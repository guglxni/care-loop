# The shared demo on Azure

One Azure Container App serves the website and the API. The demo has fictional patients, asks for a passcode, and cannot place calls.

**Do not use this setup for a real patient.** It has one shared passcode, not a sign-in for each person. See [Before real patients](#before-real-patients).

## How it behaves

- **Public:** the landing page. Search engines are asked not to list it.
- **Passcode:** every chart, and the file for the proposal page. A session lasts 12 hours.
- **Refused for visitors:** calls, phone number changes, and document uploads. The app does not start if a calling, phone, or Nightscout setting is present.
- **Fresh charts:** the database is a file in the container. It is rebuilt when the container starts, so changes are lost when the app sleeps, restarts, or is updated.
- **Sleep:** with no visitors for about five minutes, it stops. The next visit took about 47 seconds when measured, so open the address a minute before showing it.
- **Shared:** all visitors use the same charts, so one sees another's changes.

## What it uses

Everything is in the resource group `rg-care-loop-demo`, in Central India.

| Resource | Name | Cost |
| --- | --- | --- |
| Container registry, Basic | `careloopdemoguglxni` | About $5 a month |
| Container Apps environment | `care-loop-demo-env` | None by itself |
| Container app, 0 to 1 copies | `care-loop-demo` | By use. Azure's monthly free amount is shared by the whole subscription |

Keep the limit at one copy. A second one would have its own, different charts.

## Read the address and passcode

```bash
az containerapp show -g rg-care-loop-demo -n care-loop-demo --query properties.configuration.ingress.fqdn -o tsv
```

```bash
az containerapp secret show -g rg-care-loop-demo -n care-loop-demo --secret-name demo-passcode --query value -o tsv
```

## Update it

From the repository root, on a clean checkout of the commit you want. `.dockerignore` lists the only files that are sent.

```bash
az acr build -r careloopdemoguglxni -t care-loop-demo:$(git rev-parse --short=12 HEAD) --platform linux/amd64 .
```

```bash
az containerapp update -g rg-care-loop-demo -n care-loop-demo --image careloopdemoguglxni.azurecr.io/care-loop-demo:$(git rev-parse --short=12 HEAD)
```

A push to GitHub does not update the demo.

## Change the passcode

This ends every session. Use at least 20 characters.

```bash
az containerapp secret set -g rg-care-loop-demo -n care-loop-demo --secrets demo-passcode="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')" --output none
```

Then restart the app so it reads the new value:

```bash
az containerapp revision restart -g rg-care-loop-demo -n care-loop-demo --revision "$(az containerapp show -g rg-care-loop-demo -n care-loop-demo --query properties.latestRevisionName -o tsv)"
```

## Take it offline

This stops public access and keeps the setup:

```bash
az containerapp ingress disable -g rg-care-loop-demo -n care-loop-demo
```

This deletes the demo and ends its cost. It cannot be undone:

```bash
az group delete -n rg-care-loop-demo
```

## Before real patients

- A sign-in for each person, with access checked for each patient.
- A lasting database, with backups. The SQL for Postgres is in `supabase/`.
- A clinician's approval of the draft rules and the emergency phrase list.
- A privacy and legal review, including consent and where the data is kept.
- A tested Bolna call.
