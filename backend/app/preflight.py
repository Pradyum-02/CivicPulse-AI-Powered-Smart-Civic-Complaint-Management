import httpx
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.services import storage
from app.core.config import settings
from app.core.db import engine


def preflight():
    cfg = settings()
    cfg.check()
    try:
        with engine().connect() as db:
            db.exec_driver_sql("select 1")
            if cfg.run_mode == "hosted":
                encrypted = db.exec_driver_sql(
                    "select ssl from pg_stat_ssl where pid=pg_backend_pid()").scalar()
                if not encrypted:
                    raise RuntimeError("The hosted PostgreSQL connection must use SSL.")
    except SQLAlchemyError:
        raise RuntimeError("PostgreSQL connection failed. Verify DATABASE_URL and connectivity.") from None
    if cfg.run_mode == "hosted":
        try:
            bucket = storage.remote("GET", f"bucket/{cfg.supabase_storage_bucket}").json()
        except (HTTPException, ValueError):
            raise RuntimeError("Supabase Storage access failed. Verify the URL, secret key and bucket.") from None
        if bucket.get("public") is not False:
            raise RuntimeError("The configured Supabase Storage bucket must be private.")
        try:
            health = httpx.get(cfg.supabase_url.rstrip("/") + "/auth/v1/settings",
                               headers={"apikey": cfg.supabase_publishable_key}, timeout=10)
            health.raise_for_status()
        except httpx.HTTPError:
            raise RuntimeError("Supabase Auth could not be reached. Verify SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY.") from None


if __name__ == "__main__":
    try:
        preflight()
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None
