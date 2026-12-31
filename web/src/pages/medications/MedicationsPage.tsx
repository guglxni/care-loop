import { Check, CircleDashed, X, type LucideIcon } from "lucide-react"
import { useState } from "react"
import { Link } from "react-router-dom"
import { PageHeader } from "@/components/layout/PageHeader"
import { SectionHeading } from "@/components/layout/SectionHeading"
import { DoseRow, doseName } from "@/components/medicine/DoseRow"
import { Card } from "@/components/ui/card"
import { DEMO_TODAY, medications, type DoseStatus } from "@/data/demo"
import { formatClock, formatDay, formatDayNumber, formatLongDay, formatWeekday } from "@/lib/dates"
import { cn } from "@/lib/utils"
import { useDoseTracker } from "@/state/dose-tracker"

const WEEK = Array.from({ length: 7 }, (_, index) => {
  const day = new Date(`${DEMO_TODAY}T00:00:00Z`)
  day.setUTCDate(day.getUTCDate() + index - 6)
  return day.toISOString().slice(0, 10)
})

const MARK: Record<DoseStatus, { icon: LucideIcon; label: string; className: string }> = {
  taken: { icon: Check, label: "Taken", className: "bg-sage-soft text-sage" },
  missed: { icon: X, label: "Missed", className: "bg-amber text-card" },
  unknown: { icon: CircleDashed, label: "Not confirmed", className: "bg-amber-soft text-amber" },
}

export function MedicationsPage() {
  const { slots } = useDoseTracker()
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const week = slots.filter((slot) => WEEK.includes(slot.date))
  const today = week.filter((slot) => slot.date === DEMO_TODAY).sort((a, b) => a.time.localeCompare(b.time))
  const rows = medications.flatMap((medicine) =>
    medicine.times
      .map((time) => ({
        id: `${medicine.id}-${time}`,
        medicine,
        time,
        slots: week.filter((slot) => slot.medicationId === medicine.id && slot.time === time),
      }))
      .filter((row) => row.slots.length > 0),
  )
  const selected = week.find((slot) => slot.id === selectedId)

  return (
    <div className="flex w-full min-w-0 flex-col gap-10">
      <PageHeader
        title="Medicines"
        lede="Mark what was taken. A mark is someone’s word, so it is saved as reported, never as measured."
      />

      <section aria-labelledby="today-heading" className="flex flex-col gap-3">
        <SectionHeading id="today-heading" title={`Today, ${formatLongDay(DEMO_TODAY)}`} />
        <Card>
          <ul className="divide-y divide-line">
            {today.map((slot) => (
              <li key={slot.id}>
                <DoseRow slot={slot} />
              </li>
            ))}
          </ul>
        </Card>
      </section>

      <section aria-labelledby="week-heading" className="flex min-w-0 flex-col gap-3">
        <SectionHeading id="week-heading" title="Last 7 days" lede="Choose a dose to correct it." />
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[38rem] text-sm">
              <caption className="sr-only">Doses by day for the last seven days</caption>
              <thead>
                <tr className="border-b border-line text-muted">
                  <th scope="col" className="px-5 py-3 text-left font-medium md:px-6">
                    Medicine
                  </th>
                  {WEEK.map((day) => (
                    <th
                      key={day}
                      scope="col"
                      className={cn("px-1 py-3 text-center font-medium", day === DEMO_TODAY && "text-ink")}
                    >
                      <span className="block text-xs">{formatWeekday(day)}</span>
                      {formatDayNumber(day)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.id} className="border-b border-line last:border-b-0">
                    <th scope="row" className="px-5 py-2 text-left font-semibold md:px-6">
                      {row.medicine.name}
                      <span className="block font-normal text-muted">{formatClock(row.time)}</span>
                    </th>
                    {WEEK.map((day) => {
                      const slot = row.slots.find((item) => item.date === day)
                      if (!slot) {
                        return (
                          <td key={day} className="text-center text-muted">
                            <span className="sr-only">Not scheduled</span>
                          </td>
                        )
                      }
                      const mark = MARK[slot.status]
                      const Icon = mark.icon
                      return (
                        <td key={day} className="px-1 py-2 text-center">
                          <button
                            type="button"
                            aria-pressed={slot.id === selectedId}
                            aria-label={`${doseName(slot)}, ${formatDay(day)}, ${formatClock(slot.time)}: ${mark.label}`}
                            onClick={() => setSelectedId(slot.id === selectedId ? null : slot.id)}
                            className={cn(
                              "inline-flex size-11 cursor-pointer items-center justify-center rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2 aria-pressed:ring-2 aria-pressed:ring-ink aria-pressed:ring-offset-2",
                              mark.className,
                            )}
                          >
                            <Icon aria-hidden="true" className="size-4" strokeWidth={2.5} />
                          </button>
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div aria-live="polite" className="border-t border-line bg-canvas">
            {selected ? (
              <DoseRow slot={selected} />
            ) : (
              <ul aria-label="Key" className="flex flex-wrap gap-x-5 gap-y-2 px-5 py-3 text-sm text-muted md:px-6">
                {Object.values(MARK).map(({ icon: Icon, label, className }) => (
                  <li key={label} className="flex items-center gap-2">
                    <span className={cn("inline-flex size-5 items-center justify-center rounded-md", className)}>
                      <Icon aria-hidden="true" className="size-3" strokeWidth={2.5} />
                    </span>
                    {label}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>
      </section>

      <section aria-labelledby="prescribed-heading" className="flex flex-col gap-3">
        <SectionHeading
          id="prescribed-heading"
          title="Prescribed"
          lede="Set by the clinic. Neither this app nor a call can change a dose."
        />
        <Card>
          <ul className="divide-y divide-line">
            {medications.map((medicine) => (
              <li
                key={medicine.id}
                className="grid gap-1 px-5 py-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.2fr)] sm:items-baseline sm:gap-6 md:px-6"
              >
                <p className="font-semibold">
                  {medicine.name} {medicine.dose}
                </p>
                <p className="text-sm text-muted">
                  {medicine.frequency}, {medicine.times.map(formatClock).join(" and ")}
                </p>
                <p className="text-sm text-muted">
                  {medicine.end
                    ? `Finished ${formatDay(medicine.end)}`
                    : `Since ${formatDay(medicine.start)}`}
                </p>
              </li>
            ))}
          </ul>
        </Card>
        <p className="text-sm text-muted">
          Prescription files are in{" "}
          <Link
            to="/reports"
            className="font-semibold text-ink underline decoration-muted underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage"
          >
            Reports
          </Link>
          .
        </p>
      </section>
    </div>
  )
}
