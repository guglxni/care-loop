import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react"
import { Link } from "react-router-dom"
import { DemoBanner } from "@/components/layout/DemoBanner"
import { Wordmark } from "@/components/layout/Wordmark"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Input, Label } from "@/components/ui/field"
import { reasonOf } from "@/lib/api"
import { givePasscode, needsPasscode } from "@/lib/demoAccess"

/** Asks for the passcode on a hosted demo. The API enforces it; this only collects it. */
export function DemoGate({ children }: { children: ReactNode }) {
  const [state, setState] = useState<"checking" | "locked" | "open">("checking")

  useEffect(() => {
    let cancelled = false
    void needsPasscode().then((locked) => {
      if (!cancelled) setState(locked ? "locked" : "open")
    })
    return () => {
      cancelled = true
    }
  }, [])

  if (state === "open") return children
  return (
    <div className="flex min-h-dvh flex-col bg-canvas text-ink">
      <DemoBanner />
      <main className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center gap-6 px-4 py-10">
        <Wordmark />
        {state === "locked" ? (
          <PasscodeForm onOpen={() => setState("open")} />
        ) : (
          <p role="status" className="text-sm text-muted">
            Opening the demo.
          </p>
        )}
      </main>
    </div>
  )
}

function PasscodeForm({ onOpen }: { onOpen: () => void }) {
  const [passcode, setPasscode] = useState("")
  const [problem, setProblem] = useState("")
  const [pending, setPending] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (pending) return
    if (!passcode.trim()) {
      setProblem("Enter the passcode.")
      input.current?.focus()
      return
    }
    setPending(true)
    setProblem("")
    try {
      await givePasscode(passcode)
      onOpen()
    } catch (cause) {
      setProblem(reasonOf(cause))
      setPending(false)
      // Focused and selected, so typing replaces the wrong passcode.
      input.current?.select()
    }
  }

  return (
    <Card className="flex flex-col gap-5 px-5 py-6 md:px-6">
      <div className="flex flex-col gap-1.5">
        <h1 className="font-display text-2xl font-semibold">Enter the demo passcode</h1>
        <p className="text-sm leading-6 text-muted">
          This demo is shared by invitation. Do not enter a real person's health details.
        </p>
      </div>
      <form noValidate onSubmit={(event) => void submit(event)} className="flex flex-col gap-4">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="passcode">Passcode</Label>
          <Input
            ref={input}
            id="passcode"
            type="password"
            autoComplete="current-password"
            maxLength={200}
            value={passcode}
            onChange={(event) => setPasscode(event.target.value)}
            aria-invalid={problem ? true : undefined}
            aria-describedby={problem ? "passcode-problem" : undefined}
          />
          {problem ? (
            <p id="passcode-problem" role="alert" className="text-sm text-amber">
              {problem}
            </p>
          ) : null}
        </div>
        <Button type="submit" disabled={pending} aria-busy={pending}>
          {pending ? "Opening" : "Open the demo"}
        </Button>
      </form>
      <Link
        to="/"
        className="inline-flex min-h-11 items-center self-start rounded text-sm font-medium text-sage focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage"
      >
        About Care Loop
      </Link>
    </Card>
  )
}
