from typing import Literal

from fastapi import APIRouter, Depends, Header, Response
from pydantic import BaseModel

from errors import APIError
from ids import parse_id
from modules.client_process_data.infrastructure.process_data_entries import find_duplicate_document_number, find_entry, find_instance_header
from modules.document_management.application.document_access.routes import Document
from modules.document_management.infrastructure.documents import create_document, find_active_document
from modules.document_management.infrastructure.job_queue import queue_document_generation
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.process_execution.infrastructure.process_instances import missing_required_sections
from modules.process_management.infrastructure.process_definitions import find_process_steps

router = APIRouter()


class GenerateDocumentRequest(BaseModel):
    document_type_id: Literal[0]


@router.post("/process-instances/{process_instance_id}/documents", status_code=202, response_model=Document)
def post_generate_document(
    process_instance_id: str,
    request: GenerateDocumentRequest,
    response: Response,
    if_match: str | None = Header(default=None),
    x_client_viewport: Literal["phone", "desktop"] = Header(),
    user=Depends(current_user),
):
    if user["tier_code"] != 1:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot perform this action.")

    instance_id = parse_id(process_instance_id)
    header = find_instance_header(instance_id)
    if header is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if header["current_responsible_user_id"] != user["user_id"]:
        raise APIError(403, "Forbidden", "not_responsible", "You are not the responsible user of this process instance.")
    if header["process_instance_status_id"] == 1:
        raise APIError(409, "Conflict", "data_locked", "The data cannot change because the process is completed.")
    active_document_id = find_active_document(instance_id)
    if active_document_id is not None:
        raise APIError(409, "Conflict", "document_in_progress", "This process instance already has a document.",
                       document_id=str(active_document_id))
    if x_client_viewport != "desktop":
        raise APIError(403, "Forbidden", "viewport_rule", "Generar Acta is only available on desktop.",
                       allowed_viewports=["desktop"])

    if if_match is None:
        raise APIError(428, "Precondition Required", "precondition_required", "If-Match is required.")
    if if_match.strip('"') != str(header["version"]):
        raise APIError(412, "Precondition Failed", "stale_data", "The data changed since you last read it.")

    subprocess_id = find_process_steps(header["process_id"])[header["current_step"]]["subprocess_id"]
    missing = missing_required_sections(instance_id, header["process_data_id"], subprocess_id, header["client_id"], header["loan_id"])
    if missing:
        raise APIError(422, "Unprocessable Content", "incomplete_data", "The data is not complete yet.", missing=missing)

    # Completeness only confirms the field is filled, not that it's still unique -- a second
    # client could have claimed the same document number since this one last saved it, and
    # personal_data's own constraint would otherwise only surface this as a raw 500 at Aprobar.
    entry = find_entry(header["process_data_id"], subprocess_id)
    client = (entry["payload"].get("client") if entry else {}) or {}
    if (client.get("user_document_type") is not None and client.get("client_document_number")
            and find_duplicate_document_number(client["user_document_type"], client["client_document_number"], header["client_id"])):
        raise APIError(422, "Unprocessable Content", "validation_error", "One or more fields are invalid.", errors=[
            {"path": "client.client_document_number", "message": "Ya existe un cliente con este número de documento."},
        ])

    document_id = create_document(instance_id, header["process_data_id"], request.document_type_id)
    queue_document_generation(document_id)

    response.headers["Location"] = f"/api/v1/documents/{document_id}"
    return {
        "document_id": document_id, "process_instance_id": instance_id, "document_type_id": request.document_type_id,
        "document_status_id": 0, "generated_at": None, "approved_at": None, "approved_by": None,
    }