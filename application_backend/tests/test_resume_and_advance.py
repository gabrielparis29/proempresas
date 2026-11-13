from modules.process_execution.infrastructure.process_instances import REQUIRED_SECTIONS, resumable_for


def test_resumable_is_unrestricted_under_viewport_rule_0():
    assert resumable_for("phone", 0, first_contact_locked=True) is True


def test_resumable_on_desktop_is_never_locked_out():
    assert resumable_for("desktop", 1, first_contact_locked=True) is True


def test_resumable_on_phone_is_true_until_locked():
    assert resumable_for("phone", 1, first_contact_locked=False) is True


def test_resumable_on_phone_is_false_once_locked():
    assert resumable_for("phone", 1, first_contact_locked=True) is False


def test_the_eight_required_sections_are_shared_with_completion():
    assert set(REQUIRED_SECTIONS) == {
        "basic_data", "qualitative_report", "activity_photos", "loan_conditions",
        "personal_guarantees", "risk_bureau_queries", "financial_information", "co_debtors",
    }