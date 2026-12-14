import asyncio
import hashlib
import hmac
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from fastapi.middleware.cors import CORSMiddleware

from app.ai.images import MAX_UPLOAD, Classifier
from app.api import admin, auth, guest, reports, waste
from app.core.config import settings
from app.core.db import engine, one
from app.core.rate_limit import RateLimiter
from app.services.reports import retry_assignments
from app.services.storage import remote

log = logging.getLogger("civicpulse")


def ready():
    with engine().connect() as db:
        row = one(db, """select to_regclass('civicpulse_demo.reports') is not null as baseline,
                   to_regclass('civicpulse_demo.sessions') is not null as sessions,
                   exists(select from information_schema.columns where table_schema='civicpulse_demo'
                      and table_name='report_media' and column_name='perceptual_hash') as fingerprints,
                   exists(select from information_schema.columns where table_schema='civicpulse_demo'
                      and table_name='reports' and column_name='guest_tracking_token_hash') as guest,
                   exists(select from information_schema.columns where table_schema='civicpulse_demo'
                      and table_name='users' and column_name='supabase_auth_id') as hosted_auth,
                   exists(select from information_schema.columns where table_schema='civicpulse_demo'
                      and table_name='feedback' and column_name='review_event_id') as automation,
                   exists(select from pg_extension where extname='postgis') as postgis""")
        if not all(row.values()):
            raise RuntimeError("CivicPulse database migrations are missing.")


@asynccontextmanager
async def lifespan(app):
    cfg = settings()
    cfg.check()
    app.state.rate_limiter = RateLimiter()
    try:
        ready()
    except SQLAlchemyError:
        raise RuntimeError("PostgreSQL connection failed. Check DATABASE_URL and SSL settings.") from None
    app.state.classifier = Classifier(cfg.model_dir)
    # Supabase owns hosted retries, including when a developer connects locally.
    queue = asyncio.create_task(process_assignment_queue()) if cfg.run_mode == "local" else None
    try:
        yield
    finally:
        if queue:
            queue.cancel()
            with suppress(asyncio.CancelledError):
                await queue


async def process_assignment_queue():
    while True:
        await asyncio.sleep(30)
        try:
            await asyncio.to_thread(retry_assignments)
        except SQLAlchemyError:
            log.warning("Could not retry queued CivicPulse assignments")


app = FastAPI(title="CivicPulse API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings().browser_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CivicPulse-Actor"],
)


@app.middleware("http")
async def protect_and_cache(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if length.isdecimal() and len(length) < 20 and int(length) > MAX_UPLOAD + 65_536:
        return JSONResponse({"detail": "Choose a photo smaller than 8 MB."}, status_code=413)
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin:
        same_origin = f"{request.url.scheme}://{request.headers.get('host')}"
        if origin not in {settings().browser_origin, same_origin}:
            return JSONResponse({"detail": "Request origin is not allowed."}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_request, exc):
    fields = [{"field": ".".join(map(str, error["loc"])), "message": error["msg"]}
              for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": fields})


@app.exception_handler(SQLAlchemyError)
async def database_error(_request, _exc):
    log.warning("A database operation failed")
    return JSONResponse(status_code=503, content={"detail": "Database operation failed. Please retry."})


@app.get("/api/health")
def health(request: Request):
    try:
        ready()
    except (SQLAlchemyError, RuntimeError):
        raise HTTPException(503, "CivicPulse's database is unavailable.") from None
    cfg = settings()
    if cfg.app_env == "production":
        if not request.app.state.classifier.model:
            raise HTTPException(503, "The CLIP classifier is unavailable.")
        if cfg.run_mode == "hosted":
            bucket = remote("GET", f"bucket/{cfg.supabase_storage_bucket}").json()
            if bucket.get("public") is not False:
                raise HTTPException(503, "The evidence storage bucket must be private.")
    return {"status": "ok", "database": "postgresql", "postgis": True, "mode": cfg.run_mode,
            "storage": "supabase" if cfg.run_mode == "hosted" else "local",
            "classifier": "clip" if request.app.state.classifier.model else "unavailable"}


@app.post("/api/internal/retry-assignments", status_code=204, include_in_schema=False)
def retry_assignment_queue(request: Request):
    headers = request.headers.getlist("Authorization")
    scheme, _, token = headers[0].partition(" ") if len(headers) == 1 else ("", "", "")
    expected = settings().assignment_cron_token_sha256
    if (scheme.lower() != "bearer" or not token or not expected
            or not hmac.compare_digest(hashlib.sha256(token.encode()).hexdigest(), expected)):
        raise HTTPException(401, "Scheduler authentication is required.")
    retry_assignments()


for router in (auth.router, reports.router, guest.router, admin.router, waste.router):
    app.include_router(router)
