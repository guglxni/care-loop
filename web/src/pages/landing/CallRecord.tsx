import { useState } from "react"
import { BasisTag, type Basis } from "@/components/ui/basis"
import { cn } from "@/lib/utils"

type RecordId = "morning" | "evening" | "glucose" | "telmisartan"

const TURNS: { speaker: "Care Loop" | "Meera"; text: string; records?: RecordId[] }[] = [
  { speaker: "Care Loop", text: "Good evening, Meera. Did you take your metformin today?" },
  { speaker: "Meera", text: "This morning, yes.", records: ["morning"] },
  { speaker: "Meera", text: "Not tonight’s. I’m at my sister’s and I left it at home.", records: ["evening"] },
  { speaker: "Care Loop", text: "Thank you for telling me. And your sugar this morning?" },
  { speaker: "Meera", text: "I checked. It’s in the meter.", records: ["glucose"] },
]

const RECORDS: { id: RecordId; label: string; value: string; basis: Basis; why: string }[] = [
  {
    id: "morning",
    label: "Metformin, 8:00 am",
    value: "Taken",
    basis: "reported",
    why: "Meera said so. That is useful, and it is not proof.",
  },
  {
    id: "evening",
    label: "Metformin, 8:00 pm",
    value: "Missed: left at home",
    basis: "reported",
    why: "Goes to the family as a follow-up, with the reason kept for the care team.",
  },
  {
    id: "glucose",
    label: "Glucose, 7:20 am",
    value: "125 mg/dL",
    basis: "measured",
    why: "The number comes from the glucometer, not from the conversation.",
  },
  {
    id: "telmisartan",
    label: "Telmisartan, 8:00 am",
    value: "Not confirmed",
    basis: "unconfirmed",
    why: "It never came up on the call. Care Loop says so instead of assuming.",
  },
]

/** A sample call beside the record it leaves. Choosing either side shows its other half. */
export function CallRecord() {
  const [active, setActive] = useState<RecordId>("evening")

  return (
    <figure className="overflow-hidden rounded-2xl bg-card text-ink shadow-raised">
      <div className="grid md:grid-cols-2">
        <div className="border-b border-line px-5 py-6 md:border-r md:border-b-0 md:px-7">
          <h2 className="text-sm font-semibold text-muted">What was said</h2>
          <ol className="mt-4 flex flex-col gap-2.5">
            {TURNS.map((turn) => {
              const record = turn.records?.[0]
              if (!record) {
                return (
                  <li key={turn.text} className="max-w-[85%] text-sm leading-6 text-muted">
                    <span className="sr-only">{turn.speaker}: </span>
                    {turn.text}
                  </li>
                )
              }
              const selected = active === record
              return (
                <li key={turn.text} className="flex justify-end">
                  <button
                    type="button"
                    aria-pressed={selected}
                    onClick={() => setActive(record)}
                    className={cn(
                      "min-h-11 max-w-[85%] cursor-pointer rounded-2xl rounded-br-sm px-4 py-2.5 text-left leading-6 font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2",
                      selected ? "bg-deep text-on-deep" : "bg-neutral-soft text-ink hover:bg-sage-soft",
                    )}
                  >
                    <span className="sr-only">{turn.speaker}: </span>
                    {turn.text}
                  </button>
                </li>
              )
            })}
          </ol>
        </div>

        <div className="px-2 py-6 md:px-4">
          <h2 className="px-3 text-sm font-semibold text-muted">What the record says</h2>
          <ul className="mt-3 flex flex-col gap-1">
            {RECORDS.map((record) => {
              const selected = active === record.id
              return (
                <li key={record.id}>
                  <button
                    type="button"
                    aria-pressed={selected}
                    onClick={() => setActive(record.id)}
                    className={cn(
                      "w-full cursor-pointer rounded-xl px-3 py-3 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-sage",
                      selected ? "bg-neutral-soft" : "hover:bg-canvas",
                    )}
                  >
                    <span className="flex items-center justify-between gap-3">
                      <span className="min-w-0">
                        <span className="block text-sm text-muted">{record.label}</span>
                        <span className="block font-semibold">{record.value}</span>
                      </span>
                      <BasisTag basis={record.basis} />
                    </span>
                    {selected ? (
                      <span className="settle-in mt-2 block text-sm leading-6 text-ink">{record.why}</span>
                    ) : null}
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
      </div>
      <figcaption className="border-t border-line bg-canvas px-5 py-3 text-sm text-muted md:px-7">
        Sample call with a fictional patient. Choose a reply or a record to see how they connect.
      </figcaption>
    </figure>
  )
}
