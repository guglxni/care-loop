import { Play, SkipForward } from "lucide-react"
import { useEffect, useState } from "react"
import { BasisTag } from "@/components/ui/basis"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import type { RingPart } from "@/pages/landing/loop/ring"

export type RecordId = "morning" | "evening" | "glucose" | "telmisartan"

const TURNS: { speaker: "Care Loop" | "Meera"; text: string; record?: RecordId }[] = [
  { speaker: "Care Loop", text: "Good evening, Meera. Did you take your metformin today?" },
  { speaker: "Meera", text: "This morning, yes.", record: "morning" },
  { speaker: "Meera", text: "Not tonight’s. I’m at my sister’s and I left it at home.", record: "evening" },
  { speaker: "Care Loop", text: "Thank you for telling me. And your sugar this morning?" },
  { speaker: "Meera", text: "I checked. It’s in the meter.", record: "glucose" },
]

const RECORDS: { id: RecordId; label: string; value: string; basis: RingPart; why: string }[] = [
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

/** The record that best shows each label. */
export const RECORD_FOR: Record<RingPart, RecordId> = {
  measured: "glucose",
  reported: "evening",
  unconfirmed: "telmisartan",
}

/*
 * Playing the call:
 *    0 ms   the replies clear, and every fact goes back to unconfirmed
 *  400 ms   the first line is spoken
 *    then   one line at a time, held for as long as it takes to read;
 *           a reply lands on the record as it is spoken
 *     end   the one fact that never came up is still unconfirmed
 */
const TIMING = { start: 400, line: 700, letter: 22 }

/** A sample call beside the record it leaves. Choosing either side shows its other half. */
export function CallRecord({
  active,
  onActive,
  onSpeak,
}: {
  active: RecordId | null
  onActive: (id: RecordId | null, basis: RingPart) => void
  onSpeak: () => void
}) {
  /** How many lines have been spoken, while the call plays. */
  const [spoken, setSpoken] = useState<number | null>(null)
  const playing = spoken !== null

  function choose(id: RecordId) {
    const record = RECORDS.find((item) => item.id === id)
    if (record) onActive(id, record.basis)
  }

  function select(id: RecordId) {
    setSpoken(null)
    choose(id)
  }

  function play() {
    onActive(null, "unconfirmed")
    setSpoken(0)
  }

  useEffect(() => {
    if (spoken === null) return
    const last = TURNS[spoken - 1]
    const wait = last ? TIMING.line + last.text.length * TIMING.letter : TIMING.start
    const timer = window.setTimeout(() => {
      const next = TURNS[spoken]
      if (!next) {
        select("telmisartan")
        return
      }
      if (next.record) {
        choose(next.record)
        onSpeak()
      }
      setSpoken(spoken + 1)
    }, wait)
    return () => window.clearTimeout(timer)
    // The timer belongs to the line on screen. New callbacks must not restart it.
  }, [spoken])

  /** While the call plays, a fact is known only once its reply has been spoken. */
  function isKnown(id: RecordId): boolean {
    return spoken === null || TURNS.slice(0, spoken).some((turn) => turn.record === id)
  }

  return (
    <figure className="overflow-hidden rounded-2xl bg-card text-ink shadow-raised">
      <div className="grid md:grid-cols-2">
        <div className="border-b border-line px-5 py-6 md:border-r md:border-b-0 md:px-7">
          <div className="flex min-h-10 items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-muted">What was said</h2>
            <Button
              variant="outline"
              size="sm"
              className="shrink-0"
              onClick={() => (playing ? select("telmisartan") : play())}
            >
              {playing ? (
                <SkipForward aria-hidden="true" className="size-4" />
              ) : (
                <Play aria-hidden="true" className="size-4" />
              )}
              {playing ? "Skip to the end" : "Play the call"}
            </Button>
          </div>
          <ol className="mt-4 flex flex-col gap-2.5">
            {TURNS.map((turn, index) => {
              const heard = spoken === null || index < spoken
              const arrival = playing && (heard ? "settle-in" : "invisible")
              const record = turn.record
              if (!record) {
                return (
                  <li key={turn.text} className={cn("max-w-[85%] text-sm leading-6 text-muted", arrival)}>
                    <span className="sr-only">{turn.speaker}: </span>
                    {turn.text}
                  </li>
                )
              }
              const selected = active === record
              return (
                <li key={turn.text} className={cn("flex justify-end", arrival)}>
                  <button
                    type="button"
                    aria-pressed={selected}
                    onClick={() => select(record)}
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
          <h2 className="flex min-h-10 items-center px-3 text-sm font-semibold text-muted">What the record says</h2>
          <ul className="mt-3 flex flex-col gap-1">
            {RECORDS.map((record) => {
              const selected = active === record.id
              const known = isKnown(record.id)
              return (
                <li key={record.id}>
                  <button
                    type="button"
                    aria-pressed={selected}
                    onClick={() => select(record.id)}
                    className={cn(
                      "w-full cursor-pointer rounded-xl px-3 py-3 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-sage",
                      selected ? "bg-neutral-soft" : "hover:bg-canvas",
                    )}
                  >
                    <span className="flex items-center justify-between gap-3">
                      <span className="min-w-0">
                        <span className="block text-sm text-muted">{record.label}</span>
                        <span className="block font-semibold">{known ? record.value : "Not confirmed"}</span>
                      </span>
                      <BasisTag basis={known ? record.basis : "unconfirmed"} />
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
        Sample call with a fictional patient. Play it, or choose a reply to see what it became.
      </figcaption>
    </figure>
  )
}
