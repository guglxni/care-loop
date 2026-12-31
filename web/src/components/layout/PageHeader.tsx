import type { ReactNode } from "react"
import { cn } from "@/lib/utils"

type PageHeaderProps = {
  title: string
  lede?: string
  action?: ReactNode
  className?: string
}

export function PageHeader({ title, lede, action, className }: PageHeaderProps) {
  return (
    <header className={cn("flex flex-col gap-5 md:flex-row md:items-end md:justify-between", className)}>
      <div className="flex max-w-2xl flex-col gap-2">
        <h1 className="font-display text-3xl font-semibold tracking-tight text-ink md:text-4xl">{title}</h1>
        {lede ? <p className="text-base leading-7 text-muted">{lede}</p> : null}
      </div>
      {action ? <div className="flex shrink-0 flex-wrap gap-2 print-hidden">{action}</div> : null}
    </header>
  )
}
