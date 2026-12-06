"""Provision the designated hosted CivicPulse demo administrator through Supabase Auth."""
from getpass import getpass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from supabase_auth.errors import AuthApiError, AuthError

from app.core.config import settings
from app.core.db import engine, one, sql
from app.preflight import preflight
from app.services.supabase_auth import (DEMO_ADMIN_EMAIL, DEMO_ADMIN_METADATA,
                                        auth_client, authenticate_supabase)

PROJECT_URL = "https://xwpxdawskbnmqpryzaoe.supabase.co"


def find_user(client, email):
    page = 1
    while True:
        users = client.admin.list_users(page=page, per_page=100)
        found = next((item for item in users if (item.email or "").lower() == email), None)
        if found or len(users) < 100:
            return found
        page += 1


def has_demo_marker(account):
    metadata = account.app_metadata or {}
    return all(metadata.get(k) == v for k, v in DEMO_ADMIN_METADATA.items())


def provision():
    cfg = settings()
    cfg.check()
    if cfg.run_mode != "hosted" or cfg.app_env != "development" or cfg.supabase_url.rstrip("/") != PROJECT_URL:
        raise RuntimeError("Provisioning requires the designated hosted project in the development environment.")
    preflight()
    password = cfg.demo_admin_password.get_secret_value() or getpass("Requested demo administrator password: ")
    if not 10 <= len(password) <= 128:
        raise RuntimeError("Supply the requested password through DEMO_ADMIN_PASSWORD or the hidden prompt.")
    with engine().begin() as db:
        sql(db, "select pg_advisory_xact_lock(12983317, 3)")
        record = one(db, """select id,role,is_demo,supabase_auth_id from civicpulse_demo.users
                            where lower(login_id)=:email for update""", email=DEMO_ADMIN_EMAIL)
        if record and (record["role"] != "admin" or not record["is_demo"]):
            raise RuntimeError("The application login belongs to a different account.")
        with auth_client(cfg, admin=True) as client:
            account = find_user(client, DEMO_ADMIN_EMAIL)
            if account:
                expected = record and str(record["supabase_auth_id"] or record["id"]) == str(account.id)
                if not has_demo_marker(account) and not expected:
                    raise RuntimeError("This Supabase identity has no trusted CivicPulse demo association.")
            else:
                if record and record["supabase_auth_id"]:
                    raise RuntimeError("The application administrator points to a missing Supabase identity.")
                account = client.admin.create_user({
                    "email": DEMO_ADMIN_EMAIL, "password": password,
                    "email_confirm": True, "app_metadata": DEMO_ADMIN_METADATA,
                }).user
                if not has_demo_marker(account):
                    raise RuntimeError("Supabase Auth did not retain the requested demo administrator metadata.")
        verified_id, _ = authenticate_supabase(DEMO_ADMIN_EMAIL, password)
        if str(verified_id) != str(account.id):
            raise RuntimeError("The signed-in identity differs from the intended demo administrator.")
        attached = one(db, """select id,role,is_demo from civicpulse_demo.users
                              where supabase_auth_id=:identity for update""", identity=verified_id)
        if attached and (attached["role"] != "admin" or not attached["is_demo"]
                         or (record and record["id"] != attached["id"])):
            raise RuntimeError("This Supabase identity is already mapped to a different application account.")
        if record and record["supabase_auth_id"] and record["supabase_auth_id"] != verified_id:
            raise RuntimeError("The existing administrator is mapped to a different Supabase identity.")
        if not has_demo_marker(account):
            with auth_client(cfg, admin=True) as client:
                client.admin.update_user_by_id(str(verified_id), {
                    "app_metadata": (account.app_metadata or {}) | DEMO_ADMIN_METADATA,
                })
        target = record or attached
        if target:
            sql(db, """update civicpulse_demo.users set login_id=:email,supabase_auth_id=:identity,
                        active=true,password_hash=null where id=:id""",
                email=DEMO_ADMIN_EMAIL, identity=verified_id, id=target["id"])
        else:
            sql(db, """insert into civicpulse_demo.users (name,login_id,role,active,is_demo,supabase_auth_id)
                        values ('CivicPulse Demo Administrator',:email,'admin',true,true,:identity)""",
                email=DEMO_ADMIN_EMAIL, identity=verified_id)
    print("Hosted CivicPulse demo administrator provisioned and verified.")


if __name__ == "__main__":
    try:
        provision()
    except AuthApiError as exc:
        raise SystemExit(f"Supabase Auth refused provisioning (HTTP {exc.status}, {exc.code or 'auth_error'}).") from None
    except AuthError:
        raise SystemExit("Supabase Auth was unavailable during provisioning.") from None
    except HTTPException as exc:
        raise SystemExit(str(exc.detail)) from None
    except SQLAlchemyError:
        raise SystemExit("Could not reconcile the administrator in civicpulse_demo. Verify the database and migrations.") from None
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None
