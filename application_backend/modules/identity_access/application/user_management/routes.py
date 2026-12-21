from typing import Annotated, Literal
from uuid import UUID
from document_numbers import document_number_is_valid

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from errors import APIError
from modules.identity_access.application.authentication_access_control.current_user import admin_user
from modules.identity_access.application.authentication_access_control.routes import Tier, session_user
from modules.identity_access.infrastructure.users import create_user, find_user

router = APIRouter()


class CreateUserRequest(BaseModel):
    # Trims spaces around every text field, so " Ana " is saved as "Ana".
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1)
    user_document_type: Literal[0, 1, 2]
    document_number: str
    tier_code: Literal[1]
    email: Annotated[str, StringConstraints(to_lower=True, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
    contact_number: str = Field(min_length=1)
    # Estructura Numeración Pagarés y Créditos: one shared letter for Finnet/Finance, a separate
    # two-digit code each for Promociones and Oscorp (relational_database migration 0027).
    # pattern is checked before to_upper is applied, so it has to accept either case itself.
    finnet_finance_code: Annotated[str, StringConstraints(to_upper=True, pattern=r"^[A-Za-z]$")]
    promociones_code: Annotated[str, StringConstraints(pattern=r"^[0-9]{2}$")]
    oscorp_code: Annotated[str, StringConstraints(pattern=r"^[0-9]{2}$")]

    @model_validator(mode="after")
    def check_document_number(self):
        if not document_number_is_valid(self.user_document_type, self.document_number):
            raise ValueError("Número de identificación: el formato no corresponde al tipo de documento seleccionado.")
        return self


class User(BaseModel):
    user_id: UUID
    name: str
    user_document_type: int
    document_number: str
    tier: Tier
    user_status_id: int
    email: str
    contact_number: str


@router.post("/users", status_code=201, response_model=User)
def create_user_route(request: CreateUserRequest, response: Response, admin=Depends(admin_user)):
    outcome, detail = create_user(request.model_dump())
    if outcome == "duplicate":
        raise APIError(409, "Conflict", "duplicate_user", f"A user with this {detail['field']} already exists.",
                       field=detail["field"], user_id=str(detail["user_id"]))
    user = find_user(detail)
    response.headers["Location"] = f"/api/v1/users/{detail}"
    return {
        **session_user(user),
        "user_document_type": user["user_document_type"],
        "document_number": user["document_number"],
        "email": user["email"],
        "contact_number": user["contact_number"],
    }