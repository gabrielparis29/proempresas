from sqlalchemy import text

CLIENT_TYPE_OF_DOCUMENT = {0: 1, 1: 0, 2: 0}


def _or_none(value):
    """Primer contacto can leave name/document blank -- stored as NULL, not '', so an unknown
    document never collides with another client's equally-unknown one under the UNIQUE constraint
    (Postgres treats NULLs as distinct) or with a real document number later typed as ''."""
    return value or None

FIND_CLIENT_BY_DOCUMENT = text("""
    SELECT client_id FROM personal_data
    WHERE user_document_type = :user_document_type AND client_document_number = :client_document_number
""")

INSERT_CLIENT = text(
    "INSERT INTO client (responsible_user_id, client_type_id) VALUES (:user_id, :client_type_id)  RETURNING client_id"
)

INSERT_PERSONAL_DATA = text("""
    INSERT INTO personal_data (client_id, user_document_type, client_document_number, client_name)
    VALUES (:client_id, :user_document_type, :client_document_number, :client_name)
""")

# loan_status_id 0 is "Por confirmar": Process 1 only records the visit, so every loan it
# creates starts unconfirmed until a later subprocess confirms it.
INSERT_LOAN = text("INSERT INTO loan_data (client_id, loan_status_id) VALUES (:client_id, 0) RETURNING loan_id")

UPDATE_PERSONAL_DATA = text("""
    UPDATE personal_data
    SET user_document_type = :user_document_type, client_document_number = :client_document_number,
        client_name = :client_name
    WHERE client_id = :client_id
""")


def find_client_by_document(connection, user_document_type, client_document_number):
    """The client_id already using this document, or None. An unset document_number is never a
    match (NULL = NULL is never true), so partial Primer contacto instances never collide."""
    row = connection.execute(FIND_CLIENT_BY_DOCUMENT, {
        "user_document_type": user_document_type,
        "client_document_number": _or_none(client_document_number)
    }).first()
    return row.client_id if row else None


def create_client(connection, user_id, user_document_type, client_document_number, client_name):
    """A new Client, its PersonalData and a LoanData "Por confirmar". Caller already checked the document is new."""
    client_id = connection.execute(INSERT_CLIENT, {
        "user_id": user_id,
        "client_type_id": CLIENT_TYPE_OF_DOCUMENT[user_document_type],
    }).scalar_one()
    connection.execute(INSERT_PERSONAL_DATA, {
        "client_id": client_id,
        "user_document_type": user_document_type,
        "client_document_number": _or_none(client_document_number),
        "client_name": _or_none(client_name)
    })
    loan_id = connection.execute(INSERT_LOAN, {"client_id": client_id}).scalar_one()
    return client_id, loan_id


def update_client(connection, client_id, user_document_type, client_document_number, client_name):
    connection.execute(UPDATE_PERSONAL_DATA, {
        "client_id": client_id,
        "user_document_type": user_document_type,
        "client_document_number": _or_none(client_document_number),
        "client_name": _or_none(client_name),
    })