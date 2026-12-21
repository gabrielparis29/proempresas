from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field

from errors import APIError
from ids import parse_id
from modules.client_process_data.infrastructure import object_storage
from modules.client_process_data.infrastructure.process_data_entries import find_duplicate_document_number, find_entry
from modules.document_management.application.document_access.routes import Document, document_of
from modules.document_management.infrastructure.documents import (
    approve_document, ciiu_code_exists, find_document_for_access, return_to_edit, start_review,
)
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.identity_access.infrastructure.credentials import confirm_pin
from modules.process_management.infrastructure.process_definitions import find_process_steps

router = APIRouter()


class SignedUrlResponse(BaseModel):
    url: str
    expires_at: datetime


class ApproveDocumentRequest(BaseModel):
    pin: str = Field(pattern=r"^[0-9]{4}$")


class ApproveDocumentResponse(BaseModel):
    document: Document
    process_instance_status_id: int
    download_url: SignedUrlResponse


def responsible_document(document_id, user, check_tier=False):
    """404, then 403 not_responsible (and forbidden_tier if asked), for the three Responsible/desktop routes."""
    if check_tier and user["tier_code"] != 1:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot perform this action.")
    document = find_document_for_access(document_id)
    if document is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if document["current_responsible_user_id"] != user["user_id"]:
        raise APIError(403, "Forbidden", "not_responsible", "You are not the responsible user of this process instance.")
    return document


def require_desktop(x_client_viewport):
    if x_client_viewport != "desktop":
        raise APIError(403, "Forbidden", "viewport_rule", "This action is only available on desktop.",
                       allowed_viewports=["desktop"])


@router.post("/documents/{document_id}/review", response_model=Document)
def post_start_document_review(document_id: str, x_client_viewport: Literal["phone", "desktop"] = Header(), user=Depends(current_user)):
    document = responsible_document(parse_id(document_id), user)
    require_desktop(x_client_viewport)
    if document["document_status_id"] in (0, 3):
        raise APIError(409, "Conflict", "document_not_ready", "The document is still being generated, or failed.")
    if document["document_status_id"] == 1:
        start_review(document["document_id"])
        document = find_document_for_access(document["document_id"])
    return document_of(document)


@router.post("/documents/{document_id}/approve", response_model=ApproveDocumentResponse)
def post_approve_document(
    document_id: str,
    request: ApproveDocumentRequest,
    x_client_viewport: Literal["phone", "desktop"] = Header(),
    user=Depends(current_user),
):
    document = responsible_document(parse_id(document_id), user, check_tier=True)
    if document["document_status_id"] == 5:
        raise APIError(409, "Conflict", "data_locked", "The document was already approved.")
    if document["document_status_id"] != 2:
        raise APIError(409, "Conflict", "document_not_ready", "The document is not in review yet.")
    require_desktop(x_client_viewport)
    if not confirm_pin(user["user_id"], request.pin):
        raise APIError(403, "Forbidden", "wrong_pin", "The PIN does not match.")

    # Completeness is already guaranteed by here: Generar Acta refused to run otherwise, and the
    # data has been locked (consolidation_status_id != 0) ever since. Only a value's validity, not
    # its presence, is worth checking again.
    subprocess_id = find_process_steps(document["process_id"])[document["current_step"]]["subprocess_id"]
    entry = find_entry(document["process_data_id"], subprocess_id)
    payload = entry["payload"] if entry else {}
    client = payload.get("client") or {}
    loan = payload.get("loan") or {}

    for code in (client.get("client_ciiu_code"), loan.get("intended_ciiu_code")):
        if code is not None and not ciiu_code_exists(code):
            raise APIError(422, "Unprocessable Content", "validation_error", "One or more fields are invalid.", errors=[
                {"path": "client_ciiu_code / intended_ciiu_code", "message": f"Código CIIU: '{code}' no es un código válido."},
            ])

    # Same reasoning as the CIIU check above: a value can stop being valid after Generar Acta
    # ran. personal_data's own unique constraint would otherwise reject this mid-consolidation
    # as a raw 500 instead of a clean, actionable error.
    doc_type, doc_number = client.get("user_document_type"), client.get("client_document_number")
    if doc_type is not None and doc_number and find_duplicate_document_number(doc_type, doc_number, document["client_id"]):
        raise APIError(422, "Unprocessable Content", "validation_error", "One or more fields are invalid.", errors=[
            {"path": "client.client_document_number", "message": "Ya existe un cliente con este número de documento."},
        ])

    approve_document(document["document_id"], document["process_instance_id"], document["process_data_id"],
                      document["client_id"], document["loan_id"], payload, user["user_id"])

    approved = find_document_for_access(document["document_id"])
    url = object_storage.presigned_get_url(approved["storage_key"], content_type="application/pdf",
                                            disposition=f"attachment; filename=\"{document_id}.pdf\"")
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=object_storage.GET_URL_EXPIRES_IN)
    return {
        "document": document_of(approved),
        "process_instance_status_id": 1,
        "download_url": {"url": url, "expires_at": expires_at},
    }


@router.post("/documents/{document_id}/return-to-edit", status_code=204)
def post_return_document_to_edit(document_id: str, x_client_viewport: Literal["phone", "desktop"] = Header(), user=Depends(current_user)):
    document = responsible_document(parse_id(document_id), user)
    require_desktop(x_client_viewport)
    if document["document_status_id"] == 0:
        raise APIError(409, "Conflict", "document_not_ready", "The document is still being generated.")
    if document["document_status_id"] == 5:
        raise APIError(409, "Conflict", "data_locked", "The document was already approved.")

    return_to_edit(document["document_id"], document["process_data_id"])
    if document["storage_key"]:
        object_storage.delete_object(document["storage_key"])