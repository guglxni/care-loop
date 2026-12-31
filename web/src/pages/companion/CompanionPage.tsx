import { Link } from "react-router-dom"
import { CallSchedule } from "@/components/calls/CallSchedule"
import { EmptyState } from "@/components/layout/EmptyState"
import { PageHeader } from "@/components/layout/PageHeader"
import { SectionHeading } from "@/components/layout/SectionHeading"
import { doseName } from "@/components/medicine/DoseRow"
import { Badge } from "@/components/ui/badge"
import { BasisTag } from "@/components/ui/basis"
import { buttonClass } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { calls, DEMO_TODAY, demoPatient, nextConsultation } from "@/data/demo"
import { formatClock, formatDay, formatWhen } from "@/lib/dates"
import { useDoseTracker } from "@/state/dose-tracker"

const recentCalls = [...calls].sort((a, b) => b.at.localeCompare(a.at))

export function CompanionPage() {
  const { slots, queuedCheckIns } = useDoseTracker()
  const queued = new Set(queuedCheckIns.map((item) => item.slotId))
  const topics = slots.filter(
    (slot) => queued.has(slot.id) || (slot.date === DEMO_TODAY && slot.status !== "taken"),
  )

  return (
    <div className="flex w-full min-w-0 flex-col gap-10">
      <PageHeader
        title="Check-ins"
        lede={`${demoPatient.preferredName} answers a normal phone call. The chart decides what it is about.`}
        action={
          <Link to="/demo" className={buttonClass("outline", "sm")}>
            Call console
          </Link>
        }
      />

      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-10">
          <section aria-labelledby="next-heading" className="flex flex-col gap-3">
            <SectionHeading id="next-heading" title="The next call will ask about" />
            <Card>
              <ul className="divide-y divide-line">
                {topics.map((slot) => (
                  <li key={slot.id} className="flex items-center justify-between gap-4 px-5 py-4 md:px-6">
                    <div>
                      <p className="font-semibold">{doseName(slot)}</p>
                      <p className="text-sm text-muted">
                        {formatDay(slot.date)}, {formatClock(slot.time)}
                        {slot.status === "missed" ? ", reported missed" : ""}
                      </p>
                    </div>
                    <BasisTag basis={slot.status === "unknown" ? "unconfirmed" : "reported"} />
                  </li>
                ))}
                <li className="px-5 py-4 md:px-6">
                  <p className="font-semibold">Sugar checks</p>
                  <p className="text-sm text-muted">Whether there is a reading that is not on the chart yet.</p>
                </li>
                {nextConsultation ? (
                  <li className="px-5 py-4 md:px-6">
                    <p className="font-semibold">The next consultation</p>
                    <p className="text-sm text-muted">{formatWhen(nextConsultation.start)}</p>
                  </li>
                ) : null}
              </ul>
            </Card>
          </section>

          <CallSchedule />

          <section aria-labelledby="past-heading" className="flex flex-col gap-3">
            <SectionHeading id="past-heading" title="Past calls" lede="Sample notes. No real call was placed." />
            {recentCalls.length === 0 ? (
              <EmptyState title="No calls yet.">Notes from finished calls will be listed here.</EmptyState>
            ) : (
              <ol className="ml-1.5 flex flex-col gap-8 border-l-2 border-line pl-6">
                {recentCalls.map((call) => (
                  <li key={call.id} className="relative">
                    <span
                      aria-hidden="true"
                      className="absolute top-1.5 -left-[1.95rem] size-3 rounded-full bg-sage ring-4 ring-canvas"
                    />
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <h3 className="font-semibold">{formatWhen(call.at)}</h3>
                      <Badge tone={call.status === "completed" ? "green" : "neutral"}>
                        {call.status === "completed" ? "Completed" : call.status}
                      </Badge>
                      <span className="text-sm text-muted">
                        {call.durationMin} min, {call.language}
                      </span>
                    </div>
                    <p className="mt-2 max-w-prose leading-7">{call.summary}</p>
                    {call.followUps.length > 0 ? (
                      <ul className="mt-2 flex flex-col gap-1">
                        {call.followUps.map((item) => (
                          <li key={item} className="text-sm leading-6">
                            <span className="font-semibold">Follow up: </span>
                            {item}
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </li>
                ))}
              </ol>
            )}
          </section>
        </div>

        <aside aria-labelledby="about-heading" className="flex flex-col gap-3 text-sm leading-6 text-muted">
          <h2 id="about-heading" className="font-display text-lg font-semibold text-ink">
            On every call
          </h2>
          <p>The clinic places the call. Nobody has to install an app or press a button.</p>
          <p>The caller is not a clinician. It will not diagnose, give advice, or change a dose.</p>
          <p>If something sounds urgent, it says to get help now and tells the care team.</p>
          <p>
            To call in instead, the line is{" "}
            <a
              href="tel:+14235838428"
              className="font-semibold text-ink underline decoration-muted underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage"
            >
              +1 423 583 8428
            </a>
            .
          </p>
        </aside>
      </div>
    </div>
  )
}
