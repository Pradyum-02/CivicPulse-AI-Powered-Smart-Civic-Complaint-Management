from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException, Request, Response

from .config import settings
from .db import engine, one, sql

COOKIE = "civicpulse_session"
SESSION_SECONDS = 8 * 3600
hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("CivicPulse unknown account")


def password_hash(password):
    return hasher.hash(password)


def check_password(stored, password):
    try:
        return hasher.verify(stored or DUMMY_HASH, password) and bool(stored)
    except (VerificationError, ValueError):
        return False


def create_session(user_id, response: Response, lifetime=SESSION_SECONDS, *, supabase_identity=None):
    cfg = settings()
    session_id = uuid4()
    expiry = datetime.now(timezone.utc) + timedelta(seconds=lifetime)
    with engine().begin() as db:
        sql(db, "delete from civicpulse_demo.sessions where expires_at <= now()")
        sql(db, """insert into civicpulse_demo.sessions(id,user_id,expires_at)
                   values (:id,:user,:expiry)""", id=session_id, user=user_id, expiry=expiry)
    claims = {"sub": str(user_id), "jti": str(session_id), "exp": expiry, "iss": "civicpulse"}
    if supabase_identity is not None:
        claims["supabase_sub"] = str(supabase_identity)
    token = jwt.encode(claims, cfg.jwt_secret.get_secret_value(), algorithm="HS256")
    response.set_cookie(COOKIE, token, max_age=lifetime, httponly=True,
                        samesite="none" if cfg.app_env == "production" else "strict",
                        secure=cfg.app_env == "production", path="/")
    response.headers["Cache-Control"] = "no-store"


def uses_supabase_only(user):
    return bool(user and settings().run_mode == "hosted"
                and (user["role"] == "admin" or user["supabase_auth_id"] is not None))


def actor(request: Request):
    cfg = settings()
    try:
        claims = jwt.decode(request.cookies.get(COOKIE, ""), cfg.jwt_secret.get_secret_value(),
                            algorithms=["HS256"], issuer="civicpulse",
                            options={"require": ["sub", "jti", "exp", "iss"]})
        session_id = UUID(claims["jti"])
        user_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError):
        raise HTTPException(401, "Please sign in.") from None
    with engine().connect() as db:
        row = one(db, """select u.id,u.name,u.role,u.login_id,u.department_id,u.ward_id,u.is_demo,u.phone,
                                u.supabase_auth_id,s.id as session_id,
                                case when u.supabase_auth_id is not null then u.supabase_auth_id
                                     when not exists (select 1 from civicpulse_demo.users mapped
                                                      where mapped.supabase_auth_id=u.id)
                                     then u.id end as bound_supabase_id
                         from civicpulse_demo.sessions s join civicpulse_demo.users u on u.id=s.user_id
                         where u.id=:user and s.id=:session and s.expires_at>now() and u.active""",
                  user=user_id, session=session_id)
    if not row:
        raise HTTPException(401, "Please sign in.")
    verified_subject = claims.get("supabase_sub")
    if verified_subject is not None:
        demo_disabled = row["is_demo"] and cfg.app_env != "development"
        if cfg.run_mode != "hosted" or verified_subject != str(row["bound_supabase_id"]) or demo_disabled:
            raise HTTPException(401, "Please sign in again.")
    elif uses_supabase_only(row):
        raise HTTPException(401, "Sign in with your Supabase email.")
    expected_actor = request.headers.get("X-CivicPulse-Actor")
    if expected_actor is not None and expected_actor != str(user_id):
        raise HTTPException(
            409, "Your sign-in changed. Sign in again to continue in this workspace.",
            headers={"X-CivicPulse-Session-Changed": "1"},
        )
    return dict(row)


def require(user, *roles):
    if user["role"] not in roles:
        raise HTTPException(403, "Your role cannot perform this action.")


def profile(user):
    public = {key: user[key] for key in ("id", "name", "role", "login_id", "department_id", "ward_id", "is_demo")}
    return public | ({"phone": user.get("phone")} if user["role"] == "citizen" else {})
