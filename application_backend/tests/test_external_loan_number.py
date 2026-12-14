import pytest

from modules.client_process_data.infrastructure import process_data_entries
from modules.client_process_data.infrastructure.process_data_entries import external_loan_number


@pytest.fixture(autouse=True)
def fake_executive_codes(monkeypatch):
    codes = {"promociones": "16", "oscorp": "53", "finnet_finance": "B"}
    monkeypatch.setattr(process_data_entries, "find_executive_code", lambda user_id, code_group: codes[code_group])


def test_none_until_a_portfolio_is_chosen():
    assert external_loan_number(None, "exec-1", 7) is None


def test_promociones_and_oscorp_lead_with_their_own_executive_code():
    assert external_loan_number(0, "exec-1", 7) == "1601-----"  # Promociones
    assert external_loan_number(3, "exec-1", 1) == "5301-----"  # Oscorp


def test_finnet_and_finance_prefix_with_their_fund_and_share_one_letter():
    assert external_loan_number(1, "exec-1", 7) == "FGF01B-----"  # Finnet
    assert external_loan_number(2, "exec-1", 1) == "FP01B-----"  # Finance
