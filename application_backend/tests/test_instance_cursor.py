from datetime import datetime, timezone
from uuid import UUID

import pytest
from fastapi.exceptions import RequestValidationError

from modules.process_execution.infrastructure.process_instances import decode_instance_cursor, encode_instance_cursor


def test_cursor_round_trips_the_values_it_was_given():
    started_at = datetime(2026, 10, 20, 14, 32, tzinfo=timezone.utc)
    instance_id = UUID("00000000-0000-0000-0000-000000000001")
    cursor = encode_instance_cursor(started_at, instance_id)
    assert decode_instance_cursor(cursor) == (started_at, str(instance_id))


def test_a_garbled_cursor_is_a_422_not_a_crash():
    with pytest.raises(RequestValidationError):
        decode_instance_cursor("not-base64-json")