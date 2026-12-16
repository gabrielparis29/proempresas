import json
import math
from datetime import date
from uuid import uuid4

from fastapi.exceptions import RequestValidationError
from sqlalchemy import text

from database import engine
from document_numbers import document_number_is_valid
from merge_patch import merge_patch
from modules.identity_access.infrastructure.users import find_executive_code

# The two catalog values (relational_database migration 0021) reserved for a codeudor placeholder
# that stands for the client themselves, not a third party -- "Firma el cliente"'s own recommended
# template. personal_guarantee_type_id Personal is only ever valid paired with kinship self.
SELF_GUARANTEE_KINSHIP_ID = 14
PERSONAL_GUARANTEE_TYPE_ID = 2

# Persona Natural needs a legal adult; Jurídico (client_type_id 1) only needs a founding date
# that's actually in the past, not a person's own coming-of-age.
MINIMUM_NATURAL_CLIENT_AGE = 18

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
    # payday is left out on purpose -- it's unknown at Levantamiento (before disbursement) and is
    # meant to be set by a later subprocess, so it must not block loan_conditions completion or
    # get copied into loan_data until that subprocess exists.
    "loan_destination_id", "intended_ciiu_code", "loan_payment_frequency_id", "portfolio_id",
    "loan_amount", "loan_term", "loan_rate",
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
PROPERTY_GUARANTEE_FIELDS = [
    "property_type_id", "property_registration_number", "property_commercial_value", "property_cadastral_value",
    "fire_insurance_value", "description",
]
VEHICULAR_GUARANTEE_FIELDS = ["vehicle_type_id", "license_plate", "market_value", "real_value", "description"]
EXTRA_GUARANTEE_FIELDS = ["identification_number", "market_value", "real_value", "description"]

# file_type ids (Architecture, "File types" table). risk_bureau_queries needs both: Cédula +
# Autorización (5) and the Consulta itself (6). Fotos Información Financiera (9) is the one
# optional upload, so it is not in here.
REQUIRED_FILE_TYPES = {"activity_photos": [1], "risk_bureau_queries": [5, 6], "financial_information": [8], "co_debtors": [10]}

PAYMENTS_PER_YEAR = {0: 52, 1: 12, 2: 1}  # loan_payment_frequency_id: 0 Semanal, 1 Mensual, 2 Anual

# The 8 required section keys, in order. advance (process_execution) reuses this list so a
# section only ever has one definition of "complete", shared with completion.percent.
REQUIRED_SECTIONS = [
    "basic_data", "qualitative_report", "activity_photos", "loan_conditions",
    "personal_guarantees", "risk_bureau_queries", "financial_information", "co_debtors",
]

COUNT_CLIENT_OPERATIONS = text("""
    SELECT count(*) FROM loan_data
    WHERE client_id = :client_id AND created_at <= (SELECT created_at FROM loan_data WHERE loan_id = :loan_id)
""")


def fields_filled(data, fields):
    """"True if data is a non-empty dict with every one of fields present and non-blank."""
    return isinstance(data, dict) and bool(data) and all(data.get(field) not in (None, "") for field in fields)


def count_filled(data, fields):
    """How many of fields are present and non-blank in data -- completion.percent's own X of a
    section's X/Y, the same count its accordion badge shows."""
    data = data or {}
    return sum(1 for field in fields if data.get(field) not in (None, ""))


def map_section_complete(section_map, fields):
    """"True iff section_map (a repeating group) has at least one card and every card is complete."""
    entries = section_map or {}
    return bool(entries) and all(fields_filled(entry, fields) for entry in entries.values())


def _only_self_guarantee(personal_guarantees):
    """True iff Información básica has exactly one codeudor card and it's Firma personal -- the
    client's own signature, whose financial info is already covered by Información financiera
    (the client's own tab), so Información financiera de codeudores (the XLSX, file type 10)
    isn't a separate requirement in that case."""
    entries = [entry for entry in (personal_guarantees or {}).values() if entry]
    return len(entries) == 1 and entries[0].get("personal_guarantee_kinship_id") == SELF_GUARANTEE_KINSHIP_ID


def compute_completion(payload, file_counts, mortgage_required=False):
    """The Completion tree (percent, tabs, sections) for one payload, per Architecture's
    'Completion'. mortgage_required (Codeudores recomendados' own Hipoteca case) swaps which
    section Información del préstamo requires: Garantía - Bien Inmueble instead of Codeudores
    (personal_guarantees) and its own co_debtors file, both unnecessary to fill once a mortgage
    applies -- sections.property_guarantee is always reported either way, same as the other two
    Garantía sections, which never count toward percent."""
    payload = payload or {}
    co_debtor_financials_waived = _only_self_guarantee(payload.get("personal_guarantees"))
    sections = {
        "basic_data": fields_filled(payload.get("client"), BASIC_DATA_FIELDS),
        "qualitative_report": fields_filled(payload.get("qualitative_report"), QUALITATIVE_REPORT_FIELDS),
        "activity_photos": file_counts.get(1, 0) >= 1,
        "loan_conditions": fields_filled(payload.get("loan"), LOAN_CONDITIONS_FIELDS),
        "personal_guarantees": map_section_complete(payload.get("personal_guarantees"), PERSONAL_GUARANTEE_FIELDS),
        "risk_bureau_queries": file_counts.get(5, 0) >= 1 and file_counts.get(6, 0) >= 1,
        "financial_information": file_counts.get(8, 0) >= 1,
        "co_debtors": co_debtor_financials_waived or file_counts.get(10, 0) >= 1,
        "family_references": map_section_complete(payload.get("family_references"), FAMILY_REFERENCE_FIELDS),
        "sector_references": map_section_complete(payload.get("sector_references"), SECTOR_REFERENCE_FIELDS),
        "commercial_references": map_section_complete(payload.get("commercial_references"), COMMERCIAL_REFERENCE_FIELDS),
        # A garantía's own fields alone aren't enough -- Bien Inmueble needs its two documents
        # (Cert. Tradición y Libertad, Seguro contra incendios) and at least one photo, and
        # Vehículo/Otras prendas each need at least one photo, same as activity_photos above.
        "property_guarantee": (
            fields_filled(payload.get("property_guarantee"), PROPERTY_GUARANTEE_FIELDS)
            and file_counts.get(2, 0) >= 1 and file_counts.get(7, 0) >= 1 and file_counts.get(11, 0) >= 1
        ),
        "vehicular_guarantee": (
            fields_filled(payload.get("vehicular_guarantee"), VEHICULAR_GUARANTEE_FIELDS) and file_counts.get(3, 0) >= 1
        ),
        "extra_guarantee": (
            fields_filled(payload.get("extra_guarantee"), EXTRA_GUARANTEE_FIELDS) and file_counts.get(4, 0) >= 1
        ),
    }
    # completion.percent sums each mandatory section's own X/Y -- the same numbers its accordion
    # badge shows -- instead of counting a section as all-or-nothing once every field is filled;
    # sections/tabs above and below keep doing that for the checkmarks/Generar Acta gating,
    # unchanged. A section with no X/Y of its own (Fotos de la actividad, Codeudores, Garantía -
    # Bien Inmueble -- one accordion, one badge, not a fraction of some target) is worth a single
    # point instead, and Codeudores' own point only looks at its first card, same as the user
    # asked: "count only the first one for the percentage".
    first_personal_guarantee = next(iter((payload.get("personal_guarantees") or {}).values()), None)
    progress = {
        "basic_data": (count_filled(payload.get("client"), BASIC_DATA_FIELDS), len(BASIC_DATA_FIELDS)),
        "qualitative_report": (count_filled(payload.get("qualitative_report"), QUALITATIVE_REPORT_FIELDS), len(QUALITATIVE_REPORT_FIELDS)),
        "activity_photos": (int(sections["activity_photos"]), 1),
        "loan_conditions": (count_filled(payload.get("loan"), LOAN_CONDITIONS_FIELDS), len(LOAN_CONDITIONS_FIELDS)),
        "codeudores": (int(fields_filled(first_personal_guarantee, PERSONAL_GUARANTEE_FIELDS) and sections["co_debtors"]), 1),
        "risk_bureau_queries": ((file_counts.get(5, 0) >= 1) + (file_counts.get(6, 0) >= 1), 2),
        "financial_information": (int(sections["financial_information"]), 1),
    }
    if mortgage_required:
        # Same swap as sections/weights used to make: a mortgage replaces Codeudores entirely.
        del progress["codeudores"]
        progress["property_guarantee"] = (int(sections["property_guarantee"]), 1)
    total = sum(y for _, y in progress.values())
    filled = sum(x for x, _ in progress.values())
    tabs = {
        "client": sections["basic_data"] and sections["qualitative_report"] and sections["activity_photos"],
        "loan": sections["loan_conditions"] and (sections["property_guarantee"] if mortgage_required else sections["personal_guarantees"]),
        "financial": sections["risk_bureau_queries"] and sections["financial_information"] and sections["co_debtors"],
    }
    return {"percent": round(100 * filled / total) if total else 0, "tabs": tabs, "sections": sections}


def requires_mortgage_for(payload, operation_number):
    """Whether this payload's own loan currently recommends Hipoteca instead of co-debtors -- the
    one thing that makes Garantía - Bien Inmueble itself a required section (compute_completion's
    mortgage_required) and blocks Generar Acta/advance until it's filled."""
    payload = payload or {}
    recommendation = compute_recommended_co_debtors(payload.get("client"), payload.get("loan"), operation_number)
    return bool(recommendation and recommendation["requires_mortgage"])


# Pagaré/crédito numbering scheme (Estructura Numeración Pagarés y Créditos). Finnet/Finance
# prefix with their own fund code and use their shared executive letter (one executive_portfolio_code
# row covers both); Promociones/Oscorp skip the fund prefix and use their own two-digit executive
# code instead -- each executive's own codes live in executive_portfolio_code (relational_database
# migration 0027), assigned at user creation.
CITY_CODES = {1: "01"}  # 1 = Bogotá; add more cities here as they're supported
PORTFOLIO_PREFIX = {1: "FGF", 2: "FP"}  # Finnet, Finance (DSH)
CODE_GROUP_BY_PORTFOLIO = {0: "promociones", 1: "finnet_finance", 2: "finnet_finance", 3: "oscorp"}


# shortcut: loan_data.consecutive_number (what this function receives) is only the order a loan
# row was *created* in -- every Levantamiento reserves one immediately, approved or not -- not the
# real, final consecutivo. That can only be settled once a loan is actually approved, which needs a
# future subprocess of this same process (a different tier/role that can approve a loan). The real
# rule for that subprocess: every not-yet-approved loan shows the SAME next number -- one more than
# the highest consecutivo already approved (seeded by the eventual massive historical import, then
# advanced each time a loan is approved) -- so no two in-flight Levantamientos stake a claim on a
# specific number ahead of time; approval itself, whenever it happens and in whatever order, is
# what actually assigns a loan its number. Until that subprocess exists there's no "approved" to
# count, so the consecutive digits are left undetermined below; portfolio/city/executive are real
# today and don't need that subprocess to be correct.
UNDETERMINED_CONSECUTIVE = "-----"


def external_loan_number(portfolio_id, responsible_user_id, _consecutive_number):
    """Fondo-Ciudad-Ejecutivo-Consecutivo for Finnet/Finance, Ejecutivo-Ciudad-Consecutivo for
    Promociones/Oscorp -- None until a portfolio is chosen, since the format itself depends on it.
    _consecutive_number is unused for now (see UNDETERMINED_CONSECUTIVE above); kept as a parameter
    since every caller already has loan_data.consecutive_number at hand for whichever loan it's
    computing this for, the same thing the future, approval-aware version of this will still need."""
    if portfolio_id is None:
        return None
    city = CITY_CODES[1]
    executive = find_executive_code(responsible_user_id, CODE_GROUP_BY_PORTFOLIO[portfolio_id])
    consecutive = UNDETERMINED_CONSECUTIVE
    if portfolio_id in PORTFOLIO_PREFIX:
        return f"{PORTFOLIO_PREFIX[portfolio_id]}{city}{executive}{consecutive}"
    return f"{executive}{city}{consecutive}"


LIFE_INSURANCE_RATE = 0.00132  # Valor del seguro de vida: 0.132% of loan_amount (Condiciones financieras).


def compute_insurance_value(loan):
    """Valor del seguro de vida: 0.132% of loan_amount, auto-calculated -- never a manual input --
    or None until loan_amount is set."""
    amount = (loan or {}).get("loan_amount")
    return amount * LIFE_INSURANCE_RATE if amount is not None else None


def compute_fire_insurance_fee(property_guarantee, loan):
    """Garantía - Bien Inmueble's own Seguro contra incendios, divided across loan_term's months --
    the per-cuota share Condiciones financieras shows and compute_monthly_fee folds into Valor
    cuota. None until both the fire insurance value and loan_term are set (one alone, with nothing
    to divide by or add to, isn't a fee)."""
    fire_insurance = (property_guarantee or {}).get("fire_insurance_value")
    term = (loan or {}).get("loan_term")
    if fire_insurance is None or term is None:
        return None
    return fire_insurance / term


def compute_monthly_fee(loan, property_guarantee=None):
    """Valor cuota (Estimación de cuota): French amortization plus Seguro contra incendios' own
    per-cuota share, plus a life-insurance estimate for the *second* installment -- not Valor del
    seguro de vida's own flat 0.132% of loan_amount (that field stays as-is), but 0.132% of the
    balance left after the first payment's principal (amortization - loan_amount * i), exactly
    matching a real Plan de pagos' own declining-balance life insurance from the second
    installment on (verified against Crédito 160100137: 219,725,860/18/2% gives a 14,932,670
    cuota, to the peso). None until amount, term, rate and frequency are all set -- insurance
    alone, with nothing to add it to, isn't a fee either.

    loan_rate is already the periodic rate for loan_payment_frequency_id (e.g. 2.8 means 2.8% per
    month for a Mensual loan, M.V. -- Mes Vencido -- in the business's own convention), confirmed
    against a real Plan de pagos: its own effective annual rate is a *derived* display figure,
    (1 + loan_rate/100) ** k - 1, not an input to amortize with."""
    loan = loan or {}
    amount, term, rate = loan.get("loan_amount"), loan.get("loan_term"), loan.get("loan_rate")
    frequency = loan.get("loan_payment_frequency_id")
    if amount is None or term is None or rate is None or frequency is None:
        return None
    k = PAYMENTS_PER_YEAR[frequency]
    n = math.ceil(term * k / 12)
    fire_insurance = compute_fire_insurance_fee(property_guarantee, loan) or 0
    i = rate / 100
    amortization = round(amount / n) if rate == 0 else round(amount * i / (1 - (1 + i) ** -n))
    principal_after_first_payment = amortization - amount * i
    balance_after_first_payment = amount - principal_after_first_payment
    estimated_insurance = balance_after_first_payment * LIFE_INSURANCE_RATE
    return amortization + estimated_insurance + fire_insurance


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


def _age_in_years(iso_date):
    """Years elapsed from an ISO "YYYY-MM-DD" to today, the plain calendar-age way -- mirrors
    DateField.jsx's own ageInYears so both sides agree on what "18" or "0" means."""
    year, month, day = (int(part) for part in iso_date.split("-"))
    today = date.today()
    had_birthday_this_year = (today.month, today.day) >= (month, day)
    return today.year - year - (0 if had_birthday_this_year else 1)


def check_birth_date(payload):
    """Fecha de nacimiento/fundación, from the merged payload rather than the patch alone: a
    patch can set birth_date before client_type_id is known, or the other way around, so only the
    merged result ever has both together. Persona Natural needs a legal adult (>= 18); Jurídico
    only needs a founding date that's genuinely in the past (> 0), not a person's own age."""
    client = payload.get("client") or {}
    birth_date, client_type_id = client.get("birth_date"), client.get("client_type_id")
    if birth_date is None or client_type_id is None:
        return
    age = _age_in_years(birth_date)
    if client_type_id == 1:
        if age <= 0:
            raise RequestValidationError([{"loc": ["body", "client", "birth_date"],
                                            "msg": "La fecha de fundación debe ser anterior a hace un año.", "type": "value_error"}])
    elif age < MINIMUM_NATURAL_CLIENT_AGE:
        raise RequestValidationError([{"loc": ["body", "client", "birth_date"],
                                        "msg": f"El cliente debe ser mayor de edad ({MINIMUM_NATURAL_CLIENT_AGE} años).", "type": "value_error"}])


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


def _signature_of(cards):
    return sorted(json.dumps(card, sort_keys=True) for card in cards)


def fill_recommended_co_debtor_templates(merged, operation_number):
    """Keeps personal_guarantees in sync with Codeudores recomendados' own current recommendation,
    for as long as it's untouched -- an empty set is always safe to (re)seed from scratch, since
    there's nothing in it to lose; a non-empty one keeps following the recommendation only while it
    still matches, card for card, what personal_guarantees_recommendation (the recommendation it was
    last generated from) would itself produce. The moment it doesn't -- a loan officer edited a
    card, deleted one, or added an extra one -- that's permanent proof of a human hand already in
    there, so neither key is touched again no matter how the recommendation goes on to change.
    Deleting every card is the one way back into auto-sync: nothing stored left to diverge from."""
    client = merged.get("client") or {}
    current_recommendation = compute_recommended_co_debtors(client, merged.get("loan"), operation_number)
    existing = merged.get("personal_guarantees") or {}

    if not existing:
        templates = _co_debtor_templates(current_recommendation, client)
        if templates:
            merged["personal_guarantees"] = {str(uuid4()): template for template in templates}
            merged["personal_guarantees_recommendation"] = current_recommendation
        return merged

    last_recommendation = merged.get("personal_guarantees_recommendation")
    expected = _co_debtor_templates(last_recommendation, client) or []
    if _signature_of(existing.values()) != _signature_of(expected):
        return merged  # a human hand is already in this set -- leave it alone for good.

    new_templates = _co_debtor_templates(current_recommendation, client)
    if new_templates is None:
        return merged  # "Firma el cliente", but Datos básicos isn't ready yet -- keep waiting.

    if _signature_of(new_templates) != _signature_of(existing.values()):
        merged["personal_guarantees"] = {str(uuid4()): template for template in new_templates}
    merged["personal_guarantees_recommendation"] = current_recommendation
    return merged


def save_entry(process_data_id, subprocess_id, patch, client_id, operation_number):
    """Merges patch (RFC 7396) onto the stored payload and bumps process_data.version.

    Returns the merged payload and the new version. Raises RequestValidationError, leaving
    stored data untouched, if the merged result has a document number for the wrong type, one
    already claimed by a different client, or a birth/founding date outside what its client type allows.
    """
    with engine.begin() as connection:
        current = connection.execute(FIND_ENTRY, {"process_data_id": process_data_id, "subprocess_id": subprocess_id}).mappings().first()
        merged = fill_ciiu_cross_reference(merge_patch(current.payload if current else {}, patch))
        merged = fill_recommended_co_debtor_templates(merged, operation_number)
        check_document_numbers(merged, client_id)
        check_birth_date(merged)
        connection.execute(UPSERT_ENTRY, {
            "process_data_id": process_data_id, "subprocess_id": subprocess_id, "payload": json.dumps(merged),
        })
        version = connection.execute(BUMP_VERSION, {"process_data_id": process_data_id}).scalar_one()
    return merged, version
