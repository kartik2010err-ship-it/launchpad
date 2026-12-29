# Deploying and running Research Coach

Research Coach runs as **one Vercel project** (the React frontend plus the
FastAPI backend as a Python serverless function) and **one hosted Postgres
database** (Neon recommended). Both are on free tiers. Nothing runs all the
time, so there is no server to pay for or keep awake.

```
browser ──► researchcoach.app ──► Vercel
                                   ├─ /            static React build (frontend/dist)
                                   └─ /api/*       Python function (api/index.py → backend/app)
                                                      └─► Neon Postgres (DATABASE_URL)
```

Frontend and API share one origin, so there is no CORS to configure and no API
URL baked into the frontend.

---

## What it costs

| Piece | Plan | Monthly cost | Limits that matter |
|---|---|---|---|
| Vercel | Hobby | $0 | 1M function invocations, 4 h active CPU, 360 GB-h memory. Over the limit the project is **paused, never billed**. Hobby is for non-commercial use. |
| Neon | Free | $0 | 0.5 GB storage, 100 compute-hours, scales to zero after 5 min idle. Over the limit compute is **suspended, never billed**. No card required. |
| GitHub Actions | Free | $0 | 2,000 min/month on private repos (unlimited on public). One CI run is ~5 min. |
| Domain | Yearly | ~$1–1.25/mo | The only real cost. See "Custom domain" below. |

**What "free" costs you in speed:** after about 5 minutes with no traffic the
database sleeps and the function instance is recycled. The next request takes
roughly **2–3 seconds** while both wake (about 0.5 s for Neon, 1.5–2.5 s for the
Python cold start). After that, requests take tens of milliseconds. The old
free Render server took 30–60 seconds to wake. The app also retries a read once
by itself and shows "Starting up…" instead of an error while this happens.
Truly always-on compute is not available for free. Don't add keep-alive pings:
they waste your free compute hours and break the spirit of the free-tier terms.

---

## One-time setup

### 1. Create the database (Neon)

1. Sign up at <https://neon.tech> (GitHub login works; no card).
2. Create a project in **AWS US East 2 (Ohio)**. `vercel.json` pins the API
   to Vercel's `cle1` (Cleveland) region next to it. If you ever move the
   database to another region, change `regions` in `vercel.json` to the
   nearest Vercel region, or every query pays a cross-country round trip.
3. On the dashboard, open **Connect**, turn on **Connection pooling**, and copy
   the connection string. Its host ends in `-pooler`, for example
   `postgresql://user:pass@ep-xxx-pooler.us-east-1.aws.neon.tech/neondb?sslmode=require`.
   Paste it as-is; the app fixes the driver prefix itself.

### 2. Point the Vercel project at the repository root

The project used to build from `frontend/`. The backend now lives in the same
project, so the build must start at the repository root.

1. Vercel → your project → **Settings → Build and Deployment → Root Directory**:
   clear it, leaving the repository root, and save.
2. Leave **Framework Preset** as "Other". `vercel.json` supplies the install,
   build and output settings.

### 3. Set environment variables

Vercel → **Settings → Environment Variables**. Set these for **Production**
only:

| Name | Value |
|---|---|
| `DATABASE_URL` | the Neon pooled connection string |
| `SECRET_KEY` | output of `python -c "import secrets; print(secrets.token_urlsafe(48))"`. If the old Render server already had a key of 32+ characters, reuse it so nobody gets signed out. |
| `AI_PROVIDER` | `heuristic` (free). Use `anthropic` only with `ANTHROPIC_API_KEY` set; that is paid per use. |
| `VITE_SITE_URL` | `https://researchcoach.app` once the domain is live (adds a canonical link and sitemap). Leave it unset until then. |

Optional: `SEED_DEMO_DATA=false` stops the demo accounts from being created in
an empty database. `AUTH_RATE_LIMIT` (default 10) sets how many failed
sign-ins each account gets per 5 minutes.

**Do not give Preview deployments the production `DATABASE_URL`.** A preview
build runs whatever code is on its branch, including schema changes, against
whatever database it is given.

Previews use their own permanent database: a **separate Neon project**
(`research-coach-preview`), with its `DATABASE_URL` and its own `SECRET_KEY`
set in Vercel for **Preview only**. Leave `SEED_DEMO_DATA` unset there, so it
holds the made-up demo accounts and nothing else. They all use the password
`coach1234`: try `ava@example.edu` for a weak project, `priya@example.edu` for a
strong one, or `mentor@example.edu` for the advisor view. The sign-in page no
longer lists them, and production has `SEED_DEMO_DATA=false` and no demo
accounts. Do not use a Neon *branch* of
production for this: a branch starts as a full copy of every student's data.
All preview deployments share this database, so a branch that adds a
migration upgrades it for every preview.

Without a Preview `DATABASE_URL`, a preview falls back to a SQLite file in the
server's temporary folder. Vercel runs several short-lived servers, each with
its own copy, so an account made on one is unknown to the next and sign-in
fails with "Email or password is incorrect". Production refuses this fallback.

If production is missing `SECRET_KEY` or `DATABASE_URL`, the API refuses every
request with "The server is not configured yet" instead of running unsafely.
`/api/health` lists exactly what is missing.

### 4. Move the existing data from Render (only if there is data to keep)

Do this before switching traffic. It only reads from the old database.

```bash
# 1. Back up the current database (Render dashboard → the Postgres instance → "External Database URL")
pg_dump --no-owner --no-acl "$OLD_RENDER_DATABASE_URL" > research-coach-backup.sql

# 2. Load it into Neon (use the direct, non-pooler URL for restores)
psql "$NEON_DIRECT_URL" < research-coach-backup.sql

# 3. Check the row counts match
psql "$OLD_RENDER_DATABASE_URL" -c "select count(*) from users"
psql "$NEON_DIRECT_URL"         -c "select count(*) from users"
```

Keep `research-coach-backup.sql` somewhere safe. On its first request the new
deployment adds its two new tables (`app_state`, `rate_limit_hits`) alongside
the existing ones. It never drops or rewrites existing data, and it does not
seed demo data into a database that already has accounts.

If the old backend used SQLite on Render's disk rather than Postgres, its data
did not survive Render's redeploys and restarts, so there is nothing to move.

### 5. Deploy and verify

Merge to `main`; Vercel deploys automatically. Then:

```bash
curl https://<your-domain>/api/health
# {"status":"ok","database":"ok","config_problems":[],"ai_provider":"heuristic","version":"abc1234"}

cd e2e && npm ci && npx playwright install chromium
E2E_BASE_URL=https://<your-domain> npm run smoke   # read-only; safe against production
```

### 6. Retire Render

Once the smoke test passes on the new deployment, delete the Render web
service (and the Render database, after the backup above is verified). That
ends the $7/month charge.

---

## Custom domain

Buy the domain yourself; Research Coach does not depend on any particular
registrar. Then:

1. Vercel → **Settings → Domains → Add** `researchcoach.app`. Also add
   `www.researchcoach.app` and set it to **redirect to** `researchcoach.app`
   (308).
2. Vercel shows the DNS records to create at your registrar: an `A` record for
   the apex (`@`) and a `CNAME` for `www` pointing at Vercel. Use the exact
   values Vercel shows, since they can change. Delete any parking-page records
   the registrar added.
3. HTTPS certificates are issued automatically once DNS resolves, usually
   within minutes. `.app` domains are HTTPS-only by design (HSTS preload), and
   `vercel.json` already sends a `Strict-Transport-Security` header.
4. Set `VITE_SITE_URL=https://researchcoach.app` (Production) and redeploy.
   This adds the canonical link, `og:url` and `sitemap.xml`.
5. Optional: redirect the old address. Add `research-coach-three.vercel.app`
   under Domains and set it to redirect to the new domain.
6. Optional: submit `https://researchcoach.app/sitemap.xml` in Google Search
   Console.

There are no OAuth callbacks or third-party allow-lists to update. Sign-in is
built in, and the API is same-origin, so CORS needs no changes.

---

## Password-reset emails (Resend, free)

"Forgot password?" emails a one-time link that expires in an hour. Emails are
sent through [Resend](https://resend.com). The free plan allows 3,000
emails a month and 100 a day, and needs no card. Until `RESEND_API_KEY` is set,
the form still answers normally but sends nothing.

1. Sign up at <https://resend.com> (GitHub login works).
2. **Domains → Add Domain** → `researchcoach.app`, region **North Virginia
   (us-east-1)**.
3. Resend lists 3–4 DNS records (an `MX` and a `TXT` for a `send` subdomain,
   a `TXT` named `resend._domainkey`, and optionally `_dmarc`). Add each one in
   Vercel → **Domains → researchcoach.app → DNS Records → Add**. In the
   **Name** box, enter only the part before `researchcoach.app` (for example
   `send` or `resend._domainkey`), and copy the type, value and priority
   exactly.
4. Back in Resend, click **Verify DNS Records**. It usually turns green within
   minutes.
5. **API Keys → Create API Key**, with permission **Sending access** and domain
   `researchcoach.app`. Copy the key; it is shown once.
6. Vercel → Settings → Environments → Production → add `RESEND_API_KEY`
   (type **Secret**) with that key, then redeploy.

Emails come from `no-reply@researchcoach.app` (override with `EMAIL_FROM`).
Links point at `VITE_SITE_URL` (override with `SITE_URL`), never at whatever
host a request claims to come from. To test, use **Forgot password?** on the
live site with your own account. Delivery problems appear in Vercel's logs and
in Resend's **Emails** page.

---

## Environment variables

Set these in Vercel under **Settings → Environments → (environment) →
Environment Variables**. Secrets are marked **Sensitive** there and never
appear in the code or the browser. Variables starting with `VITE_` are built
into the website, so **they must never hold a secret**.

| Name | Used by | Production | Staging | Required | Notes |
|---|---|---|---|---|---|
| `DATABASE_URL` | API | Neon production (pooled URL) | Neon staging project (pooled URL) | Yes | Paste as Neon gives it. |
| `SECRET_KEY` | API | random, 32+ chars | a **different** random value | Yes | Signs sign-in tokens. Changing it signs everyone out. |
| `ENVIRONMENT` | API | (leave unset) | `staging` | Staging only | Production is detected automatically. |
| `AI_PROVIDER` | API | `heuristic` | `heuristic` | No | `anthropic` also needs `ANTHROPIC_API_KEY` (paid per use). |
| `ANTHROPIC_API_KEY` | API | only if AI is on | only if AI is on | No | Sensitive. |
| `AI_STUDENT_MONTHLY_LIMIT` | API | `40` | | No | Real AI requests each person gets per calendar month (UTC). After that, offline guidance until the 1st. |
| `AI_MONTHLY_BUDGET_USD` | API | `10` | `2` | No | Real AI pauses for everyone once this month's estimated spend would pass this. |
| `ANTHROPIC_MODEL` | API | (default is fine) | | No | Default `claude-sonnet-4-6`. A model the app has no price for is costed at $10 / $50 per million tokens, so the cap trips early, until `AI_PRICE_INPUT_PER_MTOK` and `AI_PRICE_OUTPUT_PER_MTOK` are set. |
| `RESEND_API_KEY` | API | from Resend | optional | For emails | Sensitive. Without it password-reset emails are not sent. |
| `EMAIL_FROM` | API | (default is fine) | | No | Default `Research Coach <no-reply@researchcoach.app>`. |
| `SENTRY_DSN` | API | from Sentry | same DSN is fine | No | Turns on server error reports. |
| `SEED_DEMO_DATA` | API | `true` today | `true` | No | Creates demo accounts in an *empty* database only. |
| `AUTH_RATE_LIMIT` | API | `10` | | No | Failed sign-ins per account per 5 min (5x per network). |
| `VITE_SITE_URL` | website + API | `https://www.researchcoach.app` | staging URL | Yes | Canonical link, sitemap and password-reset links. |
| `VITE_ENVIRONMENT` | website | (leave unset) | `staging` | Staging only | Shows the "test copy" banner. |
| `VITE_SENTRY_DSN` | website | from Sentry | same DSN is fine | No | Turns on browser error reports. |

GitHub repository secrets (Settings → Secrets and variables → Actions):

| Name | Used by | Notes |
|---|---|---|
| `BACKUP_DATABASE_URL` | nightly backup | Neon production **direct** URL (no `-pooler`). |
| `BACKUP_PASSPHRASE` | nightly backup | Long random passphrase. Keep a copy outside GitHub: without it backups can't be opened. |

## Staging

Staging is a second copy of the site with its own empty database, so a change
can be tried on the real hosting before students see it.

1. **Database:** in Neon, create a **new project** `research-coach-staging`
   in AWS US East 2 (Ohio), and cap its compute at 0.25 CU like production.
   A separate project (rather than a branch of production) keeps student data
   out of staging and gives staging its own free compute allowance.
2. **Branch:** create a `staging` branch in GitHub from `main`.
3. **Vercel:** Settings → Environments → **Preview** → add each staging
   variable from the table above, choosing **Branch: `staging`** so it applies
   only to that branch. Other previews keep using the shared preview database.
4. Push to `staging`. Its address stays the same every time:
   `research-coach-git-staging-<your-team>.vercel.app` (Deployments shows it).
   Vercel asks for your Vercel login before showing previews; that is expected.

How a change ships: open its pull request **into `staging`**, merge, test on
the staging address, then open a pull request from `staging` into `main`.
Merging that deploys production.

## Error monitoring (Sentry, free)

1. Sign up at <https://sentry.io> (Developer plan, free: 5,000 errors/month, one
   user).
2. Create one project (platform: React). Copy its **DSN**.
3. In Vercel, set `SENTRY_DSN` and `VITE_SENTRY_DSN` to that DSN for Production
   (and Staging if you like), then redeploy.

Reports never contain names, email addresses, IP addresses, request bodies,
sign-in tokens or URL query strings; the scrubbing is covered by tests in
`backend/tests/test_monitoring.py`. Errors are reported; performance tracing is
off, which keeps usage inside the free plan.

## Backups and restoring

A GitHub Action (`.github/workflows/backup.yml`) dumps the production database
every night at 08:17 UTC, encrypts it with your passphrase, and keeps each copy
for 30 days under **Actions → Database backup → (a run) → Artifacts**. Add the
two repository secrets above to turn it on, then run it once by hand (**Run
workflow**) and check it succeeds.

To restore (first into a scratch database, never straight over production):

```bash
gpg -d research-coach-<date>.dump.gpg > restore.dump          # asks for the passphrase
createdb restore_check   # or create a new Neon branch/project to restore into
pg_restore --no-owner --no-acl -d "<target database URL>" restore.dump
```

Check the restored data, then decide with care whether to copy anything back.
Neon's own 6-hour restore window (Neon → Backup & Restore) is quicker for a
mistake noticed the same morning.

## Everyday maintenance

| Task | How |
|---|---|
| Ship a change | Push a branch and open a PR into `staging`. CI runs backend tests on SQLite and Postgres (including a check that migrations match the models), the frontend build, and browser checks. Merge, test on staging, then PR `staging` into `main` to deploy. |
| Deployment fails in ~5 seconds with no build log | On the free Hobby plan, Vercel only builds commits whose **author** is the account owner; anyone else needs the paid Pro plan. Make sure commits are authored with your own GitHub email (`git config user.email`). The newest commit on a branch is the one that counts, so one commit by you on top unblocks it. |
| Roll back | Vercel → Deployments → pick the last good one → **Promote to Production**. Instant, no rebuild. |
| See errors | Vercel → project → **Logs**. Every request is logged with method, path, status, duration and a request id. Users see "Reference: <id>" on errors, so search the logs for it. |
| Uptime monitoring | Optional. If you add a free monitor (UptimeRobot, Better Stack) on `https://<domain>/api/health`, check **at most once an hour**: every check wakes the database for ~5 minutes, and frequent checks alone can use a large share of Neon's free compute hours. It returns 503 when the database is unreachable or configuration is missing. |
| Check free-tier usage | Vercel → **Usage**; Neon → **Billing → Usage**. Both pause rather than bill when a limit is reached. |
| Back up the database | Automatic nightly, see "Backups and restoring". Before a risky migration, also run the backup workflow by hand. |
| Change the database | Edit the SQLAlchemy model, then in `backend/` run `alembic revision --autogenerate -m "what changed"` and **read the generated file**: autogenerate cannot tell a rename from a drop-and-add. Commit it with the model change. CI fails if a model and the migrations disagree. On deploy, the first request applies pending migrations under a lock. For anything that rewrites or removes data, take a backup first and test the migration on the staging database. |

## Running locally

```bash
# backend (SQLite, demo data seeded automatically)
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload            # http://localhost:8000/docs

# frontend, in a second terminal (proxies /api to :8000, same as production)
cd frontend && npm install && npm run dev  # http://localhost:5173

# tests
cd backend && python -m pytest
DATABASE_URL=postgresql://coach:coach@localhost:5432/research_coach python -m pytest  # against Postgres (docker compose up db)
cd e2e && npm ci && npm run smoke && npm run flows                                   # with both servers running
```
