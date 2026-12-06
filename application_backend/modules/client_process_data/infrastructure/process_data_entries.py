import json
import math
from uuid import uuid4

from fastapi.exceptions import RequestValidationError
from sqlalchemy import text

from database import engine
from document_numbers import document_number_is_valid
from merge_patch import merge_patch

# The two catalog values (relational_database migration 0021) reserved for a codeudor placeholder
# that stands for the client themselves, not a third party -- "Firma el cliente"'s own recommended
# template. personal_guarantee_type_id Personal is only ever valid paired with kinship self.
SELF_GUARANTEE_KINSHIP_ID = 14
PERSONAL_GUARANTEE_TYPE_ID = 2

FIND_INSTANCE_HEADER = text("""
    SELECT pi.current_responsible_user_id, pi.process_instance_status_id, pi.process_id, pi.current_step,
        pi.client_id, pi.loan_id, pd.process_data_id, pd.consolidation_status_id, pd.last_completed_step,
        pd.version, pd.consolidated_at, ld.consecutive_number
    FROM process_instance pi
    JOIN process_data pd ON pd.process_instance_id = pi.process_instance_id
    JOIN loan_data ld ON ld.loan_id = pi.loan_id
    WHERE pi.process_instance_id = :process_instance_id
""")

FIND_SUBPROCESS = text("""
    SELECT s.subprocess_id, s.tier_code, vr.code AS viewport_rules_code
    FROM subprocess s
    JOIN viewport_rules vr ON vr.viewport_rules_id = s.viewport_rules_id
    WHERE s.subprocess_id = :subprocess_id
""")

FIND_ENTRIES = text("""
    SELECT subprocess_id, payload, updated_at FROM process_data_entry
    WHERE process_data_id = :process_data_id ORDER BY subprocess_id
""")

FIND_ENTRY = text("""
    SELECT payload, updated_at FROM process_data_entry
    WHERE process_data_id = :process_data_id AND subprocess_id = :subprocess_id
""")

FIND_DUPLICATE_CLIENT = text("""
    SELECT 1 FROM personal_data
    WHERE user_document_type = :user_document_type AND client_document_number = :client_document_number
      AND client_id != :exclude_client_id
""")

UPSERT_ENTRY = text("""
    INSERT INTO process_data_entry (process_data_id, subprocess_id, payload)
    VALUES (:process_data_id, :subprocess_id, CAST(:payload AS jsonb))
    ON CONFLICT (process_data_id, subprocess_id) DO UPDATE
    SET payload = CAST(:payload AS jsonb), updated_at = now()
""")

BUMP_VERSION = text("""
    UPDATE process_data SET version = version + 1 WHERE process_data_id = :process_data_id
    RETURNING version
""")

UPDATE_COMPLETION_PERCENT = text("""
    UPDATE process_data SET completion_percent = :percent WHERE process_data_id = :process_data_id
""")

FIND_FILES = text("""
    SELECT file_id, file_type_id, file_format_id, original_name, size_bytes, created_at
    FROM supporting_file_reference
    WHERE process_instance_id = :process_instance_id
      AND (CAST(:file_type_id AS integer) IS NULL OR file_type_id = CAST(:file_type_id AS integer))
    ORDER BY created_at
""")

COUNT_FILES_BY_TYPE = text("""
    SELECT file_type_id, count(*) AS n FROM supporting_file_reference
    WHERE process_instance_id = :process_instance_id GROUP BY file_type_id
""")

# ---- Payload for Process 1 (Architecture, table "Payload for Process 1") --------------------

BASIC_DATA_FIELDS = [
    "client_type_id", "client_name", "user_document_type", "client_document_number", "birth_date",
    "birth_city_id", "client_ciiu_code", "client_email", "client_contact_number", "client_main_address",
    "main_address_city_id", "client_height", "client_weight", "owns_real_estate"
]
QUALITATIVE_REPORT_FIELDS = [
    "main_activity", "products_services", "business_organization", "willingness_to_pay",
    "investment_plan", "cash_flow_basis", "risks", "weaknesses", "strengths", "final_impressions",
]
LOAN_CONDITIONS_FIELDS = [
    "loan_destination_id", "intended_ciiu_code", "loan_payment_frequency_id", "portfolio_id",
    "loan_amount", "loan_term", "loan_rate", "payday", "insurance_value",
]
PERSONAL_GUARANTEE_FIELDS = [
    "personal_guarantee_kinship_id", "name", "personal_guarantee_type_id", "user_document_type",
    "guarantee_document_number",
]
FAMILY_REFERENCE_FIELDS = ["reference_name", "reference_contact_number", "reference_occupation", "kinship_id", "observations"]
SECTOR_REFERENCE_FIELDS = ["name", "reference_address", "observations"]
COMMERCIAL_REFERENCE_FIELDS = [
    "name", "reference_address", "reference_contact_number", "reference_business_relation",
    "reference_birth_date", "payment_method_id", "reference_amount", "observations",
]
PROPERTY_GUARANTEE_FIELDS = ["property_type_id", "property_registration_number", "property_commercial_value", "property_cadastral_value", "description"]
VEHICULAR_GUARANTEE_FIELDS = ["vehicle_type_id", "license_plate", "market_value", "real_value", "description"]
EXTRA_GUARANTEE_FIELDS = ["identification_number", "market_value", "real_value", "description"]

# file_type ids (Architecture, "File types" table). risk_bureau_queries needs both: Cédula +
# Autorización (5) and the Consulta itself (6). Fotos Información Financiera (9) is the one
# optional upload, so it is not in here.
REQUIRED_FILE_TYPES = {"activity_photos": [1], "risk_bureau_queries": [5, 6], "financial_information": [8], "co_debtors": [10]}

# Weight of each required section in completion.percent: its own field count (or, for a file
# or repeating-group section, 1 per required file slot). Matches "every field... counts" as
# closely as a section-level (not per-field) check can: see the M13 delivery notes for why
# this is an approximation, same spirit as completion.percent being "approximate by design".
REQUIRED_SECTION_WEIGHTS = {
    "basic_data": len(BASIC_DATA_FIELDS),
    "qualitative_report": len(QUALITATIVE_REPORT_FIELDS),
    "activity_photos": len(REQUIRED_FILE_TYPES["activity_photos"]),
    "loan_conditions": len(LOAN_CONDITIONS_FIELDS),
    "personal_guarantees": 1,
    "risk_bureau_queries": len(REQUIRED_FILE_TYPES["risk_bureau_queries"]),
    "financial_information": len(REQUIRED_FILE_TYPES["financial_information"]),
    "co_debtors": len(REQUIRED_FILE_TYPES["co_debtors"]),
}

PAYMENTS_PER_YEAR = {0: 52, 1: 12, 2: 1}  # loan_payment_frequency_id: 0 Semanal, 1 Mensual, 2 Anual

# The 8 required section keys, in order. advance (process_execution) reuses this list so a
# section only ever has one definition of "complete", shared with completion.percent.
REQUIRED_SECTIONS = list(REQUIRED_SECTION_WEIGHTS)

COUNT_CLIENT_OPERATIONS = text("""
    SELECT count(*) FROM loan_data
    WHERE client_id = :client_id AND created_at <= (SELECT created_at FROM loan_data WHERE loan_id = :loan_id)
""")


def fields_filled(data, fields):
    """"True if data is a non-empty dict with every one of fields present and non-blank."""
    return isinstance(data, dict) and bool(data) and all(data.get(field) not in (None, "") for field in fields)


def map_section_complete(section_map, fields):
    """"True iff section_map (a repeating group) has at least one card and every card is complete."""
    entries = section_map or {}
    return bool(entries) and all(fields_filled(entry, fields) for entry in entries.values())


def compute_completion(payload, file_counts, mortgage_required=False):
    """The Completion tree (percent, tabs, sections) for one payload, per Architecture's
    'Completion'. mortgage_required (Codeudores recomendados' own Hipoteca case) swaps which
    section Información del préstamo requires: Garantía - Bien Inmueble instead of Codeudores,
    which a mortgage makes unnecessary to fill at all -- sections.property_guarantee is always
    reported either way, same as the other two Garantía sections, which never count toward percent."""
    payload = payload or {}
    sections = {
        "basic_data": fields_filled(payload.get("client"), BASIC_DATA_FIELDS),
        "qualitative_report": fields_filled(payload.get("qualitative_report"), QUALITATIVE_REPORT_FIELDS),
        "activity_photos": file_counts.get(1, 0) >= 1,
        "loan_conditions": fields_filled(payload.get("loan"), LOAN_CONDITIONS_FIELDS),
        "personal_guarantees": map_section_complete(payload.get("personal_guarantees"), PERSONAL_GUARANTEE_FIELDS),
        "risk_bureau_queries": file_counts.get(5, 0) >= 1 and file_counts.get(6, 0) >= 1,
        "financial_information": file_counts.get(8, 0) >= 1,
        "co_debtors": file_counts.get(10, 0) >= 1,
        "family_references": map_section_complete(payload.get("family_references"), FAMILY_REFERENCE_FIELDS),
        "sector_references": map_section_complete(payload.get("sector_references"), SECTOR_REFERENCE_FIELDS),
        "commercial_references": map_section_complete(payload.get("commercial_references"), COMMERCIAL_REFERENCE_FIELDS),
        "property_guarantee": fields_filled(payload.get("property_guarantee"), PROPERTY_GUARANTEE_FIELDS),
        "vehicular_guarantee": fields_filled(payload.get("vehicular_guarantee"), VEHICULAR_GUARANTEE_FIELDS),
        "extra_guarantee": fields_filled(payload.get("extra_guarantee"), EXTRA_GUARANTEE_FIELDS),
    }
    weights = REQUIRED_SECTION_WEIGHTS
    if mortgage_required:
        weights = {k: v for k, v in weights.items() if k != "personal_guarantees"}
        weights = {**weights, "property_guarantee": len(PROPERTY_GUARANTEE_FIELDS)}
    total_weight = sum(weights.values())
    filled_weight = sum(weight for key, weight in weights.items() if sections[key])
    tabs = {
        "client": sections["basic_data"] and sections["qualitative_report"] and sections["activity_photos"],
        "loan": sections["loan_conditions"] and (sections["property_guarantee"] if mortgage_required else sections["personal_guarantees"]),
        "financial": sections["risk_bureau_queries"] and sections["financial_information"] and sections["co_debtors"],
    }
    return {"percent": round(100 * filled_weight / total_weight), "tabs": tabs, "sections": sections}


def requires_mortgage_for(payload, operation_number):
    """Whether this payload's own loan currently recommends Hipoteca instead of co-debtors -- the
    one thing that makes Garantía - Bien Inmueble itself a required section (compute_completion's
    mortgage_required) and blocks Generar Acta/advance until it's filled."""
    payload = payload or {}
    recommendation = compute_recommended_co_debtors(payload.get("client"), payload.get("loan"), operation_number)
    return bool(recommendation and recommendation["requires_mortgage"])


# Sample pagaré/crédito numbering scheme (Estructura Numeración Pagarés y Créditos). Only one
# placeholder executive and city exist right now -- there's no per-user executive code or cities
# catalog yet -- so every loan reuses the same codes (all keyed to "Aldemar", the one name common
# to all three code tables) until those exist. Promociones/Oscorp prefix with a portfolio code and
# use that portfolio's own 2-digit executive code; Finnet/Finance (DSH) skip the portfolio prefix
# and use a 1-letter executive code instead.
CITY_CODES = {1: "01"}  # 1 = Bogotá; add more cities here as they're supported
PORTFOLIO_CODES = {0: "PRO", 3: "OSC"}  # Promociones, Oscorp
EXECUTIVE_CODE_BY_PORTFOLIO = {0: "10", 1: "A", 2: "A", 3: "54"}  # Promociones, Finnet, Finance, Oscorp
PORTFOLIOS_WITH_PREFIX = {0, 3}  # Promociones, Oscorp


def external_loan_number(portfolio_id, consecutive_number):
    """Portafolio-Ciudad-Ejecutivo-Consecutivo for Promociones/Oscorp, Ejecutivo-Ciudad-Consecutivo
    for Finnet/Finance -- None until a portfolio is chosen, since the format itself depends on it."""
    if portfolio_id is None:
        return None
    city = CITY_CODES[1]
    executive = EXECUTIVE_CODE_BY_PORTFOLIO[portfolio_id]
    consecutive = f"{consecutive_number:05d}"
    if portfolio_id in PORTFOLIOS_WITH_PREFIX:
        return f"{PORTFOLIO_CODES[portfolio_id]}{city}{executive}{consecutive}"
    return f"{executive}{city}{consecutive}"


def compute_monthly_fee(loan):
    """Valor cuota: French amortization plus insurance_value added flat on top (it isn't amortized,
    just carried alongside each installment), or None until amount, term, rate and frequency are
    all set -- insurance_value alone, with nothing to add it to, isn't a fee either."""
    loan = loan or {}
    amount, term, rate = loan.get("loan_amount"), loan.get("loan_term"), loan.get("loan_rate")
    frequency = loan.get("loan_payment_frequency_id")
    if amount is None or term is None or rate is None or frequency is None:
        return None
    k = PAYMENTS_PER_YEAR[frequency]
    n = math.ceil(term * k / 12)
    insurance = loan.get("insurance_value") or 0
    if rate == 0:
        return round(amount / n) + insurance
    i = (1 + rate / 100) ** (1 / k) - 1
    return round(amount * i / (1 - (1 + i) ** -n)) + insurance


# Codeudores recomendados (Architecture, table "Codeudores recomendados"). The 1st/2nd operation a
# client has use one set of money bands; the 3rd onward uses a wider one. Each band then branches
# on client_type_id (0 Natural, 1 Jurídico) and owns_real_estate. Below the lowest band, the table
# gives no recommendation at all, so none is made; above the highest, a mortgage replaces co-debtors
# entirely regardless of type or owns_real_estate.
EARLY_OPERATIONS_BANDS = [20_000_000, 40_000_000, 50_000_000]
LATER_OPERATIONS_BANDS = [30_000_000, 45_000_000, 60_000_000]
MIN_LOAN_AMOUNT_WITH_A_RECOMMENDATION = 10_000_000

# (band_index, client_type_id, owns_real_estate) -> (message, guarantors, include_partners, external_only)
CO_DEBTOR_RECOMMENDATIONS = {
    (0, 0, True): ("Firma el cliente", {}, False, False),
    (0, 0, False): ("1 codeudor insuficiente", {"1": 1}, False, False),
    (0, 1, True): ("Socios como codeudores + 1 codeudor insuficiente", {"1": 1}, True, False),
    (0, 1, False): ("Socios como codeudores + 1 codeudor suficiente", {"0": 1}, True, False),
    (1, 0, True): ("1 codeudor insuficiente", {"1": 1}, False, False),
    (1, 0, False): ("1 codeudor suficiente o 2 codeudores insuficientes", {"0": 1}, False, False),
    (1, 1, True): ("Socios como codeudores + 1 codeudor insuficiente", {"1": 1}, True, False),
    (1, 1, False): ("Socios como codeudores + 1 codeudor suficiente", {"0": 1}, True, False),
    (2, 0, True): ("1 codeudor suficiente", {"0": 1}, False, False),
    (2, 0, False): ("1 codeudor suficiente + 1 codeudor insuficiente", {"0": 1, "1": 1}, False, False),
    (2, 1, True): ("Socios como codeudores + 1 codeudor suficiente (externo)", {"0": 1}, True, True),
    (2, 1, False): ("Socios como codeudores + 1 codeudor suficiente (externo) + 1 codeudor insuficiente (externo)", {"0": 1, "1": 1}, True, True),
}


def compute_recommended_co_debtors(client, loan, operation_number):
    """None until loan_conditions and the client's type/owns_real_estate are known; see compute_completion."""
    client, loan = client or {}, loan or {}
    if not fields_filled(loan, LOAN_CONDITIONS_FIELDS):
        return None
    client_type_id, owns_real_estate = client.get("client_type_id"), client.get("owns_real_estate")
    loan_amount = loan["loan_amount"]
    if client_type_id is None or owns_real_estate is None or loan_amount < MIN_LOAN_AMOUNT_WITH_A_RECOMMENDATION:
        return None

    bands = EARLY_OPERATIONS_BANDS if operation_number <= 2 else LATER_OPERATIONS_BANDS
    if loan_amount > bands[2]:
        return {"message": "Hipoteca (60 meses)", "guarantors": {}, "include_partners": False,
                "external_only": False, "requires_mortgage": True}

    band_index = next(i for i, upper in enumerate(bands) if loan_amount <= upper)
    message, guarantors, include_partners, external_only = CO_DEBTOR_RECOMMENDATIONS[(band_index, client_type_id, owns_real_estate)]
    return {"message": message, "guarantors": guarantors, "include_partners": include_partners,
            "external_only": external_only, "requires_mortgage": False}


def count_client_operations(client_id, loan_id):
    """This loan's 1-indexed position among the client's loans, oldest first (Architecture: Operación 1, 2, 3...)."""
    with engine.connect() as connection:
        return connection.execute(COUNT_CLIENT_OPERATIONS, {"client_id": client_id, "loan_id": loan_id}).scalar_one()


def find_instance_header(process_instance_id):
    with engine.connect() as connection:
        return connection.execute(FIND_INSTANCE_HEADER, {"process_instance_id": process_instance_id}).mappings().first()
    

def find_subprocess(subprocess_id):
    with engine.connect() as connection:
        return connection.execute(FIND_SUBPROCESS, {"subprocess_id": subprocess_id}).mappings().first()
    

def find_entries(process_data_id):
    with engine.connect() as connection:
        return connection.execute(FIND_ENTRIES, {"process_data_id": process_data_id}).mappings().all()


def find_entry(process_data_id, subprocess_id):
    with engine.connect() as connection:
        return connection.execute(FIND_ENTRY, {"process_data_id": process_data_id, "subprocess_id": subprocess_id}).mappings().first()


def update_completion_percent(process_data_id, percent):
    """Caches compute_completion's percent onto process_data, for the Pendientes list (and any
    other instance-summary view) to read without recomputing it from the full payload + files."""
    with engine.begin() as connection:
        connection.execute(UPDATE_COMPLETION_PERCENT, {"process_data_id": process_data_id, "percent": percent})
        

def find_files(process_instance_id, file_type_id=None):
    with engine.connect() as connection:
        return connection.execute(FIND_FILES, {"process_instance_id": process_instance_id, "file_type_id": file_type_id}).mappings().all()


def file_counts_of(process_instance_id):
    with engine.connect() as connection:
        rows = connection.execute(COUNT_FILES_BY_TYPE, {"process_instance_id": process_instance_id}).all()
    return {row.file_type_id: row.n for row in rows}


def find_duplicate_document_number(user_document_type, client_document_number, exclude_client_id):
    """Whether some OTHER client already holds this (type, number) pair -- personal_data's own
    unique constraint would reject it at Aprobar time regardless, but only as a raw DB error."""
    with engine.connect() as connection:
        return connection.execute(FIND_DUPLICATE_CLIENT, {
            "user_document_type": user_document_type, "client_document_number": client_document_number,
            "exclude_client_id": exclude_client_id,
        }).first() is not None


def check_document_numbers(payload, client_id):
    """Validates every document number against its own type, and each guarantor's type against
    its kinship, from the merged payload rather than the patch alone: a patch can send one half
    of a pair while the other half came from an earlier save, so only the merged result ever has
    both together."""
    errors = []
    client = payload.get("client") or {}
    if client.get("user_document_type") is not None and client.get("client_document_number") is not None:
        if not document_number_is_valid(client["user_document_type"], client["client_document_number"]):
            errors.append({"loc": ["body", "client", "client_document_number"],
                            "msg": "Does not match its document type's format", "type": "value_error"})
        elif find_duplicate_document_number(client["user_document_type"], client["client_document_number"], client_id):
            errors.append({"loc": ["body", "client", "client_document_number"],
                            "msg": "Ya existe un cliente con este número de documento.", "type": "value_error"})
    for guarantee_id, guarantee in (payload.get("personal_guarantees") or {}).items():
        guarantee = guarantee or {}
        # A codeudor is always a person, never a company -- NIT (0) never applies, regardless of
        # whether the number itself happens to be NIT-shaped.
        if guarantee.get("user_document_type") == 0:
            errors.append({"loc": ["body", "personal_guarantees", guarantee_id, "user_document_type"],
                            "msg": "Un codeudor no puede tener NIT.", "type": "value_error"})
        if guarantee.get("user_document_type") is not None and guarantee.get("guarantee_document_number") is not None:
            if not document_number_is_valid(guarantee["user_document_type"], guarantee["guarantee_document_number"]):
                errors.append({"loc": ["body", "personal_guarantees", guarantee_id, "guarantee_document_number"],
                                "msg": "Does not match its document type's format", "type": "value_error"})
        if (guarantee.get("personal_guarantee_type_id") == PERSONAL_GUARANTEE_TYPE_ID
                and guarantee.get("personal_guarantee_kinship_id") != SELF_GUARANTEE_KINSHIP_ID):
            errors.append({"loc": ["body", "personal_guarantees", guarantee_id, "personal_guarantee_type_id"],
                            "msg": "Solo puede usarse cuando el Vínculo es el del propio cliente.", "type": "value_error"})
    if errors:
        raise RequestValidationError(errors)


def fill_ciiu_cross_reference(merged):
    """Client and loan CIIU codes default to each other's value the first time either is set, but
    never overwrite one that's already there: whichever gets typed first (on either Información
    Cliente or Información Préstamo) fills the other's blank, and from then on each stays exactly
    what was put in it, even if the one that filled it later changes."""
    client = merged.get("client")
    loan = merged.get("loan")
    client_ciiu = (client or {}).get("client_ciiu_code")
    loan_ciiu = (loan or {}).get("intended_ciiu_code")
    if client_ciiu not in (None, "") and loan_ciiu in (None, ""):
        merged["loan"] = {**(loan or {}), "intended_ciiu_code": client_ciiu}
    elif loan_ciiu not in (None, "") and client_ciiu in (None, ""):
        merged["client"] = {**(client or {}), "client_ciiu_code": loan_ciiu}
    return merged


def _is_pristine_guarantor_card(card, client, recommendation):
    """True if this card is still exactly what _co_debtor_templates could have produced -- nothing
    a loan officer has typed into it (beyond a template's own preset fields) would be lost by
    regenerating it to match a since-changed recommendation.

    A full self-guarantee card only counts as that template's own output -- and so only as safe to
    regenerate away -- when the CURRENT recommendation still is "Firma el cliente". An officer can
    pick Firma personal by hand on any card regardless of what's recommended (Vínculo always lists
    it), and once picked it fills out to this exact shape too; treating it as pristine there would
    silently revert the officer's own choice back to the recommended template on the next save."""
    non_empty = {key: value for key, value in (card or {}).items() if value not in (None, "")}
    if not non_empty:
        return True  # a blank placeholder (Socios como codeudores)
    if set(non_empty) == {"personal_guarantee_type_id"}:
        return True  # a numeric-recommendation placeholder, type only
    if set(non_empty) == {
        "personal_guarantee_kinship_id", "name", "personal_guarantee_type_id",
        "user_document_type", "guarantee_document_number",
    }:
        return (
            recommendation is not None
            and not recommendation["requires_mortgage"]
            and not recommendation["guarantors"]
            and non_empty["personal_guarantee_kinship_id"] == SELF_GUARANTEE_KINSHIP_ID
            and non_empty["personal_guarantee_type_id"] == PERSONAL_GUARANTEE_TYPE_ID
            and non_empty["name"] == client.get("client_name")
            and non_empty["user_document_type"] == client.get("user_document_type")
            and non_empty["guarantee_document_number"] == client.get("client_document_number")
        )
    return False


def _co_debtor_templates(recommendation, client):
    """The personal_guarantees cards Codeudores recomendados currently calls for, as plain field
    dicts (not yet keyed) -- [] once there's no recommendation to follow (Condiciones comerciales
    isn't complete enough yet, or it's Hipoteca, which needs none; Garantía - Bien Inmueble becomes
    the required section instead, compute_completion's mortgage_required). None for "Firma el
    cliente" specifically, until Datos básicos has what it needs -- holding back is different from
    "nothing needed", so an existing card isn't cleared out just because the wait continues.

    - "Socios como codeudores" (include_partners): one blank card -- a partner/board co-debtor
      isn't a specific person the system can predict, so nothing is preset.
    - No guarantors at all ("Firma el cliente"): one card for the client's own signature, using
      Datos básicos' own name and document.
    - A guarantors count by type (e.g. 1 suficiente + 1 insuficiente): that many cards per type,
      with only the type preset.
    """
    if not recommendation or recommendation["requires_mortgage"]:
        return []
    if recommendation["include_partners"]:
        return [{}]
    if not recommendation["guarantors"]:
        name = client.get("client_name")
        document_type, document_number = client.get("user_document_type"), client.get("client_document_number")
        if not name or document_type is None or not document_number:
            return None
        return [{
            "personal_guarantee_kinship_id": SELF_GUARANTEE_KINSHIP_ID,
            "name": name,
            "personal_guarantee_type_id": PERSONAL_GUARANTEE_TYPE_ID,
            "user_document_type": document_type,
            "guarantee_document_number": document_number,
        }]
    return [
        {"personal_guarantee_type_id": int(type_id)}
        for type_id, count in recommendation["guarantors"].items()
        for _ in range(count)
    ]


def fill_recommended_co_debtor_templates(merged, operation_number):
    """Keeps personal_guarantees in sync with Codeudores recomendados' own current recommendation
    -- filled the moment one exists, and regenerated to match it again as Condiciones comerciales
    keeps changing, for as long as every card is still exactly what some template produced. The
    moment a loan officer types anything of their own into a card (a name, a document, an extra
    card), none of them are touched again, however the recommendation goes on to change."""
    client = merged.get("client") or {}
    existing = merged.get("personal_guarantees") or {}
    recommendation = compute_recommended_co_debtors(client, merged.get("loan"), operation_number)
    if existing and not all(_is_pristine_guarantor_card(card, client, recommendation) for card in existing.values()):
        return merged

    templates = _co_debtor_templates(recommendation, client)
    if templates is None:
        return merged

    current_signature = sorted(json.dumps(card, sort_keys=True) for card in existing.values())
    new_signature = sorted(json.dumps(template, sort_keys=True) for template in templates)
    if current_signature == new_signature:
        return merged

    merged["personal_guarantees"] = {str(uuid4()): template for template in templates}
    return merged


def save_entry(process_data_id, subprocess_id, patch, client_id, operation_number):
    """Merges patch (RFC 7396) onto the stored payload and bumps process_data.version.

    Returns the merged payload and the new version. Raises RequestValidationError, leaving
    stored data untouched, if the merged result has a document number for the wrong type or
    one already claimed by a different client.
    """
    with engine.begin() as connection:
        current = connection.execute(FIND_ENTRY, {"process_data_id": process_data_id, "subprocess_id": subprocess_id}).mappings().first()
        merged = fill_ciiu_cross_reference(merge_patch(current.payload if current else {}, patch))
        merged = fill_recommended_co_debtor_templates(merged, operation_number)
        check_document_numbers(merged, client_id)
        connection.execute(UPSERT_ENTRY, {
            "process_data_id": process_data_id, "subprocess_id": subprocess_id, "payload": json.dumps(merged),
        })
        version = connection.execute(BUMP_VERSION, {"process_data_id": process_data_id}).scalar_one()
    return merged, version
