import { useCallback, useEffect, useState } from "react"
import { SectionHeading } from "@/components/layout/SectionHeading"
import { Badge, type BadgeTone } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Input, Label } from "@/components/ui/field"
import { reasonOf } from "@/lib/api"
import {
  loadCallPlans,
  saveCallPlan,
  type CallPlan,
  type CallPlans,
  type CallType,
  type PlannedCall,
} from "@/lib/careTeam"
import { formatClock, formatWhen } from "@/lib/dates"
import { cn } from "@/lib/utils"

const DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

const KINDS: { type: CallType; title: string; detail: string; earliest: string | null; preset: CallPlan }[] = [
  {
    type: "medication_adherence",
    title: "Evening medicine call",
    detail: "Placed only when an evening dose is still unconfirmed.",
    earliest: "17:00",
    preset: { call_type: "medication_adherence", local_time: "20:30", weekdays: DAYS, active: false },
  },
  {
    type: "weekly_checkin",
    title: "Weekly check-in",
    detail: "Readings, symptoms, and the next visit.",
    earliest: null,
    preset: { call_type: "weekly_checkin", local_time: "10:00", weekdays: ["monday"], active: false },
  },
]

const STATUS: Record<PlannedCall["status"], { label: string; tone: BadgeTone }> = {
  pending: { label: "Waiting", tone: "neutral" },
  dialing: { label: "Dialing", tone: "neutral" },
  placed: { label: "Placed", tone: "blue" },
  answered: { label: "Answered", tone: "green" },
  not_reached: { label: "Not reached", tone: "amber" },
  skipped: { label: "Skipped", tone: "neutral" },
}

type PlanRowProps = {
  kind: (typeof KINDS)[number]
  data: CallPlans
  onSaved: (plans: CallPlans) => void
}

function PlanRow({ kind, data, onSaved }: PlanRowProps) {
  const stored = data.plans.find((plan) => plan.call_type === kind.type)
  const [draft, setDraft] = useState<CallPlan>(stored ?? kind.preset)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const active = stored?.active ?? false
  const timeId = `call-time-${kind.type}`
  const changed =
    active && (draft.local_time !== stored?.local_time || draft.weekdays.join() !== stored.weekdays.join())

  async function save(nextActive: boolean) {
    setPending(true)
    setError(null)
    try {
      onSaved(await saveCallPlan({ ...draft, active: nextActive }))
    } catch (cause) {
      setError(`The plan was not saved. ${reasonOf(cause)}`)
    } finally {
      setPending(false)
    }
  }

  function toggleDay(day: string) {
    setDraft((current) => ({
      ...current,
      weekdays: DAYS.filter((item) => (item === day) !== current.weekdays.includes(item)),
    }))
  }

  return (
    <li className="flex flex-col gap-4 px-5 py-5 md:px-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h3 className="font-semibold">{kind.title}</h3>
          <p className="text-sm text-muted">{kind.detail}</p>
        </div>
        <Badge tone={active ? "green" : "neutral"}>{active ? "On" : "Off"}</Badge>
      </div>
      <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={timeId}>Time (India)</Label>
          <Input
            id={timeId}
            type="time"
            className="w-36"
            min={kind.earliest ?? data.hours.from}
            max={data.hours.until}
            value={draft.local_time}
            onChange={(event) => {
              const local_time = event.target.value
              setDraft((current) => ({ ...current, local_time }))
            }}
          />
        </div>
        <fieldset className="min-w-0">
          <legend className="mb-1.5 text-sm font-medium">Days</legend>
          <div className="flex flex-wrap gap-1.5">
            {DAYS.map((day) => {
              const on = draft.weekdays.includes(day)
              return (
                <button
                  key={day}
                  type="button"
                  aria-pressed={on}
                  aria-label={day[0].toUpperCase() + day.slice(1)}
                  onClick={() => toggleDay(day)}
                  className={cn(
                    "size-11 cursor-pointer rounded-full border text-sm font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2",
                    on ? "border-sage bg-sage text-card" : "border-line bg-card text-muted hover:border-muted",
                  )}
                >
                  {day.slice(0, 2).replace(/^./, (letter) => letter.toUpperCase())}
                </button>
              )
            })}
          </div>
        </fieldset>
      </div>
      <div className="flex flex-wrap gap-2">
        {active ? (
          <>
            {changed ? (
              <Button size="sm" disabled={pending} onClick={() => void save(true)}>
                Save changes
              </Button>
            ) : null}
            <Button variant="outline" size="sm" disabled={pending} onClick={() => void save(false)}>
              Turn off
            </Button>
          </>
        ) : (
          <Button size="sm" disabled={pending || !data.consent} onClick={() => void save(true)}>
            Turn on
          </Button>
        )}
      </div>
      {error ? (
        <p role="alert" className="text-sm text-amber">
          {error}
        </p>
      ) : null}
    </li>
  )
}

export function CallSchedule() {
  const [data, setData] = useState<CallPlans | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      setData(await loadCallPlans())
    } catch (cause) {
      setError(reasonOf(cause))
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  return (
    <section aria-labelledby="schedule-heading" className="flex flex-col gap-3">
      <SectionHeading
        id="schedule-heading"
        title="Call schedule"
        lede={
          data
            ? `Calls go out between ${formatClock(data.hours.from)} and ${formatClock(data.hours.until)}. An unanswered call is tried up to ${data.max_attempts} times, then goes to the care team. It is never counted as a missed dose.`
            : undefined
        }
      />
      {error ? (
        <Card className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 md:px-6">
          <p role="alert" className="text-sm">
            The schedule could not be loaded. {error}
          </p>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            Try again
          </Button>
        </Card>
      ) : data ? (
        <>
          {!data.consent ? (
            <p className="rounded-2xl bg-amber-soft px-5 py-3 text-sm leading-6">
              Consent to calls is not on this chart, so calls cannot be turned on. An onboarding call records it.
            </p>
          ) : !data.enabled ? (
            <p className="rounded-2xl bg-amber-soft px-5 py-3 text-sm leading-6">
              Automatic dialing is off on this server. Plans are saved, but no call is placed.
            </p>
          ) : null}
          <Card>
            <ul className="divide-y divide-line">
              {KINDS.map((kind) => (
                <PlanRow key={kind.type} kind={kind} data={data} onSaved={setData} />
              ))}
            </ul>
          </Card>
          {data.recent.length > 0 ? (
            <Card>
              <h3 className="px-5 pt-5 font-semibold md:px-6">Planned calls</h3>
              <ul className="divide-y divide-line">
                {data.recent.map((call) => (
                  <li key={call.id} className="flex items-start justify-between gap-4 px-5 py-4 md:px-6">
                    <div>
                      <p className="font-medium">{formatWhen(call.due_at)}</p>
                      <p className="text-sm text-muted">
                        {KINDS.find((kind) => kind.type === call.call_type)?.title}
                        {call.note ? `. ${call.note}` : ""}
                      </p>
                    </div>
                    <Badge tone={STATUS[call.status].tone}>{STATUS[call.status].label}</Badge>
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}
        </>
      ) : (
        <div role="status" aria-label="Loading the call schedule" className="h-64 rounded-2xl bg-neutral-soft" />
      )}
    </section>
  )
}
