"""Idempotent, clearly labeled CivicPulse demonstration fixtures."""
from datetime import datetime, timedelta, timezone
from io import BytesIO
from uuid import NAMESPACE_URL, uuid5

from PIL import Image, ImageDraw, ImageFont

from app.services import reports, storage
from app.core.config import settings
from app.core.db import engine, one, routing_lock, sql
from app.ai.images import photo_from_bytes
from app.core.security import password_hash
from app.services.supabase_auth import DEMO_ADMIN_EMAIL

CENTER = (12.9716, 77.5946)
FIXTURES = [
    ("Waste beside park entrance", "garbage", "assigned"),
    ("Pavement pothole near crossing", "pothole", "in_progress"),
    ("Burst water pipe beside footpath", "water_leak", "pending_approval"),
    ("Overflowing drain near the crossing", "sewage", "pending_confirmation"),
    ("Illegally dumped bags", "garbage", "resolved"),
    ("Recurring drainage overflow", "sewage", "reopened"),
    ("Missed collection on side lane", "missed_pickup", "submitted"),
    ("Damaged public toilet", "public_toilet", "submitted"),
    ("Waste burning on vacant land", "waste_burning", "rejected"),
    ("Mixed waste outside community bins", "mixed_waste", "cancelled"),
    ("Road surface damaged after rain", "pothole", "resolved"),
    ("Water seeping near bus shelter", "water_leak", "assigned"),
]
CHAINS = {
    "submitted": ["submitted"], "assigned": ["submitted", "assigned"],
    "in_progress": ["submitted", "assigned", "in_progress"],
    "pending_approval": ["submitted", "assigned", "in_progress", "pending_approval"],
    "pending_confirmation": ["submitted", "assigned", "in_progress", "pending_approval", "pending_confirmation"],
    "resolved": ["submitted", "assigned", "in_progress", "pending_approval", "pending_confirmation", "resolved"],
    "reopened": ["submitted", "assigned", "in_progress", "pending_approval", "pending_confirmation", "reopened"],
    "rejected": ["submitted", "rejected"], "cancelled": ["submitted", "cancelled"],
}


def stable(key):
    return uuid5(NAMESPACE_URL, f"civicpulse-demo::{key}")


def fixture_photo(number, after=False):
    image = Image.new("RGB", (640, 440), "#c9e5d8" if after else "#d7e6ec")
    draw = ImageDraw.Draw(image)
    draw.ellipse((440, 45, 532, 137), fill="#faf1c8")
    draw.polygon([(0, 210), (140, 115), (375, 245), (640, 120), (640, 440), (0, 440)], fill="#86a58e")
    draw.polygon([(0, 292), (260, 222), (640, 346), (640, 440), (0, 440)], fill="#4e5c57")
    draw.line((0, 355, 220, 273, 640, 393), fill="#e9de9e", width=4)
    if not after:
        x = 180 + (number % 5) * 56
        draw.ellipse((x, 285, x + 175, 365), fill="#383a32")
        draw.line((x + 22, 319, x + 66, 291, x + 129, 335), fill="#ae8c70", width=10)
    draw.rounded_rectangle((24, 24, 292, 95), radius=14, fill="#173629")
    draw.text((44, 42), "SYNTHETIC DEMO", fill="#ffffff", font=ImageFont.load_default(21))
    draw.text((44, 68), f"Illustration {number:02d} / {'After' if after else 'Before'}",
              fill="#bce1ca", font=ImageFont.load_default(14))
    out = BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def seed(reset_passwords=False):
    cfg = settings()
    if cfg.app_env != "development" or len(cfg.demo_password.get_secret_value()) < 10:
        raise RuntimeError("Set APP_ENV=development and DEMO_PASSWORD with at least ten characters.")
    hashed = password_hash(cfg.demo_password.get_secret_value())
    roles = [
        ("demo-citizen", "Demo Citizen", "citizen", None),
        ("demo-citizen-2", "Demo Citizen Two", "citizen", None),
        ("demo-waste", "Demo Waste Worker", "worker", "waste"),
        ("demo-roads", "Demo Roads Worker", "worker", "roads"),
        ("demo-water", "Demo Water Worker", "worker", "water"),
        ("demo-drainage", "Demo Drainage Worker", "worker", "drainage"),
    ]
    if cfg.run_mode == "local":
        roles.insert(0, ("demo-admin", "Demo Administrator", "admin", None))
    ward = stable("ward")
    paths = []
    count = 0
    try:
        with engine().begin() as db:
            routing_lock(db)
            admin_id = stable("demo-admin")
            if cfg.run_mode == "hosted":
                admin = one(db, """select id from civicpulse_demo.users where login_id=:email and role='admin'
                                    and active and is_demo and supabase_auth_id is not null""", email=DEMO_ADMIN_EMAIL)
                if not admin:
                    raise RuntimeError("Provision the hosted demo administrator before seeding hosted reports.")
                admin_id = admin["id"]
            for key, name, bounds in (
                ("ward", "Central Demo Ward", (77.55, 12.94, 77.64, 13.01)),
                ("ward-east", "East Demo Ward", (77.64, 12.94, 77.73, 13.01)),
            ):
                west, south, east, north = bounds
                sql(db, """insert into civicpulse_demo.wards(id,code,name,boundary)
                      values (:id,:code,:name,extensions.st_multi(
                        extensions.st_makeenvelope(:west,:south,:east,:north,4326)))
                      on conflict(id) do nothing""", id=stable(key), code="DEMO-"+key.upper(),
                    name=name, west=west, south=south, east=east, north=north)
            for login, name, role, department in roles:
                account = one(db, """insert into civicpulse_demo.users
                     (id,role,name,login_id,password_hash,department_id,ward_id,capacity,is_demo)
                     values (:id,:role,:name,:login,:hash,
                       (select id from civicpulse_demo.departments where code=:department),:ward,5,true)
                     on conflict(id) do update set password_hash=excluded.password_hash
                     where civicpulse_demo.users.is_demo and :reset returning id""",
                    id=stable(login), role=role, name=name, login=login, hash=hashed,
                    department=department, ward=ward if department else None, reset=reset_passwords)
                if account and reset_passwords:
                    sql(db, "delete from civicpulse_demo.sessions where user_id=:id", id=account["id"])
            for number, (title, category, status) in enumerate(FIXTURES, 1):
                chain = CHAINS[status]
                cat = one(db, """select c.*,d.code as department from civicpulse_demo.categories c
                    join civicpulse_demo.departments d on d.id=c.department_id where c.code=:code""",
                          code=category)
                worker = stable("demo-" + cat["department"]) if "assigned" in chain else None
                report_id = stable(f"report-{number}")
                citizen = stable("demo-citizen" if number % 2 else "demo-citizen-2")
                instant = datetime.now(timezone.utc) - timedelta(hours=number * 6)
                due = instant + timedelta(hours=cat["sla_hours"])
                row = one(db, """insert into civicpulse_demo.reports
                    (id,tracking_code,citizen_id,category_id,department_id,ward_id,assigned_worker_id,
                     title,description,address,latitude,longitude,status,priority,due_at,is_demo,
                     created_at,updated_at,resolved_at)
                    values (:id,:code,:citizen,:category,:department,:ward,:worker,:title,
                            'Synthetic example for the CivicPulse demonstration.',
                            'Central Demo Ward',:lat,:lon,:status,:priority,:due,true,:created,:updated,:resolved)
                    on conflict(id) do nothing returning id""", id=report_id,
                    code=f"CP-DEMO-{number:03d}", citizen=citizen, category=cat["id"],
                    department=cat["department_id"], ward=ward, worker=worker, title=title,
                    lat=CENTER[0]+number*0.001, lon=CENTER[1]+number*0.001,
                    status=status, priority="high" if category in {"sewage","waste_burning"} else "medium",
                    due=due, created=instant, updated=instant+timedelta(minutes=len(chain)),
                    resolved=instant+timedelta(minutes=len(chain)) if status=="resolved" else None)
                if not row:
                    continue
                count += 1
                if worker:
                    sql(db, """insert into civicpulse_demo.assignments(report_id,worker_id,assigned_at,ended_at)
                          values (:id,:worker,:instant,:ended)""", id=report_id, worker=worker, instant=instant,
                        ended=instant+timedelta(minutes=len(chain)) if status=="resolved" else None)
                actors = {"submitted": citizen, "assigned": None, "in_progress": worker,
                          "pending_approval": worker, "pending_confirmation": admin_id,
                          "resolved": citizen, "reopened": citizen, "rejected": admin_id,
                          "cancelled": citizen}
                old = None
                for idx, state in enumerate(chain):
                    sql(db, """insert into civicpulse_demo.report_status_history
                               (report_id,actor_id,old_status,new_status,note,created_at)
                               values (:id,:actor,:old,:new,'Synthetic demo history.',:instant)""",
                        id=report_id, actor=actors[state], old=old, new=state,
                        instant=instant+timedelta(minutes=idx))
                    old = state
                for kind in (["before", "after"] if "pending_approval" in chain else ["before"]):
                    after = kind == "after"
                    path = reports.object_path(report_id, kind)
                    photo = photo_from_bytes(fixture_photo(number, after), "image/png")
                    paths.append(path)
                    storage.upload(path, photo.jpeg)
                    reports.media_row(db, report_id, worker if after else citizen, path, kind, photo)
                reports.assessment(db, report_id, "intake",
                                   reports.rule_result("manual", "demo_fixture", synthetic=True))
                if status in {"resolved", "reopened"}:
                    sql(db, """insert into civicpulse_demo.feedback(report_id,citizen_id,confirmed,rating,comment)
                        values (:id,:citizen,:confirmed,:rating,'Synthetic demo feedback.')""",
                        id=report_id, citizen=citizen, confirmed=status=="resolved",
                        rating=5 if status=="resolved" else 2)
            for number, segregation in enumerate(("segregated","mixed","partly_segregated","locked"), 1):
                household = stable(f"household-{number}")
                sql(db, """insert into civicpulse_demo.households(id,household_code,ward_id,address,is_demo)
                     values (:id,:code,:ward,:address,true) on conflict(id) do nothing""",
                    id=household, code=f"DEMO-H{number:02d}", ward=ward,
                    address=f"Demo Lane, building {number}")
                sql(db, """insert into civicpulse_demo.waste_collections
                     (id,household_id,worker_id,segregation_status,note,is_demo)
                     values (:id,:household,:worker,:status,'Synthetic demo collection',true)
                     on conflict(id) do nothing""", id=stable(f"collection-{number}"), household=household,
                    worker=stable("demo-waste"), status=segregation)
    except Exception:
        for path in paths:
            storage.cleanup(path)
        raise
    print(f"Demo seed complete. Added {count} reports.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--reset-passwords", action="store_true")
    args = parser.parse_args()
    seed(args.reset_passwords)
