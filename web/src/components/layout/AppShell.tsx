import {
  Activity,
  CalendarDays,
  ClipboardList,
  Database,
  Droplet,
  FileText,
  House,
  ListChecks,
  Menu,
  Phone,
  Pill,
  UserRound,
  UsersRound,
  X,
  type LucideIcon,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { NavLink, Outlet, useLocation } from "react-router-dom"
import { DemoBanner } from "@/components/layout/DemoBanner"
import { Wordmark } from "@/components/layout/Wordmark"
import { demoPatient } from "@/data/demo"
import { cn } from "@/lib/utils"

const RAVI_ID = "a52a0000-0000-4000-8000-000000000052"
const OPERATOR_PATH = "/demo"

type ShellPerson = {
  name: string
  detail: string
}

function useDemoShellPerson(active: boolean): ShellPerson | null {
  const [person, setPerson] = useState<ShellPerson | null>(null)

  useEffect(() => {
    if (!active) return
    let cancelled = false
    fetch("/api/v1/demo/ravi", { headers: { Accept: "application/json" }, cache: "no-store" })
      .then(async (response) => (response.ok ? response.json() : null))
      .then((body: unknown) => {
        if (cancelled || !body || typeof body !== "object") return
        const profile = (body as { profile?: unknown }).profile
        if (!profile || typeof profile !== "object") return
        const record = profile as { id?: unknown; preferred_name?: unknown; clinic?: unknown }
        const name = typeof record.preferred_name === "string" ? record.preferred_name.replace(/\s+/g, " ").trim() : ""
        if (record.id !== RAVI_ID || name !== "Ravi Sharma") return
        const clinic = typeof record.clinic === "string" ? record.clinic.trim() : ""
        setPerson({ name, detail: clinic })
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [active])

  return person
}

type NavItem = {
  to: string
  label: string
  icon: LucideIcon
}

const TODAY: NavItem = { to: "/today", label: "Today", icon: House }
const FAMILY: NavItem = { to: "/family", label: "Family update", icon: UsersRound }
const CARE_TEAM: NavItem = { to: "/care-team", label: "Care team", icon: ListChecks }
const MEDICINES: NavItem = { to: "/medications", label: "Medicines", icon: Pill }
const CHECK_INS: NavItem = { to: "/companion", label: "Check-ins", icon: Phone }

const navGroups: { label: string; items: NavItem[] }[] = [
  { label: "Overview", items: [TODAY, CARE_TEAM, FAMILY] },
  {
    label: "Calls",
    items: [CHECK_INS, { to: OPERATOR_PATH, label: "Call console", icon: ClipboardList }],
  },
  {
    label: "Chart",
    items: [
      MEDICINES,
      { to: "/glucose", label: "Glucose", icon: Droplet },
      { to: "/blood-pressure", label: "Blood pressure", icon: Activity },
      { to: "/calendar", label: "Calendar", icon: CalendarDays },
      { to: "/reports", label: "Reports", icon: FileText },
      { to: "/ingest", label: "Data sources", icon: Database },
      { to: "/profile", label: "Profile", icon: UserRound },
    ],
  },
]

const tabItems: NavItem[] = [TODAY, { ...FAMILY, label: "Family" }, MEDICINES, CHECK_INS]

const focusRing =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-sage"

function initials(name: string): string {
  const letters = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
  return letters.join("") || "CL"
}

function NavGroups({ onNavigate }: { onNavigate?: () => void }) {
  return navGroups.map((group) => (
    <div key={group.label}>
      <p className="px-3 text-xs font-semibold text-muted">{group.label}</p>
      <ul className="mt-1.5 flex flex-col gap-0.5">
        {group.items.map(({ to, label, icon: Icon }) => (
          <li key={to}>
            <NavLink
              to={to}
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  "flex min-h-10 items-center gap-3 rounded-lg px-3 text-sm font-medium no-underline transition-colors duration-150",
                  focusRing,
                  isActive ? "bg-sage-soft text-sage" : "text-ink hover:bg-neutral-soft",
                )
              }
            >
              <Icon aria-hidden="true" className="size-[1.125rem] shrink-0" strokeWidth={1.9} />
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    </div>
  ))
}

function Person({ person }: { person: ShellPerson | null }) {
  return (
    <div className="flex items-center gap-3">
      <span
        aria-hidden="true"
        className="flex size-9 shrink-0 items-center justify-center rounded-full bg-deep text-xs font-semibold text-on-deep"
      >
        {initials(person?.name ?? "")}
      </span>
      <span className="min-w-0">
        <span className="block truncate text-sm font-semibold leading-tight text-ink">
          {person?.name ?? "Loading chart"}
        </span>
        {person?.detail ? <span className="mt-0.5 block truncate text-xs text-muted">{person.detail}</span> : null}
      </span>
    </div>
  )
}

export function AppShell() {
  const { pathname } = useLocation()
  const onDemo = pathname === OPERATOR_PATH
  // This page has its own patient picker, so the shell must not name someone else.
  const choosesPatient = pathname === CARE_TEAM.to
  const demoPerson = useDemoShellPerson(onDemo)
  const person = onDemo ? demoPerson : { name: demoPatient.preferredName, detail: demoPatient.city }
  const mainRef = useRef<HTMLElement>(null)
  const menuRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    mainRef.current?.scrollTo(0, 0)
  }, [pathname])

  const closeMenu = () => menuRef.current?.close()

  return (
    <div className="relative flex h-dvh flex-col overflow-hidden bg-canvas text-ink print:h-auto print:overflow-visible">
      <a
        href="#main"
        className="absolute top-2 left-4 z-50 -translate-y-24 rounded-lg bg-card px-3 py-2.5 text-sm font-medium text-ink focus:translate-y-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage"
      >
        Skip to content
      </a>
      <DemoBanner />
      <div className="flex min-h-0 flex-1 print:block">
        <aside className="hidden min-h-0 w-60 shrink-0 flex-col border-r border-line bg-sidebar lg:flex print-hidden">
          <div className="px-5 pt-4 pb-3">
            <Wordmark />
          </div>
          <nav aria-label="Primary" className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto px-2 py-2">
            <NavGroups />
          </nav>
          <div className="border-t border-line px-5 py-4">
            <p className="sr-only">Open chart</p>
            {choosesPatient ? null : <Person person={person} />}
          </div>
        </aside>

        <div className="flex min-h-0 min-w-0 flex-1 flex-col">
          <header className="flex shrink-0 items-center justify-between gap-3 border-b border-line bg-card px-4 py-1.5 lg:hidden print-hidden">
            <Wordmark />
            {choosesPatient ? null : <Person person={person} />}
          </header>
          <main
            id="main"
            ref={mainRef}
            tabIndex={-1}
            className="min-h-0 min-w-0 flex-1 overflow-auto outline-none print:overflow-visible"
          >
            <div className="mx-auto w-full max-w-6xl px-4 py-7 md:px-8 md:py-10">
              <Outlet />
            </div>
          </main>
          <nav
            aria-label="Primary"
            className="grid shrink-0 grid-cols-5 border-t border-line bg-card pb-[env(safe-area-inset-bottom)] lg:hidden print-hidden"
          >
            {tabItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  cn(
                    "flex min-h-14 flex-col items-center justify-center gap-1 text-xs font-medium no-underline",
                    focusRing,
                    isActive ? "text-sage" : "text-muted",
                  )
                }
              >
                <Icon aria-hidden="true" className="size-5" strokeWidth={1.9} />
                {label}
              </NavLink>
            ))}
            <button
              type="button"
              aria-haspopup="dialog"
              onClick={() => menuRef.current?.showModal()}
              className={cn(
                "flex min-h-14 cursor-pointer flex-col items-center justify-center gap-1 text-xs font-medium text-muted",
                focusRing,
              )}
            >
              <Menu aria-hidden="true" className="size-5" strokeWidth={1.9} />
              More
            </button>
          </nav>
        </div>
      </div>

      <dialog
        ref={menuRef}
        aria-label="All pages"
        onClick={(event) => {
          if (event.target === event.currentTarget) closeMenu()
        }}
        className="sheet mx-auto mt-auto mb-0 max-h-[85dvh] w-full max-w-xl overflow-y-auto rounded-t-2xl bg-card p-0 text-ink backdrop:bg-deep/50 lg:hidden"
      >
        <div className="flex flex-col gap-5 px-3 pt-3 pb-6">
          <div className="flex items-center justify-between pl-3">
            <h2 className="font-display text-lg font-semibold">All pages</h2>
            <button
              type="button"
              aria-label="Close"
              onClick={closeMenu}
              className={cn("flex size-11 cursor-pointer items-center justify-center rounded-full", focusRing)}
            >
              <X aria-hidden="true" className="size-5" />
            </button>
          </div>
          <NavGroups onNavigate={closeMenu} />
        </div>
      </dialog>
    </div>
  )
}
