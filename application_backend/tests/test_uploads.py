from modules.client_process_data.infrastructure.uploads import (
    ALLOWED_FORMATS_BY_TYPE,
    SINGLE_FILE_TYPES,
    format_fits_type,
)


def test_image_slots_accept_jpg_and_png_only():
    for file_type_id in [1, 2, 3, 4]:
        assert format_fits_type(file_type_id, 2) is True   # JPG
        assert format_fits_type(file_type_id, 3) is True   # PNG
        assert format_fits_type(file_type_id, 0) is False  # PDF
        assert format_fits_type(file_type_id, 1) is False  # XLSX


def test_financial_photos_slot_also_accepts_pdf():
    """Fotos Información Financiera (9) is the one image slot that also takes a PDF."""
    assert format_fits_type(9, 2) is True   # JPG
    assert format_fits_type(9, 3) is True   # PNG
    assert format_fits_type(9, 0) is True   # PDF
    assert format_fits_type(9, 1) is False  # XLSX


def test_pdf_only_slots():
    for file_type_id in [5, 6, 7]:
        assert format_fits_type(file_type_id, 0) is True
        assert format_fits_type(file_type_id, 2) is False


def test_xlsx_only_slots():
    for file_type_id in [8, 10]:
        assert format_fits_type(file_type_id, 1) is True
        assert format_fits_type(file_type_id, 0) is False


def test_generated_only_slot_accepts_nothing():
    assert format_fits_type(0, 0) is False


def test_single_vs_multi_file_slots_match_the_architecture_table():
    assert SINGLE_FILE_TYPES == {5, 6, 7, 8, 10, 11}
    assert set(ALLOWED_FORMATS_BY_TYPE) == {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11}