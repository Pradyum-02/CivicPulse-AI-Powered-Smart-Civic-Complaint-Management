from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.db import engine, many, one, sql
from app.core.rate_limit import RateLimiter
from app.ai.images import MAX_UPLOAD, Classifier, photo_from_bytes
from app.ai.evidence import intake_assessment, result
from app.api import guest as guest_api, reports as reports_api
from app.main import app
from app.seed import fixture_photo
from app.services import reports
from app.services.storage import cleanup


@pytest.fixture(scope="module", autouse=True)
def live_app():
    assert settings().run_mode == "local", "Tests require the standalone local development database."
    with TestClient(app):
        yield


@pytest.fixture(autouse=True)
def isolated_request_limits(live_app):
    app.state.rate_limiter = RateLimiter()


@pytest.fixture
def accounts():
    clients = {}
    for role, username in (("citizen", "demo-citizen"), ("other", "demo-citizen-2"),
                           ("waste", "demo-waste"), ("roads", "demo-roads"), ("admin", "demo-admin")):
        client = TestClient(app)
        assert client.post("/api/auth/login", json={
            "login_id": username, "password": settings().demo_password.get_secret_value()
        }).status_code == 200
        clients[role] = client
    yield clients
    for client in clients.values():
        client.post("/api/auth/logout")
        client.close()


def test_workspace_scope(accounts):
    for role in ("citizen", "roads", "admin"):
        client = accounts[role]
        admin = role == "admin"
        result = client.get("/api/workspace").json()
        assert result["queue"] == client.get("/api/admin/reports?page_size=100" if admin else "/api/reports").json()
        assert result["configuration"] == client.get("/api/catalog").json()
        assert result["staff"] is None
        staff = client.get("/api/workspace?workers=true")
        if admin:
            assert result["counts"] == client.get("/api/admin/metrics").json()
            assert staff.json()["staff"] == client.get("/api/admin/workers").json()
        else:
            assert result["counts"] is None and staff.status_code == 403


@pytest.fixture
def deterministic_assessments(monkeypatch):
    # Synthetic inputs isolate workflow and database behavior. The real classifier is evaluated separately.
    road_hash = photo_from_bytes(fixture_photo(901), "image/png").sha256

    def intake(_classifier, photo):
        return result("accepted", "Fixture photo accepted.", label="pothole" if photo.sha256 == road_hash else "garbage")

    monkeypatch.setattr(reports_api, "intake_assessment", intake)
    monkeypatch.setattr(guest_api, "intake_assessment", intake)


@pytest.fixture
def complaint_factory(accounts, deterministic_assessments):
    created = []

    def make(number=37, latitude="12.950", category="garbage"):
        result = accounts["citizen"].post("/api/reports", data={
            "title": f"QA test complaint {uuid4().hex[:8]}",
            "phone": "5557770011",
            "latitude": latitude, "longitude": "77.560", "category": category,
        }, files={"photo": ("issue.png", fixture_photo(901 if category == "pothole" else number), "image/png")})
        assert result.status_code == 201, result.text
        data = result.json()
        created.append(data["id"])
        return data

    yield make
    for report_id in reversed(created):
        with engine().begin() as db:
            photos = many(db, "select object_path from civicpulse_demo.report_media where report_id=:id", id=report_id)
            sql(db, "delete from civicpulse_demo.reports where id=:id", id=report_id)
        for photo in photos:
            cleanup(photo["object_path"])


def test_database_and_postgis():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["postgis"] is True
    with engine().connect() as db:
        assert one(db, """select count(*) as count from civicpulse_demo.categories""")["count"] == 8
        assert one(db, "select count(*) as count from pg_tables where schemaname='public'")["count"] == 0


def test_registration_and_revoked_session():
    client = TestClient(app)
    client_id = f"qa-{uuid4().hex}"
    credentials = {"login_id": client_id, "password": "Registration-QA-2026!"}
    assert client.get("/api/reports").status_code == 401
    assert client.post("/api/auth/register", json=credentials | {"name": "QA Citizen", "role": "admin"}).status_code == 422
    result = client.post("/api/auth/register", json=credentials | {"name": "QA Citizen"})
    assert result.status_code == 201
    user_id = result.json()["id"]
    try:
        assert result.json()["role"] == "citizen"
        assert client.get("/api/auth/me").json()["id"] == user_id
        assert client.get("/api/admin/metrics").status_code == 403
        session_cookie = client.cookies.get("civicpulse_session")
        assert client.post("/api/auth/logout").status_code == 204
        client.cookies.set("civicpulse_session", session_cookie)
        assert client.get("/api/auth/me").status_code == 401
        assert client.post("/api/auth/login", json=credentials | {"password": "incorrect"}).status_code == 401
        assert client.post("/api/auth/login", headers={"Origin": "https://example.org"}, json=credentials).status_code == 403
        assert client.post("/api/auth/login", json=credentials).status_code == 200
        with engine().connect() as db:
            row = one(db, "select password_hash from civicpulse_demo.users where id=:id", id=user_id)
            assert row["password_hash"].startswith("$argon2id$")
    finally:
        with engine().begin() as db:
            sql(db, "delete from civicpulse_demo.users where id=:id", id=user_id)
        client.close()


def test_validation_and_model_unavailability(accounts, tmp_path):
    citizen = accounts["citizen"]
    assert citizen.post("/api/analysis", files={"photo": ("bad.png", b"invalid", "image/png")}).status_code == 422
    assert citizen.post("/api/analysis", files={"photo": ("bad.gif", fixture_photo(37), "image/gif")}).status_code == 415
    assert citizen.post("/api/analysis", files={"photo": ("bad.jpg", fixture_photo(37), "image/jpeg")}).status_code == 415
    result = citizen.post("/api/analysis", files={"photo": ("image.png", fixture_photo(37), "image/png")})
    assert result.status_code == 200, result.text
    assert set(result.json()) == {"decision", "predicted_label", "explanation"}
    fallback = intake_assessment(Classifier(tmp_path), photo_from_bytes(fixture_photo(37), "image/png"))
    assert fallback["decision"] in {"unavailable", "invalid"} and fallback["confidence"] is None


def test_resolution_and_reopening(accounts, complaint_factory, monkeypatch):
    citizen, worker, admin = (accounts[role] for role in ("citizen", "waste", "admin"))
    created = complaint_factory()
    assert created["status"] == "assigned"
    url = f"/api/reports/{created['id']}"
    detail = citizen.get(url).json()
    assert detail["department"] == "Solid Waste Management"
    assert detail["ward"] == "Central Demo Ward"
    assert detail["worker"] == "Demo Waste Worker"
    media_url = url + f"/media/{detail['media'][0]['id']}"
    assert citizen.get(media_url).headers["content-type"] == "image/jpeg"
    assert worker.get(media_url).status_code == 200
    assert admin.get(media_url).status_code == 200
    for other in ("other", "roads"):
        assert accounts[other].get(url).status_code == 404
        assert accounts[other].get(media_url).status_code == 404
    assert citizen.post(url + "/actions/start", json={}).status_code == 403
    assert admin.post(url + "/actions/approve", json={"note": "QA exception"}).status_code == 409
    assert worker.post(url + "/actions/start", json={}).json()["status"] == "in_progress"
    # Reusing the original and a different viewpoint are decisions for the citizen.
    monkeypatch.setattr(app.state, "classifier", None)
    original = {"photo": ("same.png", fixture_photo(37), "image/png")}
    assert accounts["roads"].post(url + "/proof", files=original).status_code == 404
    assert citizen.post(url + "/proof", files=original).status_code == 403
    for payload, expected in ((("broken.png", b"invalid", "image/png"), 422),
                              (("wrong.jpg", fixture_photo(37), "image/jpeg"), 415),
                              (("oversize.png", b"p" * (MAX_UPLOAD + 1), "image/png"), 413)):
        assert worker.post(url + "/proof", files={"photo": payload}).status_code == expected
    unchanged = worker.get(url).json()
    assert unchanged["status"] == "in_progress"
    assert [item["kind"] for item in unchanged["media"]] == ["before"]
    assert worker.post(url + "/proof", files=original).json()["status"] == "pending_confirmation"
    proof = {"photo": ("after.png", fixture_photo(88), "image/png")}
    assert worker.post(url + "/proof", files=proof).status_code == 409
    assert worker.post(url + "/actions/confirm", json={}).status_code == 403
    review_id = citizen.get(url).json()["review_id"]
    assert citizen.post(url + "/actions/reopen", json={"review_id": review_id}).json()["status"] == "reopened"
    assert worker.post(url + "/actions/start", json={}).status_code == 200
    assert worker.post(url + "/proof", files=proof).status_code == 200
    assert citizen.post(url + "/actions/confirm", json={"review_id": review_id}).status_code == 409
    new_review = citizen.get(url).json()["review_id"]
    confirmation = {"rating": 5, "review_id": new_review}
    for _ in range(2):
        assert citizen.post(url + "/actions/confirm", json=confirmation).json()["status"] == "resolved"
    track = TestClient(app).get(f"/api/track/{created['tracking_code']}").json()
    assert set(track) == {"tracking_code", "status", "created_at", "updated_at", "resolved_at",
                          "category", "department", "submission_type", "history", "follows_duplicate"}
    assert all(set(event) == {"new_status", "created_at"} for event in track["history"])
    assert track["status"] == "resolved"
    detail = admin.get(url).json()
    assert detail["assignments"][0]["ended_at"]
    assert detail["feedback"][0]["confirmed"] is True
    assert len(detail["feedback"]) == 2
    assert detail["resolved_at"]
    after = next(item for item in detail["media"] if item["kind"] == "after")
    assert citizen.get(url + f"/media/{after['id']}").headers["content-type"] == "image/jpeg"
    assert all(item["assessment_type"] != "resolution" for item in detail["assessments"])


def test_duplicates_and_ward_restrictions(accounts, complaint_factory):
    first = complaint_factory(number=48)
    near = complaint_factory(number=48, latitude="12.9502")
    distant = complaint_factory(number=48, latitude="13.5")
    another_category = complaint_factory(number=48, category="pothole")
    assert first["possible_duplicate"] is False
    assert near["possible_duplicate"] is True and near["linked"] is True
    assert distant["possible_duplicate"] is False
    assert distant["status"] == "submitted"
    assert another_category["possible_duplicate"] is False
    worker = accounts["roads"].get("/api/auth/me").json()["id"]
    assert accounts["admin"].post(f"/api/admin/reports/{near['id']}/assignment",
                                    json={"worker_id": worker}).status_code == 409


def test_capacity_under_concurrent_submissions(accounts, complaint_factory):
    worker = accounts["waste"].get("/api/auth/me").json()
    with engine().begin() as db:
        before = one(db, """select count(*)::int as total from civicpulse_demo.assignments
                         where worker_id=:id and ended_at is null""", id=worker["id"])["total"]
        sql(db, "update civicpulse_demo.users set capacity=:capacity where id=:id",
            capacity=before+1, id=worker["id"])
    try:
        with ThreadPoolExecutor(max_workers=2) as jobs:
            results = list(jobs.map(complaint_factory, [61, 62], ["12.950", "12.953"]))
        assert sorted(item["status"] for item in results) == ["assigned", "submitted"]
    finally:
        with engine().begin() as db:
            sql(db, "update civicpulse_demo.users set capacity=5 where id=:id", id=worker["id"])


def test_simultaneous_identical_submissions_link_once(accounts, complaint_factory):
    with ThreadPoolExecutor(max_workers=2) as jobs:
        submitted = list(jobs.map(
            lambda _: complaint_factory(number=221, latitude="12.975"), range(2)
        ))

    assert sum(item["linked"] for item in submitted) == 1
    with engine().connect() as db:
        rows = many(db, """select id,duplicate_of from civicpulse_demo.reports
                           where id=any(cast(:ids as uuid[]))""",
                    ids=[item["id"] for item in submitted])
    assert len(rows) == 2
    assert sum(row["duplicate_of"] is None for row in rows) == 1
    original_id = next(row["id"] for row in rows if row["duplicate_of"] is None)
    assert all(row["duplicate_of"] is None or row["duplicate_of"] == original_id for row in rows)


def test_competing_worker_assignments_leave_one_active_assignment(
    accounts, alternate_road_worker, complaint_factory
):
    report = complaint_factory(category="pothole", latitude="12.975")
    admin = accounts["admin"]
    worker_ids = [
        accounts["roads"].get("/api/auth/me").json()["id"],
        alternate_road_worker(),
    ]

    def assign(worker_id):
        return admin.post(f"/api/admin/reports/{report['id']}/assignment",
                          json={"worker_id": worker_id})

    with ThreadPoolExecutor(max_workers=2) as jobs:
        responses = list(jobs.map(assign, worker_ids))
    assert all(response.status_code == 200 for response in responses)

    with engine().connect() as db:
        current = one(db, """select assigned_worker_id,status from civicpulse_demo.reports
                             where id=:id""", id=report["id"])
        active = many(db, """select worker_id from civicpulse_demo.assignments
                             where report_id=:id and ended_at is null""", id=report["id"])
    assert current["status"] == "assigned"
    assert len(active) == 1
    assert str(active[0]["worker_id"]) == str(current["assigned_worker_id"])


def test_competing_worker_start_actions_have_one_valid_transition(accounts, complaint_factory):
    report = complaint_factory(latitude="12.976")
    worker = accounts["waste"]
    path = f"/api/reports/{report['id']}/actions/start"
    with ThreadPoolExecutor(max_workers=2) as jobs:
        responses = list(jobs.map(lambda _: worker.post(path, json={}), range(2)))

    assert sorted(response.status_code for response in responses) == [200, 409]
    with engine().connect() as db:
        row = one(db, """select status,
                   count(*) filter(where new_status='in_progress') as transitions
                   from civicpulse_demo.reports r
                   join civicpulse_demo.report_status_history h on h.report_id=r.id
                   where r.id=:id group by r.status""", id=report["id"])
    assert row["status"] == "in_progress"
    assert row["transitions"] == 1


def test_overlapping_assignment_retries_assign_once(accounts, complaint_factory):
    worker = accounts["waste"].get("/api/auth/me").json()
    with engine().begin() as db:
        row = one(db, """select capacity,
                   count(a.id)::int as workload
                   from civicpulse_demo.users u
                   left join civicpulse_demo.assignments a
                     on a.worker_id=u.id and a.ended_at is null
                   where u.id=:id group by u.capacity""", id=worker["id"])
        assert row["workload"] > 0
        sql(db, "update civicpulse_demo.users set capacity=:capacity where id=:id",
            capacity=row["workload"], id=worker["id"])

    try:
        report = complaint_factory(latitude="12.977")
        assert report["status"] == "submitted"
        with engine().begin() as db:
            sql(db, "update civicpulse_demo.users set capacity=:capacity where id=:id",
                capacity=row["capacity"], id=worker["id"])

        with ThreadPoolExecutor(max_workers=2) as jobs:
            list(jobs.map(lambda _: reports.retry_assignments(), range(2)))

        with engine().connect() as db:
            current = one(db, "select status,assigned_worker_id from civicpulse_demo.reports where id=:id",
                          id=report["id"])
            active = many(db, """select worker_id from civicpulse_demo.assignments
                                 where report_id=:id and ended_at is null""", id=report["id"])
        assert current["status"] == "assigned"
        assert len(active) == 1
        assert str(active[0]["worker_id"]) == str(current["assigned_worker_id"])
    finally:
        with engine().begin() as db:
            sql(db, "update civicpulse_demo.users set capacity=:capacity where id=:id",
                capacity=row["capacity"], id=worker["id"])


def test_concurrent_confirmation_and_reopening_are_serialized(accounts, complaint_factory):
    citizen, worker = accounts["citizen"], accounts["waste"]
    report = complaint_factory(latitude="12.978")
    path = f"/api/reports/{report['id']}"
    assert worker.post(path + "/actions/start", json={}).status_code == 200
    assert worker.post(path + "/proof", files={
        "photo": ("after.png", fixture_photo(88), "image/png"),
    }).status_code == 200
    review_id = citizen.get(path).json()["review_id"]

    def decide(action):
        return citizen.post(path + f"/actions/{action}", json={"review_id": review_id})

    with ThreadPoolExecutor(max_workers=2) as jobs:
        responses = list(jobs.map(decide, ("confirm", "reopen")))
    assert sorted(response.status_code for response in responses) == [200, 409]
    with engine().connect() as db:
        row = one(db, """select r.status,count(f.id)::int as feedback
                         from civicpulse_demo.reports r
                         left join civicpulse_demo.feedback f on f.report_id=r.id
                         where r.id=:id group by r.status""", id=report["id"])
    assert row["status"] in {"resolved", "reopened", "assigned"}
    assert row["feedback"] == 1


def test_analytics_and_waste(accounts):
    admin, worker = accounts["admin"], accounts["waste"]
    metrics = admin.get("/api/admin/metrics").json()
    with engine().connect() as db:
        expected = one(db, """select count(*)::int as total,
               count(*) filter(where priority in ('high','critical'))::int as high from civicpulse_demo.reports""")
    assert metrics["total"] == expected["total"] == sum(metrics["statuses"].values())
    assert metrics["high_priority"] == expected["high"]
    assert len(worker.get("/api/waste").json()["households"]) == 4
    assert accounts["roads"].get("/api/waste").status_code == 403
    household = worker.get("/api/waste").json()["households"][0]
    response = worker.post("/api/waste", json={"household_id": household["id"], "segregation_status": "segregated"})
    assert response.status_code == 201
    with engine().begin() as db:
        sql(db, "delete from civicpulse_demo.waste_collections where id=:id", id=response.json()["id"])


def test_department_and_worker_management(accounts):
    admin = accounts["admin"]
    suffix = uuid4().hex[:10]
    department = {"code": f"qa_{suffix}", "name": "QA Department", "active": True}
    response = admin.post("/api/admin/departments", json=department)
    assert response.status_code == 201
    department_id = response.json()["id"]
    worker_id = None
    worker_client = TestClient(app)
    credentials = {"login_id": f"qa-worker-{suffix}", "password": "QA-Worker-2026!"}
    try:
        update = department | {"name": "QA Department Updated"}
        assert admin.put(f"/api/admin/departments/{department_id}", json=update).status_code == 200
        payload = credentials | {"name": "QA Worker", "department_id": department_id, "capacity": 2}
        response = admin.post("/api/admin/workers", json=payload)
        assert response.status_code == 201
        worker_id = response.json()["id"]
        assert worker_client.post("/api/auth/login", json=credentials).json()["role"] == "worker"
        assert admin.put(f"/api/admin/workers/{worker_id}",
                         json=payload | {"active": False, "password": None}).status_code == 200
        assert worker_client.get("/api/auth/me").status_code == 401
        assert worker_client.post("/api/auth/login", json=credentials).status_code == 401
        assert admin.put(f"/api/admin/departments/{department_id}",
                         json=update | {"active": False}).status_code == 200
    finally:
        worker_client.close()
        with engine().begin() as db:
            if worker_id:
                sql(db, "delete from civicpulse_demo.users where id=:id", id=worker_id)
            sql(db, "delete from civicpulse_demo.departments where id=:id", id=department_id)


def test_admin_portal_permissions_and_pagination(accounts):
    admin = accounts["admin"]
    citizen = accounts["citizen"]
    assert citizen.get("/api/admin/reports").status_code == 403
    assert citizen.get("/api/admin/metrics").status_code == 403
    assert citizen.post("/api/auth/admin/login", json={
        "email": "demo-citizen", "password": settings().demo_password.get_secret_value(),
    }).status_code == 403
    with TestClient(app) as client:
        assert client.get("/api/admin/reports").status_code == 401
        assert client.post("/api/auth/admin/login", json={"email": "demo-admin",
            "password": settings().demo_password.get_secret_value()}).json()["role"] == "admin"
        assert client.post("/api/auth/logout").status_code == 204
        assert client.get("/api/admin/metrics").status_code == 401
    first = admin.get("/api/admin/reports?page_size=2").json()
    second = admin.get("/api/admin/reports?page=2&page_size=2").json()
    assert first["total"] == second["total"] >= 12
    assert len(first["items"]) == len(second["items"]) == 2
    assert {r["id"] for r in first["items"]}.isdisjoint(r["id"] for r in second["items"])
    match = admin.get("/api/admin/reports?q=CP-DEMO-001&status=assigned&department="
                      + first_department_id(admin)).json()
    assert match["total"] == 1 and match["items"][0]["submission_type"] == "registered"


def first_department_id(admin):
    departments = admin.get("/api/catalog").json()["departments"]
    return next(row["id"] for row in departments if row["code"] == "waste")


@pytest.fixture
def alternate_road_worker(accounts):
    created = []

    def create():
        road_worker = accounts["roads"].get("/api/auth/me").json()
        login = "qa-road-" + uuid4().hex[:10]
        payload = {"login_id": login, "password": "QA-Road-Worker-2026!", "name": "Temporary Roads Worker",
                   "department_id": road_worker["department_id"], "ward_id": road_worker["ward_id"],
                   "capacity": 2, "is_demo": True}
        response = accounts["admin"].post("/api/admin/workers", json=payload)
        assert response.status_code == 201
        created.append(response.json()["id"])
        return created[-1]

    yield create
    with engine().begin() as db:
        for worker_id in created:
            sql(db, "delete from civicpulse_demo.users where id=:id", id=worker_id)


def test_admin_reassignment_and_rejection(accounts, alternate_road_worker, complaint_factory):
    report = complaint_factory(category="pothole")
    detail = f"/api/reports/{report['id']}"
    admin_path = f"/api/admin/reports/{report['id']}"
    admin, first_worker = accounts["admin"], accounts["roads"]
    assert first_worker.get(detail).status_code == 200
    assert first_worker.post(detail + "/actions/start", json={}).status_code == 200
    new_worker = alternate_road_worker()
    options = admin.get(admin_path + "/eligible?include_reason=true").json()
    assert options["unavailable_reason"] is None
    assert options["workers"] == [{
        "id": new_worker, "name": "Temporary Roads Worker", "department": "Public Works",
        "workload": 0, "capacity": 2,
    }]
    assert admin.post(admin_path + "/assignment", json={"worker_id": new_worker}).json()["status"] == "assigned"
    assert admin.post(admin_path + "/assignment", json={"worker_id": new_worker}).json()["status"] == "assigned"
    assert first_worker.get(detail).status_code == 404
    assignments = admin.get(detail).json()["assignments"]
    assert {item["method"] for item in assignments} == {"Automatic", "Administrator"}
    assert len(assignments) == 2 and sum(item["ended_at"] is None for item in assignments) == 1
    assert admin.post(detail + "/actions/reject", json={"note": "Synthetic QA rejection."}).json()["status"] == "rejected"
    assert all(item["ended_at"] for item in admin.get(detail).json()["assignments"])


def test_wardless_regular_coverage_with_linked_demo_worker(complaint_factory, monkeypatch):
    created = complaint_factory(latitude="13.5")
    staff = uuid4()
    with engine().connect() as db, db.begin() as transaction:
        report = one(db, """update civicpulse_demo.reports set is_demo=false where id=:id returning *""",
                     id=created["id"])
        sql(db, """insert into civicpulse_demo.users
            (id,role,name,department_id,is_demo,supabase_auth_id)
            values (:id,'worker','Temporary Wardless Worker',:department,true,:id)""",
            id=staff, department=report["department_id"])
        assert reports.worker_availability(db, report) == (
            [], "No active workers in Solid Waste Management are configured for regular complaints.")
        with monkeypatch.context() as hosted:
            hosted.setattr(settings(), "run_mode", "hosted")
            hosted.setattr(settings(), "hosted_wardless_worker_ids", (staff,))
            options, reason = reports.worker_availability(db, report)
            assert [(worker["id"], worker["department"], worker["workload"]) for worker in options] == [
                (staff, "Solid Waste Management", 0)]
            assert reason is None
            sql(db, "insert into civicpulse_demo.wards(code,name) values ('QA-WARD','Temporary mapped ward')")
            assert reports.worker_availability(db, report) == (
                [], "No mapped ward or department-wide coverage is available in Solid Waste Management.")
        transaction.rollback()


def test_guest_rate_limit_and_confident_unrelated_photo(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(guest_api, "intake_assessment",
                        lambda *_: result("unsupported", "The photo is unrelated to a civic issue."))
    form = {"name": "Synthetic QA Guest", "phone": "5551234567", "category": "garbage",
            "latitude": "12.9523", "longitude": "77.5582"}
    files = {"photo": ("guest.png", fixture_photo(37), "image/png")}
    for _ in range(8):
        response = client.post("/api/guest/reports", data=form, files=files)
        assert response.status_code == 422 and "unrelated" in response.json()["detail"]
    response = client.post("/api/guest/reports", data=form, files=files)
    assert response.status_code == 429 and int(response.headers["Retry-After"]) > 0
    client.close()


def test_guest_submission_privacy_and_confirmation(accounts, deterministic_assessments):
    from hashlib import sha256

    client = TestClient(app)
    form = {"name": "Synthetic QA Guest", "phone": "+91 98765 09999", "category": "garbage",
            "latitude": "12.9523", "longitude": "77.5582"}
    files = {"photo": ("guest.png", fixture_photo(37), "image/png")}
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/guest/catalog").status_code == 200
    assert client.get("/api/track/CP-UNKNOWN-TRACK").status_code == 404
    assert client.get("/api/track/invalid").status_code == 422
    assert client.post("/api/guest/reports", data=form | {"phone": "invalid number"}, files=files).status_code == 422
    assert client.post("/api/guest/reports", data=form,
                       files={"photo": ("guest.png", b"corrupt", "image/png")}).status_code == 422
    analysis = client.post("/api/guest/analysis", files=files).json()
    assert analysis["decision"] == "accepted" and "confidence" not in analysis
    made = []
    try:
        for phone in (form["phone"], "555 123 4567"):
            response = client.post("/api/guest/reports", data=form | {"phone": phone}, files=files)
            assert response.status_code == 201, response.text
            made.append(response.json())
        created, duplicate = made
        assert created["tracking_code"] != duplicate["tracking_code"]
        assert created["confirmation_key"] != duplicate["confirmation_key"]
        tracking_path = "/api/track/" + created["tracking_code"]
        public = client.get(tracking_path).json()
        assert public["department"] == "Solid Waste Management"
        assert public["status"] == "assigned"
        assert public["submission_type"] == "guest"
        assert set(public) == {"tracking_code", "status", "created_at", "updated_at", "resolved_at",
                               "category", "department", "submission_type", "history", "follows_duplicate"}
        assert all(set(event) == {"new_status", "created_at"} for event in public["history"])
        with engine().connect() as db:
            row = one(db, """select r.id,r.citizen_id,r.guest_phone,r.guest_tracking_token_hash,
                      r.submission_type,u.name as worker from civicpulse_demo.reports r
                      join civicpulse_demo.users u on u.id=r.assigned_worker_id where r.tracking_code=:code""",
                      code=created["tracking_code"])
        assert row["citizen_id"] is None and row["guest_phone"] == "+919876509999"
        assert row["guest_tracking_token_hash"] == sha256(created["confirmation_key"].replace("-", "").encode()).hexdigest()
        assert row["worker"] == "Demo Waste Worker"
        worker = accounts["waste"]
        path = f"/api/reports/{row['id']}"
        assert accounts["citizen"].get(path).status_code == 404
        assert client.post(tracking_path + "/resolution", json={
            "confirmation_key": duplicate["confirmation_key"], "decision": "confirm",
        }).status_code == 403
        assert client.post(tracking_path + "/resolution", json={
            "confirmation_key": created["confirmation_key"], "decision": "confirm",
        }).status_code == 409
        original = client.post(tracking_path + "/evidence", json={"confirmation_key": created["confirmation_key"]})
        assert original.json().keys() == {"before", "review_id"}
        assert worker.post(path + "/actions/start", json={}).status_code == 200
        assert worker.post(path + "/proof", files={
            "photo": ("after.png", fixture_photo(37, after=True), "image/png"),
        }).status_code == 200
        photos = client.post(tracking_path + "/evidence", json={"confirmation_key": created["confirmation_key"]})
        assert set(photos.json()) == {"before", "after", "review_id"}
        assert client.get(photos.json()["after"]).headers["content-type"] == "image/jpeg"
        response = {"confirmation_key": created["confirmation_key"], "decision": "confirm", "rating": 5,
                    "review_id": photos.json()["review_id"]}
        for _ in range(2):
            assert client.post(tracking_path + "/resolution", json=response).json()["status"] == "resolved"
        assert client.get(tracking_path).json()["history"][-1]["new_status"] == "resolved"
        followed = client.get("/api/track/" + duplicate["tracking_code"]).json()
        assert followed["follows_duplicate"] is True and followed["status"] == "resolved"
        with engine().connect() as db:
            saved = one(db, """select citizen_id,submission_type,confirmed from civicpulse_demo.feedback
                               where report_id=:id""", id=row["id"])
            assert dict(saved) == {"citizen_id": None, "submission_type": "guest", "confirmed": True}
    finally:
        for created in reversed(made):
            with engine().begin() as db:
                objects = many(db, """select m.object_path from civicpulse_demo.report_media m
                    join civicpulse_demo.reports r on r.id=m.report_id where r.tracking_code=:code""",
                    code=created["tracking_code"])
                sql(db, "delete from civicpulse_demo.reports where tracking_code=:code", code=created["tracking_code"])
            for image in objects:
                cleanup(image["object_path"])
        client.close()
