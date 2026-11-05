from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel

from modules.identity_access.infrastructure.sign_in_options import find_sign_in_options

router = APIRouter()

class Tier(BaseModel):
    tier_code: int
    description: str

class SignInOption(BaseModel):
    user_id: UUID
    name: str
    tier: Tier 

class SignInOptionsPage(BaseModel):
    items: list[SignInOption]
    next_cursor: str | None = None


@router.get('/auth/sign-in-options', response_model=SignInOptionsPage)
def list_sign_in_options(limit: int = Query(20, ge=1, le=100)):
    rows = find_sign_in_options(limit)
    items = [
        SignInOption(
            user_id=row['user_id'],
            name=row['name'],
            tier=Tier(
                tier_code=row['tier_code'],
                description=row['description']
            )
        )
        for row in rows
    ]
    return {"items": items, "next_cursor": None}
