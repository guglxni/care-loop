import type { Basis } from "@/components/ui/basis"

/** The parts of the ring. Nothing on it is scheduled. */
export type RingPart = Exclude<Basis, "scheduled">

export const RADIUS = 2
/** Half the height of the view, in ring units. The still ring and the 3D ring share it, so they line up. */
export const HALF_VIEW = 2.75
export const BAR_RADIUS = 0.034

export type Bar = { angle: number; part: RingPart; height: number }

/** Half of the opening, in radians. It faces right, as in the logo. */
const GAP = 0.6
const SOLID_BARS = 112
const MEASURED_BARS = 38

const spacing = (2 * Math.PI - 2 * GAP) / (SOLID_BARS - 1)

/** Uneven, like speech. */
function voiceHeight(i: number): number {
  const phrase = 0.35 + 0.65 * Math.abs(Math.sin(i * 0.17 + 0.4))
  const syllable = 0.3 + 0.7 * Math.abs(Math.sin(i * 0.83) * Math.cos(i * 0.31))
  return 0.12 + 1.25 * phrase * syllable
}

/** Even, like a ruler. */
function rulerHeight(i: number): number {
  return i % 5 === 0 ? 0.78 : 0.36
}

function buildBars(): Bar[] {
  const bars: Bar[] = []
  const reported = SOLID_BARS - MEASURED_BARS
  for (let i = 0; i < SOLID_BARS; i += 1) {
    const angle = GAP + i * spacing
    bars.push(
      i < reported
        ? { angle, part: "reported", height: voiceHeight(i) }
        : { angle, part: "measured", height: rulerHeight(i - reported) },
    )
  }
  // Points across the opening: a place for each answer nobody has given.
  const missing = Math.round((2 * GAP) / spacing) - 1
  for (let i = 1; i <= missing; i += 1) {
    if (i % 2 === 0) bars.push({ angle: -GAP + i * spacing, part: "unconfirmed", height: 0 })
  }
  return bars
}

export const BARS = buildBars()

/** The middle of each part, used to turn it towards the reader. */
export const PART_ANGLE: Record<RingPart, number> = {
  unconfirmed: 0,
  reported: GAP + ((SOLID_BARS - MEASURED_BARS) / 2) * spacing,
  measured: GAP + (SOLID_BARS - MEASURED_BARS / 2) * spacing,
}
