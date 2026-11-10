from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from errors import APIError
from ids import parse_id
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.process_management.application.method_definition.routes import Method
from modules.process_management.infrastructure.process_definitions import find_subprocess, find_subprocess_methods

router = APIRouter()


class ViewportRules(BaseModel):
    viewport_rules_id: UUID
    code: int


def viewport_rules_of(row):
    """The viewport_rules object of a subprocess row."""
    return {"viewport_rules_id": row["viewport_rules_id"], "code": row["viewport_rules_code"]}


class Subprocess(BaseModel):
    subprocess_id: UUID
    name: str
    tier_code: int
    viewport_rules: ViewportRules
    methods: list[Method]


@router.get("/subprocesses/{subprocess_id}", response_model=Subprocess)
def get_subprocess(subprocess_id: str, user=Depends(current_user)):
    subprocess = find_subprocess(parse_id(subprocess_id))
    if subprocess is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    return {
        **subprocess,
        "viewport_rules": viewport_rules_of(subprocess),
        "methods": find_subprocess_methods(subprocess["subprocess_id"]),
    }