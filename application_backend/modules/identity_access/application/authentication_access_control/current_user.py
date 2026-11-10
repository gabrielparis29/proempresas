from typing import Literal

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from errors import APIError
from modules.identity_access.application.authentication_access_control.access_tokens import read_access_token
from modules.identity_access.infrastructure.users import find_user

# auto_error=False: we answer a missing token ourselves, in the contract's error format.
bearer = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    x_client_viewport: Literal["phone", "desktop"] = Header(),
):
    """Every authenticated route depends on this. Returns the signed-in user, read fresh from the database."""
    claims = read_access_token(credentials.credentials) if credentials else None
    user = find_user(claims["sub"]) if claims else None
    if user is None:
        raise APIError(401, "Unauthorized", "unauthenticated", "The access token is missing or expired.")
    if user["user_status_id"] != 1:
        raise APIError(403, "Forbidden", "user_not_active", "The user is not active.")
    return user