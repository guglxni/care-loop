import { BasisTag } from "@/components/ui/basis"
import type { FamilyFact, FamilyFollowUp } from "@/lib/familyUpdate"

const SOURCE_LABEL: Record<string, string> = {
  glucometer: "Glucometer",
  cgm: "Glucose sensor",
  home_monitor: "Home monitor",
  clinic: "Clinic",
  manual: "Typed in",
}

const TIME_ZONE = "Asia/Kolkata"

export function formatFactTime(iso: string, dayAlreadyShown: string): string {
  const date = new Date(iso)
  const time = new Intl.DateTimeFormat("en-IN", { timeZone: TIME_ZONE, hour: "numeric", minute: "2-digit" }).format(date)
  const day = new Intl.DateTimeFormat("en-IN", { timeZone: TIME_ZONE, day: "numeric", month: "short" })
  return day.format(date) === day.format(new Date(dayAlreadyShown)) ? time : `${day.format(date)}, ${time}`
}

function sentence(value: string): string {
  return value.charAt(0).toUpperCase() + value.slice(1)
}

export function UpdateFacts({ facts, asOf }: { facts: FamilyFact[]; asOf: string }) {
  return (
    <ul className="divide-y divide-line">
      {facts.map((fact) => (
        <li
          key={`${fact.kind}-${fact.label}-${fact.at}`}
          className="flex items-center justify-between gap-4 px-5 py-3.5 md:px-6"
        >
          <div className="min-w-0">
            <p className="text-sm text-muted">
              {fact.label}
              <span aria-hidden="true"> · </span>
              <time dateTime={fact.at}>{formatFactTime(fact.at, asOf)}</time>
              {fact.source ? ` · ${SOURCE_LABEL[fact.source] ?? fact.source}` : ""}
            </p>
            <p className="mt-0.5 font-semibold text-ink">{sentence(fact.value)}</p>
          </div>
          <BasisTag basis={fact.basis} />
        </li>
      ))}
    </ul>
  )
}

export function FollowUps({ items, asOf }: { items: FamilyFollowUp[]; asOf: string }) {
  if (items.length === 0) {
    return <p className="text-sm leading-6 text-ink">Nothing on the chart needs a follow-up right now.</p>
  }
  return (
    <ul className="flex flex-col gap-3">
      {items.map((item) => (
        <li key={`${item.kind}-${item.text}-${item.at ?? ""}`} className="text-sm leading-6 text-ink">
          <span className="font-semibold">{item.text}</span>
          {item.at ? <span className="block text-muted">{formatFactTime(item.at, asOf)}</span> : null}
        </li>
      ))}
    </ul>
  )
}
