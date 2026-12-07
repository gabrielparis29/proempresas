from datetime import date

import pytest
from fastapi.exceptions import RequestValidationError

from modules.client_process_data.infrastructure.process_data_entries import check_birth_date

TODAY = date.today()


def years_ago(n):
    return TODAY.replace(year=TODAY.year - n).isoformat()


def test_natural_client_under_18_is_rejected():
    payload = {"client": {"client_type_id": 0, "birth_date": years_ago(17)}}
    with pytest.raises(RequestValidationError):
        check_birth_date(payload)


def test_natural_client_exactly_18_is_allowed():
    payload = {"client": {"client_type_id": 0, "birth_date": years_ago(18)}}
    check_birth_date(payload)  # does not raise


def test_juridico_founded_today_is_rejected():
    """Jurídico only needs age > 0 -- founded today (age 0) still isn't a real founding date yet."""
    payload = {"client": {"client_type_id": 1, "birth_date": TODAY.isoformat()}}
    with pytest.raises(RequestValidationError):
        check_birth_date(payload)


def test_juridico_founded_over_a_year_ago_is_allowed():
    payload = {"client": {"client_type_id": 1, "birth_date": years_ago(1)}}
    check_birth_date(payload)  # does not raise


def test_missing_birth_date_or_client_type_does_not_raise():
    """A patch can set one before the other exists -- nothing to check yet with only one of them."""
    check_birth_date({})
    check_birth_date({"client": {"client_type_id": 0}})
    check_birth_date({"client": {"birth_date": years_ago(5)}})
