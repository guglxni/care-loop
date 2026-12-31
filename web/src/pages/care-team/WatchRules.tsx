import { useEffect, useState, type FormEvent } from "react"
import { SectionHeading } from "@/components/layout/SectionHeading"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Input, Label } from "@/components/ui/field"
import { reasonOf } from "@/lib/api"
import { loadWatchRules, saveWatchRules, type WatchRules as Rules } from "@/lib/careTeam"
import { formatWhen } from "@/lib/dates"

type WatchRulesProps = { patientId: string; onSaved: () => void }

function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function WatchRules({ patientId, onSaved }: WatchRulesProps) {
  const [data, setData] = useState<Rules | null>(null)
  const [chosen, setChosen] = useState<string[]>([])
  const [name, setName] = useState("")
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    loadWatchRules(patientId)
      .then((rules) => {
        if (cancelled) return
        setData(rules)
        setChosen(rules.rules.filter((rule) => rule.enabled).map((rule) => rule.id))
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(`The rules could not be loaded. ${reasonOf(cause)}`)
      })
    return () => {
      cancelled = true
    }
  }, [patientId])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!name.trim()) {
      setError("Enter the name of the clinician who approved these rules.")
      return
    }
    setPending(true)
    setError(null)
    try {
      setData(await saveWatchRules(patientId, chosen, name.trim()))
      setName("")
      onSaved()
    } catch (cause) {
      setError(`The rules were not saved. ${reasonOf(cause)}`)
    } finally {
      setPending(false)
    }
  }

  const reviewed = data?.rules.filter((rule) => rule.reviewed) ?? []
  const drafts = data?.rules.filter((rule) => !rule.reviewed) ?? []

  return (
    <section aria-labelledby="rules-heading" className="flex flex-col gap-3">
      <SectionHeading
        id="rules-heading"
        title="Watch rules"
        lede="Each new reading is checked against the rules that are on. A match adds an item here. It never contacts the patient."
      />
      {data ? (
        <Card>
          <form noValidate onSubmit={(event) => void save(event)}>
            <ul className="divide-y divide-line">
              {reviewed.map((rule) => (
                <li key={rule.id}>
                  <label className="flex min-h-12 cursor-pointer items-center gap-3 px-5 py-3 md:px-6">
                    <input
                      type="checkbox"
                      className="size-5 shrink-0 accent-sage focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2"
                      checked={chosen.includes(rule.id)}
                      onChange={(event) => {
                        const on = event.target.checked
                        setChosen((current) =>
                          on ? [...current, rule.id] : current.filter((item) => item !== rule.id),
                        )
                      }}
                    />
                    <span className="flex-1">{capitalize(rule.text)}</span>
                  </label>
                </li>
              ))}
            </ul>
            <div className="flex flex-col gap-3 border-t border-line px-5 py-4 md:px-6">
              <div className="flex flex-wrap items-end gap-3">
                <div className="flex min-w-0 flex-1 basis-52 flex-col gap-1.5">
                  <Label htmlFor="approved-by">Approved by</Label>
                  <Input
                    id="approved-by"
                    autoComplete="off"
                    maxLength={120}
                    placeholder="Clinician's name"
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />
                </div>
                <Button type="submit" disabled={pending || !data.has_care_plan} aria-busy={pending}>
                  {pending ? "Saving rules" : "Save rules"}
                </Button>
              </div>
              <p className="text-sm text-muted">
                {data.approval
                  ? `Last approved by ${data.approval.approved_by}, ${formatWhen(data.approval.recorded_at)}.`
                  : "No approval is recorded yet."}
              </p>
              {error ? (
                <p role="alert" className="text-sm text-amber">
                  {error}
                </p>
              ) : null}
            </div>
          </form>
          {drafts.length > 0 ? (
            <details className="border-t border-line">
              <summary className="min-h-12 cursor-pointer px-5 py-3 text-sm font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-sage md:px-6">
                {drafts.length} rules waiting for clinical review
              </summary>
              <p className="px-5 text-sm leading-6 text-muted md:px-6">
                These cannot be turned on until a clinician has checked the numbers.
              </p>
              <ul className="flex flex-col gap-2 px-5 py-4 text-sm md:px-6">
                {drafts.map((rule) => (
                  <li key={rule.id} className="flex items-center justify-between gap-3">
                    <span>{capitalize(rule.text)}</span>
                    <Badge>Draft</Badge>
                  </li>
                ))}
              </ul>
            </details>
          ) : null}
        </Card>
      ) : error ? (
        <p role="alert" className="text-sm text-amber">
          {error}
        </p>
      ) : (
        <div role="status" aria-label="Loading rules" className="h-48 rounded-2xl bg-neutral-soft" />
      )}
    </section>
  )
}
