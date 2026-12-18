from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from database import database_reachable
from mailer import email_service_reachable
from modules.client_process_data.infrastructure.object_storage import bucket_reachable
from modules.identity_access.application.authentication_access_control.current_user import admin_user
from modules.operations.infrastructure.dashboard import (
    job_queue_summary,
    open_processes_by_executive,
    security_summary,
    storage_files_of_type,
    storage_usage,
    worker_heartbeat_age_seconds,
)

router = APIRouter()

# No heartbeat yet (the worker has never run) also reads as down -- that's correct, not a bug:
# there's nothing else to call it on.
WORKER_HEARTBEAT_TIMEOUT_SECONDS = 30


class ServiceStatus(BaseModel):
    api: bool
    database: bool
    storage: bool
    email: bool
    worker: bool


class JobQueue(BaseModel):
    pending: int
    running: int
    failed: int
    oldest_pending_seconds: int | None


class StorageByType(BaseModel):
    file_type_id: int
    file_type: str
    bytes: int


class StorageFile(BaseModel):
    file_id: UUID
    original_name: str
    bytes: int
    exists: bool


class LockedAccount(BaseModel):
    user_id: UUID
    name: str


class Security(BaseModel):
    locked_accounts: list[LockedAccount]
    active_sessions: int
    recently_active_sessions: int
    users_pending: int
    users_active: int
    users_deactivated: int
    admin_count: int


class OpenProcessesByExecutive(BaseModel):
    user_id: UUID
    name: str
    open_count: int


class AdminDashboard(BaseModel):
    services: ServiceStatus
    jobs: JobQueue
    storage: list[StorageByType]
    security: Security
    open_processes: list[OpenProcessesByExecutive]


@router.get("/admin/dashboard", response_model=AdminDashboard)
def get_admin_dashboard(admin=Depends(admin_user)):
    heartbeat_age = worker_heartbeat_age_seconds()
    jobs = job_queue_summary()
    return {
        "services": {
            "api": True,
            "database": database_reachable(),
            "storage": bucket_reachable(),
            "email": email_service_reachable(),
            "worker": heartbeat_age is not None and heartbeat_age < WORKER_HEARTBEAT_TIMEOUT_SECONDS,
        },
        "jobs": jobs,
        "storage": storage_usage(),
        "security": security_summary(),
        "open_processes": open_processes_by_executive(),
    }


@router.get("/admin/storage/{file_type_id}/files", response_model=list[StorageFile])
def get_storage_files(file_type_id: int, admin=Depends(admin_user)):
    return storage_files_of_type(file_type_id)
