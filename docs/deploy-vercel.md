# Put the private demo on Vercel and Supabase

The running demo is on Azure: see [deploy.md](deploy.md). This is another way to host it, prepared but never deployed.

One Vercel project serves the website and the API on one address. Supabase holds the database. The demo has fictional patients, asks for a passcode, and cannot place calls.

**Do not use this setup for a real patient.** It has one shared passcode, not a sign-in for each person. See [Before real patients](#before-real-patients).

## What keeps it private

- **Passcode.** `DEMO_PASSCODE` guards every chart. A visitor's session lasts 12 hours and ends when the passcode changes. It reaches the fictional charts only: calls, phone numbers, and document uploads are refused.
- **No calling.** The API does not start if `DEMO_PASSCODE` is set together with `BOLNA_API_KEY`, `SCHEDULED_CALLS_ENABLED`, `DEMO_PARTICIPANT_PHONE`, `USER_PHONE_NUMBER`, or `NIGHTSCOUT_URL`.
- **Vercel login.** A second lock, set in step 2. The app cannot see whether it is on, so check it yourself. The landing page is public without it. The proposal page asks for the passcode, but its file is not protected here.

All visitors share the same charts, so one visitor sees another's changes.

## 1. Database

1. Create a new Supabase project in Mumbai (`ap-south-1`). Check the price shown before you confirm.
2. In **Connect**, copy the **Session pooler** string. In your own terminal, from the repository root, set it as `DATABASE_URL` and run:

```bash
for file in supabase/migrations/*.sql supabase/seed/*.sql; do psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$file" || break; done
```

3. Copy the **Transaction pooler** string (port 6543) for step 3. Percent-encode any special characters in the password.

## 2. Vercel project

Use a current Vercel CLI (`npm i -g vercel@latest`). Version 54 rejects this `vercel.json`; version 69 builds it.

```bash
vercel project add care-loop
```

```bash
vercel link --project care-loop
```

In the project's **Settings, Deployment Protection**, turn on **Vercel Authentication** for **All Deployments** and save. The default setting leaves the production address open. Do this first, because a project's first deployment goes to production.

## 3. Settings

Add each one to **Production** in **Settings, Environment Variables**, marked sensitive where it is a secret.

| Name | Value |
| --- | --- |
| `DATABASE_URL` | The transaction pooler string from step 1 |
| `FLASK_ENV` | `production` |
| `CARE_LOOP_ENABLE_DEMO` | `1` |
| `CARE_LOOP_API_KEY` | A new random value |
| `BOLNA_WEBHOOK_SECRET` | Another new random value. The API needs it to start, even with calls off |
| `DEMO_PASSCODE` | A third random value. This is the one you share |

Make each random value with:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

## 4. Deploy

```bash
vercel deploy --prod
```

`vercel.json` turns off automatic deployments from Git, so nothing goes online until you run this.

## 5. Check it

1. In a private window, the address asks for a Vercel login.
2. After that, `/care-team` asks for the passcode and refuses a wrong one.
3. With the passcode, Care team lists items for Meera and for Ravi.
4. **Start call** in the Call console says it is turned off in the shared demo.

To take the demo offline, delete the deployment, or change `DEMO_PASSCODE` and deploy again to end every session.

## Before real patients

- A sign-in for each person, with access checked for each patient.
- A clinician's approval of the draft rules and the emergency phrase list.
- A privacy and legal review, including consent and where the data is kept.
- A tested Bolna call. Vercel's login blocks Bolna's webhook until you add an exception for it.
