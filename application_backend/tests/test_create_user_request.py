import pytest
from pydantic import ValidationError

from modules.identity_access.application.user_management.routes import CreateUserRequest

GOOD = {
    "name": " Ana Ruiz ",
    "user_document_type": 1,
    "document_number": "80123456",
    "tier_code": 1,
    "email": " Ana.Ruiz@Example.COM ",
    "contact_number": "3001234567",
}


def test_trims_spaces_and_lowercases_the_email():
    request = CreateUserRequest(**GOOD)
    assert request.name == "Ana Ruiz"
    assert request.email == "ana.ruiz@example.com"


@pytest.mark.parametrize("field, value", [
    ("tier_code", 0),
    ("user_document_type", 3),
    ("document_number", "80.123.456"),
    ("email", "ana.example.com"),
    ("name", "   "),
])
def test_refuses_bad_values(field, value):
    with pytest.raises(ValidationError):
        CreateUserRequest(**{**GOOD, field: value})