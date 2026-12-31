import { BasisTag } from "@/components/ui/basis"
import { Button } from "@/components/ui/button"
import { DEMO_TODAY, medications } from "@/data/demo"
import { formatClock, formatDay } from "@/lib/dates"
import { useDoseTracker, type DoseSync, type TrackedDose } from "@/state/dose-tracker"

const SYNC_TEXT: Record<DoseSync, string> = {
  saving: "Saving to the chart.",
  chart: "Saved to the chart as reported.",
  tab: "Kept in this tab only. The chart was not updated.",
}

export function doseName(slot: TrackedDose): string {
  const medicine = medications.find((item) => item.id === slot.medicationId)
  return medicine ? `${medicine.name} ${medicine.dose}` : "Scheduled medicine"
}

const STATUS_TEXT: Record<TrackedDose["status"], string> = {
  taken: "Taken",
  missed: "Missed",
  unknown: "Not confirmed",
}

/** One scheduled dose, how it is known, and the two ways to settle it. */
export function DoseRow({ slot }: { slot: TrackedDose }) {
  const { setStatus } = useDoseTracker()
  const name = doseName(slot)
  const taken = slot.status === "taken"
  const missed = slot.status === "missed"
  const when =
    slot.date === DEMO_TODAY ? formatClock(slot.time) : `${formatDay(slot.date)}, ${formatClock(slot.time)}`

  return (
    <div className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between md:px-6">
      <div className="min-w-0">
        <p className="text-sm text-muted">{when}</p>
        <p className="font-semibold text-ink">{name}</p>
        <div className="mt-1.5 flex flex-wrap items-center gap-2 text-sm">
          <BasisTag basis={slot.status === "unknown" ? "unconfirmed" : "reported"} />
          <span>{STATUS_TEXT[slot.status]}</span>
        </div>
        <p role="status" className="text-sm text-muted">
          {slot.sync ? SYNC_TEXT[slot.sync] : ""}
        </p>
      </div>
      <div role="group" aria-label={`${name}, ${when}`} className="flex shrink-0 gap-2">
        <Button
          size="sm"
          variant={taken ? "default" : "outline"}
          aria-pressed={taken}
          onClick={() => setStatus(slot.id, "taken")}
        >
          Taken
        </Button>
        <Button
          size="sm"
          variant="outline"
          aria-pressed={missed}
          className={missed ? "border-amber bg-amber-soft text-amber hover:bg-amber-soft" : undefined}
          onClick={() => setStatus(slot.id, "missed")}
        >
          Not taken
        </Button>
      </div>
    </div>
  )
}
