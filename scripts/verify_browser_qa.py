"""Verify the two local Chrome workflows and remove exactly their synthetic records."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("CIVICPULSE_ENV_FILE", str(ROOT / ".runtime/local.env"))

from app.core.config import settings
from app.core.db import engine, many, one, sql
from app.services import storage

QA = ROOT / ".runtime/qa/automation/chrome-local"
EXPECTED = ["submitted", "assigned", "in_progress", "pending_confirmation", "resolved"]


def load(name):
    return json.loads((QA / f"{name}.json").read_text(encoding="utf-8"))


def verify_and_clean():
    if settings().run_mode != "local":
        raise RuntimeError("This verifier is restricted to the standalone development database.")
    outcomes, paths, ids = [], [], []
    with engine().begin() as db:
        for origin in ("registered", "guest"):
            capture = load(origin)
            row = one(db, """select id,tracking_code,title,description,submission_type,is_demo,guest_name,
                   citizen_id is null as anonymous,status, resolved_at
                   from civicpulse_demo.reports where tracking_code=:code for update""", code=capture["code"])
            if (not row or row["description"] or row["submission_type"] != origin
                    or (origin == "registered" and not row["title"].startswith("Automation Browser QA"))
                    or (origin == "guest" and row["guest_name"] != "Automation Browser QA Guest")
                    or not row["is_demo"] or (capture.get("id") and str(row["id"]) != capture["id"])):
                raise RuntimeError("The browser capture does not match the current synthetic report.")
            ids.append(row["id"])
            events = many(db, """select new_status from civicpulse_demo.report_status_history
                                 where report_id=:id order by id""", id=row["id"])
            media = many(db, """select object_path,kind from civicpulse_demo.report_media
                               where report_id=:id order by kind""", id=row["id"])
            feedback = one(db, """select confirmed,submission_type from civicpulse_demo.feedback
                                  where report_id=:id order by created_at desc limit 1""", id=row["id"])
            assignment = one(db, """select ended_at is not null as closed from civicpulse_demo.assignments
                                    where report_id=:id""", id=row["id"])
            statuses = [event["new_status"] for event in events]
            if (row["status"] != "resolved" or not row["resolved_at"] or statuses != EXPECTED
                    or row["anonymous"] != (origin == "guest") or [p["kind"] for p in media] != ["after", "before"]
                    or not feedback or not feedback["confirmed"] or feedback["submission_type"] != origin
                    or not assignment or not assignment["closed"]):
                raise RuntimeError(f"The {origin} browser workflow did not persist a completed lifecycle.")
            outcomes.append({"type": origin, "tracking_code": row["tracking_code"], "status": row["status"],
                             "events": statuses, "photos": len(media), "confirmation": True})
            paths.extend(item["object_path"] for item in media)
        mobile = load("mobile")
        sql(db, "delete from civicpulse_demo.reports where id=any(cast(:ids as uuid[]))", ids=ids)
        sql(db, """delete from civicpulse_demo.users
               where id=:id and login_id=:login and role='citizen' and name='Mobile QA Citizen'""",
            id=mobile["id"], login=mobile["loginId"])
        if (QA / "directory.json").exists():
            directory = load("directory")
            if directory.get("workerId"):
                sql(db, """delete from civicpulse_demo.users where id=:id and login_id=:login
                           and role='worker' and name='Synthetic Browser QA Worker'""",
                    id=directory["workerId"], login=directory["loginId"])
            sql(db, """delete from civicpulse_demo.departments where id=:id and code=:code
                       and name in ('Synthetic Browser QA Department','Updated Browser QA Department')""",
                id=directory["departmentId"], code=directory["code"])
    for path in paths:
        image = storage.local_path(path)
        image.unlink(missing_ok=True)
        stop = settings().runtime_dir / "media" / settings().storage_prefix / "reports"
        for parent in (image.parent, image.parent.parent):
            if parent.is_relative_to(stop) and parent != stop and parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()
    (QA / "verified.json").write_text(json.dumps(outcomes, indent=2), encoding="utf-8")
    print(json.dumps(outcomes))
    print("Removed the verified browser complaints, their photo objects, and the test accounts and directory entries.")


if __name__ == "__main__":
    verify_and_clean()
