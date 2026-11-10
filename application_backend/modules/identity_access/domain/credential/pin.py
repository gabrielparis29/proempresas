import hashlib
import hmac
import os

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError


def pepper(pin):
    return hmac.new(os.environ["PIN_PEPPER"].encode(), pin.encode(), hashlib.sha256).hexdigest()


def hash_pin(pin):
    """Hash a PIN using Argon2."""
    return PasswordHasher().hash(pepper(pin))


def verify_pin(pin_hash, pin):
    try:
        return PasswordHasher().verify(pin_hash, pepper(pin))
    except VerificationError:
        return False