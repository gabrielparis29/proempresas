from modules.document_management.infrastructure.pdf import (
    ciiu_label,
    format_document_number,
    format_matricula,
    money,
)


def test_format_document_number_dots_cc_and_ce_but_not_nit():
    assert format_document_number(1, "1004572213") == "1.004.572.213"  # C.C
    assert format_document_number(2, "1004572213") == "1.004.572.213"  # C.E
    assert format_document_number(0, "900591007-9") == "900591007-9"  # NIT keeps its own shape


def test_format_document_number_passes_through_missing_values():
    assert format_document_number(1, None) is None
    assert format_document_number(1, "") == ""


def test_format_matricula_groups_office_code_from_sequential_number():
    assert format_matricula("0501234567") == "050-1234567"
    assert format_matricula("05") == "05"  # fewer than 3 digits: nothing to split off yet


def test_money_is_dot_grouped_and_peso_prefixed():
    assert money(1500000) == "$ 1.500.000"
    assert money(1000) == "$ 1.000"


def test_ciiu_label_appends_description_when_known():
    catalog = {"6201": "Actividades de desarrollo de sistemas informáticos"}
    assert ciiu_label("6201", catalog) == "6201 - Actividades de desarrollo de sistemas informáticos"
    assert ciiu_label("9999", catalog) == "9999"
