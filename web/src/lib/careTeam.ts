import type { Basis } from "@/components/ui/basis"
import { send } from "@/lib/api"
import { FAMILY_AS_OF } from "@/lib/familyUpdate"
import { MEERA_PATIENT_ID } from "@/lib/phoneLinks"

export const PATIENTS = [
  { id: MEERA_PATIENT_ID, name: "Meera Iyer" },
  { id: "a52a0000-0000-4000-8000-000000000052", name: "Ravi Sharma" },
]

export type Priority = "high" | "medium" | "low"
export type ItemStatus = "open" | "acknowledged" | "resolved"

export type Evidence = {
  id: string
  voice_call_id: string | null
  team: string | null
  quote: string | null
  quote_check: "verified" | "not_found" | "no_transcript" | null
  basis: Basis
  details: Record<string, unknown>
}

export type WorkItem = {
  id: string
  event_type: string
  event_description: string
  priority: Priority
  status: ItemStatus
  created_at: string
  resolved_at: string | null
  evidence: Evidence[]
}

export type WorkList = {
  patient: { id: string; preferred_name: string }
  items: WorkItem[]
  resolved: WorkItem[]
}

export type WatchRule = { id: string; text: string; priority: Priority; reviewed: boolean; enabled: boolean }

export type WatchRules = {
  has_care_plan: boolean
  approval: { approved_by: string; recorded_at: string } | null
  rules: WatchRule[]
}

export type CallType = "medication_adherence" | "weekly_checkin"
export type CallPlan = { call_type: CallType; local_time: string; weekdays: string[]; active: boolean }

export type PlannedCall = {
  id: string
  call_type: CallType
  due_at: string
  status: "pending" | "dialing" | "placed" | "answered" | "not_reached" | "skipped"
  attempts: number
  note: string | null
}

export type CallPlans = {
  enabled: boolean
  consent: boolean
  hours: { from: string; until: string }
  max_attempts: number
  plans: CallPlan[]
  recent: PlannedCall[]
}

export type GlucoseRanges = Record<"very_low" | "low" | "in_range" | "high" | "very_high", number>

export type GlucoseSummaryData = {
  days: number
  sensor: {
    count: number
    coverage_percent: number
    enough_data: boolean
    minimum_coverage_percent: number
    synthetic: boolean
    mean_mg_dl: number
    estimated_a1c_percent: number | null
    ranges: GlucoseRanges | null
  } | null
  meter: {
    count: number
    below_70: number
    in_range: number
    above_180: number
    lowest_mg_dl: number
    highest_mg_dl: number
  } | null
}

const AS_OF = `as_of=${encodeURIComponent(FAMILY_AS_OF)}`

function chart(patientId: string): string {
  return `/api/v1/patients/${patientId}`
}

export async function loadWorkList(patientId: string): Promise<WorkList> {
  // Opening Ravi's demo creates his chart when it is not there yet.
  if (patientId !== MEERA_PATIENT_ID) await send("/api/v1/demo/ravi")
  return (await send(`${chart(patientId)}/work-list`)) as WorkList
}

export async function reviewChart(patientId: string): Promise<WorkList> {
  return (await send(`${chart(patientId)}/review?${AS_OF}`, { method: "POST" })) as WorkList
}

export async function setItemStatus(patientId: string, itemId: string, status: ItemStatus): Promise<void> {
  await send(`${chart(patientId)}/care-events/${itemId}/status`, { method: "POST", body: JSON.stringify({ status }) })
}

export async function loadWatchRules(patientId: string): Promise<WatchRules> {
  return (await send(`${chart(patientId)}/watch-rules`)) as WatchRules
}

export async function saveWatchRules(patientId: string, ruleIds: string[], approvedBy: string): Promise<WatchRules> {
  const body = JSON.stringify({ rule_ids: ruleIds, approved_by: approvedBy })
  return (await send(`${chart(patientId)}/watch-rules`, { method: "PUT", body })) as WatchRules
}

export async function loadCallPlans(): Promise<CallPlans> {
  return (await send(`${chart(MEERA_PATIENT_ID)}/call-plans`)) as CallPlans
}

export async function saveCallPlan(plan: CallPlan): Promise<CallPlans> {
  const { call_type, local_time, weekdays, active } = plan
  const body = JSON.stringify({ call_type, local_time, weekdays, active })
  return (await send(`${chart(MEERA_PATIENT_ID)}/call-plans`, { method: "PUT", body })) as CallPlans
}

export async function loadGlucoseSummary(): Promise<GlucoseSummaryData> {
  return (await send(`${chart(MEERA_PATIENT_ID)}/glucose-summary?${AS_OF}`)) as GlucoseSummaryData
}

export async function loadFhirBundle(): Promise<{ entry: unknown[] }> {
  return (await send(`${chart(MEERA_PATIENT_ID)}/fhir?${AS_OF}`)) as { entry: unknown[] }
}
