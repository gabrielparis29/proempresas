import os
from datetime import datetime, timedelta, timezone

import jwt

from modules.identity_access.application.authentication_access_control.access_tokens import create_access_token, read_access_token
from modules.identity_access.domain.credential.pin import hash_pin, verify_pin


def test_right_pin_verifies():
    assert verify_pin(hash_pin("4821"), "4821") is True


def test_wrong_pin_does_not_verify():
    assert verify_pin(hash_pin("4821"), "4822") is False


def test_access_token_lasts_15_minutes_and_names_the_user():
    claims = jwt.decode(create_access_token("abc", 1), os.environ["JWT_SIGNING_KEY"], algorithms=["HS256"])
    assert claims["sub"] == "abc" and claims["tier"] == 1 and claims["exp"] - claims["iat"] == 900


def test_read_access_token_gives_back_the_user():
    assert read_access_token(create_access_token("abc", 1))["sub"] == "abc"


def test_read_access_token_refuses_forged_expired_and_broken_tokens():
    now = datetime.now(timezone.utc)
    forged = jwt.encode({"sub": "abc", "exp": now + timedelta(minutes=5)}, "a-key-that-is-not-ours-" * 2, algorithm="HS256")
    expired = jwt.encode({"sub": "abc", "exp": now - timedelta(seconds=1)}, os.environ["JWT_SIGNING_KEY"], algorithm="HS256")
    assert read_access_token(forged) is None
    assert read_access_token(expired) is None
    assert read_access_token("not-a-token") is None