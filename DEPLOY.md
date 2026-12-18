# Live demo deploy: GitHub Pages (frontend) + Render (backend) + Neon (DB)

GitHub Pages only serves static files, so the frontend goes there and the real FastAPI
backend + Postgres run on Render + Neon. No seeded demo data -- just one bootstrap
Administrador (same as local dev), then everything else happens live through the real UI.

Two URLs are needed by each other, but both are known before either side deploys:
- **Pages URL**: `https://<your-github-username>.github.io/<repo-name>/`
- **Render URL**: `https://<the-service-name-you-pick>.onrender.com`

Fill those in below as soon as you've created the repo and chosen a Render service name --
you don't have to wait for a successful deploy to know them.

## 1. GitHub repo

Push this code to your new public repo, then:
- **Settings -> Pages -> Build and deployment -> Source**: "GitHub Actions" (the
  `.github/workflows/deploy-pages.yml` already in this repo handles the rest).
- **Settings -> Secrets and variables -> Actions -> Variables tab -> New repository
  variable**: `API_BASE_URL` = your Render URL (step 3). Nothing secret lives here, it's
  just the backend's URL.

## 2. Neon (Postgres)

Create a free project at neon.tech. Copy the **pooled** connection string (it already
includes `sslmode=require`) -- that's `DATABASE_URL`.

## 3. Render (backend)

New -> Blueprint -> pick this repo. Render reads `render.yaml` and asks you to fill in
the env vars marked `sync: false` (everything below except `JWT_SIGNING_KEY`/`PIN_PEPPER`,
which it generates):

| Env var | Value |
|---|---|
| `DATABASE_URL` | from step 2 |
| `S3_*` | from step 4 |
| `RESEND_API_KEY`, `MAIL_FROM` | from step 5 |
| `APP_BASE_URL` | your Pages URL, no trailing slash |
| `ALLOWED_ORIGINS` | your Pages URL, no trailing slash |

Free plan: it spins down after 15 min idle and takes ~1 minute to wake on the next
request. **Open the Render URL yourself 5 minutes before the meeting** so it's already
awake when you demo.

## 4. File storage (Cloudflare R2)

Create a free Cloudflare account -> R2 -> create a bucket -> create an API token scoped
to that bucket (gives you an access key ID + secret). From the R2 dashboard:
- `S3_ENDPOINT_URL` = the account's S3 API endpoint (`https://<account-id>.r2.cloudflarestorage.com`)
- `S3_BUCKET` = the bucket name
- `S3_ACCESS_KEY_ID` / `S3_SECRET_ACCESS_KEY` = from the API token

Uploads go browser -> R2 directly (presigned URL), so the **bucket itself** needs a CORS
policy, separately from the backend's `ALLOWED_ORIGINS`. In the bucket's Settings -> CORS
Policy, add:

```json
[
  {
    "AllowedOrigins": ["https://<your-github-username>.github.io"],
    "AllowedMethods": ["GET", "PUT"],
    "AllowedHeaders": ["*"]
  }
]
```

## 5. Email (Resend)

Render's free plan blocks outbound SMTP entirely (ports 25/465/587), so production email
goes through Resend's HTTPS API instead -- Gmail/Mailtrap SMTP won't work from Render at
any plan below Starter.

Free account at resend.com (sign up with your own email) -> API Keys -> create one. Then:
`RESEND_API_KEY=<the key>`, `MAIL_FROM=onboarding@resend.dev`.

Without verifying your own domain, Resend can only deliver to the email address on your
Resend account -- fine here, since the one admin being activated is that same address. To
email anyone else, verify a domain under resend.com/domains and use an address on it for
`MAIL_FROM` instead.

## 6. Migrate + bootstrap the one real admin

From your own machine, pointed at Neon (do this after Render has deployed at least once,
so the activation email it queues actually gets sent by the running worker):

```bash
cp relational_database/modules/identity_access/seed_data/users.example.csv \
   relational_database/modules/identity_access/seed_data/users.csv
# edit users.csv: put the real name/email of whoever logs in first
DATABASE_URL="<the Neon connection string>" uv run --project application_backend \
  alembic -c relational_database/alembic.ini upgrade head
DATABASE_URL="<the Neon connection string>" uv run --project application_backend \
  python relational_database/seed_admin.py
```

That's the only non-live step -- it's the same bootstrap local dev always needed, not demo
data. The activation email lands wherever step 5 points; open it, set the PIN, and from
there everything (clients, loan processes, documents) happens live in the meeting.

## 7. Day-of smoke test

Open the Pages URL on a phone or another network (not this computer) and walk the whole
path once: wake Render, log in, create a client + process, upload a document, generate
the Acta PDF.
