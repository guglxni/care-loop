import { useEffect, useRef, useState } from "react"
import { useReducedMotion } from "@/lib/motion"
import { cn } from "@/lib/utils"
import { BARS, HALF_VIEW, RADIUS, type RingPart } from "./ring"
import type { LoopScene } from "./scene"

const PARTS: { part: RingPart; label: string; dot: string }[] = [
  { part: "measured", label: "Measured", dot: "bg-calm-bright" },
  { part: "reported", label: "Reported", dot: "bg-sage-bright" },
  { part: "unconfirmed", label: "Unconfirmed", dot: "bg-amber-bright" },
]

const FILL: Record<RingPart, string> = {
  measured: "fill-calm-bright",
  reported: "fill-sage-bright",
  unconfirmed: "fill-amber-bright/35",
}

/** The same ring, flat. It shows while the 3D one loads, and stays if WebGL is not available. */
function StillRing({ focus }: { focus: RingPart | null }) {
  const view = `${-HALF_VIEW} ${-HALF_VIEW} ${2 * HALF_VIEW} ${2 * HALF_VIEW}`
  const fade = (part: RingPart) => (focus && focus !== part ? 0.35 : 1)
  return (
    <svg viewBox={view} className="size-full">
      {BARS.map((bar) => (
        <circle
          key={bar.angle}
          cx={Math.cos(bar.angle) * RADIUS}
          cy={-Math.sin(bar.angle) * RADIUS}
          r={0.04}
          className={FILL[bar.part]}
          opacity={fade(bar.part)}
        />
      ))}
      <circle cx={RADIUS} cy={0} r={0.17} className="fill-amber-bright" opacity={fade("unconfirmed")} />
    </svg>
  )
}

function readColors() {
  const style = getComputedStyle(document.documentElement)
  const token = (name: string) => style.getPropertyValue(`--color-${name}`).trim()
  return {
    measured: token("calm-bright"),
    reported: token("sage-bright"),
    unconfirmed: token("amber-bright"),
    background: token("deep"),
  }
}

/** The logo as a call: ruled ticks were measured, the wave was said, and the opening is not confirmed. */
export function LoopRing({
  focus,
  voice,
  onFocus,
}: {
  focus: RingPart | null
  /** Each new number sends one wave through the ring. */
  voice: number
  onFocus: (part: RingPart | null) => void
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const sceneRef = useRef<LoopScene | null>(null)
  const latestFocus = useRef(focus)
  const [ready, setReady] = useState(false)
  const reduced = useReducedMotion()

  useEffect(() => {
    let cancelled = false
    import("./scene")
      .then(({ createLoopScene }) => {
        if (cancelled || !canvasRef.current) return
        sceneRef.current = createLoopScene(canvasRef.current, {
          colors: readColors(),
          still: reduced,
          onReady: () => setReady(true),
          onLost: () => setReady(false),
        })
        sceneRef.current.focus(latestFocus.current)
      })
      // No WebGL, or the file did not load. The flat ring stays.
      .catch(() => {})
    return () => {
      cancelled = true
      sceneRef.current?.dispose()
      sceneRef.current = null
      setReady(false)
    }
  }, [reduced])

  useEffect(() => {
    latestFocus.current = focus
    sceneRef.current?.focus(focus)
  }, [focus])

  useEffect(() => {
    if (voice > 0) sceneRef.current?.speak()
  }, [voice])

  return (
    <div className="flex flex-col items-center">
      <div aria-hidden="true" className="relative aspect-[4/3] w-full max-w-xl">
        <div className={cn("absolute inset-0 motion-safe:transition-opacity motion-safe:duration-200", ready && "opacity-0")}>
          <StillRing focus={focus} />
        </div>
        <canvas
          ref={canvasRef}
          className={cn(
            "absolute inset-0 size-full motion-safe:transition-opacity motion-safe:duration-200",
            !ready && "opacity-0",
          )}
        />
      </div>
      <div role="group" aria-label="Parts of the loop" className="flex flex-wrap justify-center gap-1">
        {PARTS.map(({ part, label, dot }) => (
          <button
            key={part}
            type="button"
            aria-pressed={focus === part}
            onClick={() => onFocus(focus === part ? null : part)}
            className={cn(
              "inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full px-2.5 text-sm sm:px-3.5 font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-on-deep",
              focus === part ? "bg-deep-raised text-on-deep" : "text-on-deep-muted hover:text-on-deep",
            )}
          >
            <span aria-hidden="true" className={cn("size-2.5 rounded-full", dot)} />
            {label}
          </button>
        ))}
      </div>
    </div>
  )
}
