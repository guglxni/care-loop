import { useCallback, useEffect, useState } from "react"
import { SectionHeading } from "@/components/layout/SectionHeading"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { reasonOf } from "@/lib/api"
import { loadGlucoseSummary, type GlucoseRanges, type GlucoseSummaryData } from "@/lib/careTeam"
import { cn } from "@/lib/utils"

type Sensor = NonNullable<GlucoseSummaryData["sensor"]>
type Meter = NonNullable<GlucoseSummaryData["meter"]>

const RANGES: { key: keyof GlucoseRanges; label: string; className: string }[] = [
  { key: "very_low", label: "Below 54", className: "bg-amber" },
  { key: "low", label: "54 to 69", className: "bg-amber/50" },
  { key: "in_range", label: "70 to 180", className: "bg-sage" },
  { key: "high", label: "181 to 250", className: "bg-calm/50" },
  { key: "very_high", label: "Above 250", className: "bg-calm" },
]

function SensorCard({ sensor, days }: { sensor: Sensor; days: number }) {
  const ranges = sensor.ranges
  return (
    <Card className="flex flex-col gap-4 px-5 py-5 md:px-6">
      <div>
        <h3 className="text-sm font-medium text-muted">Sensor</h3>
        <p className="mt-1 font-display text-3xl font-semibold tracking-tight tabular-nums">
          {ranges ? `${ranges.in_range}%` : sensor.count}{" "}
          <span className="text-base font-medium tracking-normal">
            {ranges ? "in range" : sensor.count === 1 ? "reading" : "readings"}
          </span>
        </p>
      </div>
      {ranges ? (
        <>
          <div aria-hidden="true" className="flex h-3 gap-0.5 overflow-hidden rounded-full">
            {RANGES.filter((range) => ranges[range.key] > 0).map((range) => (
              <span key={range.key} className={range.className} style={{ width: `${ranges[range.key]}%` }} />
            ))}
          </div>
          <dl className="flex flex-wrap gap-x-5 gap-y-2 text-sm">
            {RANGES.map((range) => (
              <div key={range.key} className="flex items-center gap-2">
                <span aria-hidden="true" className={cn("size-2.5 rounded-full", range.className)} />
                <dt className="text-muted">{range.label}</dt>
                <dd className="font-semibold tabular-nums">{ranges[range.key]}%</dd>
              </div>
            ))}
          </dl>
        </>
      ) : null}
      <p className="text-sm leading-6 text-muted">
        {sensor.enough_data
          ? `Estimated A1C ${sensor.estimated_a1c_percent}%. It is not a lab result.`
          : `The sensor covered ${sensor.coverage_percent}% of ${days} days. Time in range needs at least ${sensor.minimum_coverage_percent}%, so it is not shown.`}
        {sensor.synthetic ? " These sensor readings are made up for the demo." : ""}
      </p>
    </Card>
  )
}

function MeterCard({ meter }: { meter: Meter }) {
  const rows = [
    { label: "Below 70", value: meter.below_70 },
    { label: "70 to 180", value: meter.in_range },
    { label: "Above 180", value: meter.above_180 },
  ]
  return (
    <Card className="flex flex-col gap-4 px-5 py-5 md:px-6">
      <div>
        <h3 className="text-sm font-medium text-muted">Finger-stick and typed in</h3>
        <p className="mt-1 font-display text-3xl font-semibold tracking-tight tabular-nums">
          {meter.count} <span className="text-base font-medium tracking-normal">readings</span>
        </p>
      </div>
      <dl className="grid grid-cols-3 gap-3 text-sm">
        {rows.map((row) => (
          <div key={row.label}>
            <dt className="text-muted">{row.label}</dt>
            <dd className="text-lg font-semibold tabular-nums">{row.value}</dd>
          </div>
        ))}
      </dl>
      <p className="text-sm leading-6 text-muted">
        From {meter.lowest_mg_dl} to {meter.highest_mg_dl} mg/dL. These are single moments, so they do not show time in
        range.
      </p>
    </Card>
  )
}

export function GlucoseSummary() {
  const [data, setData] = useState<GlucoseSummaryData | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      setData(await loadGlucoseSummary())
    } catch (cause) {
      setError(reasonOf(cause))
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  return (
    <section aria-labelledby="glucose-summary-heading" className="flex flex-col gap-3">
      <SectionHeading
        id="glucose-summary-heading"
        title="Last 14 days"
        lede="From the saved chart, in mg/dL. Sensor and finger-stick readings are never mixed."
      />
      {error ? (
        <Card className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 md:px-6">
          <p role="alert" className="text-sm">
            The summary could not be loaded. {error}
          </p>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            Try again
          </Button>
        </Card>
      ) : !data ? (
        <div role="status" aria-label="Loading the glucose summary" className="h-48 rounded-2xl bg-neutral-soft" />
      ) : !data.sensor && !data.meter ? (
        <p className="text-sm text-muted">No glucose reading was saved in these 14 days.</p>
      ) : (
        <div className="grid items-start gap-4 md:grid-cols-2">
          {data.sensor ? <SensorCard sensor={data.sensor} days={data.days} /> : null}
          {data.meter ? <MeterCard meter={data.meter} /> : null}
        </div>
      )}
    </section>
  )
}
