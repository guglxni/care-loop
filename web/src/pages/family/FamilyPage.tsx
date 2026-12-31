import { Printer } from "lucide-react"
import { useCallback, useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { FollowUps, UpdateFacts } from "@/components/family/UpdateFacts"
import { PageHeader } from "@/components/layout/PageHeader"
import { BasisTag, type Basis } from "@/components/ui/basis"
import { Button, buttonClass } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { loadFamilyUpdate, SAMPLE_UPDATE, setFamilyPermission, type FamilyUpdate } from "@/lib/familyUpdate"

const MEANINGS: { basis: Basis; text: string }[] = [
  { basis: "measured", text: "A device, clinic, or the phone system recorded it." },
  { basis: "reported", text: "Someone said it, on a call or in the app. It is not proof." },
  { basis: "unconfirmed", text: "It was due and nobody has settled it. Worth a call." },
  { basis: "scheduled", text: "It has not happened yet." },
]

function formatDate(iso: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    weekday: "long",
    day: "numeric",
    month: "long",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(iso))
}

function summaryLine(update: FamilyUpdate): string {
  const count = update.follow_ups.length
  if (count === 0) return "Nothing needs a follow-up."
  return count === 1 ? "One thing to follow up." : `${count} things to follow up.`
}

export function FamilyPage() {
  const [update, setUpdate] = useState<FamilyUpdate | null>(null)
  const [isSample, setIsSample] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setUpdate(await loadFamilyUpdate())
      setIsSample(false)
    } catch {
      setUpdate(SAMPLE_UPDATE)
      setIsSample(true)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function changePermission(allowed: boolean) {
    setPending(true)
    setError(null)
    try {
      await setFamilyPermission(allowed)
      setUpdate(await loadFamilyUpdate())
    } catch (cause) {
      const reason = cause instanceof Error ? cause.message : ""
      setError(`The permission was not changed. ${reason}`.trim())
    } finally {
      setPending(false)
    }
  }

  if (!update) {
    return (
      <div role="status" aria-label="Loading the family update" className="flex flex-col gap-6">
        <div className="h-10 w-64 rounded-lg bg-neutral-soft" />
        <div className="h-96 rounded-2xl bg-neutral-soft" />
      </div>
    )
  }

  const granted = update.permission.status === "granted"
  const contact = update.contact.name ?? "the family contact"
  const patient = update.patient.preferred_name

  return (
    <div className="flex w-full min-w-0 flex-col gap-8">
      <PageHeader
        title="Family update"
        lede={`What ${contact} can see about ${patient}. Each line says how it is known.`}
        action={
          granted ? (
            <Button variant="outline" size="sm" onClick={() => window.print()}>
              <Printer aria-hidden="true" className="size-4" />
              Print
            </Button>
          ) : null
        }
      />

      {isSample ? (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-amber-soft px-5 py-3 text-sm text-ink print-hidden"
        >
          <p>This is a sample. The API is not reachable, so changes cannot be saved.</p>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            Try again
          </Button>
        </div>
      ) : null}

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        {granted ? (
          <Card className="overflow-hidden">
            <div className="border-b border-line px-5 py-5 md:px-6">
              <h2 className="font-display text-2xl font-semibold tracking-tight">{summaryLine(update)}</h2>
              <p className="mt-1 text-sm text-muted">
                {patient}, {formatDate(update.as_of)}
              </p>
            </div>
            {update.follow_ups.length > 0 ? (
              <div className="border-b border-line bg-amber-soft px-5 py-4 md:px-6">
                <FollowUps items={update.follow_ups} asOf={update.as_of} />
              </div>
            ) : null}
            <UpdateFacts facts={update.facts} asOf={update.as_of} />
            <p className="border-t border-line px-5 py-4 text-sm leading-6 text-muted md:px-6">{update.limits}</p>
          </Card>
        ) : (
          <Card className="flex flex-col items-start gap-4 px-5 py-8 md:px-8 md:py-10">
            <h2 className="font-display text-2xl font-semibold tracking-tight">Nothing is shared yet</h2>
            <p className="max-w-prose leading-7 text-muted">
              {patient} has not given permission to update {contact}. Ask {patient} first, then record the answer here.
              The API returns no chart facts until you do.
            </p>
            <Button disabled={pending || isSample} aria-busy={pending} onClick={() => void changePermission(true)}>
              {pending ? "Recording permission" : `Record ${patient}'s permission`}
            </Button>
            {error ? (
              <p role="alert" className="text-sm text-amber">
                {error}
              </p>
            ) : null}
          </Card>
        )}

        <div className="flex flex-col gap-6 print-hidden">
          {granted ? (
            <section aria-labelledby="permission-heading" className="flex flex-col items-start gap-3">
              <h2 id="permission-heading" className="font-display text-lg font-semibold">
                Permission
              </h2>
              <p className="text-sm leading-6 text-muted">
                {patient} agreed to share this with {contact}
                {update.contact.relation ? ` (${update.contact.relation.toLowerCase()})` : ""}. Call notes stay with the
                care team.
              </p>
              <Button
                variant="outline"
                size="sm"
                disabled={pending || isSample}
                aria-busy={pending}
                onClick={() => void changePermission(false)}
              >
                {pending ? "Stopping" : "Stop sharing"}
              </Button>
              {error ? (
                <p role="alert" className="text-sm text-amber">
                  {error}
                </p>
              ) : null}
            </section>
          ) : null}
          <section aria-labelledby="meanings-heading" className="flex flex-col gap-3">
            <h2 id="meanings-heading" className="font-display text-lg font-semibold">
              What the labels mean
            </h2>
            <dl className="flex flex-col gap-3">
              {MEANINGS.map((item) => (
                <div key={item.basis} className="flex flex-col items-start gap-1">
                  <dt>
                    <BasisTag basis={item.basis} />
                  </dt>
                  <dd className="text-sm leading-6 text-muted">{item.text}</dd>
                </div>
              ))}
            </dl>
          </section>
          {granted ? (
            <Link to="/medications" className={buttonClass("ghost", "sm", "self-start border border-line")}>
              Mark a dose
            </Link>
          ) : null}
        </div>
      </div>
    </div>
  )
}
