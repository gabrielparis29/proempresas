import pytest
from fastapi.exceptions import RequestValidationError

from modules.client_process_data.infrastructure.process_data_entries import (
    PERSONAL_GUARANTEE_TYPE_ID,
    SELF_GUARANTEE_KINSHIP_ID,
    check_document_numbers,
    fill_recommended_co_debtor_templates,
)

NATURAL, JURIDICO = 0, 1

COMPLETE_LOAN = {
    "loan_destination_id": 0, "intended_ciiu_code": "4711", "loan_payment_frequency_id": 1, "portfolio_id": 0,
    "loan_term": 12, "loan_rate": 24, "payday": 5, "insurance_value": 50000,
}


def loan_of(amount):
    return {**COMPLETE_LOAN, "loan_amount": amount}


def test_hipoteca_creates_nothing():
    merged = {"client": {"client_type_id": NATURAL, "owns_real_estate": True}, "loan": loan_of(60_000_000)}
    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert "personal_guarantees" not in result


def test_firma_el_cliente_creates_a_self_template_once_datos_basicos_is_filled():
    client = {
        "client_type_id": NATURAL, "owns_real_estate": True,
        "client_name": "Ana Pérez", "user_document_type": 1, "client_document_number": "123",
    }
    merged = {"client": client, "loan": loan_of(15_000_000)}
    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    [template] = result["personal_guarantees"].values()
    assert template == {
        "personal_guarantee_kinship_id": SELF_GUARANTEE_KINSHIP_ID,
        "name": "Ana Pérez",
        "personal_guarantee_type_id": PERSONAL_GUARANTEE_TYPE_ID,
        "user_document_type": 1,
        "guarantee_document_number": "123",
    }


def test_firma_el_cliente_waits_for_datos_basicos_document_fields():
    client = {"client_type_id": NATURAL, "owns_real_estate": True, "client_name": "Ana Pérez"}
    merged = {"client": client, "loan": loan_of(15_000_000)}
    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert "personal_guarantees" not in result


def test_numeric_recommendation_creates_one_card_per_type_and_count():
    client = {"client_type_id": NATURAL, "owns_real_estate": False}
    merged = {"client": client, "loan": loan_of(45_000_000)}  # band 2, natural, not owns -> 1 suficiente + 1 insuficiente
    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    types = sorted(card["personal_guarantee_type_id"] for card in result["personal_guarantees"].values())
    assert types == [0, 1]
    assert all(set(card) == {"personal_guarantee_type_id"} for card in result["personal_guarantees"].values())


def test_socios_como_codeudores_creates_one_blank_card():
    client = {"client_type_id": JURIDICO, "owns_real_estate": True}
    merged = {"client": client, "loan": loan_of(15_000_000)}  # Socios como codeudores + 1 codeudor insuficiente
    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    cards = list(result["personal_guarantees"].values())
    assert cards == [{}]


def test_never_overwrites_existing_cards():
    client = {"client_type_id": NATURAL, "owns_real_estate": True}
    existing = {"g1": {"name": "ya existe"}}
    merged = {"client": client, "loan": loan_of(15_000_000), "personal_guarantees": existing}
    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert result["personal_guarantees"] == existing


def test_regenerates_pristine_cards_when_the_recommendation_changes():
    client = {"client_type_id": NATURAL, "owns_real_estate": False}
    # Band 2 (45M): 1 suficiente + 1 insuficiente.
    merged = {"client": client, "loan": loan_of(45_000_000)}
    merged = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert len(merged["personal_guarantees"]) == 2

    # The loan amount drops into band 0 (15M): just 1 insuficiente -- the stale 2-card set, still
    # untouched by hand, is replaced rather than left stuck on the old recommendation.
    merged["loan"] = loan_of(15_000_000)
    merged = fill_recommended_co_debtor_templates(merged, operation_number=1)
    [card] = merged["personal_guarantees"].values()
    assert card == {"personal_guarantee_type_id": 1}


def test_clears_pristine_cards_once_hipoteca_applies():
    client = {"client_type_id": NATURAL, "owns_real_estate": False}
    merged = {"client": client, "loan": loan_of(45_000_000)}
    merged = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert len(merged["personal_guarantees"]) == 2

    merged["loan"] = loan_of(60_000_000)  # now Hipoteca
    merged = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert merged["personal_guarantees"] == {}


def test_never_regenerates_once_a_card_has_been_hand_edited():
    client = {"client_type_id": NATURAL, "owns_real_estate": False}
    merged = {"client": client, "loan": loan_of(45_000_000)}
    merged = fill_recommended_co_debtor_templates(merged, operation_number=1)
    [card_id] = [k for k, v in merged["personal_guarantees"].items() if v.get("personal_guarantee_type_id") == 0]
    merged["personal_guarantees"][card_id]["name"] = "Juan Pérez"  # a loan officer fills one in

    merged["loan"] = loan_of(15_000_000)  # recommendation changes to just 1 insuficiente
    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert len(result["personal_guarantees"]) == 2  # left exactly as it was, not re-generated


def test_never_regenerates_once_an_extra_card_is_added():
    client = {"client_type_id": NATURAL, "owns_real_estate": False}
    merged = {"client": client, "loan": loan_of(45_000_000)}
    merged = fill_recommended_co_debtor_templates(merged, operation_number=1)
    merged["personal_guarantees"]["extra"] = {}  # a loan officer adds one more, beyond the template

    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert len(result["personal_guarantees"]) == 3  # the extra card survives the next save


def test_firma_el_cliente_card_is_replaced_once_the_recommendation_changes():
    client = {
        "client_type_id": NATURAL, "owns_real_estate": True,
        "client_name": "Ana Pérez", "user_document_type": 1, "client_document_number": "123",
    }
    merged = {"client": client, "loan": loan_of(15_000_000)}  # Firma el cliente
    merged = fill_recommended_co_debtor_templates(merged, operation_number=1)
    [card] = merged["personal_guarantees"].values()
    assert card["personal_guarantee_kinship_id"] == SELF_GUARANTEE_KINSHIP_ID

    merged["client"] = {**client, "owns_real_estate": False}  # now: 1 codeudor insuficiente
    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    [card] = result["personal_guarantees"].values()
    assert card == {"personal_guarantee_type_id": 1}  # the stale self-guarantee card is gone


def test_deleting_every_card_reseeds_from_the_current_recommendation():
    client = {"client_type_id": NATURAL, "owns_real_estate": False}
    merged = {"client": client, "loan": loan_of(45_000_000)}
    merged = fill_recommended_co_debtor_templates(merged, operation_number=1)
    merged["personal_guarantees"]["extra"] = {}  # take the set out of auto-sync
    merged = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert len(merged["personal_guarantees"]) == 3

    merged["personal_guarantees"] = {}  # delete everything
    result = fill_recommended_co_debtor_templates(merged, operation_number=1)
    assert len(result["personal_guarantees"]) == 2  # back to a fresh, current-recommendation set


def test_personal_type_rejected_without_self_kinship():
    payload = {"personal_guarantees": {"g1": {"personal_guarantee_type_id": PERSONAL_GUARANTEE_TYPE_ID}}}
    with pytest.raises(RequestValidationError):
        check_document_numbers(payload, client_id="irrelevant")


def test_personal_type_allowed_with_self_kinship():
    payload = {"personal_guarantees": {"g1": {
        "personal_guarantee_type_id": PERSONAL_GUARANTEE_TYPE_ID,
        "personal_guarantee_kinship_id": SELF_GUARANTEE_KINSHIP_ID,
    }}}
    check_document_numbers(payload, client_id="irrelevant")  # does not raise
