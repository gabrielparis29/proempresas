import hashlib
from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, Field

from errors import APIError
from modules.identity_access.application.authentication_access_control.routes import Tier
from modules.identity_access.domain.credential.pin import hash_pin
from modules.identity_access.infrastructure.activation_tokens import complete_activation, find_valid_token

router = APIRouter()

class ValidateRequest(BaseModel):
    token: str = Field(min_length=1)
    
class CompleteRequest(BaseModel):
    token: str = Field(min_length=1)
    pin: str = Field(pattern=r"^[0-9]{4}$", description="A 4-digit PIN")
    
class ValidateResponse(BaseModel):
    name: str
    tier: Tier
    expires_at: datetime
    
def hash_token(token):
    """Hash a token using SHA-256."""
    return hashlib.sha256(token.encode()).hexdigest()

def invalid_token():
    return APIError(410, "Gone", "activation_token_invalid", "This activation link was already used or has expired.")


@router.post("/activation/validate", response_model=ValidateResponse)
def validate_activation(request: ValidateRequest):
    row = find_valid_token(hash_token(request.token))
    if row is None:
        raise invalid_token()
    return {
        "name": row["name"],
        "tier": {"tier_code": row["tier_code"], "description": row["description"]},
        "expires_at": row["expires_at"],
    }
    
    
@router.post("/activation/complete", status_code=204)
def complete_activation_route(request: CompleteRequest):
    token_hash = hash_token(request.token)
    if find_valid_token(token_hash) is None:
        raise invalid_token()
    if not complete_activation(token_hash, hash_pin(request.pin)):
        raise invalid_token()
