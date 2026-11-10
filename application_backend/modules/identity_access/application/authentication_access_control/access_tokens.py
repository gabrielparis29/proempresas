import os
from datetime import datetime, timedelta, timezone

import jwt

ACCESS_TOKEN_SECONDS = 900


def create_access_token(user_id, tier_code):
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "tier": tier_code,
        "iat": now,
        "exp": now + timedelta(seconds=ACCESS_TOKEN_SECONDS),
    }
    return jwt.encode(claims, os.environ["JWT_SIGNING_KEY"], algorithm="HS256")