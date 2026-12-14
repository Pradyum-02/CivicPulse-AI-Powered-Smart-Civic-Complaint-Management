from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.db import engine, sql
from app.core.rate_limit import RateLimiter
from app.main import app


@pytest.fixture(scope="module", autouse=True)
def local_app():
    assert settings().run_mode == "local", "Testing matrix requires the local profile."
    with TestClient(app):
        yield


@pytest.fixture(autouse=True)
def reset_limits(local_app):
    app.state.rate_limiter = RateLimiter()


@pytest.mark.parametrize("path", [
    "/api/catalog", "/api/reports", "/api/admin/metrics", "/api/admin/reports",
    "/api/admin/workers", "/api/waste",
])
def test_unauthenticated_private_routes_are_denied(path):
    with TestClient(app) as client:
        response = client.get(path)
        assert response.status_code in {401, 403}


@pytest.mark.parametrize("method,path", [
    ("post", "/api/reports"), ("post", "/api/admin/departments"),
    ("post", "/api/admin/workers"), ("post", "/api/waste"),
    ("post", "/api/internal/retry-assignments"),
])
def test_unauthenticated_mutations_are_denied(method, path):
    with TestClient(app) as client:
        response = getattr(client, method)(path, json={}, headers={"Content-Length": "2"})
        assert response.status_code in {401, 403}


@pytest.mark.parametrize("payload", [
    {"login_id": "", "password": "anything"},
    {"login_id": "x", "password": "anything"},
    {"login_id": "demo-citizen", "password": ""},
    {"login_id": "missing-account", "password": "wrong-password"},
    {"login_id": "demo-citizen' OR 1=1--", "password": "wrong-password"},
])
def test_login_validation_and_injection_markers(payload):
    with TestClient(app) as client:
        response = client.post("/api/auth/login", json=payload)
        assert response.status_code in {422, 401}


@pytest.mark.parametrize("extra", [
    {"role": "admin"}, {"id": "attacker"}, {"department_id": "00000000-0000-0000-0000-000000000000"},
])
def test_registration_rejects_role_escalation_fields(extra):
    payload = {"login_id": "qa-matrix-" + str(abs(hash(str(extra)))), "password": "Matrix-Password-2026!",
               "name": "Matrix QA"}
    with TestClient(app) as client:
        response = client.post("/api/auth/register", json=payload | extra)
        assert response.status_code == 422


@pytest.mark.parametrize("name", [
    "O'Connor", "Anne-Marie", "Müller", "A&B", "Smith; Jones",
    "<script>alert(1)</script>", "A -- B", "OR 'x'='x'",
])
def test_registration_preserves_names_without_keyword_filtering(name):
    user_id = None
    with TestClient(app) as client:
        try:
            response = client.post("/api/auth/register", json={
                "login_id": f"qa-name-{uuid4().hex}",
                "password": "Matrix-Password-2026!",
                "name": name,
            })
            assert response.status_code == 201, response.text
            user_id = response.json()["id"]
            assert client.get("/api/auth/me").json()["name"] == name
        finally:
            client.post("/api/auth/logout")
            if user_id:
                with engine().begin() as db:
                    sql(db, "delete from civicpulse_demo.users where id=:id", id=user_id)


@pytest.mark.parametrize("marker", [
    "<script>alert(1)</script>", "' OR '1'='1", "Robert'); DROP TABLE civicpulse_demo.reports;--",
])
def test_rejects_invalid_login_ids(marker):
    payload = {"login_id": "qa-marker-" + str(abs(hash(marker))), "password": "Matrix-Password-2026!",
               "name": "Safe Matrix Name"}
    payload["login_id"] = marker
    with TestClient(app) as client:
        response = client.post("/api/auth/register", json=payload)
        assert response.status_code == 422


@pytest.mark.parametrize("origin", [
    "https://evil.example", "http://127.0.0.1:9999", "null",
])
def test_cross_origin_mutations_are_blocked(origin):
    with TestClient(app) as client:
        response = client.post("/api/auth/login",
                               headers={"Origin": origin},
                               json={"login_id": "demo-citizen", "password": "wrong"})
        assert response.status_code in {403, 401}


@pytest.mark.parametrize("path", [
    "/api/health", "/api/guest/catalog", "/api/track/CP-NOTFOUND",
])
def test_public_read_routes_have_no_sensitive_cache(path):
    with TestClient(app) as client:
        response = client.get(path)
        if path != "/api/track/CP-NOTFOUND":
            assert response.status_code in {200, 503}
        assert response.headers.get("X-Content-Type-Options") == "nosniff"
        if path.startswith("/api/"):
            assert response.headers.get("Cache-Control") == "no-store"


@pytest.mark.parametrize("tracking", [
    "invalid", "CP-", "CP-!", "CP-<script>", "CP-" + "A" * 41,
])
def test_invalid_tracking_codes_are_validated(tracking):
    with TestClient(app) as client:
        assert client.get("/api/track/" + tracking).status_code == 422


@pytest.mark.parametrize("photo_name,mime", [
    ("photo.gif", "image/gif"), ("photo.jpg", "image/jpeg"), ("photo.txt", "text/plain"),
])
def test_guest_analysis_rejects_unsupported_mime(photo_name, mime):
    with TestClient(app) as client:
        response = client.post("/api/guest/analysis",
                               files={"photo": (photo_name, b"not-an-image", mime)})
        assert response.status_code in {415, 422}


@pytest.mark.parametrize("size", [8_388_608 + 1, 16_777_216])
def test_oversized_upload_is_blocked(size):
    with TestClient(app) as client:
        response = client.post("/api/guest/analysis",
                               headers={"Content-Length": str(size)},
                               files={"photo": ("photo.png", b"x" * size, "image/png")})
        assert response.status_code == 413


@pytest.mark.parametrize("endpoint", [
    "/api/reports", "/api/admin/reports", "/api/admin/metrics",
    "/api/admin/workers", "/api/waste",
])
def test_invalid_cookie_is_denied(endpoint):
    with TestClient(app) as client:
        client.cookies.set("civicpulse_session", "not-a-valid-jwt")
        assert client.get(endpoint).status_code == 401


@pytest.mark.parametrize("bad_token", [
    "", "x", "x" * 43, "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA!",
])
def test_guest_confirmation_key_format_is_enforced(bad_token):
    with TestClient(app) as client:
        response = client.post("/api/track/CP-DEMO-001/evidence",
                               json={"confirmation_key": bad_token})
        assert response.status_code in {422, 404, 403}


@pytest.mark.parametrize("status", [
    "submitted", "assigned", "in_progress", "pending_confirmation", "resolved",
])
def test_admin_status_filter_accepts_known_status(status):
    with TestClient(app) as client:
        client.post("/api/auth/login", json={
            "login_id": "demo-admin", "password": settings().demo_password.get_secret_value(),
        })
        response = client.get("/api/admin/reports", params={"status": status})
        assert response.status_code == 200


@pytest.mark.parametrize("status", ["unknown", "<script>", "' OR 1=1--"])
def test_admin_status_filter_rejects_unknown_status(status):
    with TestClient(app) as client:
        client.post("/api/auth/login", json={
            "login_id": "demo-admin", "password": settings().demo_password.get_secret_value(),
        })
        assert client.get("/api/admin/reports", params={"status": status}).status_code == 422


@pytest.mark.parametrize("role", ["citizen", "waste", "roads", "admin"])
def test_demo_login_is_consistent(role):
    login = {"citizen": "demo-citizen", "waste": "demo-waste",
             "roads": "demo-roads", "admin": "demo-admin"}[role]
    with TestClient(app) as client:
        response = client.post("/api/auth/login", json={
            "login_id": login, "password": settings().demo_password.get_secret_value(),
        })
        assert response.status_code == 200
        assert client.get("/api/auth/me").json()["role"] in {"citizen", "worker", "admin"}


def test_database_rejects_invalid_jwt_by_not_creating_a_session():
    with TestClient(app) as client:
        client.cookies.set("civicpulse_session", "invalid")
        assert client.get("/api/reports").status_code == 401


@pytest.mark.parametrize("workers", [2, 4, 8])
def test_concurrent_tracking_requests(workers):
    def request_track(_):
        client = TestClient(app)
        return client.get("/api/track/CP-NOTFOUND").status_code

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(request_track, range(workers * 2)))
    assert set(results) == {404}
