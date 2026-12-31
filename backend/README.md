# Care Loop API

Flask is the only writer of the chart. The browser and Bolna do not connect to Postgres. This service does not call Bolna. It receives HTTP from the patient app and from Bolna webhooks.

SQLite is used by `pytest` only. The running API uses Postgres. Do not point `DATABASE_URL` at a SQLite file.

## Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

Edit `.env` and set `DATABASE_URL` to your Supabase Postgres URI. The example value is the local Supabase default:

`postgresql://postgres:postgres@127.0.0.1:54322/postgres`

For hosted Supabase, copy the connection string from the project settings and put it in `.env`. The app reads `DATABASE_URL` and rewrites a `postgresql://` URL to the psycopg 3 driver. It does not embed a password.

`SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are reserved for later storage work. These endpoints talk to Postgres through `DATABASE_URL` only. Leave the service role out of the browser.

For a deployment, install the pinned and hashed set instead: `pip install --require-hashes -r requirements.lock`. After changing `requirements.txt`, rebuild it with `uv pip compile requirements.txt --universal --python-version 3.11 --generate-hashes -o requirements.lock`.

## Access

Every route needs a key. Generate each value with `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`.

| Variable | Sent as | Reaches |
| --- | --- | --- |
| `CARE_LOOP_API_KEY` | `Authorization: Bearer <key>` | Every route except the webhook |
| `CARE_LOOP_AGENT_KEY` | `Authorization: Bearer <key>` | Only the voice agent's nine tool routes, listed in `app/security.py` |
| `BOLNA_WEBHOOK_SECRET` | `X-Care-Loop-Secret: <secret>` | `POST /api/v1/bolna/webhook` |
| `DEMO_PASSCODE` | A session cookie, after the passcode page | Only the fictional chart routes, listed in `app/demo_access.py`. For a [hosted demo](../docs/deploy.md) |

While a value is blank, development accepts only direct requests from the same machine. A request through a tunnel or proxy gets 401. Production (`FLASK_ENV=production`) does not start without `CARE_LOOP_API_KEY` and `BOLNA_WEBHOOK_SECRET`, and it leaves the demo routes off unless `CARE_LOOP_ENABLE_DEMO=1`.

Before exposing the API to Bolna, set all three. On the agent, set each tool's `api_token` to `Bearer <CARE_LOOP_AGENT_KEY>` and add the webhook header `X-Care-Loop-Secret`. The knowledge page is not an agent route, so Bolna cannot crawl it by URL.

The Vite server adds the operator key to `/api` requests, so the browser never holds it. Anyone who can reach that server has operator access. Keep it on localhost.

These keys identify the clinic and the agent, not individual users. Any operator can read any chart. Add per-user sign-in and patient-level checks before storing a real patient's data.

Outbound calls are limited by country prefix and by hourly counts. See `.env.example`. The counts are in the database, so every process shares them.

## Schema and seed

Apply the SQL migrations yourself. This app does not create tables on startup.

From the repository root, with `DATABASE_URL` exported:

```bash
for file in supabase/migrations/*.sql; do psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$file"; done
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/seed/0001_synthetic.sql
```

Or, if the Supabase CLI is linked to this project, `supabase db push` applies the migration. Load the seed with the `psql` command above. The seed is fictional: Meera Iyer, `11111111-1111-4111-8111-111111111111`, with both conditions, metformin `22222222-2222-4222-8222-222222222222`, telmisartan `33333333-3333-4333-8333-333333333333`, readings, and consultation `44444444-4444-4444-8444-444444444444` on 2026-11-20.

`flask --app wsgi seed`, run from `backend/`, inserts that same patient when the row is absent. It does not duplicate a chart the SQL seed already loaded. It does not create tables.

For a local SQLite demo file made before a new migration, `flask --app wsgi upgrade-sqlite` adds the missing tables. It refuses any other database.

## Run

From `backend/`, with the virtualenv active and `.env` in place:

```bash
flask --app wsgi run
```

The API is served at `http://127.0.0.1:5000`. Routes live under `/api/v1`.

## Scheduled work

| Command | How often | What it does |
| --- | --- | --- |
| `flask --app wsgi run-due-calls` | Every 5 minutes | Places planned calls that are due. Lists them and places none unless `SCHEDULED_CALLS_ENABLED=1`. `--dry-run` always places none. |
| `flask --app wsgi review-charts` | Once a day | Updates care-team items for missing readings, unconfirmed doses, and overdue visits |

A planned call needs recorded consent, a number that may be dialed, and a time from 09:00 to 21:00 in India. An unanswered call is tried again after 45 minutes and then 2 hours, on the same day. After three tries, or when calling hours end, it becomes a care-team item. It never marks a dose missed. If the process stops while dialing, the call is reported as having no result and is not dialed again.

Rules run right after each reading, dose, or call. `intelligence/` must be deployed beside `backend/`.

## Tests

```bash
cd backend
pytest
```

`tests/conftest.py` overrides `DATABASE_URL` with an in-memory SQLite database, creates the tables, and seeds the same fictional patient. That database is discarded after the tests. It is not a substitute for Postgres.

## Endpoints

| Method | Path | Success |
| --- | --- | --- |
| GET | `/api/v1/patients/<patient_id>` | 200 profile |
| PATCH | `/api/v1/patients/<patient_id>` | 200. Only `preferred_name`, `preferred_language`, `contact_number`, `medical_history`, `allergies`, and `emergency_contact`. A diagnosis, prescription, or dose field is 400 and is not saved. |
| GET | `/api/v1/patients/<patient_id>/history` | 200 chart: conditions, medications, recent readings, consultations, care plan summary, document metadata |
| POST | `/api/v1/patients/<patient_id>/readings/glucose` | 201 one glucose row |
| POST | `/api/v1/patients/<patient_id>/readings/blood-pressure` | 201 `{"readings": [...]}`. Systolic `secondary_value` is the diastolic. A pulse, when sent, is a third row. |
| GET | `/api/v1/patients/<patient_id>/medications` | 200 active medication schedules |
| POST | `/api/v1/patients/<patient_id>/adherence` | 201 one adherence row for an existing medication. A dose change is 400. |
| GET | `/api/v1/patients/<patient_id>/family-update` | 200 what the named contact may see. `facts` and `follow_ups` are empty until permission is recorded. Each fact has a `basis` of `measured`, `reported`, `unconfirmed`, or `scheduled`. Call summaries and care notes are never included. Optional `as_of` is an ISO 8601 time with an offset. |
| PUT | `/api/v1/patients/<patient_id>/family-permission` | 200. Body `{"allowed": true}` or `{"allowed": false}`. 409 when no named contact is on the chart. Replacing `emergency_contact` withdraws it. |
| GET | `/api/v1/patients/<patient_id>/consultations/upcoming` | 200 `{"consultation": ...}` or `{"consultation": null}` |
| POST | `/api/v1/consultations/<consultation_id>` | 200 updated status and/or `appointment_date` |
| GET | `/api/v1/patients/<patient_id>/care-events` | 200 |
| POST | `/api/v1/patients/<patient_id>/care-events` | 201. `event_description` is stored as submitted. |
| GET | `/api/v1/patients/<patient_id>/work-list` | 200 open items, then the last 10 resolved, each with its evidence |
| POST | `/api/v1/patients/<patient_id>/review` | 200 the work list after checking the chart. Optional `as_of`. |
| POST | `/api/v1/patients/<patient_id>/care-events/<event_id>/status` | 200. Body `{"status": "acknowledged"}` or `{"status": "resolved"}`. A resolved item cannot be reopened. |
| GET, PUT | `/api/v1/patients/<patient_id>/watch-rules` | 200 rules. PUT takes `rule_ids` and `approved_by`. A draft rule is 400. The name is what the operator typed, because there is no sign-in per person yet. |
| GET, PUT | `/api/v1/patients/<patient_id>/call-plans` | 200 plans and recent planned calls. PUT takes `call_type`, `local_time`, `weekdays`, and `active`. 409 without consent. |
| GET | `/api/v1/patients/<patient_id>/glucose-summary` | 200 last 14 days. Range shares and estimated A1C are null below 70% sensor coverage. |
| GET | `/api/v1/patients/<patient_id>/fhir` | 200 FHIR R4 collection Bundle, last 90 days |
| GET | `/api/v1/patients/<patient_id>/bolna/context?purpose=glucose_check\|bp_check\|medication_check\|appointment_reminder\|general` | 200 allow-listed call packet |
| POST | `/api/v1/patients/<patient_id>/bolna/call-outcomes` | 201 insert or 200 update, keyed by `bolna_call_id` |
| POST | `/api/v1/bolna/webhook` | 200. The same delivery key returns `{"duplicate": true}` and does not insert another voice call. If no patient can be resolved, 202 `{"ignored": true}` and no voice call is stored. |

Timestamps must include a timezone offset. The API stores UTC and returns ISO 8601 with a `Z` suffix. `measured_at` more than five minutes in the future is rejected. Glucose outside `20 < mg/dL < 600` or `1 < mmol/L < 33` is a validation error. The response does not label a reading high or low.

Unknown patients and consultations return `404` with `{"error": {"code": "not_found", "message", "details"}}`. Validation failures return `400` with code `validation_error` and a `details` list.

The voice packet contains only the patient id, preferred name, language, purpose, due medicine names and today's times, the latest glucose and blood pressure when they exist, the next consultation when it exists, and this instruction:

`Record what the patient reports. Do not diagnose, prescribe, or change medicines. Ask a clinician to review urgent concerns.`
