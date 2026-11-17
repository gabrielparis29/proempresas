from modules.client_process_data.infrastructure.consolidation import qualitative_report_of


def test_numbers_only_the_answered_questions_in_order():
    answers = {"main_activity": "Tienda", "risks": "Competencia", "strengths": ""}
    assert qualitative_report_of(answers) == "1. Tienda 2. Competencia"


def test_no_answers_gives_none():
    assert qualitative_report_of({}) is None