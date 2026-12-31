<p align="center">
  <img src="docs/images/readme-banner.png" alt="Care Loop. The chart, then the check-in." width="100%" />
</p>

<p align="center">
  Multilingual chronic care for type 2 diabetes and hypertension.<br />
  The chart is the source of truth. A missed dose is what queues the check-in.
</p>

<p align="center">
  <a href="https://care-loop-demo.victorioushill-208e92ac.centralindia.azurecontainerapps.io">Live demo</a> ·
  <a href="DEMO.md">Demo walkthrough</a> ·
  <a href="architecture.md">Architecture</a> ·
  <a href="presentation/Care-Loop-deck.pdf">Slide deck (PDF)</a> ·
  <a href="docs/hackathon.md">Hackathon notes</a>
</p>

**[Live demo](https://care-loop-demo.victorioushill-208e92ac.centralindia.azurecontainerapps.io).** The landing page is open to everyone. The charts need a passcode, shared by invitation. The patients are fictional and calls are off. The first load can take about a minute while the demo wakes.

Care Loop is a patient chart and a voice check-in for two conditions: type 2 diabetes and hypertension. The person sees glucose, blood pressure, medicines, visits, and reports. They mark a dose taken or not taken. A dose left not taken is missed on the dashboard, and that miss is the reason a check-in is queued.

The database holds the chart. Bolna places and understands calls. Neither the browser nor the voice agent writes a diagnosis, a prescription, or a dose change.

Development data is synthetic. Meera Iyer and Ravi Sharma are fixtures. This repository does not contain a real patient record.

## The loop

<p align="center">
  <img src="docs/images/loop.png" alt="Flow from recording the chart, through marking a dose, to a Bolna call when it is missed." width="100%" />
</p>

| Beat | What happens | What does not happen |
| --- | --- | --- |
| Record | Glucose, pressure, medicines, visits, and language sit on the chart. | A CGM label is not a paired sensor. |
| Mark | The person presses **Taken** or **Not taken**. | The app does not change the prescribed dose. |
| Ask | Not taken stays off the taken count and queues a check-in. | The call does not diagnose or prescribe. |

## What you can open

| Surface | Route | What it holds |
| --- | --- | --- |
| Landing | `/` | What Care Loop does, with a sample call beside its record |
| Today | `/today` | What needs a follow-up, today's medicines, latest readings, next visits |
| Care team | `/care-team` | Open items with the evidence behind them, and the rules that are on |
| Family update | `/family` | What a named contact may see, once the patient's permission is recorded |
| Profile | `/profile` | Name, conditions, language, phones |
| Glucose | `/glucose` | A 14-day summary, then mg/dL, time, context, and source |
| Blood pressure | `/blood-pressure` | mmHg, time, source, optional pulse |
| Medicines | `/medications` | Today's doses, the last 7 days, and the prescribed schedule |
| Calendar | `/calendar` | Visits, labs, and dose times |
| Reports | `/reports` | Synthetic prescription and lab file names, and a FHIR R4 download |
| Data sources | `/ingest` | Synthetic, manual, and device rows |
| Check-ins | `/companion` | What the next call will ask about, the call schedule, and past calls |
| Call console | `/demo` | Scripted scenarios. The operator starts them. |
| Proposal | `/for-curafamily` | An independent proposal. Care Loop is not affiliated with CuraFamily. |
| Build notes | `/showcase` | Voice agent facts and event notes |

Every fact on Today, Medicines, and the family update says how it is known:

| Label | Meaning |
| --- | --- |
| Measured | A device, a clinic, or the phone system recorded it |
| Reported | Someone said it, on a call or in the app. It is not proof. |
| Unconfirmed | It was due and nothing on the chart settles it |
| Scheduled | It has not happened yet |

<p align="center">
  <img src="docs/images/slide-surfaces.png" alt="Table of Care Loop surfaces" width="92%" />
</p>

<p align="center">
  <img src="docs/images/slide-medicines.png" alt="Medicine rows with taken and not taken" width="92%" />
</p>

<p align="center">
  <img src="docs/images/slide-companion.png" alt="Companion languages beside a call photograph" width="92%" />
</p>

The stills above are frames from the deck in [`presentation/`](presentation/). The PDF is [`presentation/Care-Loop-deck.pdf`](presentation/Care-Loop-deck.pdf). To present the live deck:

```bash
cd presentation
npx hyperframes present --no-open
```

Open the printed URL and press **P**. The same slides are a Remotion composition, `CareLoopDeck`, under `presentation/remotion/`.

## How the pieces fit

<p align="center">
  <img src="docs/images/architecture.png" alt="Patient app talks to Flask. Flask writes Postgres, sends a context packet to Bolna, and receives the webhook." width="100%" />
</p>

| Piece | Job | Does not |
| --- | --- | --- |
| `web/` | Shows the chart and the dose marks | Hold a database credential |
| `backend/` | Writes readings, adherence, and call context | Place a call by itself |
| `supabase/` | Schema and the synthetic seed | Store a real chart |
| `intelligence/` | Names gaps and coordination priorities | Change a medicine |
| Bolna | Places and understands the check-in | Own the chart |

Readings keep their own time, unit, and source. A fingerstick, a CGM-labeled row, and a typed number are not averaged together. Clinical thresholds are not care rules until a clinician approves a version. The voice packet is small: name, language, why this call is happening, due medicine names and times, the latest readings when they exist, and the next visit.

```text
Record what the patient reports. Do not diagnose, prescribe, or change medicines.
Ask a clinician to review urgent concerns.
```

## Repository map

```text
care-loop/
├── web/                 Patient app
├── backend/             Flask API, tests, seed command
├── intelligence/        Care-gap and adherence rules
├── supabase/            SQL migrations and synthetic seed
├── presentation/        HyperFrames deck, Remotion cut, PDF
├── docs/                Ingest, voice, forecast, and hackathon notes
├── architecture.md      Design record
└── DEMO.md              Click-by-click demo, with WORKING and SIMULATED
```

| Document | Use it for |
| --- | --- |
| [DEMO.md](DEMO.md) | What was clicked, and what is only simulated |
| [architecture.md](architecture.md) | Product boundaries, voice packet, data model |
| [backend/README.md](backend/README.md) | Endpoints, validation, webhook rules |
| [docs/external-ingest.md](docs/external-ingest.md) | Nightscout and reading origin |
| [docs/bolna-languages.md](docs/bolna-languages.md) | Languages the check-in can use |
| [docs/call-extractions.md](docs/call-extractions.md) | Post-call dispositions |
| [docs/knowledge-base.md](docs/knowledge-base.md) | Stable education, not the chart |
| [docs/glucose-forecast.md](docs/glucose-forecast.md) | Forecast limits |
| [docs/hackathon.md](docs/hackathon.md) | Build Out Loud notes |
| [docs/bolna-demo-link.md](docs/bolna-demo-link.md) | The linked agent. Treat account ids as operational |

## Run the patient app

The screens under `web/` render without the API. Their clock is the fixture date in `web/src/data/demo.ts`, not the computer's date.

```bash
cd web
npm install
npm run dev
```

Open [http://127.0.0.1:5173/](http://127.0.0.1:5173/). The banner says the data is synthetic and is not medical advice.

## Run the API

SQLite is for `pytest` only. The running API expects Postgres.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

Set `DATABASE_URL` in `.env`. Do not commit that file. From the repository root:

```bash
for file in supabase/migrations/*.sql; do psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$file"; done
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/seed/0001_synthetic.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/seed/0002_ravi.sql
cd backend
flask --app wsgi run
```

The API listens on `http://127.0.0.1:5000`. On some Macs that port is already taken by AirPlay Receiver. Tests:

```bash
cd backend
pytest
```

The fixture patient on the API is Meera Iyer, `11111111-1111-4111-8111-111111111111`. The clinic demo patient is Ravi Sharma, `a52a0000-0000-4000-8000-000000000052`. Both charts are synthetic.

## Host the shared demo

[docs/deploy.md](docs/deploy.md) runs the website and API as one container on Azure, behind a passcode, with fictional patients and no calls.

## What is real, and what is a fixture

| Claim | State |
| --- | --- |
| Patient app screens and the dose tracker | In this repo. The web fixture does not follow the computer's date. |
| Flask chart writes, adherence, and the voice context packet | In this repo, covered by `backend/tests`. |
| Care rules, call schedule, call evidence, glucose summary, FHIR export | In this repo, covered by `backend/tests`. The scheduler has not placed a real call, and the export has not been checked with a FHIR validator. |
| Low-glucose and very-high-pressure rules | Drafts. They cannot be turned on until a clinician reviews them. |
| Nightscout mock ingest | In this repo. A failed API shows a fixture preview, not a live sensor. |
| Glucose forecast | Documented in `docs/glucose-forecast.md`. TimesFM is not a paired meter. |
| Bolna agent, inbound number, and one answered check-in | Recorded in `docs/bolna-demo-link.md`. This README does not place a call. |
| Bluetooth blood pressure, a public Bolna webhook in production, GlucoFM | Not a finished product path. See [DEMO.md](DEMO.md). |

Data-source labels stay separate:

| Label | Meaning |
| --- | --- |
| Synthetic | Demo chart data |
| Manual | Entered by a person |
| Device | Reported by a connector |

A fixture preview is not a device row.

## Safety

- No real patient chart belongs in this environment.
- `.env` is gitignored. `backend/.env.example` has empty secrets and a local Postgres URL.
- The API needs a key. Without one it accepts only direct requests from the same machine, so set the keys before opening a tunnel. See [Access](backend/README.md#access).
- Outbound calls are limited by country and by the hour. Planned calls also need consent on the chart, run only from 9 am to 9 pm India time, and are off until `SCHEDULED_CALLS_ENABLED=1`.
- Care-team items appear in the app only. Nobody is texted, emailed, or paged.
- Bolna sends `BOLNA_WEBHOOK_SECRET` as `X-Care-Loop-Secret`. Production does not start without it.
- The synthetic chart number and the Care Loop line are rejected as outbound destinations.
- Urgent symptoms collected on a call are for a clinician. The agent does not tell the person what dose to take.

## Design

The app, the deck, and this README share one palette: warm paper `#f6f3ec`, ink `#241f1a`, sage `#1e6b44`, and a muted blue `#2a5f86`. Titles are serif. Numbers are tabular. A wider social card for the GitHub preview is at [`docs/images/social-preview.png`](docs/images/social-preview.png).

## Contributors

- [Aaryan Guglani](https://github.com/guglxni)
- [Anushka Toshniwal](https://github.com/anushkatoshniwal)
