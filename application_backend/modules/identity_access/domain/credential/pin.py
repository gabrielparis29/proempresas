import hashlib
import hmac
import os

from argon2 import PasswordHasher

def hash_pin(pin):
    """Hash a PIN using Argon2."""
    peppered = hmac.new(os.environ["PIN_PEPPER"].encode(), pin.encode(), hashlib.sha256).hexdigest()
    return PasswordHasher().hash(peppered)
