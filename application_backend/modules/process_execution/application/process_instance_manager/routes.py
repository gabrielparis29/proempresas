from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from errors import APIError
from ids import parse_id
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.process_execution.infrastructure.process_instances import (
    find_process_instance,
    is_involved,
    list_pending_instances,
    start_process_instance,
)
from modules.process_management.infrastructure.process_definitions import find_process, find_process_steps

router = APIRouter()

SECTION_KEYS = [
    "basic_data", "qualitative_report", "activity_photos", "loan_conditions", "personal_guarantees",
    "risk_bureau_queries", "financial_information", "co_debtors", "family_references", "sector_references",
    "commercial_references", "property_guarantee", "vehicular_guarantee", "extra_guarantee",
]


class ProcessRef(BaseModel):
    process_id: UUID
    name: str


class ClientSummary(BaseModel):
    client_id: UUID
    client_name: str
    user_document_type: int
    client_document_number: str


class UserRef(BaseModel):
    user_id: UUID
    name: str


class Tabs(BaseModel):
    client: bool = False
    loan: bool = False
    financial: bool = False


class Completion(BaseModel):
    """Stays at zero until M12 builds the real completion tree from saved process data."""
    percent: int = 0
    tabs: Tabs = Field(default_factory=Tabs)
    sections: dict[str, bool] = Field(default_factory=lambda: {key: False for key in SECTION_KEYS})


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


class ClientFields(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    client_name: str = Field(min_length=1)
    user_document_type: Literal[0, 1, 2]
    client_document_number: str = Field(pattern=r"^[0-9]+$")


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
    if first_step["viewport_rules_code"] == 1 and x_client_viewport != "phone":
        raise APIError(403, "Forbidden", "viewport_rule", "Primer contacto is phone-only.",
                       allowed_viewports=["phone"])

    outcome = start_process_instance(
        user["user_id"], request.process_id, request.client.user_document_type,
        request.client.client_document_number, request.client.client_name, request.upload_ids,
    )
    if outcome["outcome"] == "duplicate":
        extra = {"process_instance_id": str(outcome["process_instance_id"])} if outcome["process_instance_id"] else {}
        raise APIError(409, "Conflict", "client_exists", "This document already belongs to a client.",
                       client_id=str(outcome["client_id"]), **extra)
    if outcome["outcome"] == "upload_missing":
        raise APIError(409, "Conflict", "upload_missing", "The file has not finished uploading.")

    response.headers["Location"] = f"/api/v1/process-instances/{outcome['process_instance_id']}"
    return {
        "process_instance_id": outcome["process_instance_id"],
        "process": {"process_id": process["process_id"], "name": process["name"]},
        "client": {
            "client_id": outcome["client_id"],
            "client_name": request.client.client_name,
            "user_document_type": request.client.user_document_type,
            "client_document_number": request.client.client_document_number,
        },
        "loan_id": outcome["loan_id"],
        "initiating_user": {"user_id": user["user_id"], "name": user["name"]},
        "current_responsible_user": {"user_id": user["user_id"], "name": user["name"]},
        "current_step": 0,
        "process_instance_status_id": 0,
        "started_at": outcome["started_at"],
        "completed_at": None,
        "completion_percent": 0,
        "completion": Completion(),
    }


@router.get("/process-instances", response_model=ProcessInstancePage)
def get_process_instances(
    status: int = Query(0, ge=0, le=0),
    q: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    cursor: str | None = None,
    user=Depends(current_user),
):
    rows, next_cursor = list_pending_instances(user["user_id"], status, q, limit, cursor)
    return {
        "items": [{
            "process_instance_id": row["process_instance_id"],
            "process": process_of(row),
            "client": client_of(row),
            "completion_percent": row["completion_percent"],
            # Real until M12: nothing can be locked yet, since resume doesn't exist.
            "resumable": True,
            "started_at": row["started_at"],
        } for row in rows],
        "next_cursor": next_cursor,
    }


@router.get("/process-instances/{process_instance_id}", response_model=ProcessInstance)
def get_process_instance(process_instance_id: str, user=Depends(current_user)):
    instance = find_process_instance(parse_id(process_instance_id))
    if instance is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if not is_involved(instance["process_instance_id"], user["user_id"]):
        raise APIError(403, "Forbidden", "not_responsible", "You are not involved in this instance.")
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