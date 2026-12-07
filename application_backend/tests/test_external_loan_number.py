from modules.client_process_data.infrastructure.process_data_entries import external_loan_number


def test_none_until_a_portfolio_is_chosen():
    assert external_loan_number(None, 7) is None


def test_prefixed_portfolios_show_undetermined_consecutive():
    assert external_loan_number(0, 7) == "PRO0110-----"  # Promociones
    assert external_loan_number(3, 1) == "OSC0154-----"  # Oscorp


def test_unprefixed_portfolios_show_undetermined_consecutive():
    assert external_loan_number(1, 7) == "A01-----"  # Finnet
    assert external_loan_number(2, 1) == "A01-----"  # Finance
