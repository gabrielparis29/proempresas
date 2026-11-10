from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from errors import APIError
from ids import parse_id
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.process_management.infrastructure.process_definitions import find_method

router = APIRouter()


class Method(BaseModel):
    method_id: UUID
    subprocess_id: UUID
    code: int


@router.get("/methods/{method_id}", response_model=Method)
def get_method(method_id: str, user=Depends(current_user)):
    method = find_method(parse_id(method_id))
    if method is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    return dict(method)