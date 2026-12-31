import { CircleDashed, Clock3, Gauge, MessageCircle, type LucideIcon } from "lucide-react"
import { useRef } from "react"
import { cn } from "@/lib/utils"

/** How a fact is known. The same four words are used on every surface and in the API. */
export type Basis = "measured" | "reported" | "unconfirmed" | "scheduled"

const BASIS: Record<Basis, { label: string; icon: LucideIcon; className: string }> = {
  measured: { label: "Measured", icon: Gauge, className: "bg-calm-soft text-calm" },
  reported: { label: "Reported", icon: MessageCircle, className: "bg-sage-soft text-sage" },
  unconfirmed: {
    label: "Unconfirmed",
    icon: CircleDashed,
    className: "bg-amber-soft text-amber",
  },
  scheduled: { label: "Scheduled", icon: Clock3, className: "bg-neutral-soft text-muted" },
}

export function BasisTag({ basis, className }: { basis: Basis; className?: string }) {
  const { label, icon: Icon, className: tone } = BASIS[basis]
  // Only a change is worth noticing. Labels that arrive with the page stay still.
  const first = useRef(basis)
  const changed = useRef(false)
  if (first.current !== basis) changed.current = true
  return (
    <span
      key={basis}
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded-full py-1 pr-2.5 pl-2 text-xs font-semibold leading-none",
        tone,
        changed.current && "tag-change",
        className,
      )}
    >
      <Icon aria-hidden="true" className="size-3.5" strokeWidth={2.25} />
      {label}
    </span>
  )
}
