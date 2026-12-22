import hmac
import time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse

from app.ai.evidence import intake_assessment, summary
from app.ai.images import read_photo
from app.core.config import settings
from app.core.rate_limit import limit
from app.core.security import require
from app.services import admin, reports, storage
from .schemas import Action, ActionInput, User, mobile_number


router = APIRouter()


@router.get("/api/catalog")
def catalog(_user: User):
    return admin.catalog()


@router.get("/api/workspace")
def workspace(user: User, workers: bool = False):
    """Authenticate once for the reads rendered together on every refresh."""
    is_admin = user["role"] == "admin"
    if workers:
        require(user, "admin")
    counts = admin.metrics(user) if is_admin else None
    queue = reports.list_reports(user, None, None, None, None,
                                 page=1 if is_admin else None, page_size=100 if is_admin else None,
                                 total=counts["total"] if counts is not None else None)
    return {"queue": queue, "configuration": admin.catalog(),
            "counts": counts,
            "staff": admin.workers_list(user) if workers else None}


@router.post("/api/analysis")
def analyze(request: Request, user: User, photo: Annotated[UploadFile, File()]):
    require(user, "citizen")
    limit(request, "registered-analysis", 20, 60)
    return summary(intake_assessment(request.app.state.classifier, read_photo(photo)))


@router.post("/api/reports", status_code=201)
def create_report(
    request: Request, user: User, photo: Annotated[UploadFile, File()],
    latitude: Annotated[float, Form(ge=-90, le=90)],
    longitude: Annotated[float, Form(ge=-180, le=180)],
    category: Annotated[str, Form(min_length=1, max_length=40)],
    title: Annotated[str, Form(max_length=120)] = "",
    description: Annotated[str, Form(max_length=2500)] = "",
    phone: Annotated[str | None, Form(max_length=30)] = None,
    address: Annotated[str | None, Form(max_length=250)] = None,
):
    require(user, "citizen")
    limit(request, "registered-report", 12, 60)
    clean_title, clean_description = title.strip(), description.strip()
    clean_phone = user.get("phone") or mobile_number(phone)
    image = read_photo(photo)
    return reports.create(user, clean_title, clean_description, latitude, longitude, address,
                          category, image, intake_assessment(request.app.state.classifier, image), phone=clean_phone)


@router.get("/api/reports")
def report_list(user: User, status: str | None = None, department: UUID | None = None,
                worker: UUID | None = None, q: Annotated[str | None, Query(max_length=120)] = None):
    if status and status not in reports.STATUSES:
        raise HTTPException(422, "Invalid complaint status.")
    return reports.list_reports(user, status, department, worker, q)


@router.get("/api/reports/{report_id}")
def report_detail(report_id: UUID, user: User):
    return reports.detail(user, report_id)


@router.post("/api/reports/{report_id}/actions/{action}")
def report_action(report_id: UUID, action: Action, payload: ActionInput, user: User):
    return reports.apply_action(user, report_id, action, (payload.note or "").strip() or None,
                                payload.rating, payload.review_id)


@router.post("/api/reports/{report_id}/proof")
def report_proof(
    report_id: UUID, user: User, photo: Annotated[UploadFile, File()],
    note: Annotated[str | None, Form(max_length=1000)] = None,
):
    return reports.submit_proof(user, report_id, photo, (note or "").strip() or None)


@router.post("/api/reports/{report_id}/reprocess-proof")
def report_reprocess(report_id: UUID, user: User):
    return reports.reprocess_legacy(user, report_id)


@router.get("/api/reports/{report_id}/media/{media_id}")
def media(report_id: UUID, media_id: UUID, user: User):
    return RedirectResponse(reports.signed_media(user, report_id, media_id))


@router.get("/api/local-media/{path:path}")
def local_media(path: str, expires: int, signature: str):
    if settings().run_mode != "local" or expires < time.time():
        raise HTTPException(404, "Photo not found.")
    if not hmac.compare_digest(signature, storage.local_signature(path, expires)):
        raise HTTPException(404, "Photo not found.")
    try:
        target = storage.local_path(path)
    except ValueError:
        raise HTTPException(404, "Photo not found.") from None
    if not target.is_file():
        raise HTTPException(404, "Photo not found.")
    return FileResponse(target, media_type="image/jpeg")


