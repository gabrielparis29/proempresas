from uuid import UUID


def parse_id(value):
    """The UUID in value, or None when value is not one: such an id cannot exist, so it is simply not found."""
    try:
        return UUID(value)
    except ValueError:
        return None