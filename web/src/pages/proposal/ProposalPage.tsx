import { ArrowRight } from "lucide-react"
import { useEffect } from "react"
import { Link } from "react-router-dom"
import { PublicPage, REPO_URL } from "@/components/layout/PublicPage"
import { Badge, type BadgeTone } from "@/components/ui/badge"
import { buttonClass } from "@/components/ui/button"

const CURA_URL = "https://curafamily.com"

const textLink =
  "font-semibold text-ink underline decoration-muted underline-offset-4 hover:decoration-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2"

type Readiness = "Works today" | "Needs an adapter"

const READINESS_TONE: Record<Readiness, BadgeTone> = { "Works today": "green", "Needs an adapter": "amber" }

const FITS: { today: string; adds: string; readiness: Readiness; to: string; link: string }[] = [
  {
    today: "A conversation about medicine is not proof that a dose was taken, and your FAQ says so.",
    adds: "Every dose is labelled reported or unconfirmed, so the dashboard makes the same point without a disclaimer.",
    readiness: "Works today",
    to: "/family",
    link: "Family update",
  },
  {
    today: "Check-ins do not measure vital signs.",
    adds: "Readings from glucometers, sensors, and home monitors sit beside the call, marked as measured.",
    readiness: "Works today",
    to: "/ingest",
    link: "Data sources",
  },
  {
    today: "Families agree in advance who follows up on a missed call.",
    adds: "Missed calls, missed doses, and stale readings become one short follow-up list.",
    readiness: "Works today",
    to: "/family",
    link: "Follow-up list",
  },
  {
    today: "You already have a calling service and a schedule.",
    adds: "Your calls stay as they are. Your outcomes would be mapped to the Care Loop API. It is built for Bolna today.",
    readiness: "Needs an adapter",
    to: "/demo",
    link: "Call console",
  },
]

const PILOT = [
  {
    title: "Replay",
    text: "Run Care Loop on call outcomes with names removed. Check whether the labels match what a person would say.",
  },
  {
    title: "Side by side",
    text: "Show the update to a few families who agree to it, next to the dashboard they already use.",
  },
  {
    title: "Decide",
    text: "Compare how often families found and settled a missed dose. Continue only if it helped.",
  },
]

const OPEN = [
  "It has not been used with real patients.",
  "It has one operator key per clinic. Separate family logins are not built.",
  "Conditions covered so far are type 2 diabetes and hypertension.",
  "The voice agent speaks English. Other languages are not switched on.",
]

export function ProposalPage() {
  useEffect(() => {
    document.title = "An idea for CuraFamily | Care Loop"
  }, [])

  return (
    <PublicPage>
      <div className="border-b border-line bg-amber-soft">
        <p role="note" className="mx-auto max-w-6xl px-4 py-3 text-sm leading-6 md:px-8">
          <strong className="font-semibold">Independent proposal.</strong> Care Loop is not affiliated with, endorsed by, or
          built with CuraFamily.
        </p>
      </div>

      <section className="mx-auto max-w-6xl px-4 pt-14 pb-12 md:px-8 md:pt-20">
        <h1 className="max-w-4xl font-display text-4xl leading-[1.08] font-semibold tracking-tight md:text-6xl">
          CuraFamily makes the call. Care Loop could keep the evidence.
        </h1>
        <p className="mt-6 max-w-2xl text-lg leading-8 text-muted">
          You already reach parents on a phone they know how to use. This is an idea for the step after the call: a record
          that tells the family what was measured, what was said, and what is still open.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link to="/family" className={buttonClass()}>
            See the family update
            <ArrowRight aria-hidden="true" className="size-4" />
          </Link>
          <Link to="/" className={buttonClass("outline")}>
            How Care Loop works
          </Link>
        </div>
      </section>

      <section aria-labelledby="fit-heading" className="border-y border-line bg-card">
        <div className="mx-auto max-w-6xl px-4 py-16 md:px-8 md:py-20">
          <h2 id="fit-heading" className="font-display text-3xl font-semibold tracking-tight">
            Where it could fit
          </h2>
          <p className="mt-3 max-w-2xl leading-7 text-muted">
            The left side is our reading of{" "}
            <a className={textLink} href={CURA_URL}>
              curafamily.com
            </a>{" "}
            on 31 December 2026. Please correct anything we got wrong.
          </p>
          <ul className="mt-10 border-t border-line">
            {FITS.map((row) => (
              <li
                key={row.today}
                className="grid gap-3 border-b border-line py-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_11rem] md:gap-10"
              >
                <p className="leading-7 text-muted">
                  <span className="block text-sm font-semibold text-ink">CuraFamily today</span>
                  {row.today}
                </p>
                <p className="leading-7">
                  <span className="block text-sm font-semibold text-sage">Care Loop would add</span>
                  {row.adds}
                </p>
                <div className="flex flex-row items-center gap-3 md:flex-col md:items-start">
                  <Badge tone={READINESS_TONE[row.readiness]}>{row.readiness}</Badge>
                  <Link to={row.to} className={`${textLink} inline-flex min-h-11 items-center text-sm`}>
                    {row.link}
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section aria-labelledby="pilot-heading" className="mx-auto max-w-6xl px-4 py-16 md:px-8 md:py-20">
        <h2 id="pilot-heading" className="font-display text-3xl font-semibold tracking-tight">
          A small way to find out
        </h2>
        <ol className="mt-8 grid gap-8 md:grid-cols-3">
          {PILOT.map((step, index) => (
            <li key={step.title} className="border-t-2 border-sage pt-4">
              <h3 className="font-display text-lg font-semibold">
                <span className="text-sage">{index + 1}. </span>
                {step.title}
              </h3>
              <p className="mt-2 leading-7 text-muted">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="open-heading" className="border-t border-line bg-card">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-16 md:grid-cols-2 md:px-8 md:py-20">
          <div>
            <h2 id="open-heading" className="font-display text-3xl font-semibold tracking-tight">
              What is not ready
            </h2>
            <p className="mt-3 leading-7 text-muted">
              Better to hear it here than in the second meeting. The code is open, so your team can check every claim.
            </p>
            <a className={buttonClass("outline", "md", "mt-6")} href={REPO_URL}>
              Read the code
            </a>
          </div>
          <ul className="flex flex-col divide-y divide-line border-y border-line">
            {OPEN.map((item) => (
              <li key={item} className="py-4 leading-7">
                {item}
              </li>
            ))}
          </ul>
        </div>
      </section>
    </PublicPage>
  )
}
