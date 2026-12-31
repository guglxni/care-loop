import type { ReactNode } from "react"
import { cn } from "@/lib/utils"

type EmptyStateProps = {
  title: string
  children?: ReactNode
  action?: ReactNode
  className?: string
}

export function EmptyState({ title, children, action, className }: EmptyStateProps) {
  return (
    <div className={cn("rounded-2xl border border-dashed border-line px-5 py-6", className)}>
      <p className="font-display text-base font-semibold text-ink">{title}</p>
      {children ? <div className="mt-1 max-w-prose text-sm leading-6 text-muted">{children}</div> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  )
}
