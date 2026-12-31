import { useCallback, useEffect, useState } from "react"
import { EmptyState } from "@/components/layout/EmptyState"
import { PageHeader } from "@/components/layout/PageHeader"
import { SectionHeading } from "@/components/layout/SectionHeading"
import { Badge, type BadgeTone } from "@/components/ui/badge"
import { BasisTag } from "@/components/ui/basis"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Label, Select } from "@/components/ui/field"
import { reasonOf } from "@/lib/api"
import {
  loadWorkList,
  PATIENTS,
  reviewChart,
  setItemStatus,
  type Evidence,
  type ItemStatus,
  type Priority,
  type WorkItem,
  type WorkList,
} from "@/lib/careTeam"
import { formatDay, formatWhen } from "@/lib/dates"
import { WatchRules } from "./WatchRules"

const PRIORITY: Record<Priority, { label: string; tone: BadgeTone }> = {
  high: { label: "High", tone: "amber" },
  medium: { label: "Medium", tone: "blue" },
  low: { label: "Low", tone: "neutral" },
}

const TEAMS: Record<string, string> = {
  "endocrinology-review": "For the diabetes team.",
  "hypertension-review": "For the blood pressure team.",
}

const SHOWN = 4

function text(value: unknown): string | null {
  return typeof value === "string" && value !== "" ? value : null
}

/** One line for one piece of evidence. The shape depends on what was found. */
function evidenceLine({ details }: Evidence): string {
  const medicine = text(details.medication_name)
  const measuredAt = text(details.measured_at)
  const dose = text(details.schedule_time)
  const date = text(details.date)
  if (measuredAt && typeof details.value === "number") {
    return `${details.value} ${text(details.unit) ?? ""}, ${formatWhen(measuredAt)}`
  }
  if (medicine && Array.isArray(details.missed_schedule_times)) {
    return `${medicine}: ${details.missed_schedule_times.map((at) => formatWhen(String(at))).join("; ")}`
  }
  if (medicine && dose) {
    const reason = text(details.reported_reason)
    return `${medicine}, ${formatWhen(dose)}${reason ? `. Reason: ${reason}` : ""}`
  }
  if (date && typeof details.attempts === "number") {
    return `${formatDay(date)}: ${details.attempts} ${details.attempts === 1 ? "try" : "tries"}. ${text(details.note) ?? ""}`
  }
  if (date) return `No reading on ${formatDay(date)}`
  const visit = text(details.appointment_date)
  if (visit) return `${text(details.clinician) ?? "Visit"}, ${formatWhen(visit)}`
  return ""
}

function QuoteNote({ check }: { check: Evidence["quote_check"] }) {
  if (check === "not_found") return "The quoted words are not in the call transcript. Check with the patient."
  if (check === "no_transcript") return "No transcript came with this call, so the words cannot be checked."
  return null
}

function EvidenceRow({ evidence }: { evidence: Evidence }) {
  const line = evidenceLine(evidence)
  return (
    <li className="flex items-start justify-between gap-4 py-2.5">
      <div className="min-w-0 text-sm leading-6">
        {evidence.quote ? (
          <>
            <blockquote className="font-medium">“{evidence.quote}”</blockquote>
            <p className="text-muted">The patient's words, found in the call transcript.</p>
          </>
        ) : null}
        {line ? <p>{line}</p> : null}
        <p className="text-muted">
          <QuoteNote check={evidence.quote_check} />
        </p>
      </div>
      <BasisTag basis={evidence.basis} />
    </li>
  )
}

type ItemCardProps = {
  item: WorkItem
  pending: boolean
  onStatus: (status: ItemStatus) => void
}

function ItemCard({ item, pending, onStatus }: ItemCardProps) {
  const [open, setOpen] = useState(false)
  const shown = open ? item.evidence : item.evidence.slice(0, SHOWN)
  const team = item.evidence.map((row) => row.team && TEAMS[row.team]).find(Boolean)
  return (
    <li>
      <Card className="flex flex-col gap-4 px-5 py-5 md:px-6">
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={PRIORITY[item.priority].tone}>{PRIORITY[item.priority].label}</Badge>
            {item.status === "acknowledged" ? <Badge tone="green">Seen</Badge> : null}
          </div>
          <h3 className="text-lg font-semibold leading-snug break-words">{item.event_description}</h3>
          <p className="text-sm text-muted">
            Added {formatWhen(item.created_at)}. {team}
          </p>
        </div>
        {shown.length > 0 ? (
          <div className="border-t border-line pt-1">
            <ul className="divide-y divide-line">
              {shown.map((row) => (
                <EvidenceRow key={row.id} evidence={row} />
              ))}
            </ul>
            {item.evidence.length > SHOWN ? (
              <Button variant="ghost" size="sm" aria-expanded={open} className="-ml-3.5" onClick={() => setOpen(!open)}>
                {open ? "Show fewer" : `Show all ${item.evidence.length}`}
              </Button>
            ) : null}
          </div>
        ) : null}
        <div className="flex flex-wrap gap-2">
          {item.status === "open" ? (
            <Button variant="outline" size="sm" disabled={pending} onClick={() => onStatus("acknowledged")}>
              Mark seen
            </Button>
          ) : null}
          <Button variant="outline" size="sm" disabled={pending} onClick={() => onStatus("resolved")}>
            Resolve
          </Button>
        </div>
      </Card>
    </li>
  )
}

export function CareTeamPage() {
  const [patientId, setPatientId] = useState(PATIENTS[0].id)
  const [list, setList] = useState<WorkList | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  const run = useCallback(async (work: () => Promise<WorkList>) => {
    setPending(true)
    setError(null)
    try {
      setList(await work())
    } catch (cause) {
      setError(reasonOf(cause))
    } finally {
      setPending(false)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    setList(null)
    setError(null)
    loadWorkList(patientId)
      .then((body) => {
        if (!cancelled) setList(body)
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(reasonOf(cause))
      })
    return () => {
      cancelled = true
    }
  }, [patientId])

  function changeStatus(itemId: string, status: ItemStatus) {
    void run(async () => {
      await setItemStatus(patientId, itemId, status)
      return loadWorkList(patientId)
    })
  }

  return (
    <div className="flex w-full min-w-0 flex-col gap-8">
      <PageHeader
        title="Care team"
        lede="What needs a person, most urgent first, with the evidence behind each item."
        action={
          <Button size="sm" disabled={pending || !list} aria-busy={pending} onClick={() => void run(() => reviewChart(patientId))}>
            Check chart now
          </Button>
        }
      />

      <div className="flex max-w-xs flex-col gap-1.5">
        <Label htmlFor="care-team-patient">Patient</Label>
        <Select id="care-team-patient" value={patientId} onChange={(event) => setPatientId(event.target.value)}>
          {PATIENTS.map((patient) => (
            <option key={patient.id} value={patient.id}>
              {patient.name}
            </option>
          ))}
        </Select>
      </div>

      {error ? (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-amber-soft px-5 py-3 text-sm">
          <p>{list ? `That did not work. ${error}` : `The list could not be loaded. ${error}`}</p>
          <Button variant="outline" size="sm" disabled={pending} onClick={() => void run(() => loadWorkList(patientId))}>
            Try again
          </Button>
        </div>
      ) : null}

      <div className="grid items-start gap-8 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="flex min-w-0 flex-col gap-8">
          <section aria-labelledby="open-heading" className="flex flex-col gap-3">
            <SectionHeading id="open-heading" title={list ? `Open items (${list.items.length})` : "Open items"} />
            {list ? (
              list.items.length > 0 ? (
                <ul className="flex flex-col gap-4">
                  {list.items.map((item) => (
                    <ItemCard
                      key={item.id}
                      item={item}
                      pending={pending}
                      onStatus={(status) => changeStatus(item.id, status)}
                    />
                  ))}
                </ul>
              ) : (
                <EmptyState title="Nothing is open.">
                  Check the chart to look for missing readings, unconfirmed doses, and overdue visits.
                </EmptyState>
              )
            ) : error ? null : (
              <div role="status" aria-label="Loading items" className="flex flex-col gap-4">
                <div className="h-40 rounded-2xl bg-neutral-soft" />
                <div className="h-40 rounded-2xl bg-neutral-soft" />
              </div>
            )}
          </section>
          {list && list.resolved.length > 0 ? (
            <section aria-labelledby="resolved-heading" className="flex flex-col gap-3">
              <SectionHeading id="resolved-heading" title="Recently resolved" />
              <Card>
                <ul className="divide-y divide-line">
                  {list.resolved.map((item) => (
                    <li key={item.id} className="px-5 py-4 md:px-6">
                      <p className="break-words">{item.event_description}</p>
                      {item.resolved_at ? (
                        <p className="text-sm text-muted">Resolved {formatWhen(item.resolved_at)}</p>
                      ) : null}
                    </li>
                  ))}
                </ul>
              </Card>
            </section>
          ) : null}
        </div>
        <WatchRules
          key={patientId}
          patientId={patientId}
          onSaved={() => void run(() => reviewChart(patientId))}
        />
      </div>
    </div>
  )
}
