import re

NIT_PATTERN = re.compile(r"^\d{9}-\d$")
PERSON_PATTERN = re.compile(r"^\d{1,10}$")


def document_number_is_valid(user_document_type, document_number):
    """NIT (0) is 9 digits, a hyphen and one check digit. CC and CE (1, 2) are 1 to 10 digits."""
    pattern = NIT_PATTERN if user_document_type == 0 else PERSON_PATTERN
    return bool(pattern.fullmatch(document_number))