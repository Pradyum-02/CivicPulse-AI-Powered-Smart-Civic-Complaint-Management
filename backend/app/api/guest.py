import re
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.ai.images import read_photo
from app.core.rate_limit import limit
from app.services import admin, reports
from .schemas import ActionInput, TrackingCode

router = APIRouter()
ConfirmationKey = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{43}$")]


class GuestKey(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_key: ConfirmationKey


class GuestAction(GuestKey, ActionInput):
    decision: Literal["confirm", "reopen"]


@router.get("/api/guest/catalog")
def guest_catalog():
    return {"categories": admin.public_categories()}


@router.post("/api/guest/analysis")
def guest_analysis(request: Request, photo: Annotated[UploadFile, File()]):
    limit(request, "guest-analysis", 12, 60)
    return request.app.state.classifier.assess(read_photo(photo))


@router.post("/api/guest/reports", status_code=201)
def guest_create(
    request: Request,
    photo: Annotated[UploadFile, File()],
    name: Annotated[str, Form(min_length=2, max_length=100)],
    phone: Annotated[str, Form(min_length=8, max_length=30)],
    latitude: Annotated[float, Form(ge=-90, le=90)],
    longitude: Annotated[float, Form(ge=-180, le=180)],
    category: Annotated[str, Form(min_length=1, max_length=40)],
    description: Annotated[str, Form(max_length=2500)] = "",
    address: Annotated[str | None, Form(max_length=250)] = None,
):
    limit(request, "guest-report", 8, 60)
    clean_name = name.strip()
    clean_phone = re.sub(r"[ ()-]", "", phone.strip())
    if len(clean_name) < 2:
        raise HTTPException(422, "Enter your full name.")
    if not re.fullmatch(r"\+?[0-9]{8,15}", clean_phone):
        raise HTTPException(422, "Enter a mobile number with 8 to 15 digits.")
    image = read_photo(photo)
    intake = request.app.state.classifier.assess(image)
    return reports.create(None, None, description.strip(), latitude, longitude, address,
                          category, image, intake, guest=(clean_name, clean_phone))


@router.get("/api/track/{code}")
def track(request: Request, code: TrackingCode):
    limit(request, "tracking", 60, 60)
    return reports.tracking(code)


@router.post("/api/track/{code}/evidence")
def approved_evidence(request: Request, code: TrackingCode, payload: GuestKey):
    limit(request, "guest-confirmation", 12, 60)
    return reports.guest_evidence(code, payload.confirmation_key)


@router.post("/api/track/{code}/resolution")
def guest_resolution(request: Request, code: TrackingCode, payload: GuestAction):
    limit(request, "guest-confirmation", 12, 60)
    return reports.guest_action(code, payload.confirmation_key, payload.decision,
                                (payload.note or "").strip() or None, payload.rating)
