import hashlib
import hmac
import json
import logging
from secrets import choice
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from . import storage
from app.core.config import settings
from app.core.db import engine, many, one, routing_lock, sql
from app.ai.evidence import perceptual_match, require_intake, summary, verify_repair, visual_signature
from app.ai.images import photo_from_bytes, read_photo
from app.core.security import require

STATUSES = ("submitted", "assigned", "in_progress", "pending_approval", "pending_confirmation",
            "resolved", "reopened", "rejected", "cancelled")
TERMINAL = ("resolved", "rejected", "cancelled")
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
log = logging.getLogger(__name__)
REPORTS = """select r.id,r.tracking_code,r.title,r.description,r.latitude,r.longitude,r.address,
                    r.status,r.priority,r.priority_reason,r.due_at,r.created_at,r.updated_at,
                    r.resolved_at,r.is_demo,r.department_id,r.ward_id,r.assigned_worker_id,r.submission_type,
                    c.name as category,c.code as category_code,d.name as department,w.name as ward,
                    u.name as worker,r.duplicate_of,r.follows_duplicate
             from civicpulse_demo.reports r
             join civicpulse_demo.categories c on c.id=r.category_id
             join civicpulse_demo.departments d on d.id=r.department_id
             left join civicpulse_demo.wards w on w.id=r.ward_id
             left join civicpulse_demo.users u on u.id=r.assigned_worker_id"""


def scope(user):
    if user["role"] == "citizen":
        return "r.citizen_id=:actor"
    if user["role"] == "worker":
        return "r.assigned_worker_id=:actor"
    return "true"


def list_reports(user, status, department, worker, search, *, page=None, page_size=None):
    conditions = [scope(user)]
    values = {"actor": user["id"]}
    for column, value in (("status", status), ("department_id", department), ("assigned_worker_id", worker)):
        if value:
            conditions.append(f"r.{column}=:{column}")
            values[column] = value
    if search:
        conditions.append("(strpos(lower(r.title),lower(:q))>0 or strpos(lower(r.tracking_code),lower(:q))>0)")
        values["q"] = search
    where = " where " + " and ".join(conditions)
    ordering = " order by r.created_at desc,r.id"
    with engine().connect() as db:
        if page is None:
            items = many(db, REPORTS + where + ordering, **values)
        else:
            total = one(db, "select count(*) as total from civicpulse_demo.reports r" + where, **values)["total"]
            items = many(db, REPORTS + where + ordering + " limit :limit offset :offset",
                         limit=page_size, offset=(page - 1) * page_size, **values)
    for report in items:
        report["possible_duplicate"] = bool(report.pop("duplicate_of"))
    if page is None:
        return items
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def get_report(db, user, report_id, lock=False):
    report = one(db, f"""select r.* from civicpulse_demo.reports r
                         where r.id=:id and {scope(user)}""" + (" for update" if lock else ""),
                 id=report_id, actor=user["id"])
    if not report:
        raise HTTPException(404, "Complaint not found.")
    return report


def detail(user, report_id):
    with engine().connect().execution_options(isolation_level="REPEATABLE READ") as db:
        report = one(db, REPORTS + f" where r.id=:id and {scope(user)}", id=report_id, actor=user["id"])
        if not report:
            raise HTTPException(404, "Complaint not found.")
        result = dict(report)
        result["possible_duplicate"] = bool(result.pop("duplicate_of"))
        result["history"] = many(db, """select h.old_status,h.new_status,h.note,h.created_at,
             case when :guest and h.actor_id is null and h.new_status in ('submitted','reopened','resolved')
                  then 'Guest' else u.name end as actor
             from civicpulse_demo.report_status_history h left join civicpulse_demo.users u on u.id=h.actor_id
             where h.report_id=:id order by h.created_at desc,h.id desc""", id=report_id,
             guest=report["submission_type"] == "guest")
        result["media"] = many(db, """select id,kind,created_at from civicpulse_demo.report_media
                                      where report_id=:id order by created_at desc,id""", id=report_id)
        result["assessments"] = many(db, """select assessment_type,predicted_label,decision,
                           details->>'explanation' as explanation,created_at from civicpulse_demo.ai_assessments
                           where report_id=:id order by created_at desc""", id=report_id)
        result["feedback"] = many(db, """select confirmed,rating,comment,created_at from civicpulse_demo.feedback
                            where report_id=:id order by created_at desc""", id=report_id)
        if user["role"] == "citizen" and report["status"] == "pending_confirmation" and not report["follows_duplicate"]:
            result["review_id"] = review_event(db, report_id)
        if user["role"] == "admin":
            result["assignments"] = many(db, """select u.name as worker,a.assigned_at,a.ended_at,
                case when a.assigned_by is null then 'Automatic' else 'Administrator' end as method
                from civicpulse_demo.assignments a join civicpulse_demo.users u on u.id=a.worker_id
                where a.report_id=:id order by a.assigned_at desc""", id=report_id)
        return result


def tracking(code):
    with engine().connect() as db:
        row = one(db, """select r.id,r.tracking_code,r.status,r.created_at,r.updated_at,r.resolved_at,
                        r.submission_type,r.follows_duplicate,c.name as category,d.name as department
                        from civicpulse_demo.reports r join civicpulse_demo.categories c on c.id=r.category_id
                        join civicpulse_demo.departments d on d.id=r.department_id
                        where r.tracking_code=:code""", code=code.upper())
        if not row:
            raise HTTPException(404, "Tracking code not found.")
        public = dict(row)
        report_id = public.pop("id")
        public["history"] = many(db, """select new_status,created_at from civicpulse_demo.report_status_history
                    where report_id=:id order by id""", id=report_id)
        return public


def history(db, report, actor_id, old, new, note=None):
    sql(db, """insert into civicpulse_demo.report_status_history
               (report_id,actor_id,old_status,new_status,note) values (:id,:actor,:old,:new,:note)""",
        id=report, actor=actor_id, old=old, new=new, note=note)


def transition(db, report, actor_id, new, note=None):
    sql(db, """update civicpulse_demo.reports
               set status=:state,updated_at=now(),
                   resolved_at=case when :state='resolved' then now() else null end
               where id=:id""", state=new, id=report["id"])
    history(db, report["id"], actor_id, report["status"], new, note)
    follow_status(db, report["id"], new)
    if new in TERMINAL:
        close_assignment(db, report["id"])


def close_assignment(db, report_id):
    sql(db, """update civicpulse_demo.assignments set ended_at=now()
               where report_id=:id and ended_at is null""", id=report_id)


def follow_status(db, original, status):
    sql(db, """with followers as (
                 select id,status from civicpulse_demo.reports where duplicate_of=:id and follows_duplicate
                    and status<>:state for update
               ), updated as (
                 update civicpulse_demo.reports r set status=:state,updated_at=now(),
                    resolved_at=case when :state='resolved' then now() else null end
                 from followers f where r.id=f.id returning r.id,f.status
               ) insert into civicpulse_demo.report_status_history(report_id,old_status,new_status,note)
                 select id,status,:state,'Linked complaint status updated.' from updated""", id=original, state=status)


WORKER_SCOPE = """(u.is_demo=r.is_demo or (
    u.is_demo and not r.is_demo and r.ward_id is null and u.ward_id is null
    and u.supabase_auth_id is not null and u.id=any(cast(:wardless_workers as uuid[]))
))"""
WORKER_JURISDICTION = """(u.ward_id is not distinct from r.ward_id and (
    r.ward_id is not null or not exists (
        select from civicpulse_demo.wards w where (left(w.code,5)='DEMO-')=r.is_demo)
))"""


def worker_availability(db, report):
    department = one(db, "select name,active from civicpulse_demo.departments where id=:id",
                     id=report["department_id"])
    if not department:
        return [], "The complaint has no department mapping."
    name = department["name"]
    if not department["active"]:
        return [], f"{name} is inactive."

    candidates = many(db, f"""select u.id,u.name,u.capacity,u.active,
                  {WORKER_SCOPE} as scope_matches, {WORKER_JURISDICTION} as jurisdiction_matches,
                  jobs.workload,jobs.other_workload
              from civicpulse_demo.reports r
              join civicpulse_demo.users u on u.department_id=r.department_id and u.role='worker'
              cross join lateral (
                  select count(*)::int as workload,
                      count(*) filter (where a.report_id<>r.id)::int as other_workload
                  from civicpulse_demo.assignments a where a.worker_id=u.id and a.ended_at is null
              ) jobs
              where r.id=:id order by jobs.other_workload,u.name,u.id""",
                      id=report["id"], wardless_workers=list(settings().wardless_worker_ids))
    stages = (
        ("active", f"All registered workers in {name} are inactive."),
        ("scope_matches", f"No active workers in {name} are configured for "
         f"{'demo' if report['is_demo'] else 'regular'} complaints."),
        ("jurisdiction_matches", f"No active workers in {name} cover this complaint's jurisdiction."
         if report["ward_id"] else f"No mapped ward or department-wide coverage is available in {name}."),
    )
    if not candidates:
        return [], f"No registered workers are mapped to {name}."
    for field, reason in stages:
        candidates = [worker for worker in candidates if worker[field]]
        if not candidates:
            return [], reason
    available = [
        {key: worker[key] for key in ("id", "name", "capacity", "workload")} | {"department": name}
        for worker in candidates if worker["other_workload"] < worker["capacity"]
    ]
    return available, None if available else f"All eligible workers in {name} are at capacity."


def eligible(db, report):
    return worker_availability(db, report)[0]


def assign(db, report, worker, actor_id):
    close_assignment(db, report["id"])
    sql(db, """insert into civicpulse_demo.assignments(report_id,worker_id,assigned_by)
               values (:id,:worker,:actor)""", id=report["id"], worker=worker, actor=actor_id)
    sql(db, """update civicpulse_demo.reports
               set assigned_worker_id=:worker,status='assigned',updated_at=now() where id=:id""",
        worker=worker, id=report["id"])
    history(db, report["id"], actor_id, report["status"], "assigned",
            "Assigned by an administrator." if actor_id else "Automatically assigned by department coverage and workload.")
    follow_status(db, report["id"], "assigned")


def retry_assignments():
    with engine().begin() as db:
        routing_lock(db)
        queued = many(db, f"""select r.* from civicpulse_demo.reports r
                join civicpulse_demo.departments d on d.id=r.department_id and d.active
                where r.status in ('submitted','reopened') and r.assigned_worker_id is null
                  and not r.follows_duplicate
                  and exists (select from civicpulse_demo.users u where u.role='worker' and u.active
                    and u.department_id=r.department_id and {WORKER_SCOPE} and {WORKER_JURISDICTION}
                    and u.capacity>(select count(*) from civicpulse_demo.assignments a
                                    where a.worker_id=u.id and a.ended_at is null))
                order by case r.priority when 'critical' then 0 when 'high' then 1 when 'medium' then 2 else 3 end,
                  r.created_at,r.id limit 20 for update of r skip locked""",
                      wardless_workers=list(settings().wardless_worker_ids))
        for report in queued:
            if workers := eligible(db, report):
                assign(db, report, workers[0]["id"], None)


def assessment(db, report, kind, outcome):
    sql(db, """insert into civicpulse_demo.ai_assessments
               (report_id,assessment_type,model_name,predicted_label,confidence,decision,details)
               values (:id,:kind,:model_name,:predicted_label,:confidence,:decision,cast(:details as jsonb))""",
        id=report, kind=kind, **(outcome | {"details": json.dumps(outcome["details"])}))


def rule_result(model, decision, **details):
    return {"model_name": model, "predicted_label": None, "confidence": None,
            "decision": decision, "details": details}


def duplicate(db, report, photo, signature):
    rows = many(db, """select prior.id,prior.status,m.sha256,m.perceptual_hash,m.visual_signature
             from civicpulse_demo.reports current
             join civicpulse_demo.reports prior on prior.category_id=current.category_id
                and prior.is_demo=current.is_demo and prior.id<>current.id
                and prior.status not in ('resolved','cancelled','rejected') and not prior.follows_duplicate
                and prior.ward_id is not distinct from current.ward_id
                and prior.created_at>=now()-interval '30 days'
                and extensions.st_dwithin(prior.location,current.location,100)
             join civicpulse_demo.report_media m on m.report_id=prior.id and m.kind='before'
             where current.id=:id order by (m.sha256=:sha) desc nulls last,prior.created_at desc
             for update of prior""",
             id=report, sha=photo.sha256)
    for row in rows:
        exact = row["sha256"] == photo.sha256
        near = perceptual_match(photo, signature, row["perceptual_hash"], row["visual_signature"])
        if exact or near:
            return row, "exact_photo" if exact else "similar_photo"
    return None, "no_match"


def media_row(db, report_id, actor_id, path, kind, photo, signature=None):
    sql(db, """insert into civicpulse_demo.report_media
               (report_id,uploaded_by,kind,bucket,object_path,sha256,perceptual_hash,mime_type,visual_signature)
               values (:id,:actor,:kind,:bucket,:path,:sha,:hash,'image/jpeg',cast(:signature as jsonb))""",
        id=report_id, actor=actor_id, kind=kind, bucket=settings().supabase_storage_bucket,
        path=path, sha=photo.sha256, hash=photo.fingerprint, signature=json.dumps(signature or visual_signature(photo)))


def object_path(report_id, kind):
    return f"{settings().storage_prefix}reports/{report_id}/{kind}/{uuid4()}.jpg"


def category_row(db, category):
    row = one(db, """select c.*,d.active from civicpulse_demo.categories c
                      join civicpulse_demo.departments d on d.id=c.department_id where c.code=:code""",
              code=category)
    if not row or not row["active"]:
        raise HTTPException(422, "Choose an active complaint category.")
    return row


def token_hash(token):
    if len(token) != 43:
        token = token.replace("-", "").upper()
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def random_code(*groups):
    return "-".join("".join(choice(CODE_ALPHABET) for _ in range(size)) for size in groups)


def cleanup_failed_upload(path):
    try:
        with engine().connect() as db:
            existing = one(db, "select 1 from civicpulse_demo.report_media where object_path=:path", path=path)
        if not existing:
            storage.cleanup(path)
    except SQLAlchemyError:
        # A disconnected COMMIT can leave an uncertain result. Keep the object until it can be reconciled.
        log.warning("Could not confirm the database state of a CivicPulse upload")


def create(user, title, description, latitude, longitude, address, category, photo, intake, guest=None, phone=None):
    require_intake(intake, category)
    if guest is None:
        require(user, "citizen")
        actor_id, is_demo = user["id"], user["is_demo"]
        name = guest_phone = secret = None
    else:
        actor_id, is_demo = None, settings().guest_is_demo
        name, guest_phone = guest
        secret = random_code(4, 4, 4, 4)
    report_id = uuid4()
    path = object_path(report_id, "before")
    with engine().connect() as db:
        category_row(db, category)
    try:
        storage.upload(path, photo.jpeg)
        with engine().begin() as db:
            routing_lock(db)
            cat = category_row(db, category)
            ward = one(db, """select id from civicpulse_demo.wards
                               where extensions.st_covers(boundary,
                                   extensions.st_setsrid(extensions.st_makepoint(:lon,:lat),4326))
                               and (left(code,5)='DEMO-')=:demo
                               order by extensions.st_area(boundary::extensions.geography),code limit 1""",
                       lon=longitude, lat=latitude, demo=is_demo)
            priority = "high" if category in {"sewage", "waste_burning"} else "medium"
            reason = "Category carries a public health risk." if priority == "high" else "Standard category priority."
            if user and phone and not user.get("phone"):
                try:
                    with db.begin_nested():
                        sql(db, "update civicpulse_demo.users set phone=:phone where id=:id and phone is null",
                            phone=phone, id=actor_id)
                except IntegrityError:
                    raise HTTPException(409, "That mobile number is already used by another account.") from None
            for _ in range(5):
                report = one(db, """insert into civicpulse_demo.reports
                         (id,tracking_code,citizen_id,category_id,department_id,ward_id,title,description,address,
                          latitude,longitude,due_at,is_demo,priority,priority_reason,
                          submission_type,guest_name,guest_phone,guest_tracking_token_hash)
                         values (:id,:code,:actor,:category,:department,:ward,:title,:description,:address,
                                 :lat,:lon,now()+make_interval(hours => :hours),:demo,:priority,:reason,
                                 :submission,:name,:phone,:secret)
                         on conflict (tracking_code) do nothing
                         returning id,tracking_code,department_id,ward_id,is_demo,status""",
                         id=report_id, code=f"CP-{random_code(4, 6)}", actor=actor_id, category=cat["id"], department=cat["department_id"],
                         ward=ward["id"] if ward else None, title=title or cat["name"], description=description,
                         address=address, lat=latitude, lon=longitude, hours=cat["sla_hours"], demo=is_demo,
                         priority=priority, reason=reason, submission="guest" if secret else "registered",
                         name=name, phone=guest_phone, secret=token_hash(secret) if secret else None)
                if report:
                    break
            else:
                raise HTTPException(503, "A tracking code could not be reserved. Please retry.")
            signature = visual_signature(photo)
            media_row(db, report_id, actor_id, path, "before", photo, signature)
            prior, decision = duplicate(db, report_id, photo, signature)
            if prior:
                sql(db, "update civicpulse_demo.reports set duplicate_of=:prior,follows_duplicate=true where id=:id",
                    prior=prior["id"], id=report_id)
            assessment(db, report_id, "intake", intake)
            assessment(db, report_id, "priority", rule_result("category rules", priority, reason=reason))
            assessment(db, report_id, "duplicate", rule_result("SHA-256 + dHash + pHash + color + PostGIS", decision,
                       radius_metres=100, max_hamming=6))
            history(db, report_id, actor_id, None, "submitted", "Complaint received.")
            status = "submitted"
            if prior:
                status = prior["status"]
                transition(db, report, None, status, "Linked to an existing active complaint.")
            elif workers := eligible(db, report):
                assign(db, report, workers[0]["id"], None)
                status = "assigned"
    except Exception:
        cleanup_failed_upload(path)
        raise
    response = {"tracking_code": report["tracking_code"], "status": status, "linked": bool(prior)}
    if secret:
        return response | {"confirmation_key": secret}
    return response | {"id": report_id, "possible_duplicate": bool(prior)}


ACTIONS = {
    "start": ("worker", {"assigned", "reopened"}, "in_progress"),
    "approve": ("admin", {"pending_approval"}, "pending_confirmation"),
    "return": ("admin", {"pending_approval"}, "in_progress"),
    "reject": ("admin", {"submitted", "assigned", "reopened"}, "rejected"),
    "confirm": ("citizen", {"pending_confirmation"}, "resolved"),
    "reopen": ("citizen", {"pending_confirmation"}, "reopened"),
    "cancel": ("citizen", {"submitted", "assigned", "reopened"}, "cancelled"),
}


def apply_action(user, report_id, action, note, rating, review_id=None):
    role, _, _ = ACTIONS[action]
    require(user, role)
    with engine().begin() as db:
        routing_lock(db)
        report = get_report(db, user, report_id, lock=True)
        return apply_transition(db, report, action, user["id"], note, rating, review_id)


def review_event(db, report_id):
    item = one(db, """select id from civicpulse_demo.report_status_history
            where report_id=:id and new_status='pending_confirmation' order by id desc limit 1""", id=report_id)
    return item["id"] if item else None


def apply_transition(db, report, action, actor_id, note, rating, review_id=None):
    _, allowed, new = ACTIONS[action]
    if report["follows_duplicate"]:
        raise HTTPException(409, "This complaint follows an existing report. The original reporter reviews the repair.")
    if action in {"approve", "return", "reject"} and not note:
        raise HTTPException(422, "Add a reason before continuing.")
    feedback = action in {"confirm", "reopen"}
    current_review = review_event(db, report["id"]) if feedback else None
    if feedback and review_id is not None:
        prior = one(db, """select confirmed from civicpulse_demo.feedback
                    where report_id=:id and review_event_id=:review""",
                    id=report["id"], review=review_id)
        if prior and prior["confirmed"] == (action == "confirm"):
            return {"status": report["status"]}
        if review_id != current_review:
            raise HTTPException(409, "New repair evidence is available. Refresh and review the current photos.")
    if report["status"] not in allowed:
        if feedback and report["status"] == new and review_id is None:
            return {"status": new}
        raise HTTPException(409, "That action is unavailable at the current status.")
    if feedback:
        if current_review is not None and review_id is None:
            raise HTTPException(409, "Refresh and review the current repair photos before responding.")
        sql(db, """insert into civicpulse_demo.feedback
                    (report_id,citizen_id,confirmed,rating,comment,submission_type,review_event_id)
                   values (:id,:citizen,:confirmed,:rating,:note,:submission,:review)""",
            id=report["id"], citizen=actor_id, confirmed=action == "confirm", rating=rating,
            note=note, submission=report["submission_type"], review=current_review)
    if action == "approve":
        note = f"Administrator exception: {note}"
    transition(db, report, actor_id, new, note)
    if action == "reopen":
        workers = eligible(db, report)
        if not any(worker["id"] == report["assigned_worker_id"] for worker in workers):
            close_assignment(db, report["id"])
            sql(db, "update civicpulse_demo.reports set assigned_worker_id=null where id=:id", id=report["id"])
            if workers:
                assign(db, dict(report) | {"status": new}, workers[0]["id"], None)
                new = "assigned"
    return {"status": new}


def guest_report(db, code, token, lock=False):
    row = one(db, """select * from civicpulse_demo.reports
                    where tracking_code=:code and submission_type='guest'""" + (" for update" if lock else ""),
              code=code.upper())
    expected = row["guest_tracking_token_hash"] if row else "0" * 64
    valid = hmac.compare_digest(expected, token_hash(token))
    if not row or not valid:
        raise HTTPException(403, "The confirmation key does not match this guest complaint.")
    return row


def guest_action(code, token, action, note, rating, review_id=None):
    with engine().begin() as db:
        routing_lock(db)
        report = guest_report(db, code, token, lock=True)
        return apply_transition(db, report, action, None, note, rating, review_id)


def guest_evidence(code, token):
    with engine().connect().execution_options(isolation_level="REPEATABLE READ") as db:
        report = guest_report(db, code, token)
        may_review = report["status"] in {"pending_confirmation", "resolved"} and not report["follows_duplicate"]
        rows = many(db, """select distinct on (kind) kind,object_path from civicpulse_demo.report_media
             where report_id=:id and bucket=:bucket and (kind='before' or :review)
             order by kind,created_at desc,id desc""", id=report["id"],
             bucket=settings().supabase_storage_bucket, review=may_review)
        review_id = review_event(db, report["id"]) if may_review else None
    return {row["kind"]: storage.signed(row["object_path"]) for row in rows} | {"review_id": review_id}


def assess_repair(db, report, classifier, photo):
    before = one(db, """select m.sha256,m.object_path,c.code from civicpulse_demo.report_media m
                        join civicpulse_demo.categories c on c.id=:category
                       where m.report_id=:id and m.kind='before' and m.bucket=:bucket
                       order by m.created_at desc limit 1""", id=report["id"],
                 category=report["category_id"], bucket=settings().supabase_storage_bucket)
    if not before:
        raise HTTPException(409, "The original evidence is unavailable. Ask an administrator to review this complaint.")
    return verify_repair(classifier, storage.download(before["object_path"]), photo, before["code"], before["sha256"])


def submit_proof(user, report_id, photo_file, note, classifier):
    require(user, "worker")
    path = None
    try:
        with engine().begin() as db:
            report = get_report(db, user, report_id, lock=True)
            if report["status"] != "in_progress":
                raise HTTPException(409, "Proof can only be submitted while the complaint is in progress.")
            if not one(db, """select id from civicpulse_demo.assignments
                               where report_id=:id and worker_id=:worker and ended_at is null""",
                       id=report_id, worker=user["id"]):
                raise HTTPException(409, "This complaint needs an active worker assignment.")
            photo = read_photo(photo_file)
            outcome = assess_repair(db, report, classifier, photo)
            assessment(db, report_id, "resolution", outcome)
            if outcome["decision"] == "verified":
                path = object_path(report_id, "after")
                storage.upload(path, photo.jpeg)
                media_row(db, report_id, user["id"], path, "after", photo)
                transition(db, report, user["id"], "pending_confirmation", note or "Repair photo verified automatically.")
    except Exception:
        if path is not None:
            cleanup_failed_upload(path)
        raise
    if outcome["decision"] != "verified":
        raise HTTPException(503 if outcome["decision"] == "unavailable" else 422,
                            outcome["details"]["explanation"])
    return {"status": "pending_confirmation", "verification": summary(outcome)}


def reprocess_legacy(user, report_id, classifier):
    require(user, "admin")
    with engine().begin() as db:
        report = get_report(db, user, report_id, lock=True)
        if report["status"] != "pending_approval" or report["follows_duplicate"]:
            raise HTTPException(409, "Only legacy evidence awaiting approval can be rechecked.")
        last = one(db, """select object_path from civicpulse_demo.report_media
                       where report_id=:id and kind='after' and bucket=:bucket
                       order by created_at desc limit 1""", id=report_id, bucket=settings().supabase_storage_bucket)
        if not last:
            raise HTTPException(409, "No previous repair photograph is available.")
        photo = photo_from_bytes(storage.download(last["object_path"]), "image/jpeg")
        outcome = assess_repair(db, report, classifier, photo)
        if outcome["decision"] == "unavailable":
            raise HTTPException(503, "Automatic repair verification is temporarily unavailable.")
        assessment(db, report_id, "resolution", outcome)
        status = "pending_confirmation" if outcome["decision"] == "verified" else "in_progress"
        transition(db, report, user["id"], status, outcome["details"]["explanation"])
    return {"status": status, "verification": summary(outcome)}


def signed_media(user, report_id, media_id):
    with engine().connect() as db:
        get_report(db, user, report_id)
        row = one(db, """select object_path,bucket from civicpulse_demo.report_media
                         where id=:media and report_id=:id""", media=media_id, id=report_id)
    if not row or row["bucket"] != settings().supabase_storage_bucket:
        raise HTTPException(404, "Photo not found.")
    return storage.signed(row["object_path"])
