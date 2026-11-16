from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from errors import APIError
from ids import parse_id
from modules.history.infrastructure.history import find_documents, list_history, list_history_years
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.process_execution.application.process_instance_manager.routes import ClientSummary, ProcessInstance, ProcessRef, UserRef, header_of
from modules.process_execution.infrastructure.process_instances import find_process_instance, is_involved

router = APIRouter()


class HistoryItem(BaseModel):
    process_instance_id: UUID
    completed_at: datetime
    process: ProcessRef
    client: ClientSummary
    document_id: UUID


class HistoryPage(BaseModel):
    items: list[HistoryItem]
    next_cursor: str | None


class YearsResponse(BaseModel):
    items: list[int]


class DocumentOut(BaseModel):
    document_id: UUID
    process_instance_id: UUID
    document_type_id: int
    document_status_id: int
    generated_at: datetime | None
    approved_at: datetime | None
    approved_by: UserRef | None


class HistoryRecord(ProcessInstance):
    documents: list[DocumentOut]


def document_of(row):
    return {
        "document_id": row["document_id"],
        "process_instance_id": row["process_instance_id"],
        "document_type_id": row["document_type_id"],
        "document_status_id": row["document_status_id"],
        "generated_at": row["generated_at"],
        "approved_at": row["approved_at"],
        "approved_by": {"user_id": row["approved_by_user_id"], "name": row["approved_by_name"]} if row["approved_by_user_id"] else None,
    }


@router.get("/history/years", response_model=YearsResponse)
def get_history_years(user=Depends(current_user)):
    return {"items": list_history_years(user["user_id"])}


@router.get("/history", response_model=HistoryPage)
def get_history(
    year: int | None = Query(default=None, ge=2000),
    q: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    cursor: str | None = None,
    user=Depends(current_user),
):
    rows, next_cursor = list_history(user["user_id"], year, q, limit, cursor)
    return {
        "items": [{
            "process_instance_id": row["process_instance_id"],
            "completed_at": row["completed_at"],
            "process": {"process_id": row["process_id"], "name": row["process_name"]},
            "client": {
                "client_id": row["client_id"], "client_name": row["client_name"],
                "user_document_type": row["user_document_type"], "client_document_number": row["client_document_number"],
            },
            "document_id": row["document_id"],
        } for row in rows],
        "next_cursor": next_cursor,
    }


@router.get("/history/{process_instance_id}", response_model=HistoryRecord)
def get_history_record(process_instance_id: str, user=Depends(current_user)):
    instance = find_process_instance(parse_id(process_instance_id))
    if instance is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if not is_involved(instance["process_instance_id"], user["user_id"]):
        raise APIError(403, "Forbidden", "not_responsible", "You are not involved in this instance.")
    return {**header_of(instance), "documents": [document_of(row) for row in find_documents(instance["process_instance_id"])]}