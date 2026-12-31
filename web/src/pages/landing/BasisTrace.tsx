import type { RingPart } from "@/pages/landing/loop/ring"
import { useSeen } from "@/lib/motion"
import { cn } from "@/lib/utils"

const COUNT = 26
const STEP = 6
const MIDDLE = 14

const HEIGHT: Record<RingPart, (i: number) => number> = {
  measured: (i) => (i % 5 === 0 ? 20 : 10),
  reported: (i) => 5 + 20 * Math.abs(Math.sin(i * 0.83 + 0.5) * Math.cos(i * 0.29)),
  unconfirmed: (i) => (i < 8 || i > 17 ? 10 : 0),
}

const COLOR: Record<RingPart, string> = {
  measured: "text-calm",
  reported: "text-sage",
  unconfirmed: "text-amber",
}

/** One piece of the ring, laid flat, beside the label it stands for. */
export function BasisTrace({ part }: { part: RingPart }) {
  const [ref, seen] = useSeen<SVGSVGElement>()
  return (
    <svg
      ref={ref}
      aria-hidden="true"
      viewBox={`0 0 ${COUNT * STEP} ${MIDDLE * 2}`}
      className={cn("h-7 w-39 shrink-0", COLOR[part], seen && "trace-play")}
    >
      {Array.from({ length: COUNT }, (_, i) => {
        const height = HEIGHT[part](i)
        const x = i * STEP + STEP / 2
        if (height === 0) {
          return i % 2 === 0 ? <circle key={i} cx={x} cy={MIDDLE} r={1.1} fill="currentColor" opacity={0.45} /> : null
        }
        return (
          <rect
            key={i}
            x={x - 1.25}
            y={MIDDLE - height / 2}
            width={2.5}
            height={height}
            rx={1.25}
            fill="currentColor"
            className="trace-bar"
            style={{ animationDelay: `${i * 18}ms` }}
          />
        )
      })}
      {part === "unconfirmed" ? (
        <circle cx={(COUNT * STEP) / 2} cy={MIDDLE} r={4.5} className="trace-bead fill-amber-bright" />
      ) : null}
    </svg>
  )
}
