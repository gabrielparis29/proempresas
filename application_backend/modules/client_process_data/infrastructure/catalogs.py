from sqlalchemy import text

from database import engine

# API name -> (table, id column). It is also the list of catalogs that exist: a table name
# cannot be a query parameter, so only names from this list ever go into the SQL.
CATALOGS = {
    "tiers": ("tier", "tier_code"),
    "user-statuses": ("user_status", "user_status_id"),
    "user-document-types": ("user_document_type", "user_document_type"),
    "client-types": ("client_type", "client_type_id"),
    "ciiu-codes": ("ciiu_code", "ciiu_code"),
    "cities": ("city", "city_id"),
    "kinships": ("kinship", "kinship_id"),
    "payment-methods": ("payment_method", "payment_method_id"),
    "loan-statuses": ("loan_status", "loan_status_id"),
    "loan-destinations": ("loan_destination", "loan_destination_id"),
    "loan-payment-frequencies": ("loan_payment_frequency", "loan_payment_frequency_id"),
    "portfolios": ("portfolio", "portfolio_id"),
    "property-types": ("property_type", "property_type_id"),
    "vehicle-types": ("vehicle_type", "vehicle_type_id"),
    "personal-guarantee-kinships": ("personal_guarantee_kinship", "personal_guarantee_kinship_id"),
    "personal-guarantee-types": ("personal_guarantee_type", "personal_guarantee_type_id"),
    "file-types": ("file_type", "file_type_id"),
    "file-formats": ("file_format", "file_format_id"),
    "document-types": ("document_type", "document_type_id"),
    "document-statuses": ("document_status", "document_status_id"),
    "process-instance-statuses": ("process_instance_status", "process_instance_status_id"),
    "data-consolidation-statuses": ("data_consolidation_status", "consolidation_status_id"),
}

# Lowercase both sides and drop the accents, so "NOMINA" finds the alias "nómina".
SEARCH_CIIU_CODES = text("""
    SELECT ciiu_code AS id, description
    FROM ciiu_code
    WHERE strpos(
        translate(lower(ciiu_code || ' ' || description || ' ' || aliases), 'áéíóúüñ', 'aeiouun'),
        translate(lower(:q), 'áéíóúüñ', 'aeiouun')
    ) > 0
    ORDER BY ciiu_code
""")


# Same accent-insensitive substring match as SEARCH_CIIU_CODES.
SEARCH_CITIES = text("""
    SELECT city_id AS id, description
    FROM city
    WHERE strpos(translate(lower(description), 'áéíóúüñ', 'aeiouun'), translate(lower(:q), 'áéíóúüñ', 'aeiouun')) > 0
    ORDER BY description
""")


def catalog_items(connection, name):
    table, id_column = CATALOGS[name]
    rows = connection.execute(text(f"SELECT {id_column} AS id, description FROM {table} ORDER BY {id_column}"))
    return [dict(row) for row in rows.mappings()]


def find_all_catalogs():
    with engine.connect() as connection:
        return {name: catalog_items(connection, name) for name in CATALOGS}


def find_catalog(name):
    with engine.connect() as connection:
        return catalog_items(connection, name)


def search_ciiu_codes(q):
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(SEARCH_CIIU_CODES, {"q": q}).mappings()]


def search_cities(q):
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(SEARCH_CITIES, {"q": q}).mappings()]


# portfolio_id -> (legal_name, nit), for the Acta cover's lender identification line.
def find_portfolio_entities():
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT portfolio_id, legal_name, nit FROM portfolio"))
        return {row.portfolio_id: (row.legal_name, row.nit) for row in rows}