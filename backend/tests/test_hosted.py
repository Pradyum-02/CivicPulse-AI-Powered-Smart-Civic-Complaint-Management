"""Opt-in checks of real hosted services. No mocks substitute for missing credentials."""
import subprocess
import sys
from uuid import uuid4

import httpx
import pytest

from app.core.config import ROOT, settings
from app.core.db import engine, one, sql
from app.ai.images import photo_from_bytes
from app.seed import fixture_photo
from app.services import storage
from app.services.supabase_auth import DEMO_ADMIN_EMAIL, authenticate_supabase, mapped_user


def hosted(*required):
    cfg = settings()
    if cfg.run_mode != "hosted":
        pytest.skip("Select the hosted backend environment to exercise live Supabase.")
    absent = [field.upper() for field in required if not getattr(cfg, field).get_secret_value()]
    if absent:
        pytest.skip("Missing " + ", ".join(absent))
    return cfg


def test_live_supabase_admin_auth():
    cfg = hosted("demo_admin_password")
    identity, lifetime = authenticate_supabase(DEMO_ADMIN_EMAIL, cfg.demo_admin_password.get_secret_value())
    assert identity.version == 4 and 0 < lifetime <= 3600


def test_live_hosted_postgres_write_rolls_back():
    hosted("database_url")
    code = "test_" + uuid4().hex
    with engine().connect() as db, db.begin() as transaction:
        assert one(db, "select ssl from pg_stat_ssl where pid=pg_backend_pid()")["ssl"] is True
        assert one(db, "select extensions.st_srid(extensions.st_setsrid(extensions.st_makepoint(77.55,12.95),4326)) as srid")["srid"] == 4326
        sql(db, "insert into civicpulse_demo.departments(code,name) values (:code,'Transient QA department')", code=code)
        assert one(db, "select id from civicpulse_demo.departments where code=:code", code=code)
        transaction.rollback()
    with engine().connect() as db:
        assert not one(db, "select id from civicpulse_demo.departments where code=:code", code=code)


def test_live_hosted_storage_upload_and_private_read():
    cfg = hosted("supabase_secret_key")
    assert storage.remote("GET", f"bucket/{cfg.supabase_storage_bucket}").json()["public"] is False
    path = f"{cfg.storage_prefix}reports/{uuid4()}/before/{uuid4()}.jpg"
    photo = photo_from_bytes(fixture_photo(98), "image/png")
    try:
        storage.upload(path, photo.jpeg)
        assert storage.download(path) == photo.jpeg
        signed_url = storage.signed(path)
        response = httpx.get(signed_url)
        assert response.is_success and response.content == photo.jpeg
        public = httpx.get(f"{cfg.supabase_url}/storage/v1/object/public/{cfg.supabase_storage_bucket}/{path}")
        assert public.status_code in {400, 401, 403, 404}
    finally:
        storage.remote("DELETE", f"object/{cfg.supabase_storage_bucket}", json={"prefixes": [path]})


def test_live_admin_provisioning_is_idempotent():
    cfg = hosted("demo_admin_password", "database_url", "supabase_secret_key")
    for _ in range(2):
        process = subprocess.run([sys.executable, ROOT / "scripts/provision_admin.py"],
                                 cwd=ROOT, capture_output=True, text=True, check=False)
        assert process.returncode == 0, "Hosted administrator provisioning failed."
    identity, _ = authenticate_supabase(DEMO_ADMIN_EMAIL, cfg.demo_admin_password.get_secret_value())
    row = mapped_user(identity)
    assert row["role"] == "admin" and row["is_demo"]
