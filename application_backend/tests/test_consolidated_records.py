import pytest
from fastapi.exceptions import RequestValidationError

from modules.client_process_data.infrastructure.consolidated_records import decode_client_cursor, encode_client_cursor


def test_cursor_round_trips_name_and_id():
    cursor = encode_client_cursor("Martha Gómez", "8f2c1a3e-0000-0000-0000-000000000001")
    assert decode_client_cursor(cursor) == ("Martha Gómez", "8f2c1a3e-0000-0000-0000-000000000001")


def test_malformed_cursor_raises_validation_error():
    with pytest.raises(RequestValidationError):
        decode_client_cursor("not-valid-base64!!")