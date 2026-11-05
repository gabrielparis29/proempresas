from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel

from modules.identity_access.infrastructure.sign_in_options import find_sign_in_options
from pagination import decode_cursor, encode_cursor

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
def list_sign_in_options(limit: int = Query(20, ge=1, le=100), cursor: str | None = None):
    name, user_id = decode_cursor(cursor) if cursor else (None, None)
    rows = find_sign_in_options(limit + 1, name, user_id)
    page = rows[:limit]
    has_next_page = len(rows) > limit
    items = [
        SignInOption(
            user_id=row['user_id'],
            name=row['name'],
            tier=Tier(
                tier_code=row['tier_code'],
                description=row['description']
            )
        )
        for row in page
    ]
    next_cursor = encode_cursor(page[-1]['name'], page[-1]['user_id']) if has_next_page else None
    return {"items": items, "next_cursor": next_cursor}
