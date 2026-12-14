from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.db import engine, one, sql
from app.core.security import COOKIE, check_password, create_session, password_hash, profile, require, uses_supabase_only
from app.core.rate_limit import limit
from app.services.supabase_auth import DEMO_ADMIN_EMAIL, authenticate_supabase, mapped_user
from .schemas import Login, Register, User, mobile_number


router = APIRouter()


@router.post("/api/auth/register", status_code=201)
def register(payload: Register, response: Response):
    name = payload.name.strip()
    if len(name) < 2:
        raise HTTPException(422, "Enter your name.")
    if payload.login_id.lower() == DEMO_ADMIN_EMAIL:
        raise HTTPException(409, "That login ID is reserved for the administrator portal.")
    hashed = password_hash(payload.password)
    phone = mobile_number(payload.phone) if payload.phone else None
    try:
        with engine().begin() as db:
            row = one(db, """insert into civicpulse_demo.users(role,name,login_id,password_hash,phone)
                      values ('citizen',:name,:login,:hash,:phone)
                      returning id,name,role,login_id,department_id,ward_id,is_demo,phone""",
                      name=name, login=payload.login_id.lower(), hash=hashed, phone=phone)
    except IntegrityError:
        raise HTTPException(409, "That login ID or mobile number is already in use.") from None
    create_session(row["id"], response)
    return profile(row)


def login_account(identifier):
    with engine().connect() as db:
        return one(db, """select id,name,role,login_id,department_id,ward_id,is_demo,phone,password_hash,supabase_auth_id
                           from civicpulse_demo.users where login_id=:login and active""",
                   login=identifier)


def supabase_sign_in(identifier, password, response, required_role=None):
    identity, lifetime = authenticate_supabase(identifier, password)
    row = mapped_user(identity)
    if required_role:
        require(row, required_role)
    create_session(row["id"], response, lifetime=lifetime, supabase_identity=identity)
    return profile(row)


@router.post("/api/auth/login")
def login(payload: Login, response: Response, request: Request):
    limit(request, "login", 30, 60)
    identifier = payload.login_id.strip().lower()
    row = login_account(identifier)
    if row and row["is_demo"] and settings().app_env != "development":
        raise HTTPException(401, "Invalid email, login ID or password.")
    if not uses_supabase_only(row) and check_password(row["password_hash"] if row else None, payload.password):
        create_session(row["id"], response)
        return profile(row)
    if settings().run_mode == "hosted" and "@" in identifier:
        return supabase_sign_in(identifier, payload.password, response)
    raise HTTPException(401, "Invalid email, login ID or password.")


class AdminLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


@router.post("/api/auth/admin/login")
def login_admin(payload: AdminLogin, response: Response, request: Request):
    limit(request, "admin-login", 20, 60)
    identifier = payload.email.strip().lower()
    if settings().run_mode == "hosted":
        return supabase_sign_in(identifier, payload.password, response, required_role="admin")
    row = login_account(identifier)
    if not row and "@" in identifier:
        raise HTTPException(503, "This server is running in local mode. Supabase administrator sign-in requires hosted mode.")
    if not check_password(row["password_hash"] if row else None, payload.password):
        raise HTTPException(401, "Invalid administrator login ID or password.")
    require(row, "admin")
    create_session(row["id"], response)
    return profile(row)


@router.get("/api/auth/me")
def me(user: User):
    return profile(user)


@router.post("/api/auth/logout", status_code=204)
def logout(response: Response, user: User):
    with engine().begin() as db:
        sql(db, "delete from civicpulse_demo.sessions where id=:id", id=user["session_id"])
    cfg = settings()
    response.delete_cookie(COOKIE, path="/", samesite="lax" if cfg.vercel else "strict",
                           httponly=True, secure=cfg.app_env == "production")


