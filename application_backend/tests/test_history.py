from datetime import datetime, timezone

import pytest
from fastapi.exceptions import RequestValidationError

from modules.history.infrastructure.history import decode_history_cursor, encode_history_cursor


def test_cursor_round_trips_completed_at_and_id():
    completed_at = datetime(2026, 3, 10, 21, 10, 0, tzinfo=timezone.utc)
    cursor = encode_history_cursor(completed_at, "8f2c1a3e-0000-0000-0000-000000000001")
    assert decode_history_cursor(cursor) == (completed_at, "8f2c1a3e-0000-0000-0000-000000000001")


def test_malformed_cursor_raises_validation_error():
    with pytest.raises(RequestValidationError):
        decode_history_cursor("not-valid-base64!!")