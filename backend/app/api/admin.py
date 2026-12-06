from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.core.security import require
from app.services import admin, reports
from .schemas import AssignmentInput, User


router = APIRouter()


@router.get("/api/admin/reports")
def report_page(
    user: User, status: str | None = None, department: UUID | None = None, worker: UUID | None = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
):
    require(user, "admin")
    if status and status not in reports.STATUSES:
        raise HTTPException(422, "Invalid complaint status.")
    return reports.list_reports(user, status, department, worker, q, page=page, page_size=page_size)


@router.get("/api/admin/metrics")
def admin_metrics(user: User):
    return admin.metrics(user)


@router.get("/api/admin/workers")
def worker_list(user: User):
    return admin.workers_list(user)


@router.post("/api/admin/workers", status_code=201)
def worker_create(payload: admin.WorkerInput, user: User):
    return admin.save_worker(user, payload)


@router.put("/api/admin/workers/{worker_id}")
def worker_update(worker_id: UUID, payload: admin.WorkerInput, user: User):
    return admin.save_worker(user, payload, worker_id)


@router.post("/api/admin/departments", status_code=201)
def department_create(payload: admin.DepartmentInput, user: User):
    return admin.save_department(user, payload)


@router.put("/api/admin/departments/{department_id}")
def department_update(department_id: UUID, payload: admin.DepartmentInput, user: User):
    return admin.save_department(user, payload, department_id)


@router.get("/api/admin/reports/{report_id}/eligible")
def eligible_workers(report_id: UUID, user: User, include_reason: bool = False):
    return admin.eligibility(user, report_id, include_reason)


@router.post("/api/admin/reports/{report_id}/assignment")
def report_assignment(report_id: UUID, payload: AssignmentInput, user: User):
    return admin.reassign(user, report_id, payload.worker_id)


