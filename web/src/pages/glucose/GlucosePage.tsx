import { useMemo, useState, type FormEvent } from "react";
import { GlucoseSummary } from "@/components/glucose/GlucoseSummary";
import { BasisTag } from "@/components/ui/basis";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/field";
import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { SectionHeading } from "@/components/layout/SectionHeading";
import {
  glucoseReadings,
  glucoseSchedule,
  missingGlucoseDays,
  type GlucoseContext,
  type GlucoseSource,
} from "@/data/demo";
import { formatDay, formatWhen } from "@/lib/dates";
import { GlucoseChart, glucoseContextLabel, glucoseSourceLabel, type GlucosePoint } from "./GlucoseChart";

const CONTEXTS: { value: GlucoseContext; label: string }[] = [
  { value: "fasting", label: "Fasting" },
  { value: "post_meal", label: "Post-meal" },
  { value: "other", label: "Other" },
];

const SOURCES: { value: GlucoseSource; label: string }[] = [
  { value: "manual", label: "Manual" },
  { value: "cgm", label: "CGM" },
  { value: "glucometer", label: "Glucometer" },
];

type GlucoseEntry = GlucosePoint & { id: string };

function localId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return `glucose-${crypto.randomUUID()}`;
  }
  return `glucose-${Date.now()}`;
}

function toKolkataIso(localValue: string): string {
  const withSeconds = localValue.length === 16 ? `${localValue}:00` : localValue;
  return `${withSeconds}+05:30`;
}

export function GlucosePage() {
  const [readings, setReadings] = useState<GlucoseEntry[]>(() =>
    glucoseReadings
      .map((reading) => ({
        id: String(reading.id),
        measuredAt: reading.measuredAt,
        value: reading.value,
        unit: reading.unit,
        context: reading.context,
        source: reading.source,
      }))
      .sort((a, b) => (a.measuredAt < b.measuredAt ? 1 : a.measuredAt > b.measuredAt ? -1 : 0)),
  );
  const [value, setValue] = useState("");
  const [context, setContext] = useState<GlucoseContext>("fasting");
  const [source, setSource] = useState<GlucoseSource>("glucometer");
  const [measuredAt, setMeasuredAt] = useState("");
  const [sourceFilter, setSourceFilter] = useState<GlucoseSource | "all">("all");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const filtered = useMemo(
    () => (sourceFilter === "all" ? readings : readings.filter((reading) => reading.source === sourceFilter)),
    [readings, sourceFilter],
  );
  const gapDays = useMemo(() => [...missingGlucoseDays(readings)].sort((a, b) => a.localeCompare(b)), [readings]);

  const valuePresent = value.trim() !== "" && Number.isFinite(Number(value.trim()));
  const valueInvalid = error !== null && !valuePresent;
  const timeInvalid = error !== null && measuredAt.trim() === "";

  function clearStatus() {
    setError(null);
    setSaved(false);
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = value.trim();
    const parsed = Number(trimmed);
    const valueOk = trimmed !== "" && Number.isFinite(parsed);
    const timeOk = measuredAt.trim() !== "";
    if (!valueOk && !timeOk) {
      setSaved(false);
      setError("Enter a numeric glucose value and the time of the reading.");
      return;
    }
    if (!valueOk) {
      setSaved(false);
      setError("Enter a numeric glucose value.");
      return;
    }
    if (!timeOk) {
      setSaved(false);
      setError("Enter the time of the reading.");
      return;
    }

    const entry: GlucoseEntry = {
      id: localId(),
      measuredAt: toKolkataIso(measuredAt),
      value: parsed,
      unit: "mg/dL",
      context,
      source,
    };
    setReadings((current) => [entry, ...current]);
    setValue("");
    setMeasuredAt("");
    setSourceFilter("all");
    setError(null);
    setSaved(true);
  }

  return (
    <div className="flex w-full min-w-0 flex-col gap-8 text-ink">
      <PageHeader
        title="Glucose"
        lede="Every reading keeps its time and source. Typed-in values count as reported, not measured."
      />

      <GlucoseSummary />

      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_19rem]">
        <section className="flex min-w-0 flex-col gap-4" aria-labelledby="glucose-readings-heading">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
            <SectionHeading
              id="glucose-readings-heading"
              title="Readings"
              lede={`${filtered.length} of ${readings.length} shown.`}
            />
            <div className="flex w-full flex-col gap-1.5 sm:w-56">
              <Label htmlFor="glucose-source-filter">Source</Label>
              <Select
                id="glucose-source-filter"
                value={sourceFilter}
                onChange={(event) => setSourceFilter(event.target.value as GlucoseSource | "all")}
              >
                <option value="all">All sources</option>
                {SOURCES.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <Card className="min-w-0">
            <CardHeader>
              <CardTitle>Over time</CardTitle>
            </CardHeader>
            <CardContent>
              <GlucoseChart
                readings={filtered}
                emptyLabel={
                  readings.length === 0 ? "No glucose readings to plot." : "No readings match this filter."
                }
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>History</CardTitle>
            </CardHeader>
            <CardContent>
              {filtered.length === 0 ? (
                <EmptyState
                  title={readings.length === 0 ? "No glucose readings in this demo." : "No readings match this filter."}
                >
                  {readings.length === 0
                    ? "A reading you save appears here with its time, unit, and source."
                    : "Choose another source to see time, unit, and source for those readings."}
                </EmptyState>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[32rem] text-left text-sm">
                    <caption className="sr-only">Glucose history</caption>
                    <thead>
                      <tr className="border-b border-line text-sm text-muted">
                        <th scope="col" className="pb-3 pr-4 font-medium">
                          Time
                        </th>
                        <th scope="col" className="pb-3 pr-4 font-medium">
                          Value
                        </th>
                        <th scope="col" className="pb-3 pr-4 font-medium">
                          Context
                        </th>
                        <th scope="col" className="pb-3 font-medium">
                          Source
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {filtered.map((reading) => (
                        <tr
                          key={reading.id}
                          className="border-b border-line last:border-b-0 hover:bg-neutral-soft"
                        >
                          <td className="py-3 pr-4">{formatWhen(reading.measuredAt)}</td>
                          <td className="py-3 pr-4 font-medium tabular-nums">
                            {reading.value} {reading.unit}
                          </td>
                          <td className="py-3 pr-4">{glucoseContextLabel(reading.context)}</td>
                          <td className="py-3">
                            <span className="flex flex-wrap items-center gap-2">
                              <BasisTag basis={reading.source === "manual" ? "reported" : "measured"} />
                              {glucoseSourceLabel(reading.source)}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </section>

        <div className="flex flex-col gap-8">
        <Card>
          <CardHeader>
            <CardTitle>Add a reading</CardTitle>
            <CardDescription>Kept in this tab only.</CardDescription>
          </CardHeader>
          <CardContent>
            <form noValidate onSubmit={onSubmit}>
              <fieldset className="grid grid-cols-1 gap-4 border-0 p-0 sm:grid-cols-2 lg:grid-cols-1">
                <legend className="sr-only">New glucose reading</legend>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="glucose-value">Value (mg/dL)</Label>
                  <Input
                    id="glucose-value"
                    name="value"
                    type="number"
                    inputMode="decimal"
                    step="any"
                    autoComplete="off"
                    value={value}
                    aria-invalid={valueInvalid || undefined}
                    aria-describedby={valueInvalid ? "glucose-form-error" : undefined}
                    onChange={(event) => {
                      setValue(event.target.value);
                      clearStatus();
                    }}
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="glucose-context">Context</Label>
                  <Select
                    id="glucose-context"
                    name="context"
                    value={context}
                    onChange={(event) => {
                      setContext(event.target.value as GlucoseContext);
                      clearStatus();
                    }}
                  >
                    {CONTEXTS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="glucose-source">Source</Label>
                  <Select
                    id="glucose-source"
                    name="source"
                    value={source}
                    onChange={(event) => {
                      setSource(event.target.value as GlucoseSource);
                      clearStatus();
                    }}
                  >
                    {SOURCES.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="glucose-measured-at">Time (India)</Label>
                  <Input
                    id="glucose-measured-at"
                    name="measured_at"
                    type="datetime-local"
                    step={60}
                    value={measuredAt}
                    aria-invalid={timeInvalid || undefined}
                    aria-describedby={timeInvalid ? "glucose-form-error" : undefined}
                    onChange={(event) => {
                      setMeasuredAt(event.target.value);
                      clearStatus();
                    }}
                  />
                </div>
                {error ? (
                  <p id="glucose-form-error" role="alert" className="text-sm text-amber">
                    {error}
                  </p>
                ) : null}
                {saved ? (
                  <p id="glucose-form-status" role="status" className="text-sm text-sage">
                    Added to this tab.
                  </p>
                ) : null}
                <div>
                  <Button type="submit">Add reading</Button>
                </div>
              </fieldset>
            </form>
          </CardContent>
        </Card>
        <section aria-labelledby="gaps-heading" className="flex flex-col gap-2">
          <h2 id="gaps-heading" className="font-display text-lg font-semibold">
            Missing fasting readings
          </h2>
          {gapDays.length === 0 ? (
            <p className="text-sm leading-6 text-muted">None in the last 7 days.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {gapDays.map((day) => (
                <li key={day} className="flex items-center justify-between gap-3 text-sm">
                  <span className="font-semibold">{formatDay(day)}</span>
                  <BasisTag basis="unconfirmed" />
                </li>
              ))}
            </ul>
          )}
          {glucoseSchedule.map((slot) => (
            <p key={slot.context} className="text-sm leading-6 text-muted">
              {slot.expectation}
            </p>
          ))}
        </section>
        </div>
      </div>

    </div>
  );
}

export default GlucosePage;
