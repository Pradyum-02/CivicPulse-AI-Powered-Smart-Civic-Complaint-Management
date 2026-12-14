from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError

from app.core.db import engine, many, one, routing_lock, sql
from .reports import STATUSES, assign, get_report, worker_availability
from app.core.security import password_hash, require


class DepartmentInput(BaseModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]{1,29}$")
    name: str = Field(min_length=2, max_length=100)
    active: bool = True


class WorkerInput(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    login_id: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.@-]{2,63}$")
    password: str | None = Field(default=None, min_length=10, max_length=128)
    department_id: UUID
    ward_id: UUID | None = None
    capacity: int = Field(default=5, ge=1, le=100)
    active: bool = True
    is_demo: bool = False


def public_categories():
    with engine().connect() as db:
        return active_categories(db)


def active_categories(db):
    return many(db, """select c.id,c.code,c.name,c.sla_hours,d.name as department
                       from civicpulse_demo.categories c
                       join civicpulse_demo.departments d on d.id=c.department_id
                       where d.active order by c.name""")


def catalog():
    with engine().connect() as db:
        return {
            "categories": active_categories(db),
            "departments": many(db, "select id,code,name,active from civicpulse_demo.departments order by name"),
            "wards": many(db, "select id,code,name from civicpulse_demo.wards order by name"),
        }


def workers_list(user):
    require(user, "admin")
    with engine().connect() as db:
        return many(db, """select u.id,u.name,u.login_id,u.department_id,u.ward_id,u.capacity,
                    u.is_demo,u.active,d.name as department,w.name as ward,count(a.id)::int as workload
              from civicpulse_demo.users u
              left join civicpulse_demo.departments d on d.id=u.department_id
              left join civicpulse_demo.wards w on w.id=u.ward_id
              left join civicpulse_demo.assignments a on a.worker_id=u.id and a.ended_at is null
              where u.role='worker' group by u.id,d.name,w.name order by u.name""")


def save_worker(user, payload, worker_id=None):
    require(user, "admin")
    if worker_id is None and not payload.password:
        raise HTTPException(422, "A password is required for a new worker.")
    data = payload.model_dump(exclude={"password"})
    data["login_id"] = payload.login_id.lower()
    data["hash"] = password_hash(payload.password) if payload.password else None
    try:
        with engine().begin() as db:
            routing_lock(db)
            if not one(db, "select id from civicpulse_demo.departments where id=:id and active",
                       id=payload.department_id):
                raise HTTPException(422, "Choose an active department.")
            if payload.ward_id and not one(db, """select id from civicpulse_demo.wards
                   where id=:id and (left(code,5)='DEMO-')=:demo""",
                   id=payload.ward_id, demo=payload.is_demo):
                raise HTTPException(422, "Choose a ward that matches the worker's demo setting.")
            if worker_id is None:
                row = one(db, """insert into civicpulse_demo.users
                   (role,name,login_id,password_hash,department_id,ward_id,capacity,active,is_demo)
                   values ('worker',:name,:login_id,:hash,:department_id,:ward_id,:capacity,:active,:is_demo)
                   returning id""", **data)
            else:
                previous = one(db, """select u.*, (select count(*) from civicpulse_demo.assignments a
                           where a.worker_id=u.id and a.ended_at is null) as workload
                           from civicpulse_demo.users u where u.role='worker' and u.id=:id""", id=worker_id)
                if not previous:
                    raise HTTPException(404, "Worker not found.")
                jurisdiction_changed = any(previous[field] != data[field]
                                           for field in ("department_id", "ward_id", "is_demo"))
                if previous["workload"] and (jurisdiction_changed or not payload.active
                                              or previous["workload"] > payload.capacity):
                    raise HTTPException(409, "Reassign active complaints before changing this worker.")
                row = one(db, """update civicpulse_demo.users
                     set name=:name,login_id=:login_id,password_hash=coalesce(:hash,password_hash),
                         department_id=:department_id,ward_id=:ward_id,capacity=:capacity,
                         active=:active,is_demo=:is_demo where id=:id returning id""", id=worker_id, **data)
                if payload.password or not payload.active or jurisdiction_changed:
                    sql(db, "delete from civicpulse_demo.sessions where user_id=:id", id=worker_id)
    except IntegrityError:
        raise HTTPException(409, "That login ID is already in use.") from None
    return dict(row)


def save_department(user, payload, department_id=None):
    require(user, "admin")
    try:
        with engine().begin() as db:
            routing_lock(db)
            if department_id is None:
                row = one(db, """insert into civicpulse_demo.departments(code,name,active)
                             values (:code,:name,:active) returning id""", **payload.model_dump())
            else:
                if not payload.active and one(db, """select id from civicpulse_demo.reports
                       where department_id=:id and status not in ('resolved','rejected','cancelled') limit 1""",
                       id=department_id):
                    raise HTTPException(409, "Resolve active complaints before deactivating this department.")
                row = one(db, """update civicpulse_demo.departments set code=:code,name=:name,active=:active
                             where id=:id returning id""", id=department_id, **payload.model_dump())
            if not row:
                raise HTTPException(404, "Department not found.")
    except IntegrityError:
        raise HTTPException(409, "That department code is already in use.") from None
    return dict(row)


def metrics(user):
    require(user, "admin")
    with engine().connect() as db:
        # Single scan and snapshot for totals, status counts and SLA indicators.
        counts = ", ".join(f"count(*) filter (where status='{s}')::int as n_{s}" for s in STATUSES)
        extras = dict(one(db, f"""select {counts}, count(*)::int as total,
                      count(*) filter (where due_at<now() and status not in
                        ('resolved','cancelled','rejected'))::int as overdue,
                      count(*) filter (where priority in ('high','critical'))::int as high_priority,
                      count(*) filter (where status in ('submitted','reopened')
                        and assigned_worker_id is null and not follows_duplicate)::int as unassigned,
                      count(*) filter (where status='pending_approval' and not follows_duplicate)::int as legacy_review,
                      round((percentile_cont(.5) within group (order by
                        extract(epoch from resolved_at-created_at)/3600)
                        filter (where status='resolved' and not follows_duplicate))::numeric,1)
                        as median_resolution_hours
                      from civicpulse_demo.reports"""))
        departments = many(db, """select d.name,count(r.id)::int as total from civicpulse_demo.departments d
                   left join civicpulse_demo.reports r on r.department_id=d.id group by d.id order by total desc,d.name""")
        waste = many(db, """select coalesce(w.name,'Outside mapped wards') as ward,
                   c.segregation_status,count(*)::int as total from civicpulse_demo.waste_collections c
                   join civicpulse_demo.households h on h.id=c.household_id
                   left join civicpulse_demo.wards w on w.id=h.ward_id
                   group by 1,2 order by 1,2""")
    statuses = {s: extras.pop(f"n_{s}") for s in STATUSES}
    return extras | {"statuses": statuses, "departments": departments, "waste": waste}


ASSIGNABLE = {"submitted", "assigned", "in_progress", "reopened"}


def eligibility(user, report_id, include_reason=False):
    require(user, "admin")
    with engine().connect() as db:
        report = get_report(db, user, report_id)
        if report["follows_duplicate"]:
            workers, reason = [], "This complaint follows an existing report and has no separate assignment."
        elif report["status"] not in ASSIGNABLE:
            workers, reason = [], "This complaint cannot be assigned at its current status."
        else:
            workers, reason = worker_availability(db, report)
    if not include_reason:
        return workers
    alternatives = [worker for worker in workers if worker["id"] != report["assigned_worker_id"]]
    if workers and not alternatives:
        reason = f"{workers[0]['name']} is already assigned. No other eligible workers are available."
    return {"workers": alternatives, "unavailable_reason": reason}


def reassign(user, report_id, worker_id):
    require(user, "admin")
    with engine().begin() as db:
        routing_lock(db)
        report = get_report(db, user, report_id, lock=True)
        if report["status"] not in ASSIGNABLE or report["follows_duplicate"]:
            raise HTTPException(409, "This complaint cannot be reassigned at its current status.")
        if worker_id == report["assigned_worker_id"] and one(db, """select id from civicpulse_demo.assignments
              where report_id=:id and worker_id=:worker and ended_at is null""", id=report_id, worker=worker_id):
            return {"status": report["status"]}
        workers, reason = worker_availability(db, report)
        if not any(worker["id"] == worker_id for worker in workers):
            raise HTTPException(422, reason or "That worker is no longer eligible. Choose an available worker.")
        assign(db, report, worker_id, user["id"])
    return {"status": "assigned"}
