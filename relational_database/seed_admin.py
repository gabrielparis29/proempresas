"""Loads the first Administrador from users.csv and queues the activation email.

Run it after the migrations. It is safe to repeat: a user who already exists is
skipped, so no second email is queued. users.csv stays out of git, which is why
this is a script and not a migration.
"""
import csv
import os
from pathlib import Path

import psycopg

SEED = Path(__file__).parent / "modules" / "identity_access" / "seed_data" / "users.csv"
SEND_ACTIVATION_EMAIL = 0

with SEED.open(encoding="utf-8", newline="") as rows, psycopg.connect(os.environ["DATABASE_URL"]) as connection:
    for row in csv.DictReader(rows):
        created = connection.execute(
            """
            INSERT INTO users (name, email, contact_number, user_document_type,
                               document_number, tier_code, user_status_id)
            VALUES (%(name)s, %(email)s, %(contact_number)s, %(user_document_type)s,
                    %(document_number)s, %(tier_code)s, %(user_status_id)s)
            ON CONFLICT DO NOTHING
            RETURNING user_id
            """,
            row,
        ).fetchone()
        if created:
            connection.execute(
                "INSERT INTO job (job_type_id, user_id) VALUES (%s, %s)",
                (SEND_ACTIVATION_EMAIL, created[0]),
            )
        print(f"{row['name']}: {'created, activation email queued' if created else 'already exists, skipped'}")
