from fastapi import APIRouter

from app.services import waste
from .schemas import User


router = APIRouter()


@router.get("/api/waste")
def waste_round(user: User):
    return waste.rounds(user)


@router.post("/api/waste", status_code=201)
def waste_collection(payload: waste.CollectionInput, user: User):
    return waste.log_collection(user, payload)
