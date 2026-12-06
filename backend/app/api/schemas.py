import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.security import actor

User = Annotated[dict, Depends(actor)]
LoginId = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.@-]{2,63}$")]
TrackingCode = Annotated[str, StringConstraints(pattern=r"(?i)^CP-[A-Z0-9-]{6,40}$")]
Action = Literal["start", "approve", "return", "reject", "confirm", "reopen", "cancel"]


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    login_id: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class Register(Login):
    login_id: LoginId
    password: str = Field(min_length=10, max_length=128)
    name: str = Field(min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=30)


class ActionInput(BaseModel):
    note: str | None = Field(default=None, max_length=1000)
    rating: int | None = Field(default=None, ge=1, le=5)
    review_id: int | None = Field(default=None, gt=0)


def mobile_number(value):
    clean = re.sub(r"[ ()-]", "", (value or "").strip())
    if not re.fullmatch(r"\+?[0-9]{8,15}", clean):
        raise HTTPException(422, "Enter a mobile number with 8 to 15 digits.")
    return clean


class AssignmentInput(BaseModel):
    worker_id: UUID


def safe_display_name(value: str):
    value = value.strip()
    if len(value) < 2:
        raise HTTPException(422, "Enter a name with at least 2 characters.")
    lowered = value.lower()
    if any(marker in value for marker in ("<", ">", "--", ";")):
        raise HTTPException(422, "Enter a valid name.")
    if re.search(r"\bor\s+['\"][^'\"]*['\"]?\s*=\s*", lowered):
        raise HTTPException(422, "Enter a valid name.")
    if re.search(r"\bdrop\s+(?:table|database)\b", lowered):
        raise HTTPException(422, "Enter a valid name.")
    return value


