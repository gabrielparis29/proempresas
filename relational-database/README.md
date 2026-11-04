# Seed data

Rows the database needs before the first user signs in. Each module keeps its
own seed files in a `seed-data/` folder, next to the tables it owns:

| File | Table |
|---|---|
| `modules/client-process-data/seed-data/ciiu-codes.csv` | CIIUCode |
| `modules/identity-access/seed-data/users.csv` | User (the first Administrador) |

The other catalogs have no seed file: their numbers are fixed in the contract
(`api-contract/schemas/`), so the migrations write them from there.

## ciiu-codes.csv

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
there is no PIN here: the seed must also queue one SEND_ACTIVATION_EMAIL Job
for this user, so the activation email arrives and the PIN is set through the
normal activation link. Never put a PIN or its hash in a seed file.
