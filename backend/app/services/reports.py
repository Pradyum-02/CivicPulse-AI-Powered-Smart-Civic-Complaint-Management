import hashlib
import hmac
import json
import logging
from secrets import token_urlsafe
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from . import storage
from app.core.config import settings
from app.core.db import engine, many, one, routing_lock, sql
from app.ai.images import distance, read_photo
from app.core.security import require

STATUSES = ("submitted", "assigned", "in_progress", "pending_approval", "pending_confirmation",
            "resolved", "reopened", "rejected", "cancelled")
TERMINAL = ("resolved", "rejected", "cancelled")
log = logging.getLogger(__name__)
REPORTS = """select r.id,r.tracking_code,r.title,r.description,r.latitude,r.longitude,r.address,
                    r.status,r.priority,r.priority_reason,r.due_at,r.created_at,r.updated_at,
                    r.resolved_at,r.is_demo,r.department_id,r.ward_id,r.assigned_worker_id,r.submission_type,
                    c.name as category,c.code as category_code,d.name as department,w.name as ward,
                    u.name as worker,r.duplicate_of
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
    with engine().connect() as db:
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
        result["assessments"] = many(db, """select model_name,assessment_type,predicted_label,
                           confidence,decision,details,created_at from civicpulse_demo.ai_assessments
                           where report_id=:id order by created_at desc""", id=report_id)
        result["feedback"] = many(db, """select confirmed,rating,comment,created_at from civicpulse_demo.feedback
                            where report_id=:id order by created_at desc""", id=report_id)
        if user["role"] == "admin":
            result["assignments"] = many(db, """select u.name as worker,a.assigned_at,a.ended_at,
                case when a.assigned_by is null then 'Automatic' else 'Administrator' end as method
                from civicpulse_demo.assignments a join civicpulse_demo.users u on u.id=a.worker_id
                where a.report_id=:id order by a.assigned_at desc""", id=report_id)
        return result


def tracking(code):
    with engine().connect() as db:
        row = one(db, """select r.id,r.tracking_code,r.status,r.created_at,r.updated_at,r.resolved_at,
                        r.submission_type,c.name as category,d.name as department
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
    if new in TERMINAL:
        close_assignment(db, report["id"])


def close_assignment(db, report_id):
    sql(db, """update civicpulse_demo.assignments set ended_at=now()
               where report_id=:id and ended_at is null""", id=report_id)


def eligible(db, report):
    return many(db, """select u.id,u.name,u.capacity,count(a.id)::int as workload
              from civicpulse_demo.users u
              join civicpulse_demo.departments d on d.id=u.department_id and d.active
              left join civicpulse_demo.assignments a on a.worker_id=u.id and a.ended_at is null
                    and a.report_id<>:report
              where u.role='worker' and u.active and u.department_id=:department
                and u.ward_id is not distinct from cast(:ward as uuid)
                and u.is_demo=:demo
              group by u.id having count(a.id)<u.capacity
              order by workload,u.name,u.id""", report=report["id"], department=report["department_id"],
                ward=report["ward_id"], demo=report["is_demo"])


def assign(db, report, worker, actor_id):
    close_assignment(db, report["id"])
    sql(db, """insert into civicpulse_demo.assignments(report_id,worker_id,assigned_by)
               values (:id,:worker,:actor)""", id=report["id"], worker=worker, actor=actor_id)
    sql(db, """update civicpulse_demo.reports
               set assigned_worker_id=:worker,status='assigned',updated_at=now() where id=:id""",
        worker=worker, id=report["id"])
    history(db, report["id"], actor_id, report["status"], "assigned",
            "Assigned by an administrator." if actor_id else "Automatically assigned by workload and ward.")


def assessment(db, report, kind, outcome):
    sql(db, """insert into civicpulse_demo.ai_assessments
               (report_id,assessment_type,model_name,predicted_label,confidence,decision,details)
               values (:id,:kind,:model_name,:predicted_label,:confidence,:decision,cast(:details as jsonb))""",
        id=report, kind=kind, **(outcome | {"details": json.dumps(outcome["details"])}))


def rule_result(model, decision, **details):
    return {"model_name": model, "predicted_label": None, "confidence": None,
            "decision": decision, "details": details}


def duplicate(db, report, photo):
    rows = many(db, """select prior.id,m.sha256,m.perceptual_hash
             from civicpulse_demo.reports current
             join civicpulse_demo.reports prior on prior.category_id=current.category_id
                and prior.is_demo=current.is_demo and prior.id<>current.id
                and prior.status not in ('cancelled','rejected')
                and prior.created_at>=now()-interval '30 days'
                and extensions.st_dwithin(prior.location,current.location,100)
             join civicpulse_demo.report_media m on m.report_id=prior.id and m.kind='before'
             where current.id=:id order by (m.sha256=:sha) desc nulls last,prior.created_at desc""",
             id=report, sha=photo.sha256)
    for row in rows:
        exact = row["sha256"] == photo.sha256
        near = row["perceptual_hash"] and distance(photo.fingerprint, row["perceptual_hash"]) <= 6
        if exact or near:
            return row["id"], "exact_photo" if exact else "similar_photo"
    return None, "no_match"


def media_row(db, report_id, actor_id, path, kind, photo):
    sql(db, """insert into civicpulse_demo.report_media
               (report_id,uploaded_by,kind,bucket,object_path,sha256,perceptual_hash,mime_type)
               values (:id,:actor,:kind,:bucket,:path,:sha,:hash,'image/jpeg')""",
        id=report_id, actor=actor_id, kind=kind, bucket=settings().supabase_storage_bucket,
        path=path, sha=photo.sha256, hash=photo.fingerprint)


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
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def cleanup_failed_upload(path):
    try:
        with engine().connect() as db:
            existing = one(db, "select 1 from civicpulse_demo.report_media where object_path=:path", path=path)
        if not existing:
            storage.cleanup(path)
    except SQLAlchemyError:
        # A disconnected COMMIT can leave an uncertain result. Keep the object until it can be reconciled.
        log.warning("Could not confirm the database state of a CivicPulse upload")


def create(user, title, description, latitude, longitude, address, category, photo, intake, guest=None):
    if guest is None:
        require(user, "citizen")
        actor_id, is_demo = user["id"], user["is_demo"]
        name = phone = secret = None
    else:
        if intake["decision"] == "unsupported":
            raise HTTPException(422, "The photo appears unrelated to a civic issue. Upload a clear photo of the issue.")
        actor_id, is_demo = None, settings().guest_is_demo
        name, phone = guest
        secret = token_urlsafe(32)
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
            report = one(db, """insert into civicpulse_demo.reports
                         (id,citizen_id,category_id,department_id,ward_id,title,description,address,
                          latitude,longitude,due_at,is_demo,priority,priority_reason,
                          submission_type,guest_name,guest_phone,guest_tracking_token_hash)
                         values (:id,:actor,:category,:department,:ward,:title,:description,:address,
                                 :lat,:lon,now()+make_interval(hours => :hours),:demo,:priority,:reason,
                                 :submission,:name,:phone,:secret)
                         returning id,tracking_code,department_id,ward_id,is_demo,status""",
                         id=report_id, actor=actor_id, category=cat["id"], department=cat["department_id"],
                         ward=ward["id"] if ward else None, title=title or cat["name"], description=description,
                         address=address, lat=latitude, lon=longitude, hours=cat["sla_hours"], demo=is_demo,
                         priority=priority, reason=reason, submission="guest" if secret else "registered",
                         name=name, phone=phone, secret=token_hash(secret) if secret else None)
            media_row(db, report_id, actor_id, path, "before", photo)
            prior, decision = duplicate(db, report_id, photo)
            if prior:
                sql(db, "update civicpulse_demo.reports set duplicate_of=:prior where id=:id",
                    prior=prior, id=report_id)
            assessment(db, report_id, "intake", intake)
            assessment(db, report_id, "priority", rule_result("category rules", priority, reason=reason))
            assessment(db, report_id, "duplicate", rule_result("SHA-256 + dHash + PostGIS", decision,
                       radius_metres=100, max_hamming=6))
            history(db, report_id, actor_id, None, "submitted", "Complaint received.")
            workers = eligible(db, report)
            if workers:
                assign(db, report, workers[0]["id"], None)
    except Exception:
        cleanup_failed_upload(path)
        raise
    response = {"tracking_code": report["tracking_code"], "status": "assigned" if workers else "submitted"}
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


def apply_action(user, report_id, action, note, rating):
    role, _, _ = ACTIONS[action]
    require(user, role)
    with engine().begin() as db:
        routing_lock(db)
        report = get_report(db, user, report_id, lock=True)
        return apply_transition(db, report, action, user["id"], note, rating)


def apply_transition(db, report, action, actor_id, note, rating):
    _, allowed, new = ACTIONS[action]
    if action in {"return", "reopen", "reject"} and not note:
        raise HTTPException(422, "Add a reason before continuing.")
    if report["status"] not in allowed:
        raise HTTPException(409, "That action is unavailable at the current status.")
    if action in {"confirm", "reopen"}:
        sql(db, """insert into civicpulse_demo.feedback(report_id,citizen_id,confirmed,rating,comment,submission_type)
                   values (:id,:citizen,:confirmed,:rating,:note,:submission)""",
            id=report["id"], citizen=actor_id, confirmed=action == "confirm", rating=rating,
            note=note, submission=report["submission_type"])
    transition(db, report, actor_id, new, note)
    return {"status": new}


def guest_report(db, code, token, lock=False):
    row = one(db, """select id,status,submission_type,guest_tracking_token_hash from civicpulse_demo.reports
                    where tracking_code=:code and submission_type='guest'""" + (" for update" if lock else ""),
              code=code.upper())
    expected = row["guest_tracking_token_hash"] if row else "0" * 64
    valid = hmac.compare_digest(expected, token_hash(token))
    if not row or not valid:
        raise HTTPException(403, "The confirmation key does not match this guest complaint.")
    return row


def guest_action(code, token, action, note, rating):
    with engine().begin() as db:
        routing_lock(db)
        report = guest_report(db, code, token, lock=True)
        return apply_transition(db, report, action, None, note, rating)


def guest_evidence(code, token):
    with engine().connect() as db:
        report = guest_report(db, code, token)
        if report["status"] not in {"pending_confirmation", "resolved"}:
            raise HTTPException(409, "Approved repair evidence is not available yet.")
        rows = many(db, """select distinct on (kind) kind,object_path from civicpulse_demo.report_media
             where report_id=:id and bucket=:bucket order by kind,created_at desc,id desc""",
             id=report["id"], bucket=settings().supabase_storage_bucket)
    return {row["kind"]: storage.signed(row["object_path"]) for row in rows}


def submit_proof(user, report_id, photo_file, note):
    require(user, "worker")
    path = None
    try:
        with engine().begin() as db:
            report = get_report(db, user, report_id, lock=True)
            if report["status"] != "in_progress":
                raise HTTPException(409, "Proof can only be submitted while the complaint is in progress.")
            photo = read_photo(photo_file)
            before = one(db, """select sha256,perceptual_hash from civicpulse_demo.report_media
                       where report_id=:id and kind='before' order by created_at desc limit 1""", id=report_id)
            if before and before["sha256"] == photo.sha256:
                raise HTTPException(422, "Upload a new photo showing the completed work.")
            hamming = (distance(before["perceptual_hash"], photo.fingerprint)
                       if before and before["perceptual_hash"] else None)
            decision = "similar_evidence_needs_review" if hamming is not None and hamming <= 6 else "manual_review"
            path = object_path(report_id, "after")
            storage.upload(path, photo.jpeg)
            media_row(db, report_id, user["id"], path, "after", photo)
            assessment(db, report_id, "resolution", rule_result("SHA-256 + dHash", decision,
                       hamming_distance=hamming, requires_admin_and_citizen=True))
            transition(db, report, user["id"], "pending_approval", note or "Resolution photo submitted.")
    except Exception:
        if path is not None:
            cleanup_failed_upload(path)
        raise
    return {"status": "pending_approval"}


def signed_media(user, report_id, media_id):
    with engine().connect() as db:
        get_report(db, user, report_id)
        row = one(db, """select object_path,bucket from civicpulse_demo.report_media
                         where id=:media and report_id=:id""", media=media_id, id=report_id)
    if not row or row["bucket"] != settings().supabase_storage_bucket:
        raise HTTPException(404, "Photo not found.")
    return storage.signed(row["object_path"])
