import json
import base64
from uuid import UUID

from fastapi.exceptions import RequestValidationError

def encode_cursor(name, user_id):
    text = json.dumps([name, str(user_id)])
    data = text.encode("utf-8")
    encoded = base64.urlsafe_b64encode(data)
    return encoded.decode("utf-8")

def decode_cursor(cursor):
    try: 
        name, user_id = json.loads(base64.urlsafe_b64decode(cursor.encode("utf-8")))
        if "\x00" in str(name):
            raise ValueError("Null byte in name")
        return str(name), UUID(str(user_id))
    except (ValueError, TypeError):
        raise RequestValidationError([{"loc": ["query", "cursor"], "msg": "Invalid cursor", "type": "value_error"}])