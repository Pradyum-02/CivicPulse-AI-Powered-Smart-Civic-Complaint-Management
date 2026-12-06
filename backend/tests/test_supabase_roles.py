"""Exercise real Supabase Auth against isolated, temporary rows in the local PostgreSQL test database."""
import json
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import ROOT, Settings, settings
from app.core.db import engine, one, sql
from app.main import app
from app.seed import stable
from app.services.reports import assign, eligible, history
from app.services.supabase_auth import authenticate_supabase

CASES = {"admin": ("admin", None, None), "officer": ("worker", "roads", "pothole"),
         "worker": ("worker", "waste", "garbage")}


@pytest.fixture(scope="module")
def upstream_logins():
    password = os.environ.get("CIVICPULSE_LIVE_AUTH_PASSWORD")
    accounts = json.loads(os.environ.get("CIVICPULSE_LIVE_AUTH_ACCOUNTS", "{}"))
    if not password or set(accounts) != set(CASES):
        pytest.skip("Supply the live test account emails and password in the test process environment.")
    config = settings()
    if config.run_mode != "local":
        pytest.skip("The Auth integration fixture writes only to the local test database.")
    hosted = Settings(_env_file=ROOT / "backend/.env")
    if not hosted.supabase_url or not hosted.supabase_publishable_key:
        pytest.skip("The live Supabase Auth endpoint and publishable key are required.")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(config, "supabase_url", hosted.supabase_url)
        patch.setattr(config, "supabase_publishable_key", hosted.supabase_publishable_key)
        identities = {label: authenticate_supabase(email, password)[0] for label, email in accounts.items()}
    return hosted, accounts, password, identities


@pytest.fixture
def live_sign_in(upstream_logins, monkeypatch):
    hosted, accounts, password, identities = upstream_logins
    config = settings()
    subjects = {}
    reports = {}
    db_engine = engine()
    try:
        with db_engine.begin() as db:
            for label, (role, department, _) in CASES.items():
                identity = identities[label]
                # The worker uses the primary-key convention. The other test rows use the explicit mapping.
                user_id = identity if label == "worker" else uuid4()
                sql(db, """insert into civicpulse_demo.users
                    (id,role,name,login_id,department_id,ward_id,is_demo,supabase_auth_id)
                    values (:id,:role,'Temporary live Auth test',:login,
                    (select id from civicpulse_demo.departments where code=:department),:ward,true,:identity)""",
                    id=user_id, role=role, login=f"live-auth-qa-{uuid4().hex}", department=department,
                    ward=stable("ward-east") if role == "worker" else None,
                    identity=None if label == "worker" else identity)
                subjects[label] = user_id
            for label, (_, _, category) in CASES.items():
                if not category:
                    continue
                report = one(db, """insert into civicpulse_demo.reports
                    (citizen_id,category_id,department_id,ward_id,title,latitude,longitude,due_at,is_demo)
                    select :citizen,id,department_id,:ward,'Temporary live Auth assignment test',
                           12.95,77.66,now()+interval '1 hour',true
                    from civicpulse_demo.categories where code=:category
                    returning id,department_id,ward_id,is_demo,status""",
                    citizen=stable("demo-citizen"), ward=stable("ward-east"), category=category)
                reports[label] = report["id"]
                history(db, report["id"], None, None, "submitted")
                workers = eligible(db, report)
                assert workers and workers[0]["id"] == subjects[label]
                assign(db, report, workers[0]["id"], None)

        with TestClient(app) as client:
            # The database engine is already connected to loopback. The API performs real hosted Auth here.
            with monkeypatch.context() as patch:
                patch.setattr(config, "run_mode", "hosted")
                patch.setattr(config, "supabase_url", hosted.supabase_url)
                patch.setattr(config, "supabase_publishable_key", hosted.supabase_publishable_key)
                yield client, accounts, password, subjects, reports
    finally:
        with db_engine.begin() as db:
            # Markers ensure cleanup can affect only rows added by this fixture.
            for report_id in reports.values():
                sql(db, """delete from civicpulse_demo.reports
                           where id=:id and title='Temporary live Auth assignment test'""", id=report_id)
            for user_id in subjects.values():
                sql(db, """delete from civicpulse_demo.users where id=:id and name='Temporary live Auth test'
                           and login_id like 'live-auth-qa-%'""", id=user_id)


@pytest.mark.parametrize("label", CASES)
def test_live_supabase_login_role_and_dashboard(live_sign_in, label):
    client, accounts, password, users, reports = live_sign_in
    expected_role = CASES[label][0]
    login = client.post("/api/auth/login", json={"login_id": accounts[label], "password": password})
    assert login.status_code == 200, login.text
    assert login.json()["role"] == expected_role and login.json()["id"] == str(users[label])
    assert client.get("/api/auth/me").json()["role"] == expected_role
    if expected_role == "admin":
        response = client.get("/api/admin/reports?page_size=2")
        assert response.status_code == 200
        assert {row["id"] for row in response.json()["items"]} == {str(value) for value in reports.values()}
        assert client.get("/api/admin/metrics").status_code == 200
    else:
        assert client.get("/api/admin/metrics").status_code == 403
        assert client.post("/api/auth/admin/login", json={
            "email": accounts[label], "password": password,
        }).status_code == 403
        queue = client.get("/api/reports").json()
        assert [row["id"] for row in queue] == [str(reports[label])]
        assert queue[0]["status"] == "assigned"
        other_report = next(report for worker, report in reports.items() if worker != label)
        assert client.get(f"/api/reports/{other_report}").status_code == 404
        assert client.post(f"/api/reports/{reports[label]}/actions/start", json={}).json()["status"] == "in_progress"
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401
