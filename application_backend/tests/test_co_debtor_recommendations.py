import pytest

from modules.client_process_data.infrastructure.process_data_entries import compute_recommended_co_debtors

COMPLETE_LOAN = {
    "loan_destination_id": 0, "intended_ciiu_code": "4711", "loan_payment_frequency_id": 1, "portfolio_id": 0,
    "loan_term": 12, "loan_rate": 24, "payday": 5, "insurance_value": 50000,
}
NATURAL, JURIDICO = 0, 1


def loan_of(amount):
    return {**COMPLETE_LOAN, "loan_amount": amount}


def client_of(client_type_id, owns_real_estate):
    return {"client_type_id": client_type_id, "owns_real_estate": owns_real_estate}


def recommend(amount, client_type_id, owns_real_estate, operation_number):
    return compute_recommended_co_debtors(client_of(client_type_id, owns_real_estate), loan_of(amount), operation_number)


# --- gating: None until everything needed is known ---

def test_none_when_loan_conditions_incomplete():
    assert compute_recommended_co_debtors(client_of(NATURAL, True), {"loan_amount": 15_000_000}, 1) is None


def test_none_when_client_type_unknown():
    assert compute_recommended_co_debtors({"owns_real_estate": True}, loan_of(15_000_000), 1) is None


def test_none_when_owns_real_estate_unknown():
    assert compute_recommended_co_debtors({"client_type_id": NATURAL}, loan_of(15_000_000), 1) is None


def test_none_below_the_table_s_lowest_band():
    assert recommend(9_999_999, NATURAL, True, 1) is None


# --- operation 1 and 2 share the "early" bands: 10-20M / 20M+1-40M / 40M+1-50M / 50M+ ---

@pytest.mark.parametrize("operation_number", [1, 2])
class TestEarlyOperations:
    def test_band0_natural_with_property_is_just_the_client_s_signature(self, operation_number):
        r = recommend(15_000_000, NATURAL, True, operation_number)
        assert r == {"message": "Firma el cliente", "guarantors": {}, "include_partners": False,
                     "external_only": False, "requires_mortgage": False}

    def test_band0_natural_without_property(self, operation_number):
        r = recommend(15_000_000, NATURAL, False, operation_number)
        assert r["message"] == "1 codeudor insuficiente"
        assert r["guarantors"] == {"1": 1}
        assert r["include_partners"] is False

    def test_band0_juridico_with_property(self, operation_number):
        r = recommend(20_000_000, JURIDICO, True, operation_number)
        assert r["message"] == "Socios como codeudores + 1 codeudor insuficiente"
        assert r["include_partners"] is True
        assert r["external_only"] is False

    def test_band0_juridico_without_property(self, operation_number):
        r = recommend(10_000_000, JURIDICO, False, operation_number)
        assert r["message"] == "Socios como codeudores + 1 codeudor suficiente"
        assert r["guarantors"] == {"0": 1}
        assert r["include_partners"] is True

    def test_band1_natural_with_property(self, operation_number):
        r = recommend(20_000_001, NATURAL, True, operation_number)
        assert r["message"] == "1 codeudor insuficiente"

    def test_band1_natural_without_property_is_an_either_or(self, operation_number):
        r = recommend(30_000_000, NATURAL, False, operation_number)
        assert r["message"] == "1 codeudor suficiente o 2 codeudores insuficientes"
        assert r["guarantors"] == {"0": 1}

    def test_band1_juridico_with_property(self, operation_number):
        r = recommend(40_000_000, JURIDICO, True, operation_number)
        assert r["message"] == "Socios como codeudores + 1 codeudor insuficiente"

    def test_band1_juridico_without_property(self, operation_number):
        r = recommend(35_000_000, JURIDICO, False, operation_number)
        assert r["message"] == "Socios como codeudores + 1 codeudor suficiente"

    def test_band2_natural_with_property(self, operation_number):
        r = recommend(40_000_001, NATURAL, True, operation_number)
        assert r["message"] == "1 codeudor suficiente"
        assert r["guarantors"] == {"0": 1}

    def test_band2_natural_without_property(self, operation_number):
        r = recommend(50_000_000, NATURAL, False, operation_number)
        assert r["message"] == "1 codeudor suficiente + 1 codeudor insuficiente"
        assert r["guarantors"] == {"0": 1, "1": 1}

    def test_band2_juridico_with_property_is_external(self, operation_number):
        r = recommend(45_000_000, JURIDICO, True, operation_number)
        assert r["message"] == "Socios como codeudores + 1 codeudor suficiente (externo)"
        assert r["include_partners"] is True
        assert r["external_only"] is True

    def test_band2_juridico_without_property_is_external(self, operation_number):
        r = recommend(49_000_000, JURIDICO, False, operation_number)
        assert r["message"] == "Socios como codeudores + 1 codeudor suficiente (externo) + 1 codeudor insuficiente (externo)"
        assert r["guarantors"] == {"0": 1, "1": 1}
        assert r["external_only"] is True

    def test_above_50m_requires_a_mortgage_regardless_of_type_or_property(self, operation_number):
        r = recommend(50_000_001, NATURAL, True, operation_number)
        assert r == {"message": "Hipoteca (60 meses)", "guarantors": {}, "include_partners": False,
                     "external_only": False, "requires_mortgage": True}
        assert recommend(80_000_000, JURIDICO, False, operation_number)["requires_mortgage"] is True


# --- the 3rd operation onward shares the wider "later" bands: 10-30M / 30M+1-45M / 45M+1-60M / 60M+ ---

@pytest.mark.parametrize("operation_number", [3, 4, 10])
class TestLaterOperations:
    def test_band0_natural_with_property(self, operation_number):
        assert recommend(25_000_000, NATURAL, True, operation_number)["message"] == "Firma el cliente"

    def test_band1_natural_without_property_is_an_either_or(self, operation_number):
        r = recommend(40_000_000, NATURAL, False, operation_number)
        assert r["message"] == "1 codeudor suficiente o 2 codeudores insuficientes"

    def test_band2_juridico_without_property_is_external(self, operation_number):
        r = recommend(60_000_000, JURIDICO, False, operation_number)
        assert r["external_only"] is True

    def test_above_60m_requires_a_mortgage(self, operation_number):
        assert recommend(60_000_001, NATURAL, True, operation_number)["requires_mortgage"] is True


def test_the_30m_band_boundary_differs_between_early_and_later_operations():
    """30,000,000 is past the early band (its boundary is 20M) but still inside the later band's first one (30M)."""
    assert recommend(30_000_000, NATURAL, True, 1)["message"] == "1 codeudor insuficiente"
    assert recommend(30_000_000, NATURAL, True, 3)["message"] == "Firma el cliente"