import { ArrowRight } from "lucide-react"
import type { ReactNode } from "react"
import { Link } from "react-router-dom"
import { FollowUps, UpdateFacts } from "@/components/family/UpdateFacts"
import { PublicPage } from "@/components/layout/PublicPage"
import { BasisTag, type Basis } from "@/components/ui/basis"
import { buttonClass } from "@/components/ui/button"
import { SAMPLE_UPDATE, type FamilyFact } from "@/lib/familyUpdate"
import { CallRecord } from "@/pages/landing/CallRecord"

const LABELS: { basis: Basis; means: string; next: string }[] = [
  {
    basis: "measured",
    means: "A glucometer, sensor, home monitor, or clinic recorded the number.",
    next: "It goes on the chart with its source and time.",
  },
  {
    basis: "reported",
    means: "Your parent said it, on the call or in the app.",
    next: "It counts as their word. A missed dose becomes a follow-up.",
  },
  {
    basis: "unconfirmed",
    means: "It was due, and nothing on the chart settles it.",
    next: "It stays open and gives the next call its reason.",
  },
]

const LOOP = [
  {
    title: "The chart finds the gap",
    text: "Medicine times, readings, and visits are already there, so a call starts with a reason.",
  },
  {
    title: "The call asks about it",
    text: "Your parent answers a normal phone call. Nothing to install and nothing to press.",
  },
  {
    title: "The answer lands on the chart",
    text: "Doses, readings, and concerns are saved as fields, labelled by how they are known.",
  },
  {
    title: "The right person follows up",
    text: "Family sees what needs a call. Urgent symptoms go to the care team’s list.",
  },
]

/** The sample update after the call at the top of this page. */
const EVENING = "2026-11-15T20:00:00+05:30"
const FACTS_AFTER_CALL: FamilyFact[] = SAMPLE_UPDATE.facts.map((fact) => {
  if (fact.at === EVENING) return { ...fact, value: "missed", basis: "reported" }
  if (fact.label.startsWith("Telmisartan")) return { ...fact, value: "not confirmed", basis: "unconfirmed" }
  return fact
})
const FOLLOW_UPS_AFTER_CALL = [
  { kind: "dose_missed", text: "Metformin 500 mg was reported missed.", at: EVENING },
  { kind: "dose_unconfirmed", text: "Telmisartan 40 mg is not confirmed.", at: "2026-11-15T08:00:00+05:30" },
]

const LIMITS = [
  ["It does not diagnose.", "Readings are shown as recorded. Nothing is labelled safe or dangerous."],
  ["It does not change a dose.", "The voice agent cannot edit a prescription, and neither can the app."],
  ["It does not replace emergency help.", "Nobody should wait for a call when something is wrong."],
  ["It is not in clinical use.", "This is a prototype. Every patient in it is fictional."],
]

const API_SAMPLE = `GET /api/v1/patients/{id}/family-update

{
  "permission": { "status": "granted" },
  "facts": [
    {
      "label": "Glucose",
      "value": "125 mg/dL",
      "basis": "measured",
      "source": "glucometer"
    },
    {
      "label": "Metformin 500 mg",
      "value": "not confirmed",
      "basis": "unconfirmed"
    }
  ],
  "follow_ups": [
    { "text": "Metformin 500 mg is not confirmed." }
  ]
}`

function Section({ id, title, lede, children }: { id: string; title: string; lede: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="mx-auto max-w-6xl px-4 py-16 md:px-8 md:py-24">
      <div className="max-w-2xl">
        <h2 id={id} className="font-display text-3xl font-semibold tracking-tight md:text-4xl">
          {title}
        </h2>
        <p className="mt-3 text-lg leading-8 text-muted">{lede}</p>
      </div>
      <div className="mt-10">{children}</div>
    </section>
  )
}

export function LandingPage() {
  return (
    <PublicPage>
      <section className="bg-deep text-on-deep">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 pt-12 pb-40 md:px-8 md:pt-20 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] lg:items-end">
          <h1 className="font-display text-4xl leading-[1.05] font-semibold tracking-tight sm:text-5xl md:text-6xl">
            “She said she’s fine” is not a care record.
          </h1>
          <div className="flex flex-col items-start gap-6">
            <p className="text-lg leading-8 text-on-deep-muted">
              Care Loop calls ageing parents about their medicines and readings, then shows the family what was measured,
              what was only said, and what nobody has confirmed.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link to="/family" className={buttonClass("onDeep")}>
                See a family update
                <ArrowRight aria-hidden="true" className="size-4" />
              </Link>
              <Link to="/today" className={buttonClass("onDeepOutline")}>
                Open the chart
              </Link>
            </div>
          </div>
        </div>
      </section>
      <div className="mx-auto -mt-28 max-w-6xl px-4 md:px-8">
        <CallRecord />
      </div>

      <Section
        id="labels-heading"
        title="Three labels, on every fact"
        lede="A summary can make a guess sound certain. Care Loop never drops the difference."
      >
        <dl className="border-t border-line">
          {LABELS.map((item) => (
            <div
              key={item.basis}
              className="grid gap-2 border-b border-line py-6 md:grid-cols-[11rem_minmax(0,1fr)_minmax(0,1fr)] md:items-baseline md:gap-8"
            >
              <dt>
                <BasisTag basis={item.basis} className="text-sm" />
              </dt>
              <dd className="text-lg leading-8 font-medium">{item.means}</dd>
              <dd className="leading-7 text-muted">{item.next}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <div className="border-y border-line bg-card">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 md:px-8 md:py-24 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] lg:gap-16">
          <div className="flex flex-col items-start gap-5">
            <h2 className="font-display text-3xl font-semibold tracking-tight md:text-4xl">
              The family sees what needs a call
            </h2>
            <p className="text-lg leading-8 text-muted">
              This is the update after the call above. The follow-ups come first, then the day with its evidence. A son in another city can tell in a few
              seconds whether to ring home.
            </p>
            <p className="leading-7 text-muted">
              Your parent decides. Until their permission is recorded for a named person, the update stays empty. They can
              stop sharing at any time, and call notes never leave the care team.
            </p>
            <Link to="/family" className={buttonClass("outline")}>
              Try the permission step
            </Link>
          </div>
          <div className="overflow-hidden rounded-2xl border border-line shadow-raised">
            <div className="bg-amber-soft px-5 py-4 md:px-6">
              <FollowUps items={FOLLOW_UPS_AFTER_CALL} asOf={SAMPLE_UPDATE.as_of} />
            </div>
            <UpdateFacts facts={FACTS_AFTER_CALL} asOf={SAMPLE_UPDATE.as_of} />
          </div>
        </div>
      </div>

      <Section
        id="loop-heading"
        title="Why it is a loop"
        lede="Each answer changes the chart, and the chart decides what the next call is about."
      >
        <ol className="grid gap-x-8 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
          {LOOP.map((step, index) => (
            <li key={step.title} className="border-t-2 border-sage pt-4">
              <h3 className="font-display text-lg leading-snug font-semibold">
                <span className="text-sage">{index + 1}. </span>
                {step.title}
              </h3>
              <p className="mt-2 leading-7 text-muted">{step.text}</p>
            </li>
          ))}
        </ol>
      </Section>

      <div className="bg-deep text-on-deep">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 md:px-8 md:py-24 lg:grid-cols-2 lg:gap-16">
          <div className="flex flex-col items-start gap-5">
            <h2 className="font-display text-3xl font-semibold tracking-tight md:text-4xl">
              Already calling parents? Keep your calls.
            </h2>
            <p className="text-lg leading-8 text-on-deep-muted">
              Care Loop is an API as well as an app. Send it call outcomes and readings, and read back an update your own
              dashboard can show.
            </p>
            <ul className="flex flex-col gap-3 leading-7 text-on-deep-muted">
              <li>The voice agent gets its own key. It cannot place calls or read the family update.</li>
              <li>Outbound calls are limited by country, by hour, and by number.</li>
              <li>Glucose and blood pressure can come from a device, a file, or a clinic.</li>
            </ul>
          </div>
          <pre
            tabIndex={0}
            aria-label="Sample API response"
            className="overflow-x-auto rounded-2xl border border-deep-line bg-deep-raised p-5 font-mono text-sm leading-6 text-on-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-on-deep"
          >
            {API_SAMPLE}
          </pre>
        </div>
      </div>

      <Section id="limits-heading" title="What it will not do" lede="Families should know this before the first call.">
        <dl className="grid gap-x-12 gap-y-6 md:grid-cols-2">
          {LIMITS.map(([title, text]) => (
            <div key={title}>
              <dt className="font-display text-lg font-semibold">{title}</dt>
              <dd className="mt-1 leading-7 text-muted">{text}</dd>
            </div>
          ))}
        </dl>
      </Section>
    </PublicPage>
  )
}
