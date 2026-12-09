# ProPharm AI

A point-of-sale (POS) assistant for pharmacies. While a pharmacist is serving a customer, it recommends
the best product to dispense, suggests substitutes and commonly co-sold drugs, and flags allergy and
interaction risks — using live stock and expiry data from the pharmacy's CW system.

> **Status: prototype.** Clinical reference data (drug classes, interaction rules, pair sets) are
> AI-drafted and must be reviewed by a licensed pharmacist before any production use. The system supports
> the pharmacist's decision; it never replaces it.

## Features

| Area | What it does |
| --- | --- |
| **Smart ranking** | Ranks products for a searched drug by profit, price and expiry, with two strategies (see [Ranking modes](#ranking-modes)). |
| **Substitutes** | Searching one drug also surfaces other drugs of the same class (e.g. searching *ibuprofen* lists other NSAIDs), tagged as substitutes. |
| **Co-sold drugs** | When a drug from a pharmacist-defined pair set is in the bill, the partner drug is suggested in the same card UI. |
| **Safety checks** | Allergy (direct, same group/type, cross-group), age restrictions and drug–drug interactions. Risky items are **kept visible but tagged "watch"** and pushed to the bottom, never silently hidden. |
| **POS workflow** | Customer lookup, multi-item bill, per-item stock validation, all-or-nothing batch dispense with an audit log. |
| **CW integration** | Syncs products, stock and expiry lots from CW; checks stock and expiry live again at dispense time. |
| **Transparency** | Built-in API inspector shows the exact request/response behind every screen. |

## Architecture

```
frontend/   Vite + React + Tailwind          POS-style single-page UI
backend/    FastAPI + SQLAlchemy             REST API, scoring and safety logic
  app/        main.py        app wiring only: routers, error handler, static frontend
              routers/       HTTP layer (members, recommend, dispense, cw) — parse requests, call a service
              services/      use-cases (recommend, dispense, cw) — business flow, no FastAPI imports
              schemas.py     request bodies (Pydantic)        exceptions.py   domain errors -> HTTP in one place
              recommendation.py  pure scoring/safety logic    repository.py   queries     models.py   ORM
              pairs.py (co-sold sets)    cw_client.py / cw_sync.py (CW integration)
  database/   seed/ (reference-data loaders)  mapping/ (drug classes, rules, CW name mapping)  mock/ (demo data)
  tests/      pytest suite
PostgreSQL (Supabase)                        reference data, CW snapshot (cw_* tables), dispense log
```

In production-like mode the backend serves the built frontend (`frontend/dist`), so a single process
exposes both the UI and `/api`.

## Getting started

### Prerequisites

- Python 3.12+
- Node.js 20+
- A PostgreSQL database (a Supabase project works; use the session pooler connection string)
- CW API credentials (optional — without them the app runs on the seeded demo data)

### 1. Configure

```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Windows; use .venv/bin/python on macOS/Linux
cp .env.example .env
```

Edit `backend/.env`:

| Variable | Description |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string |
| `DATABASE_PORT` | Database port (default `5432`) |
| `PMC_LICENSE_CODE`, `PMC_SECURE_CODE`, `PMC_USER_NAME`, `PMC_PASSWORD` | CW API credentials |
| `PMC_BASE_URL` | CW API base URL |
| `CW_SYNC_ON_START` | `1` = sync from CW in the background on every server start, `0` = off |
| `CW_LIVE_CHECK` | `1` = re-check stock/expiry live from CW when dispensing, `0` = off |
| `LOG_LEVEL`, `LOG_JSON` | Optional: log level (default `INFO`) and JSON log lines (`1`) |

Never commit `.env`; it is git-ignored.

### 2. Load reference data (first run only)

```bash
cd backend
PYTHONUTF8=1 .venv/Scripts/python -m database.seed.seed              # create tables + base data (drops existing data)
PYTHONUTF8=1 .venv/Scripts/python -m database.seed.seed_ingredients  # extended ingredient catalogue
PYTHONUTF8=1 .venv/Scripts/python -m database.seed.seed_classes      # drug groups/types and aliases
PYTHONUTF8=1 .venv/Scripts/python -m database.seed.seed_rules        # interactions and age restrictions (draft)
PYTHONUTF8=1 .venv/Scripts/python -m database.seed.mock_data         # demo products, members, history
```

### 3. Run

```bash
# API  → http://localhost:8000
cd backend  && .venv/Scripts/python -m uvicorn app.main:app --port 8000

# Frontend dev server → http://localhost:5173 (proxies /api to :8000)
cd frontend && npm install && npm run dev
```

Or build once and let the backend serve everything:

```bash
cd frontend && npm install && npx vite build
cd ../backend && .venv/Scripts/python -m uvicorn app.main:app --port 8000   # open http://localhost:8000
```

### 4. Test

```bash
cd backend && PYTHONUTF8=1 .venv/Scripts/python -m pytest
```

The suite (100+ tests) runs against the configured database and takes a few minutes.

## Deploying to Vercel

The repository ships with `vercel.json`, `api/index.py` (serverless entry for the FastAPI app) and a root
`requirements.txt` (runtime dependencies only). The Vite frontend is built as static files and the API runs as a
Python function under `/api/*`.

1. Push the repository to GitHub (or GitLab.com / Bitbucket) and import it in Vercel — leave the framework
   preset as *Other*; the build settings come from `vercel.json`. (Vercel cannot import a self-hosted GitLab on
   non-Enterprise plans; use `vercel` from the CLI in that case.)
2. Set these **Environment Variables** (Project → Settings → Environment Variables):

   | Variable | Value |
   | --- | --- |
   | `DATABASE_URL` | Supabase connection string — prefer the **transaction pooler** (port 6543) |
   | `PMC_LICENSE_CODE`, `PMC_SECURE_CODE`, `PMC_USER_NAME`, `PMC_PASSWORD`, `PMC_BASE_URL` | CW API credentials |
   | `CW_SYNC_ON_START` | `0` (background threads do not survive on serverless) |
   | `CW_LIVE_CHECK` | `1` |
   | `CRON_SECRET` | any long random string; Vercel Cron sends it as `Authorization: Bearer …` |

3. **CW sync** runs from Vercel Cron: `GET /api/cw/cron` once a day (`vercel.json` → `crons`; Hobby plans allow
   daily schedules only). Stock and expiry are re-checked live from CW at dispense time, so a daily sync is enough.
   The function limit is 300 s (`maxDuration`); lower it if your plan does not allow that.
4. The app has **no authentication**. Enable *Deployment Protection* (or add auth) before using real patient data.

## Ranking modes

The pharmacist picks **Option 1** (blended score) or **Option 2** (direct sort), then a strategy:

| Strategy | Option 1 — blended score | Option 2 — direct sort |
| --- | --- | --- |
| **Max Profit** | 80 % profit (baht) + 20 % expiry | Highest profit in baht |
| **Low Cost** | 80 % price + 20 % expiry | Lowest price |
| **Near expiry** | 20 % profit + 80 % expiry | Soonest expiry |
| **Balance** | not implemented yet | not implemented yet |

The Option 1 split is **adjustable per strategy** in the UI (*ตั้งค่าการจัดอันดับ* → Option 1 → slider or presets such as
60/40; the choice is remembered in the browser). Each strategy mixes a main factor (profit or price) with expiry and the two
always add up to 100 %. Via the API pass `w_expiry` (0–100, % for expiry) to `/api/recommend/search`, `/api/pairs` or
`/api/recommend`; the response's `mode` object reports the weights actually used. Option 2 ignores it.

Profit is always expressed in baht, never as a percentage. Price comparison is normalised per unit and
only made between products of the same ingredient and dosage form.

In every mode, products are first ordered by safety tag (`watch_rank`: none → same-group allergy →
cross-group → direct allergy / major interaction / age block) and only then by score.

## Data sources

- **CW** is the source of truth for products, stock and expiry. Each product's expiry is the earliest
  lot that still has stock. Products with zero stock or no usable lot are not synced.
- **Generic names** from CW are mapped to internal ingredients (curated CSV plus name-based rules in
  `backend/database/mapping/cw_name_map.py`). Name-based matches carry a *medium* confidence flag.
- **Co-sold sets** are defined by pharmacists in `backend/app/pairs.py` and trigger whenever any member
  of a set is in the bill.
- CW does not expose whether a product can be returned to the manufacturer, so near-expiry items are
  currently labelled *non-returnable* by default.

## API overview

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/suggest` | Autocomplete entries (ingredients, aliases, brands, classes) |
| `GET` | `/api/recommend/search` | Ranked recommendations for a query (`q`, `mode`, `member_id`, `basket`, optional `w_expiry`) |
| `GET` | `/api/pairs` | Co-sold drug suggestions for the current bill |
| `GET` | `/api/members`, `/api/members/{id}` | Customer lookup |
| `POST` | `/api/basket/check` | Validate a bill (stock, safety, duplicate-class warnings) |
| `POST` | `/api/dispense/batch` | Confirm a bill (all-or-nothing, writes the audit log) |
| `GET` | `/api/dispense` | Dispense history |
| `POST` | `/api/cw/sync`, `GET` `/api/cw/status` | Trigger / inspect a CW sync |

Interactive docs are available at `/docs` when the server is running.

## Logging

Every API request and key business event is logged to stdout, so logs show up in the terminal locally and in
**Vercel → Project → Logs** when deployed.

```
2026-12-09 16:21:46 INFO  app.recommend  rid=b2c98ebb search q='ibuprofen' mode=lowcost member=- -> 28 items (1 searched, 0 hidden in basket)
2026-12-09 16:21:46 INFO  app.request    rid=b2c98ebb GET /api/recommend/search 200 3766ms
2026-12-09 16:21:51 WARNING app.error    rid=eeed5e96 GET /api/members/NOPE -> 404 ไม่พบสมาชิก
```

- One `app.request` line per API call: method, path, status, duration. `rid` is a request id, also returned in the
  `X-Request-ID` response header (send your own `X-Request-ID` to trace a call end to end). Every line written while
  handling that request carries the same `rid`.
- Severity follows the outcome: 2xx/3xx `INFO`, 4xx `WARNING`, 5xx and unhandled exceptions `ERROR` (with traceback;
  the client gets `{"detail": "Internal server error", "request_id": ...}`).
- Loggers: `app.request`, `app.error`, `app.recommend` (search, pairs, basket check), `app.dispense` (single/batch
  dispense, live CW stock check), `app.cw` (CW login, sync start/finish/failure and stats, cron).
- Configure with environment variables: `LOG_LEVEL` (`INFO` default, `DEBUG` for per-call CW detail) and
  `LOG_JSON=1` for one JSON object per line (easier to search in a log platform).
- Privacy: only ids and counts are logged (member id, product id, quantities) — never names, allergies, credentials
  or connection strings.

## Known limitations

- No authentication — do not expose publicly with real patient data.
- The "Balance" strategy and a "bundle/buy-for-others" flow are not implemented.
- The class-based add-on engine (`build_addons`) is implemented and tested but disabled in the UI.
- Combination products (e.g. bromhexine + dextromethorphan) are a single ingredient, so single-component
  allergies are not detected for them.
- Drug classes, interaction rules and co-sold sets await pharmacist sign-off.

## Project layout reference

```
backend/app/recommendation.py   scoring, safety tagging, mode definitions (pure functions)
backend/app/services/           use-cases: recommend (search, substitutes, pairs), dispense (batch, live CW check), cw
backend/app/routers/            thin HTTP endpoints grouped by area
backend/app/pairs.py            pharmacist-defined co-sold sets
backend/database/mapping/       drug classes, interaction/age rules, CW name mapping
frontend/src/pages/             SearchPage, LogPage
frontend/src/components/pos/    CustomerBar, DrugSearchBar, BillTable, RecommendationPanel/Card, PairSuggestions
frontend/src/lib/modes.js       ranking-mode table (Option 1 / Option 2)
docs/                           flow diagram (drawio)
```
