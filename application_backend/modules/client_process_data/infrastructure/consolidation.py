from sqlalchemy import text

from modules.client_process_data.infrastructure.process_data_entries import (
    BASIC_DATA_FIELDS, COMMERCIAL_REFERENCE_FIELDS, EXTRA_GUARANTEE_FIELDS, FAMILY_REFERENCE_FIELDS,
    LOAN_CONDITIONS_FIELDS, PERSONAL_GUARANTEE_FIELDS, PROPERTY_GUARANTEE_FIELDS, QUALITATIVE_REPORT_FIELDS,
    SECTOR_REFERENCE_FIELDS, VEHICULAR_GUARANTEE_FIELDS, compute_insurance_value, compute_monthly_fee,
)

# field names in the payload are exactly the persistence model's column names (LevantamientoPayload's
# own description), so every write below is just "payload fields -> columns of the same name".
CLIENT_TYPE_FIELD = "client_type_id"
PERSONAL_DATA_FIELDS = [f for f in BASIC_DATA_FIELDS if f != CLIENT_TYPE_FIELD]


def _update(connection, table, pk_col, pk_value, fields, data):
    assignments = ", ".join(f"{f} = :{f}" for f in fields)
    params = {f: data.get(f) for f in fields}
    params["pk"] = pk_value
    connection.execute(text(f"UPDATE {table} SET {assignments} WHERE {pk_col} = :pk"), params)


def _insert(connection, table, fixed, fields, data):
    columns = list(fixed) + fields
    params = {**fixed, **{f: data.get(f) for f in fields}}
    placeholders = ", ".join(f":{c}" for c in columns)
    connection.execute(text(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"), params)


def qualitative_report_of(answers):
    """'1. ... 2. ...': only the answered questions, renumbered, in the fixed question order."""
    filled = [answers.get(field) for field in QUALITATIVE_REPORT_FIELDS if answers.get(field)]
    return " ".join(f"{i + 1}. {answer}" for i, answer in enumerate(filled)) or None


def consolidate(connection, client_id, loan_id, payload):
    """Writes the final draft into the real relational tables. One transaction; caller commits.

    Only client.client_ciiu_code and loan.intended_ciiu_code are ever required (by contract); every
    other field, reference card or guarantee is written if present and simply skipped if absent.
    """
    client = payload.get("client") or {}
    _update(connection, "personal_data", "client_id", client_id, PERSONAL_DATA_FIELDS, client)
    if client.get(CLIENT_TYPE_FIELD) is not None:
        connection.execute(text("UPDATE client SET client_type_id = :v WHERE client_id = :pk"),
                            {"v": client[CLIENT_TYPE_FIELD], "pk": client_id})
    connection.execute(text("UPDATE personal_data SET qualitative_report = :v WHERE client_id = :pk"), {
        "v": qualitative_report_of(payload.get("qualitative_report") or {}), "pk": client_id,
    })

    loan = payload.get("loan") or {}
    _update(connection, "loan_data", "loan_id", loan_id, LOAN_CONDITIONS_FIELDS, loan)
    connection.execute(
        text("UPDATE loan_data SET insurance_value = :insurance_value, monthly_fee = :monthly_fee WHERE loan_id = :pk"),
        {
            "insurance_value": compute_insurance_value(loan),
            "monthly_fee": compute_monthly_fee(loan, payload.get("property_guarantee")),
            "pk": loan_id,
        },
    )

    for card in (payload.get("family_references") or {}).values():
        _insert(connection, "family_references", {"client_id": client_id}, FAMILY_REFERENCE_FIELDS, card or {})
    for card in (payload.get("sector_references") or {}).values():
        _insert(connection, "sector_references", {"client_id": client_id}, SECTOR_REFERENCE_FIELDS, card or {})
    for card in (payload.get("commercial_references") or {}).values():
        _insert(connection, "commercial_references", {"client_id": client_id}, COMMERCIAL_REFERENCE_FIELDS, card or {})
    for card in (payload.get("personal_guarantees") or {}).values():
        _insert(connection, "personal_guarantee", {"loan_id": loan_id}, PERSONAL_GUARANTEE_FIELDS, card or {})

    if payload.get("property_guarantee") is not None:
        _insert(connection, "property_guarantee", {"loan_id": loan_id}, PROPERTY_GUARANTEE_FIELDS, payload["property_guarantee"])
    if payload.get("vehicular_guarantee") is not None:
        _insert(connection, "vehicular_guarantee", {"loan_id": loan_id}, VEHICULAR_GUARANTEE_FIELDS, payload["vehicular_guarantee"])
    if payload.get("extra_guarantee") is not None:
        _insert(connection, "extra_guarantee", {"loan_id": loan_id}, EXTRA_GUARANTEE_FIELDS, payload["extra_guarantee"])