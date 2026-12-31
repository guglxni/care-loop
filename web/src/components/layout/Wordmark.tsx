import { Link } from "react-router-dom"
import { cn } from "@/lib/utils"

/** An open ring with one point left to close: the follow-up. */
export function Wordmark({ onDeep = false, className }: { onDeep?: boolean; className?: string }) {
  return (
    <Link
      to="/"
      className={cn(
        "inline-flex min-h-11 items-center gap-2.5 rounded-lg font-display text-xl font-semibold tracking-tight no-underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2",
        onDeep ? "text-on-deep ring-offset-deep focus-visible:ring-on-deep" : "text-ink focus-visible:ring-sage",
        className,
      )}
    >
      <svg aria-hidden="true" viewBox="0 0 24 24" className="mark-turn size-6">
        <path
          d="M18.6 7.2a8.2 8.2 0 1 0 0 9.6"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.8"
          strokeLinecap="round"
          className={onDeep ? undefined : "text-sage"}
        />
        <circle cx="20.2" cy="12" r="2" fill="#e8992f" />
      </svg>
      Care Loop
    </Link>
  )
}
