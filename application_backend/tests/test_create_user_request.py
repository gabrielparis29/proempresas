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
    "finnet_finance_code": "b",
    "promociones_code": "16",
    "oscorp_code": "53",
}


def test_trims_spaces_and_lowercases_the_email():
    request = CreateUserRequest(**GOOD)
    assert request.name == "Ana Ruiz"
    assert request.email == "ana.ruiz@example.com"


def test_uppercases_the_finnet_finance_code():
    assert CreateUserRequest(**GOOD).finnet_finance_code == "B"


@pytest.mark.parametrize("field, value", [
    ("tier_code", 0),
    ("user_document_type", 3),
    ("document_number", "80.123.456"),
    ("email", "ana.example.com"),
    ("name", "   "),
    ("finnet_finance_code", "BB"),
    ("finnet_finance_code", "1"),
    ("promociones_code", "1"),
    ("promociones_code", "1A"),
    ("oscorp_code", "123"),
])
def test_refuses_bad_values(field, value):
    with pytest.raises(ValidationError):
        CreateUserRequest(**{**GOOD, field: value})