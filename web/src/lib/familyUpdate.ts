import type { Basis } from "@/components/ui/basis"
import { MEERA_PATIENT_ID } from "@/lib/phoneLinks"

export type FamilyFact = {
  kind: "dose" | "reading" | "call" | "visit"
  label: string
  value: string
  basis: Basis
  at: string
  source?: string
}

export type FamilyFollowUp = { kind: string; text: string; at: string | null }

export type FamilyUpdate = {
  patient: { id: string; preferred_name: string }
  contact: { name: string | null; relation: string | null }
  permission: { status: "granted" | "not_recorded"; recorded_at: string | null }
  as_of: string
  facts: FamilyFact[]
  follow_ups: FamilyFollowUp[]
  limits: string
}

/** The demo chart's clock: the evening of 15 November 2026. */
export const FAMILY_AS_OF = "2026-11-15T21:30:00+05:30"

const BASE = `/api/v1/patients/${MEERA_PATIENT_ID}`

const MEDICATION_IDS: Record<string, string> = {
  "med-metformin": "22222222-2222-4222-8222-222222222222",
  "med-telmisartan": "33333333-3333-4333-8333-333333333333",
}

async function send(path: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(path, {
    ...init,
    cache: "no-store",
    headers: { Accept: "application/json", ...(init?.body ? { "Content-Type": "application/json" } : {}) },
    signal: AbortSignal.timeout(15000),
  })
  if (!response.ok) throw new Error(`The API returned HTTP ${response.status}.`)
  return response.json()
}

function isUpdate(body: unknown): body is FamilyUpdate {
  if (!body || typeof body !== "object") return false
  const update = body as Partial<FamilyUpdate>
  return Boolean(
    update.patient && update.contact && update.permission && Array.isArray(update.facts) && Array.isArray(update.follow_ups),
  )
}

export async function loadFamilyUpdate(): Promise<FamilyUpdate> {
  const body = await send(`${BASE}/family-update?as_of=${encodeURIComponent(FAMILY_AS_OF)}`)
  if (!isUpdate(body)) throw new Error("The API did not return a family update.")
  return body
}

export async function setFamilyPermission(allowed: boolean): Promise<void> {
  await send(`${BASE}/family-permission`, { method: "PUT", body: JSON.stringify({ allowed }) })
}

/** Writes a dose mark to the chart. False when this medicine has no chart row. */
export async function saveDoseMark(
  medicationId: string,
  date: string,
  time: string,
  status: "taken" | "missed",
): Promise<boolean> {
  const id = MEDICATION_IDS[medicationId]
  if (!id) return false
  await send(`${BASE}/adherence`, {
    method: "POST",
    body: JSON.stringify({
      medication_id: id,
      schedule_time: `${date}T${time}:00+05:30`,
      reported_status: status,
      source: "app",
    }),
  })
  return true
}

/** Shown when the API is not running, and on the public pages. */
export const SAMPLE_UPDATE: FamilyUpdate = {
  patient: { id: MEERA_PATIENT_ID, preferred_name: "Meera Iyer" },
  contact: { name: "Arjun Iyer", relation: "Spouse" },
  permission: { status: "granted", recorded_at: "2026-11-01T10:00:00+05:30" },
  as_of: FAMILY_AS_OF,
  facts: [
    { kind: "dose", label: "Metformin 500 mg", value: "taken", basis: "reported", at: "2026-11-15T08:00:00+05:30" },
    { kind: "dose", label: "Telmisartan 40 mg", value: "taken", basis: "reported", at: "2026-11-15T08:00:00+05:30" },
    {
      kind: "dose",
      label: "Metformin 500 mg",
      value: "not confirmed",
      basis: "unconfirmed",
      at: "2026-11-15T20:00:00+05:30",
    },
    {
      kind: "reading",
      label: "Glucose",
      value: "125 mg/dL",
      basis: "measured",
      at: "2026-11-15T07:20:00+05:30",
      source: "glucometer",
    },
    {
      kind: "reading",
      label: "Blood pressure",
      value: "126/80 mmHg",
      basis: "measured",
      at: "2026-11-15T08:10:00+05:30",
      source: "home_monitor",
    },
    { kind: "visit", label: "Next visit", value: "Dr. Anika Shah", basis: "scheduled", at: "2026-11-20T09:30:00+05:30" },
  ],
  follow_ups: [{ kind: "dose_unconfirmed", text: "Metformin 500 mg is not confirmed.", at: "2026-11-15T20:00:00+05:30" }],
  limits:
    "This update is not medical advice or an emergency alert. Call the patient or local emergency services if you are worried.",
}
