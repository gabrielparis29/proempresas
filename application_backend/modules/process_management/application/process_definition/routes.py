from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from errors import APIError
from ids import parse_id
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.process_management.application.subprocess_definition.routes import ViewportRules, viewport_rules_of
from modules.process_management.infrastructure.process_definitions import find_process, find_process_steps, list_processes

router = APIRouter()


class ProcessSummary(BaseModel):
    process_id: UUID
    name: str
    description: str
    first_tier_required_code: int


class ProcessList(BaseModel):
    items: list[ProcessSummary]


class ProcessStep(BaseModel):
    step_position: int
    subprocess_id: UUID
    name: str
    tier_code: int
    viewport_rules: ViewportRules


class Process(ProcessSummary):
    subprocesses: list[ProcessStep]


@router.get("/processes", response_model=ProcessList)
def get_processes(creatable: bool = False, user=Depends(current_user)):
    return {"items": list_processes(user["tier_code"] if creatable else None)}


@router.get("/processes/{process_id}", response_model=Process)
def get_process(process_id: str, user=Depends(current_user)):
    process = find_process(parse_id(process_id))
    if process is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    steps = find_process_steps(process["process_id"])
    return {**process, "subprocesses": [{**step, "viewport_rules": viewport_rules_of(step)} for step in steps]}