import { ArrowRight } from "lucide-react"
import type { ReactNode } from "react"
import { Link } from "react-router-dom"
import { PageHeader } from "@/components/layout/PageHeader"
import { SectionHeading } from "@/components/layout/SectionHeading"
import { DoseRow, doseName } from "@/components/medicine/DoseRow"
import { BasisTag, type Basis } from "@/components/ui/basis"
import { buttonClass } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import {
  calendarItems,
  DEMO_TODAY,
  demoPatient,
  latestBp,
  latestGlucose,
  missingGlucoseDays,
  glucoseReadings,
} from "@/data/demo"
import { formatClock, formatDay, formatLongDay, formatWhen } from "@/lib/dates"
import { bpSourceLabel } from "@/pages/blood-pressure/BloodPressureChart"
import { TrendCharts } from "@/pages/dashboard/TrendCharts"
import { glucoseContextLabel, glucoseSourceLabel } from "@/pages/glucose/GlucoseChart"
import { useDoseTracker } from "@/state/dose-tracker"

type FollowUp = { id: string; title: string; next: string; to: string; action: string }

const visits = calendarItems.filter(
  (item) => (item.kind === "consultation" || item.kind === "laboratory") && item.status === "upcoming",
)

function basisOf(source: string): Basis {
  return source === "manual" ? "reported" : "measured"
}

function Reading({
  to,
  label,
  value,
  unit,
  detail,
  basis,
}: {
  to: string
  label: string
  value: string
  unit: string
  detail: string
  basis: Basis
}) {
  return (
    <Link
      to={to}
      className="flex flex-col gap-3 px-5 py-5 no-underline transition-colors duration-150 hover:bg-canvas focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-sage md:px-6"
    >
      <span className="flex items-center justify-between gap-3">
        <span className="font-semibold">{label}</span>
        <BasisTag basis={basis} />
      </span>
      <span className="flex items-baseline gap-2">
        <span className="font-display text-4xl font-semibold tracking-tight tabular-nums">{value}</span>
        <span className="text-sm text-muted">{unit}</span>
      </span>
      <span className="text-sm text-muted">{detail}</span>
    </Link>
  )
}

function Panel({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="flex min-w-0 flex-col gap-3">
      <SectionHeading id={id} title={title} />
      <Card className="overflow-hidden">{children}</Card>
    </section>
  )
}

export function DashboardPage() {
  const { slots } = useDoseTracker()
  const today = slots
    .filter((slot) => slot.date === DEMO_TODAY)
    .sort((a, b) => a.time.localeCompare(b.time))
  const followUps: FollowUp[] = [
    ...today
      .filter((slot) => slot.status !== "taken")
      .map((slot) => ({
        id: slot.id,
        title: `${doseName(slot)} at ${formatClock(slot.time)} ${slot.status === "missed" ? "was missed" : "is not confirmed"}`,
        next: "The next check-in call will ask about it.",
        to: "/companion",
        action: "Check-ins",
      })),
    ...missingGlucoseDays(glucoseReadings).map((day) => ({
      id: day,
      title: `No fasting glucose on ${formatDay(day)}`,
      next: "Ask whether it was checked but not written down.",
      to: "/glucose",
      action: "Glucose",
    })),
  ]

  return (
    <div className="flex w-full min-w-0 flex-col gap-10">
      <PageHeader
        title={formatLongDay(DEMO_TODAY)}
        lede={`${demoPatient.preferredName}, ${demoPatient.city}. ${demoPatient.conditions.map((item) => item.name).join(" and ")}.`}
        action={
          <Link to="/family" className={buttonClass("default", "sm")}>
            Family update
            <ArrowRight aria-hidden="true" className="size-4" />
          </Link>
        }
      />

      <section aria-labelledby="follow-up-heading" className="rounded-2xl bg-deep text-on-deep">
        <h2 id="follow-up-heading" className="px-5 pt-5 font-display text-2xl font-semibold tracking-tight md:px-6 md:pt-6">
          {followUps.length === 0
            ? "Nothing to follow up"
            : `${followUps.length} ${followUps.length === 1 ? "thing" : "things"} to follow up`}
        </h2>
        {followUps.length === 0 ? (
          <p className="px-5 pt-2 pb-6 text-on-deep-muted md:px-6">
            Every dose today is reported taken, and no fasting reading is missing this week.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-deep-line pb-2">
            {followUps.map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-4 px-5 py-3 md:px-6">
                <div className="min-w-0">
                  <p className="font-semibold">{item.title}</p>
                  <p className="text-sm leading-6 text-on-deep-muted">{item.next}</p>
                </div>
                <Link to={item.to} className={buttonClass("onDeepOutline", "sm", "shrink-0")}>
                  {item.action}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <Panel id="medicines-heading" title="Today’s medicines">
          <ul className="divide-y divide-line">
            {today.map((slot) => (
              <li key={slot.id}>
                <DoseRow slot={slot} />
              </li>
            ))}
          </ul>
        </Panel>

        <div className="flex flex-col gap-8">
          <Panel id="readings-heading" title="Latest readings">
            <div className="divide-y divide-line">
              <Reading
                to="/glucose"
                label="Glucose"
                value={String(latestGlucose.value)}
                unit={latestGlucose.unit}
                basis={basisOf(latestGlucose.source)}
                detail={`${glucoseContextLabel(latestGlucose.context)}, ${glucoseSourceLabel(latestGlucose.source).toLowerCase()}, ${formatWhen(latestGlucose.measuredAt)}`}
              />
              <Reading
                to="/blood-pressure"
                label="Blood pressure"
                value={`${latestBp.systolic}/${latestBp.diastolic}`}
                unit={latestBp.unit}
                basis={basisOf(latestBp.source)}
                detail={`${bpSourceLabel(latestBp.source)}, ${formatWhen(latestBp.measuredAt)}`}
              />
            </div>
          </Panel>

          <Panel id="visits-heading" title="Coming up">
            {visits.length === 0 ? (
              <p className="px-5 py-5 text-sm text-muted md:px-6">No visit is on the calendar.</p>
            ) : (
              <ul className="divide-y divide-line">
                {visits.map((visit) => (
                  <li key={visit.id} className="px-5 py-4 md:px-6">
                    <p className="font-semibold">{visit.title}</p>
                    <p className="text-sm text-muted">{formatWhen(visit.start)}</p>
                    {visit.location ? <p className="text-sm text-muted">{visit.location}</p> : null}
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>

      <section className="flex min-w-0 flex-col gap-3" aria-labelledby="trends-heading">
        <SectionHeading id="trends-heading" title="Trends" />
        <TrendCharts />
      </section>
    </div>
  )
}
