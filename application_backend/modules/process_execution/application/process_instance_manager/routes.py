from datetime import datetime
from typing import Literal
from uuid import UUID
from document_numbers import document_number_is_valid

from fastapi import APIRouter, Depends, Header, Query, Response
from pydantic import BaseModel, ConfigDict, model_validator

from errors import APIError
from ids import parse_id
from modules.client_process_data.infrastructure.process_data_entries import compute_completion, file_counts_of
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.process_execution.infrastructure.process_instances import (
    ACTIVITY_PHOTO_FILE_TYPE,
    advance_process_instance,
    delete_process_instance,
    find_instance_for_action,
    find_process_instance,
    is_first_contact_locked,
    is_involved,
    list_pending_instances,
    lock_first_contact,
    missing_required_sections,
    start_process_instance,
    update_instance_client,
)
from modules.client_process_data.application.process_data_management.routes import Completion
from modules.client_process_data.infrastructure.process_data_entries import compute_completion
from modules.process_management.application.method_definition.routes import Method
from modules.process_management.application.process_definition.routes import ProcessStep
from modules.process_management.application.subprocess_definition.routes import viewport_rules_of
from modules.process_management.infrastructure.process_definitions import (
    find_process,
    find_process_steps,
    find_subprocess_methods,
)

router = APIRouter()


class ProcessRef(BaseModel):
    process_id: UUID
    name: str


class ClientSummary(BaseModel):
    client_id: UUID
    client_name: str | None
    user_document_type: int
    client_document_number: str | None


class UserRef(BaseModel):
    user_id: UUID
    name: str


class ProcessInstance(BaseModel):
    process_instance_id: UUID
    process: ProcessRef
    client: ClientSummary
    loan_id: str
    initiating_user: UserRef
    current_responsible_user: UserRef
    current_step: int
    process_instance_status_id: int
    started_at: datetime
    completed_at: datetime | None
    completion_percent: int


class StartedProcessInstance(ProcessInstance):
    completion: Completion


class PendingItem(BaseModel):
    process_instance_id: UUID
    process: ProcessRef
    client: ClientSummary
    completion_percent: int
    resumable: bool
    started_at: datetime


class ProcessInstancePage(BaseModel):
    items: list[PendingItem]
    next_cursor: str | None


class ResumeResponse(BaseModel):
    process_instance_id: UUID
    current_step: int
    subprocess: ProcessStep
    methods: list[Method]
    screen_parts: dict[str, str]
    version: str


class ClientFields(BaseModel):
    """Primer contacto only ever needs one of client_name, client_document_number or a photo --
    the rest is recollected later on desktop -- so neither is required here; a document number,
    when given, still has to match its type's format."""
    model_config = ConfigDict(str_strip_whitespace=True)
    client_name: str = ""
    user_document_type: Literal[0, 1, 2]
    client_document_number: str = ""

    @model_validator(mode="after")
    def check_client_document_number(self):
        if self.client_document_number and not document_number_is_valid(self.user_document_type, self.client_document_number):
            raise ValueError("client_document_number does not match its document type's format")
        return self


class UpdateClientResponse(BaseModel):
    client: ClientSummary


class StartProcessInstanceRequest(BaseModel):
    process_id: UUID
    client: ClientFields
    upload_ids: list[str]


def process_of(row):
    return {"process_id": row["process_id"], "name": row["process_name"]}


def client_of(row):
    return {
        "client_id": row["client_id"],
        "client_name": row["client_name"],
        "user_document_type": row["user_document_type"],
        "client_document_number": row["client_document_number"],
    }


def ref_of(row, who):
    """The UserRef of the instance's initiating or current_responsible user."""
    return {"user_id": row[f"{who}_user_id"], "name": row[f"{who}_user_name"]}


def require_some_client_data(client, has_photo):
    """Primer contacto's one real rule: name, document number and photo can't all be empty --
    otherwise there would be nothing to show in Pendientes or recollect later on desktop."""
    if not (client.client_name or client.client_document_number or has_photo):
        raise APIError(422, "Unprocessable Content", "validation_error", "One or more fields are invalid.", errors=[
            {"path": "client", "message": "Diligencia al menos uno: nombre, documento o una foto."},
        ])


@router.post("/process-instances", status_code=201, response_model=StartedProcessInstance)
def post_process_instance(
    request: StartProcessInstanceRequest,
    response: Response,
    x_client_viewport: Literal["phone", "desktop"] = Header(),
    user=Depends(current_user),
):
    process = find_process(request.process_id)
    if process is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if process["first_tier_required_code"] != user["tier_code"]:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot start this process.")
    first_step = find_process_steps(request.process_id)[0]
    # Primer contacto (phone) still needs name, document or a photo -- recollecting the rest on
    # desktop only works if there's already something to show in Pendientes. Creating straight
    # from desktop skips Primer contacto entirely, so Información Cliente's own fields are what
    # the caller is expected to have filled in instead -- nothing here can tell them apart from an
    # empty POST, so this route can't require any one of them.
    if x_client_viewport == "phone":
        require_some_client_data(request.client, bool(request.upload_ids))

    outcome = start_process_instance(
        user["user_id"], request.process_id, request.client.user_document_type,
        request.client.client_document_number, request.client.client_name,
        [parse_id(upload_id) for upload_id in request.upload_ids],
    )
    if outcome["outcome"] == "duplicate":
        extra = {"process_instance_id": str(outcome["process_instance_id"])} if outcome["process_instance_id"] else {}
        raise APIError(409, "Conflict", "client_exists", "This document already belongs to a client.",
                       client_id=str(outcome["client_id"]), **extra)

    # Desktop skips Primer contacto for good on this instance -- if it's ever opened from a phone
    # anyway (Reanudar), that step must already show locked/read-only, the same as resume() locks
    # it the first time desktop opens an existing instance's Información Cliente.
    if first_step["viewport_rules_code"] == 1 and x_client_viewport == "desktop":
        lock_first_contact(outcome["process_data_id"], first_step["subprocess_id"])

    response.headers["Location"] = f"/api/v1/process-instances/{outcome['process_instance_id']}"
    # {} payload: no process_data_entry exists yet. Real file_counts, though -- any Foto rápida
    # photos given above are already attached by now, so activity_photos reflects them right away
    # instead of waiting for the next fetch to catch up.
    completion = compute_completion({}, file_counts_of(outcome["process_instance_id"]))
    return {
        "process_instance_id": outcome["process_instance_id"],
        "process": {"process_id": process["process_id"], "name": process["name"]},
        "client": {
            "client_id": outcome["client_id"],
            "client_name": request.client.client_name or None,
            "user_document_type": request.client.user_document_type,
            "client_document_number": request.client.client_document_number or None,
        },
        "loan_id": outcome["loan_id"],
        "initiating_user": {"user_id": user["user_id"], "name": user["name"]},
        "current_responsible_user": {"user_id": user["user_id"], "name": user["name"]},
        "current_step": 0,
        "process_instance_status_id": 0,
        "started_at": outcome["started_at"],
        "completed_at": None,
        "completion_percent": outcome["completion_percent"],
        "completion": Completion(**completion),
    }


@router.get("/process-instances", response_model=ProcessInstancePage)
def get_process_instances(
    status: int = Query(0, ge=0, le=1),
    q: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    cursor: str | None = None,
    x_client_viewport: Literal["phone", "desktop"] = Header(),
    user=Depends(current_user),
):
    rows, next_cursor = list_pending_instances(user["user_id"], status, q, limit, cursor, x_client_viewport)
    return {
        "items": [{
            "process_instance_id": row["process_instance_id"],
            "process": process_of(row),
            "client": client_of(row),
            "completion_percent": row["completion_percent"],
            "resumable": row["resumable"],
            "started_at": row["started_at"],
        } for row in rows],
        "next_cursor": next_cursor,
    }


def header_of(instance):
    return {
        "process_instance_id": instance["process_instance_id"],
        "process": process_of(instance),
        "client": client_of(instance),
        "loan_id": instance["loan_id"],
        "initiating_user": ref_of(instance, "initiating"),
        "current_responsible_user": ref_of(instance, "current_responsible"),
        "current_step": instance["current_step"],
        "process_instance_status_id": instance["process_instance_status_id"],
        "started_at": instance["started_at"],
        "completed_at": instance["completed_at"],
        "completion_percent": instance["completion_percent"],
    }


@router.get("/process-instances/{process_instance_id}", response_model=ProcessInstance)
def get_process_instance(process_instance_id: str, user=Depends(current_user)):
    instance = find_process_instance(parse_id(process_instance_id))
    if instance is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if not is_involved(instance["process_instance_id"], user["user_id"]):
        raise APIError(403, "Forbidden", "not_responsible", "You are not involved in this instance.")
    return header_of(instance)


def responsible_instance(process_instance_id, user):
    """The instance for advance/delete/Primer-Contacto-edit: 404, then 403 not_responsible, then
    409 data_locked."""
    instance = viewable_instance(process_instance_id, user)
    if instance["process_instance_status_id"] == 1 or instance["consolidation_status_id"] != 0:
        raise APIError(409, "Conflict", "data_locked", "The data cannot change because a document exists or the process is completed.")
    return instance


def viewable_instance(process_instance_id, user):
    """The instance for resume: 404, then 403 not_responsible -- no data_locked check. Resume
    only looks up where to navigate (and, at most, flips the one-way first_contact_locked flag);
    it doesn't touch anything data_locked protects, so a document existing or the process being
    completed must not block getting back in to view the Acta tab."""
    instance = find_instance_for_action(parse_id(process_instance_id))
    if instance is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if instance["current_responsible_user_id"] != user["user_id"]:
        raise APIError(403, "Forbidden", "not_responsible", "You are not the responsible user of this process instance.")
    return instance


@router.post("/process-instances/{process_instance_id}/resume", response_model=ResumeResponse)
def post_resume_process_instance(
    process_instance_id: str,
    x_client_viewport: Literal["phone", "desktop"] = Header(),
    user=Depends(current_user),
):
    instance = viewable_instance(process_instance_id, user)
    subprocess = find_process_steps(instance["process_id"])[instance["current_step"]]
    if subprocess["tier_code"] != user["tier_code"]:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot perform this action.")

    locked = is_first_contact_locked(instance["process_data_id"], subprocess["subprocess_id"])
    if subprocess["viewport_rules_code"] == 1:
        if x_client_viewport == "desktop":
            if not locked:
                lock_first_contact(instance["process_data_id"], subprocess["subprocess_id"])
            screen_parts = {"first_contact": "locked", "info_inputs": "open"}
        else:
            screen_parts = {"first_contact": "locked" if locked else "open", "info_inputs": "other_viewport"}
        if "open" not in screen_parts.values():
            raise APIError(403, "Forbidden", "viewport_rule", "This action is only available on desktop.",
                           allowed_viewports=["desktop"])
    else:
        screen_parts = {"first_contact": "open", "info_inputs": "open"}

    return {
        "process_instance_id": instance["process_instance_id"],
        "current_step": instance["current_step"],
        "subprocess": {**subprocess, "viewport_rules": viewport_rules_of(subprocess)},
        "methods": find_subprocess_methods(subprocess["subprocess_id"]),
        "screen_parts": screen_parts,
        "version": str(instance["version"]),
    }


@router.patch("/process-instances/{process_instance_id}/client", response_model=UpdateClientResponse)
def patch_process_instance_client(
    process_instance_id: str,
    request: ClientFields,
    user=Depends(current_user),
):
    """Primer contacto's own fields stay editable for as long as the instance's data does (see
    data_locked in responsible_instance) -- the same rule that lets Guardar re-attach more Fotos
    de la actividad. Información Cliente's own Datos básicos (desktop) PATCHes this same endpoint
    too, so its name/document edits write through to the same `clients` row Pendientes/Historial's
    cards read, instead of only updating their own process_data_entries copy."""
    instance = responsible_instance(process_instance_id, user)
    has_photo = file_counts_of(instance["process_instance_id"]).get(ACTIVITY_PHOTO_FILE_TYPE, 0) > 0
    require_some_client_data(request, has_photo)

    outcome = update_instance_client(
        instance["client_id"], request.user_document_type, request.client_document_number, request.client_name,
    )
    if outcome["outcome"] == "duplicate":
        raise APIError(409, "Conflict", "client_exists", "Ya existe un cliente con este número de documento.",
                       client_id=str(outcome["client_id"]))

    return {"client": {
        "client_id": instance["client_id"],
        "client_name": request.client_name or None,
        "user_document_type": request.user_document_type,
        "client_document_number": request.client_document_number or None,
    }}


@router.post("/process-instances/{process_instance_id}/advance", response_model=ProcessInstance)
def post_advance_process_instance(process_instance_id: str, user=Depends(current_user)):
    instance = responsible_instance(process_instance_id, user)
    subprocess = find_process_steps(instance["process_id"])[instance["current_step"]]
    if subprocess["tier_code"] != user["tier_code"]:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot perform this action.")

    missing = missing_required_sections(
        instance["process_instance_id"], instance["process_data_id"], subprocess["subprocess_id"],
        instance["client_id"], instance["loan_id"],
    )
    if missing:
        raise APIError(422, "Unprocessable Content", "incomplete_data", "The current step is not complete.",
                       missing=missing)

    advance_process_instance(instance["process_instance_id"], instance["current_step"])
    return header_of(find_process_instance(instance["process_instance_id"]))


@router.delete("/process-instances/{process_instance_id}", status_code=204)
def delete_process_instance_route(process_instance_id: str, user=Depends(current_user)):
    instance = responsible_instance(process_instance_id, user)
    delete_process_instance(instance["process_instance_id"])