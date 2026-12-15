# Seed data

Rows the database needs before the first user signs in. Each module keeps its
own seed files in a `seed_data/` folder, next to the tables it owns:

| File | Table |
|---|---|
| `modules/client_process_data/seed_data/ciiu_codes.csv` | CIIUCode |
| `modules/identity_access/seed_data/users.csv` | User (the first Administrador) |

The other catalogs have no seed file: their numbers are fixed in the contract
(`api_contract/schemas/`), so the migrations write them from there.

## ciiu_codes.csv

This file is the master list of CIIU codes; edit it directly. 506 codes with
three columns:

- `ciiu_code`: 4-digit text. Load it as text, never as a number, or `0010`
  becomes `10`. Spreadsheet apps hide the zeros too, so edit this file in a
  text editor.
- `description`: the official text, shown on the screens.
- `aliases`: everyday search words that are not in the description, separated
  by `|` (`tienda|supermercado|granero` for 4711). GET /catalogs/ciiu-codes?q=
  also matches them, but they are never returned. They only help the search,
  so a missing or odd alias never blocks anything.

## users.csv

`users.csv` holds the real Administrador, so git ignores it and only
`users.example.csv` is committed. On a new machine, copy the example to
`users.csv` and fill in the real data.

The Administrador (tier 0). `user_id` is left out because the database makes
it, as for any other user. The user starts PENDING (`user_status_id` 0), and
there is no PIN here: `seed_admin.py` also queues one SEND_ACTIVATION_EMAIL Job
for this user, so the activation email arrives and the PIN is set through the
normal activation link. Never put a PIN or its hash in a seed file.

## Running the database locally

Run these from the `proempresas` folder. The first starts Docker's virtual
machine after a restart, the second starts PostgreSQL and Mailpit, and
`application_backend/.env` is a copy of `.env.example`.

```bash
colima start
```

```bash
docker-compose up -d --wait
```

Create or update every table:

```bash
uv run --project application_backend --env-file application_backend/.env alembic -c relational_database/alembic.ini upgrade head
```

Load the first Administrador (safe to repeat):

```bash
uv run --project application_backend --env-file application_backend/.env python relational_database/seed_admin.py
```

Create the local S3 bucket and its CORS policy (safe to repeat; LocalStack
Community has no persistence, so re-run this any time the `s3` container gets
recreated -- e.g. after `docker-compose down` or a change to `compose.yaml` --
and uploads start failing with a CORS error):

```bash
uv run --project application_backend --env-file application_backend/.env python relational_database/seed_object_storage.py
```

Each migration lives in the module folder that owns its tables, and they run
in the order of their numbers, from `0001` to `0012`.
