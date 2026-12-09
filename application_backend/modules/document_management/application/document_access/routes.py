from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from errors import APIError
from ids import parse_id
from modules.client_process_data.infrastructure import object_storage
from modules.document_management.infrastructure.documents import find_document_for_access, find_documents
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.process_execution.infrastructure.process_instances import find_process_instance, is_involved

router = APIRouter()


class UserRefOut(BaseModel):
    user_id: UUID
    name: str


class DocumentSubsection(BaseModel):
    label: str
    start_page: int


class DocumentSection(BaseModel):
    key: str
    label: str
    start_page: int
    children: list[DocumentSubsection] | None = None


class Document(BaseModel):
    document_id: UUID
    process_instance_id: UUID
    document_type_id: int
    document_status_id: int
    generated_at: datetime | None
    approved_at: datetime | None
    approved_by: UserRefOut | None
    page_count: int | None = None
    section_pages: list[DocumentSection] | None = None
    progress_current: int | None = None
    progress_total: int | None = None


class DocumentsPage(BaseModel):
    items: list[Document]


class SignedUrlResponse(BaseModel):
    url: str
    expires_at: datetime


def document_of(row):
    return {
        "document_id": row["document_id"],
        "process_instance_id": row["process_instance_id"],
        "document_type_id": row["document_type_id"],
        "document_status_id": row["document_status_id"],
        "generated_at": row["generated_at"],
        "approved_at": row["approved_at"],
        "approved_by": {"user_id": row["approved_by_user_id"], "name": row["approved_by_name"]} if row["approved_by_user_id"] else None,
        "page_count": row["page_count"],
        "section_pages": row["section_pages"],
        "progress_current": row["progress_current"],
        "progress_total": row["progress_total"],
    }


@router.get("/process-instances/{process_instance_id}/documents", response_model=DocumentsPage)
def get_documents(process_instance_id: str, user=Depends(current_user)):
    instance_id = parse_id(process_instance_id)
    instance = find_process_instance(instance_id)
    if instance is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if not is_involved(instance_id, user["user_id"]):
        raise APIError(403, "Forbidden", "not_responsible", "You are not involved in this instance.")
    return {"items": [document_of(row) for row in find_documents(instance_id)]}


def involved_document(document_id, user):
    document = find_document_for_access(document_id)
    if document is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if not is_involved(document["process_instance_id"], user["user_id"]):
        raise APIError(403, "Forbidden", "not_responsible", "You are not involved in this instance.")
    return document


@router.get("/documents/{document_id}", response_model=Document)
def get_document(document_id: str, user=Depends(current_user)):
    document = involved_document(parse_id(document_id), user)
    return document_of(document)


@router.get("/documents/{document_id}/file-url", response_model=SignedUrlResponse)
def get_document_file_url(document_id: str, disposition: Literal["inline", "attachment"] = "inline", user=Depends(current_user)):
    document = involved_document(parse_id(document_id), user)
    if document["document_status_id"] in (0, 3):
        raise APIError(409, "Conflict", "document_not_ready", "The document is still being generated, or failed.")
    content_disposition = f"{disposition}; filename=\"{document_id}.pdf\""
    url = object_storage.presigned_get_url(document["storage_key"], content_type="application/pdf", disposition=content_disposition)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=object_storage.GET_URL_EXPIRES_IN)
    return {"url": url, "expires_at": expires_at}