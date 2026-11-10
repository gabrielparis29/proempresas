from uuid import UUID

from ids import parse_id


def test_parse_id_reads_a_uuid():
    assert parse_id("00000000-0000-0000-0000-000000000101") == UUID(int=0x101)


def test_parse_id_gives_none_for_anything_else():
    assert parse_id("abc") is None
    assert parse_id("") is None