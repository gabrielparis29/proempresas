import pytest
from pydantic import ValidationError

from errors import APIError
from modules.process_execution.application.process_instance_manager.routes import ClientFields, require_some_client_data


def test_name_alone_is_enough():
    client = ClientFields(client_name="Ana Ruiz", user_document_type=1, client_document_number="")
    require_some_client_data(client, has_photo=False)


def test_document_number_alone_is_enough():
    client = ClientFields(client_name="", user_document_type=1, client_document_number="123")
    require_some_client_data(client, has_photo=False)


def test_photo_alone_is_enough():
    client = ClientFields(client_name="", user_document_type=1, client_document_number="")
    require_some_client_data(client, has_photo=True)


def test_nothing_at_all_is_refused():
    client = ClientFields(client_name="", user_document_type=1, client_document_number="")
    with pytest.raises(APIError):
        require_some_client_data(client, has_photo=False)


def test_a_given_document_number_still_needs_its_type_s_format():
    with pytest.raises(ValidationError):
        ClientFields(client_name="", user_document_type=0, client_document_number="not-a-nit")
