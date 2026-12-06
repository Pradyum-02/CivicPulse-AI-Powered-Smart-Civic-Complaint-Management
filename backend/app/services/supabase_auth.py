from contextlib import contextmanager
from time import time
from uuid import UUID

import httpx
from fastapi import HTTPException
from supabase_auth import SyncGoTrueClient
from supabase_auth.errors import AuthApiError, AuthError

from app.core.config import settings
from app.core.db import engine, one

DEMO_ADMIN_EMAIL = "admin@gmail.com"
DEMO_ADMIN_METADATA = {"civicpulse_role": "admin", "civicpulse_demo_admin": True}


@contextmanager
def auth_client(config, *, admin=False, transport=None):
    key = config.supabase_secret_key.get_secret_value() if admin else config.supabase_publishable_key
    headers = {"apikey": key}
    if admin and not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    with httpx.Client(timeout=12, transport=transport) as http:
        client = SyncGoTrueClient(url=config.supabase_url.rstrip("/") + "/auth/v1",
                                  headers=headers, http_client=http,
                                  auto_refresh_token=False, persist_session=False)
        yield client


def authenticate_supabase(email, password, *, transport=None):
    cfg = settings()
    try:
        with auth_client(cfg, transport=transport) as client:
            signed_in = client.sign_in_with_password({"email": email, "password": password})
            session = signed_in.session
            if not session:
                raise HTTPException(401, "Invalid email or password.")
            verified = client.get_user(session.access_token)
    except AuthApiError as exc:
        if exc.status == 429:
            raise HTTPException(429, "Too many sign-in attempts. Try again shortly.") from None
        if exc.status in {400, 401, 403, 422}:
            raise HTTPException(401, "Invalid email or password.") from None
        raise HTTPException(503, "Supabase authentication is unavailable.") from None
    except (AuthError, httpx.HTTPError):
        raise HTTPException(503, "Supabase authentication is unavailable.") from None
    identity = verified.user if verified else None
    if not identity or str(identity.id) != str(session.user.id) or not identity.email_confirmed_at:
        raise HTTPException(401, "Supabase could not verify your identity.")
    try:
        user_id = UUID(str(identity.id))
        lifetime = min(3600, int(session.expires_at - time()))
    except (TypeError, ValueError):
        raise HTTPException(401, "Supabase could not verify the session.") from None
    if lifetime <= 0:
        raise HTTPException(401, "Supabase session expired. Sign in again.")
    return user_id, lifetime


def mapped_user(identity):
    with engine().connect() as db:
        row = one(db, """select id,name,role,login_id,department_id,ward_id,is_demo,active
                         from civicpulse_demo.users
                         where supabase_auth_id=:identity or (id=:identity and supabase_auth_id is null)
                         order by (supabase_auth_id is not null) desc limit 1""", identity=identity)
    if not row or not row["active"] or (row["is_demo"] and settings().app_env != "development"):
        raise HTTPException(403, "This Supabase account has no active CivicPulse access.")
    return row
