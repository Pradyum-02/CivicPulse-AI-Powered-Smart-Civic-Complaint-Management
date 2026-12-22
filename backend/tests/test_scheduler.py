"""Run against a disposable, seeded local PostgreSQL database."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.db import engine, one, sql
from app.core.rate_limit import RateLimiter
from app.main import app
from app.seed import stable
from app.services import reports

PATH = "/api/internal/retry-assignments"


@pytest.fixture
def scheduler(monkeypatch):
    assert settings().run_mode == "local"
    token = uuid4().hex
    monkeypatch.setattr(settings(), "assignment_cron_token_sha256", sha256(token.encode()).hexdigest())
    # Exercise the real endpoint without running the independent local periodic loop.
    return TestClient(app), {"Authorization": f"Bearer {token}"}


def test_only_scheduler_bearer_is_accepted(scheduler, monkeypatch):
    client, headers = scheduler
    calls = []
    monkeypatch.setattr("app.main.retry_assignments", lambda: calls.append(True))
    token = headers["Authorization"].split()[1]
    for value in ("", token, f"Basic {token}", "Bearer invalid", "Bearer "):
        assert client.post(PATH, headers={"Authorization": value}).status_code == 401
    assert client.post(PATH, headers=list(headers.items()) * 2).status_code == 401
    assert client.get(PATH, headers=headers).status_code == 405
    monkeypatch.setattr(app.state, "rate_limiter", RateLimiter(), raising=False)
    for account in ("demo-admin", "demo-citizen", "demo-roads"):
        login = client.post("/api/auth/login", json={
            "login_id": account, "password": settings().demo_password.get_secret_value()
        })
        assert login.status_code == 200
        assert client.post(PATH).status_code == 401
        assert client.post("/api/auth/logout").status_code == 204
    assert not calls
    assert client.post(PATH, headers=headers).status_code == 204
    assert calls == [True]
    monkeypatch.setattr(settings(), "assignment_cron_token_sha256", "")
    assert client.post(PATH, headers=headers).status_code == 401


@pytest.fixture
def pending():
    assert settings().run_mode == "local"
    worker, dept = uuid4(), uuid4()
    with engine().begin() as db:
        sql(db, """insert into civicpulse_demo.departments(id,code,name)
                  values (:id,:code,'Retry QA')""", id=dept, code=str(dept))
        sql(db, """insert into civicpulse_demo.users
                  (id,name,role,department_id,ward_id,capacity,is_demo)
                  values (:id,'Retry QA','worker',:dept,:ward,1,true)""",
            id=worker, dept=dept, ward=stable("ward-east"))
        sql(db, """insert into civicpulse_demo.reports
                  (citizen_id,category_id,department_id,ward_id,title,latitude,longitude,
                   status,due_at,is_demo)
                  select :citizen,c.id,:dept,:ward,'Retry QA',12.95,77.66,
                         case when i%2=0 then 'submitted' else 'reopened' end,now(),true
                  from civicpulse_demo.categories c cross join generate_series(1,25) i
                  where c.code='pothole'""", citizen=stable("demo-citizen"), dept=dept,
            ward=stable("ward-east"))
    try:
        yield dept
    finally:
        with engine().begin() as db:
            sql(db, "delete from civicpulse_demo.reports where department_id=:id", id=dept)
            sql(db, "delete from civicpulse_demo.users where id=:id", id=worker)
            sql(db, "delete from civicpulse_demo.departments where id=:id", id=dept)


def test_retries_recover_and_drain_once(scheduler, pending, monkeypatch):
    client, headers = scheduler

    def retry():
        return client.post(PATH, headers=headers).status_code

    def check(n):
        with engine().connect() as db:
            result = one(db, """select count(distinct r.id) as total,
                      count(distinct r.id) filter (where r.status='assigned'
                        and r.assigned_worker_id=a.worker_id and a.ended_at is null) as assigned,
                      count(a.id) as assignments, count(h.id) as events
                      from civicpulse_demo.reports r
                      left join civicpulse_demo.assignments a on a.report_id=r.id
                      left join civicpulse_demo.report_status_history h on h.report_id=r.id
                      where r.department_id=:dept""", dept=pending)
            assert tuple(result.values()) == (25, n, n, n)

    # Execute the actual dispatch predicate locally without pg_net or Vault.
    cron = (Path(__file__).parents[2] / "supabase/production_assignment_cron.sql").read_text()
    predicate = cron.split("and exists (", 1)[1].split("$job$", 1)[0].strip().removesuffix(";")
    def dispatchable():
        with engine().connect() as db:
            return one(db, "select exists (" + predicate.replace(
                "where r.status", "where r.department_id=:dept and r.status"
            ) + " as ready", dept=pending)["ready"]

    assert dispatchable()
    original = reports.assign

    def fail_after_insert(db, report, *args):
        original(db, report, *args)
        if report["department_id"] == pending:
            raise SQLAlchemyError("Simulated failure")

    with monkeypatch.context() as patch:
        patch.setattr(reports, "assign", fail_after_insert)
        assert retry() == 503
    check(0)
    assert retry() == 204
    assert retry() == 204
    check(1)
    assert not dispatchable()
    with engine().begin() as db:
        sql(db, "update civicpulse_demo.users set capacity=25 where department_id=:id", id=pending)
    assert dispatchable()
    barrier = Barrier(6)

    def concurrent(_):
        barrier.wait(timeout=15)
        return retry()

    with ThreadPoolExecutor(6) as pool:
        assert list(pool.map(concurrent, range(6))) == [204] * 6
    check(25)
    assert not dispatchable()
    assert retry() == 204
    check(25)


def test_hosted_lifespan_leaves_retries_to_supabase(monkeypatch):
    from app.main import lifespan
    import asyncio

    cfg = settings()
    monkeypatch.setattr(cfg, "run_mode", "hosted")
    monkeypatch.setattr(type(cfg), "check", lambda self: None)
    monkeypatch.setattr("app.main.ready", lambda: None)
    monkeypatch.setattr("app.main.process_assignment_queue",
                        lambda: pytest.fail("Hosted instances must not start a retry loop"))

    async def check_lifespan():
        async with lifespan(app):
            pass

    asyncio.run(check_lifespan())
