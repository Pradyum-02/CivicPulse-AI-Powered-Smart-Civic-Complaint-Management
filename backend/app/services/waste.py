from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.core.db import engine, many, one
from app.core.security import require

Segregation = Literal["segregated", "partly_segregated", "mixed", "no_waste", "locked"]


class CollectionInput(BaseModel):
    household_id: UUID
    segregation_status: Segregation
    note: str | None = Field(default=None, max_length=500)


def waste_worker(db, user):
    require(user, "worker")
    row = one(db, """select u.ward_id,u.is_demo from civicpulse_demo.users u
        join civicpulse_demo.departments d on d.id=u.department_id
        where u.id=:id and u.active and d.active and d.code='waste'""", id=user["id"])
    if not row:
        raise HTTPException(403, "Collection rounds are available to Solid Waste Management workers.")
    return dict(row)


def rounds(user):
    with engine().connect() as db:
        worker = waste_worker(db, user)
        households = many(db, """select id,household_code,address from civicpulse_demo.households
                      where ward_id is not distinct from cast(:ward_id as uuid) and is_demo=:is_demo
                      order by household_code""", **worker)
        history = many(db, """select h.household_code,c.segregation_status,c.collected_at,c.note
                        from civicpulse_demo.waste_collections c join civicpulse_demo.households h on h.id=c.household_id
                        where c.worker_id=:id order by c.collected_at desc limit 100""", id=user["id"])
    return {"households": households, "history": history}


def log_collection(user, payload):
    with engine().begin() as db:
        worker = waste_worker(db, user)
        row = one(db, """insert into civicpulse_demo.waste_collections
                   (household_id,worker_id,segregation_status,note,is_demo)
                   select h.id,:actor,:segregation_status,:note,h.is_demo from civicpulse_demo.households h
                   where h.id=:household_id and h.is_demo=:is_demo
                     and h.ward_id is not distinct from cast(:ward_id as uuid) returning id""",
                  actor=user["id"], **worker, **payload.model_dump())
        if not row:
            raise HTTPException(404, "Household not found in your ward.")
    return dict(row)
