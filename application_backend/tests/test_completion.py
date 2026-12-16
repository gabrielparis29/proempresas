import pytest

from modules.client_process_data.infrastructure.process_data_entries import (
    SELF_GUARANTEE_KINSHIP_ID,
    compute_completion,
    compute_insurance_value,
    compute_monthly_fee,
    requires_mortgage_for,
)

COMPLETE_CLIENT = {
    "client_type_id": 0, "client_name": "x", "user_document_type": 1, "client_document_number": "1",
    "birth_date": "2000-01-01", "birth_city_id": 0, "client_ciiu_code": "4711", "client_email": "a@b.com",
    "client_contact_number": "1", "client_main_address": "x", "main_address_city_id": 0,
    "client_height": 170, "client_weight": 70, "owns_real_estate": True
}
COMPLETE_QUALITATIVE_REPORT = {
    "main_activity": "x", "products_services": "x", "business_organization": "x", "willingness_to_pay": "x",
    "investment_plan": "x", "cash_flow_basis": "x", "risks": "x", "weaknesses": "x", "strengths": "x",
    "final_impressions": "x",
}
COMPLETE_LOAN = {
    "loan_destination_id": 0, "intended_ciiu_code": "4711", "loan_payment_frequency_id": 1, "portfolio_id": 0,
    "loan_amount": 15000000, "loan_term": 12, "loan_rate": 24, "payday": 5,
}
COMPLETE_GUARANTEE = {
    "personal_guarantee_kinship_id": 0, "name": "x", "personal_guarantee_type_id": 0,
    "user_document_type": 1, "guarantee_document_number": "1",
}
COMPLETE_PROPERTY_GUARANTEE = {
    "property_type_id": 0, "property_registration_number": "050-1234567",
    "property_commercial_value": 100000000, "property_cadastral_value": 90000000,
    "fire_insurance_value": 1200000, "description": "x",
}
ALL_REQUIRED_FILES = {1: 1, 2: 1, 5: 1, 6: 1, 7: 1, 8: 1, 10: 1, 11: 1}


def test_an_empty_payload_is_zero_percent_and_every_section_false():
    result = compute_completion({}, {})
    assert result["percent"] == 0
    assert all(value is False for value in result["sections"].values())
    assert result["tabs"] == {"client": False, "loan": False, "financial": False}


def test_a_section_with_one_missing_field_does_not_count():
    payload = {"client": {**COMPLETE_CLIENT, "client_email": None}}
    assert compute_completion(payload, {})["sections"]["basic_data"] is False


def test_owns_real_estate_false_still_counts_as_filled():
    """A boolean field is "filled" once it's set, even to False -- only an absent/null value is missing."""
    payload = {"client": {**COMPLETE_CLIENT, "owns_real_estate": False}}
    assert compute_completion(payload, {})["sections"]["basic_data"] is True
    payload = {"client": {**COMPLETE_CLIENT, "owns_real_estate": None}}
    assert compute_completion(payload, {})["sections"]["basic_data"] is False


def test_fully_filled_payload_and_files_is_one_hundred_percent():
    payload = {
        "client": COMPLETE_CLIENT,
        "qualitative_report": COMPLETE_QUALITATIVE_REPORT,
        "loan": COMPLETE_LOAN,
        "personal_guarantees": {"g1": COMPLETE_GUARANTEE},
    }
    result = compute_completion(payload, ALL_REQUIRED_FILES)
    assert result["percent"] == 100
    assert all(result["sections"][key] for key in [
        "basic_data", "qualitative_report", "activity_photos", "loan_conditions",
        "personal_guarantees", "risk_bureau_queries", "financial_information", "co_debtors",
    ])
    assert result["tabs"] == {"client": True, "loan": True, "financial": True}


def test_an_optional_section_never_started_is_false_but_does_not_block_others():
    result = compute_completion({"loan": COMPLETE_LOAN}, {})
    assert result["sections"]["family_references"] is False
    assert result["sections"]["loan_conditions"] is True


def test_an_optional_map_with_an_incomplete_card_is_false():
    payload = {"family_references": {"id1": {"reference_name": "Ana"}}}
    assert compute_completion(payload, {})["sections"]["family_references"] is False


def test_risk_bureau_queries_needs_both_required_file_types():
    assert compute_completion({}, {5: 1})["sections"]["risk_bureau_queries"] is False
    assert compute_completion({}, {5: 1, 6: 1})["sections"]["risk_bureau_queries"] is True


def test_property_guarantee_needs_its_documents_and_a_photo_too():
    """Filling in every field isn't enough -- Cert. Tradición y Libertad (7), Seguro contra
    incendios (11), and at least one foto del inmueble (2) all have to be attached too."""
    payload = {"property_guarantee": COMPLETE_PROPERTY_GUARANTEE}
    assert compute_completion(payload, {})["sections"]["property_guarantee"] is False
    assert compute_completion(payload, {2: 1, 7: 1})["sections"]["property_guarantee"] is False
    assert compute_completion(payload, {2: 1, 7: 1, 11: 1})["sections"]["property_guarantee"] is True


def test_vehicular_and_extra_guarantee_each_need_a_photo():
    vehicular = {"vehicle_type_id": 0, "license_plate": "ABC123", "market_value": 1, "real_value": 1, "description": "x"}
    extra = {"identification_number": "1", "market_value": 1, "real_value": 1, "description": "x"}
    assert compute_completion({"vehicular_guarantee": vehicular}, {})["sections"]["vehicular_guarantee"] is False
    assert compute_completion({"vehicular_guarantee": vehicular}, {3: 1})["sections"]["vehicular_guarantee"] is True
    assert compute_completion({"extra_guarantee": extra}, {})["sections"]["extra_guarantee"] is False
    assert compute_completion({"extra_guarantee": extra}, {4: 1})["sections"]["extra_guarantee"] is True


def test_percent_counts_a_partly_filled_section_proportionally():
    """loan_conditions alone, 5 of its 7 fields -- percent should credit those 5 out of the 36
    total points across every mandatory section, not 0 just because the section isn't done."""
    partial_loan = {
        "loan_destination_id": 0, "intended_ciiu_code": "4711", "loan_payment_frequency_id": 1,
        "portfolio_id": 0, "loan_amount": 15000000,
    }
    result = compute_completion({"loan": partial_loan}, {})
    assert result["sections"]["loan_conditions"] is False
    assert result["percent"] == round(100 * 5 / 36)


def test_percent_counts_each_risk_bureau_file_separately():
    """Only one of the two required files -- risk_bureau_queries contributes 1 of its 2 points,
    not 0 (sections["risk_bureau_queries"] still needs both, unaffected)."""
    result = compute_completion({}, {5: 1})
    assert result["sections"]["risk_bureau_queries"] is False
    assert result["percent"] == round(100 * 1 / 36)


def test_percent_for_codeudores_only_looks_at_the_first_card():
    """"Count only the first one": a second, complete card doesn't rescue an incomplete first
    one, and an incomplete second card doesn't cost a complete first one its point."""
    incomplete = {"personal_guarantee_kinship_id": 0}
    first_incomplete = compute_completion(
        {"personal_guarantees": {"g1": incomplete, "g2": COMPLETE_GUARANTEE}}, {10: 1},
    )
    assert first_incomplete["percent"] == 0
    first_complete = compute_completion(
        {"personal_guarantees": {"g1": COMPLETE_GUARANTEE, "g2": incomplete}}, {10: 1},
    )
    assert first_complete["percent"] == round(100 * 1 / 36)


def test_monthly_fee_is_none_until_all_four_inputs_are_set():
    assert compute_monthly_fee({"loan_amount": 100}) is None
    assert compute_monthly_fee({}) is None


def test_monthly_fee_uses_loan_rate_as_the_periodic_rate_directly():
    # Verified against a real Plan de pagos (FGF01A00016): 100M/60 months/2.8% gives a 3,459,897.26
    # cuota -- loan_rate is already the periodic (here monthly) rate, not an annual rate to convert down.
    fee = compute_monthly_fee({"loan_amount": 100000000, "loan_term": 60, "loan_rate": 2.8, "loan_payment_frequency_id": 1})
    assert fee == pytest.approx(3591025.93596)


def test_monthly_fee_at_zero_rate_is_a_flat_division_plus_estimated_life_insurance():
    fee = compute_monthly_fee({"loan_amount": 12000, "loan_term": 12, "loan_rate": 0, "loan_payment_frequency_id": 1})
    assert fee == pytest.approx(1014.52)


def test_compute_insurance_value_is_0_132_percent_of_the_loan_amount():
    assert compute_insurance_value({"loan_amount": 15000000}) == 19800
    assert compute_insurance_value({}) is None


def test_monthly_fee_estimates_life_insurance_off_the_balance_after_the_first_payment():
    # Valor del seguro de vida (compute_insurance_value) stays flat at 0.132% of loan_amount, but
    # Valor cuota uses 0.132% of the balance left after the first payment's principal instead --
    # exactly matching a real Plan de pagos' own second-installment life insurance (Crédito
    # 160100137: 219,725,860/18 meses/2% gives a 14,932,670 cuota, to the peso).
    fee = compute_monthly_fee({"loan_amount": 219725860, "loan_term": 18, "loan_rate": 2, "loan_payment_frequency_id": 1})
    assert round(fee) == 14932670


def test_monthly_fee_adds_fire_insurance_value_divided_by_the_term():
    base = compute_monthly_fee({"loan_amount": 15000000, "loan_term": 12, "loan_rate": 24, "loan_payment_frequency_id": 1})
    with_fire_insurance = compute_monthly_fee(
        {"loan_amount": 15000000, "loan_term": 12, "loan_rate": 24, "loan_payment_frequency_id": 1},
        {"fire_insurance_value": 1200000},
    )
    assert with_fire_insurance == base + 100000


def test_mortgage_required_adds_property_guarantee_to_the_weighting():
    payload = {
        "client": COMPLETE_CLIENT, "qualitative_report": COMPLETE_QUALITATIVE_REPORT,
        "loan": COMPLETE_LOAN, "personal_guarantees": {"g1": COMPLETE_GUARANTEE},
    }
    without_mortgage = compute_completion(payload, ALL_REQUIRED_FILES)
    with_mortgage = compute_completion(payload, ALL_REQUIRED_FILES, mortgage_required=True)
    assert without_mortgage["percent"] == 100
    assert with_mortgage["percent"] < 100
    assert with_mortgage["tabs"]["loan"] is False


def test_mortgage_required_is_satisfied_once_property_guarantee_is_filled():
    payload = {
        "client": COMPLETE_CLIENT, "qualitative_report": COMPLETE_QUALITATIVE_REPORT,
        "loan": COMPLETE_LOAN, "personal_guarantees": {"g1": COMPLETE_GUARANTEE},
        "property_guarantee": COMPLETE_PROPERTY_GUARANTEE,
    }
    result = compute_completion(payload, ALL_REQUIRED_FILES, mortgage_required=True)
    assert result["percent"] == 100
    assert result["tabs"]["loan"] is True


def test_co_debtors_file_is_waived_when_the_sole_codeudor_is_firma_personal():
    """The sole codeudor being the client's own signature means Información financiera de
    codeudores has nothing of its own to ask for -- co_debtors counts as complete, and 100% is
    reachable, with no file 10 at all."""
    self_guarantee = {"personal_guarantee_kinship_id": SELF_GUARANTEE_KINSHIP_ID, "name": "x",
                       "personal_guarantee_type_id": 2, "user_document_type": 1, "guarantee_document_number": "1"}
    payload = {
        "client": COMPLETE_CLIENT, "qualitative_report": COMPLETE_QUALITATIVE_REPORT,
        "loan": COMPLETE_LOAN, "personal_guarantees": {"g1": self_guarantee},
    }
    result = compute_completion(payload, {1: 1, 5: 1, 6: 1, 8: 1})  # no file 10
    assert result["sections"]["co_debtors"] is True
    assert result["percent"] == 100
    assert result["tabs"]["financial"] is True


def test_co_debtors_file_is_still_required_alongside_another_codeudor():
    """The waiver is specifically for the sole-codeudor case -- a Firma personal card next to any
    other codeudor still needs its own Información financiera de codeudores, same as before."""
    self_guarantee = {"personal_guarantee_kinship_id": SELF_GUARANTEE_KINSHIP_ID, "name": "x",
                       "personal_guarantee_type_id": 2, "user_document_type": 1, "guarantee_document_number": "1"}
    payload = {
        "client": COMPLETE_CLIENT, "qualitative_report": COMPLETE_QUALITATIVE_REPORT, "loan": COMPLETE_LOAN,
        "personal_guarantees": {"g1": self_guarantee, "g2": COMPLETE_GUARANTEE},
    }
    result = compute_completion(payload, {1: 1, 5: 1, 6: 1, 8: 1})  # no file 10
    assert result["sections"]["co_debtors"] is False


def test_mortgage_required_does_not_need_personal_guarantees_at_all():
    """Hipoteca replaces Codeudores in the required set -- co-debtors aren't needed to generate
    the document once a mortgage is the recommendation, even with no personal_guarantees card."""
    payload = {
        "client": COMPLETE_CLIENT, "qualitative_report": COMPLETE_QUALITATIVE_REPORT,
        "loan": COMPLETE_LOAN, "property_guarantee": COMPLETE_PROPERTY_GUARANTEE,
    }
    result = compute_completion(payload, ALL_REQUIRED_FILES, mortgage_required=True)
    assert result["percent"] == 100
    assert result["tabs"]["loan"] is True


def test_mortgage_required_does_not_need_the_co_debtors_file_either():
    """Same as personal_guarantees -- a mortgage makes Información financiera de codeudores (the
    XLSX, co_debtors) unnecessary too, not just the codeudor cards themselves."""
    payload = {
        "client": COMPLETE_CLIENT, "qualitative_report": COMPLETE_QUALITATIVE_REPORT,
        "loan": COMPLETE_LOAN, "property_guarantee": COMPLETE_PROPERTY_GUARANTEE,
    }
    result = compute_completion(payload, {1: 1, 2: 1, 5: 1, 6: 1, 7: 1, 8: 1, 11: 1}, mortgage_required=True)  # no file 10
    assert result["percent"] == 100


def test_requires_mortgage_for_above_the_top_band():
    payload = {"client": COMPLETE_CLIENT, "loan": {**COMPLETE_LOAN, "loan_amount": 60_000_000}}
    assert requires_mortgage_for(payload, operation_number=1) is True


def test_requires_mortgage_for_false_within_bands():
    assert requires_mortgage_for({"client": COMPLETE_CLIENT, "loan": COMPLETE_LOAN}, operation_number=1) is False