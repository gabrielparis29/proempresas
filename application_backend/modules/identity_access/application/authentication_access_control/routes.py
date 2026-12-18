from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Query, Response
from pydantic import BaseModel, Field

from errors import APIError
from modules.identity_access.application.authentication_access_control.access_tokens import ACCESS_TOKEN_SECONDS, create_access_token
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.identity_access.infrastructure.credentials import check_pin
from modules.identity_access.infrastructure.refresh_tokens import REFRESH_TOKEN_DAYS, create_refresh_token, revoke_session, rotate_refresh_token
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


class LoginRequest(BaseModel):
    user_id: str
    pin: str = Field(pattern=r"^[0-9]{4}$")


class SessionUser(BaseModel):
    user_id: UUID
    name: str
    tier: Tier
    user_status_id: int


def session_user(user):
    return {
        "user_id": user["user_id"],
        "name": user["name"],
        "tier": {"tier_code": user["tier_code"], "description": user["description"]},
        "user_status_id": user["user_status_id"],
    }


class Session(BaseModel):
    access_token: str
    expires_in: int
    user: SessionUser
    

def start_session(response, user, refresh_token):
    """Sets the refresh token cookie and returns the session object. Login and refresh both end up here."""
    response.set_cookie(
        "refresh_token",
        refresh_token,
        max_age=REFRESH_TOKEN_DAYS * 24 * 3600,
        path="/api/v1/auth",
        secure=True,
        httponly=True,
        # "none" (not "strict") because the frontend is on a different site once it's on GitHub
        # Pages; Secure is already required for that and was already set.
        samesite="none",
    )
    return {
        "access_token": create_access_token(user["user_id"], user["tier_code"]),
        "expires_in": ACCESS_TOKEN_SECONDS,
        "user": session_user(user)
    }


@router.post("/auth/login", response_model=Session)
def login(request: LoginRequest, response: Response):
    try:
        user_id = UUID(request.user_id)
    except ValueError:
        user_id = None
    outcome, detail = check_pin(user_id, request.pin) if user_id else ("wrong", None)
    if outcome == "wrong":
        raise APIError(401, "Unauthorized", "invalid_credentials", "The user or the PIN is not valid.")
    if outcome == "locked":
        raise APIError(423, "Locked", "account_locked", "Too many wrong PINs. The account is locked for 15 minutes.",
                       retry_after=detail.isoformat())
    user = detail
    if user["user_status_id"] != 1:
        raise APIError(403, "Forbidden", "user_not_active", "The user is not active.")
    
    return start_session(response, user, create_refresh_token(user["user_id"]))    
    
    

@router.post("/auth/refresh", response_model=Session)
def refresh(response: Response, refresh_token: str | None = Cookie(default=None)):
    outcome, user, new_token = rotate_refresh_token(refresh_token) if refresh_token else ("invalid", None, None)
    if outcome == "invalid":
        raise APIError(401, "Unauthorized", "unauthenticated", "The session is missing, expired or ended")
    if outcome == "not_active":
        raise APIError(403, "Forbidden", "user_not_active", "The user is not active.")
    return start_session(response, user, new_token)
 
 

@router.post("/auth/logout", status_code=204)
def logout(response: Response, user=Depends(current_user), refresh_token: str | None = Cookie(default=None)):
    if refresh_token:
        revoke_session(refresh_token, user["user_id"])
    response.delete_cookie("refresh_token", path="/api/v1/auth", secure=True, httponly=True, samesite="none")
    
    

@router.get("/auth/me", response_model=SessionUser)
def get_current_user(user=Depends(current_user)):
    return session_user(user)
    
    