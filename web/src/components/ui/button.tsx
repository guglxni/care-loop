import { forwardRef, type ButtonHTMLAttributes } from "react"
import { cn } from "@/lib/utils"

type ButtonVariant = "default" | "outline" | "ghost" | "onDeep" | "onDeepOutline"
type ButtonSize = "sm" | "md"

export type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant
  size?: ButtonSize
}

const variants: Record<ButtonVariant, string> = {
  default: "bg-sage text-card hover:bg-sage-strong",
  outline: "border border-line bg-card text-ink hover:border-muted hover:bg-neutral-soft",
  ghost: "bg-transparent text-ink hover:bg-neutral-soft",
  onDeep: "bg-on-deep text-deep ring-offset-deep hover:bg-card",
  onDeepOutline: "border border-deep-line text-on-deep ring-offset-deep hover:bg-deep-raised",
}

const sizes: Record<ButtonSize, string> = {
  sm: "min-h-10 px-3.5 text-sm",
  md: "min-h-11 px-5 text-base",
}

/** Shared by buttons and by links that look like buttons. */
export function buttonClass(variant: ButtonVariant = "default", size: ButtonSize = "md", className?: string) {
  return cn(
    "inline-flex cursor-pointer items-center justify-center gap-2 rounded-full font-semibold no-underline transition-[color,background-color,border-color,scale] duration-150 motion-safe:active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60",
    variants[variant],
    variant.startsWith("onDeep") ? "focus-visible:ring-on-deep" : "",
    sizes[size],
    className,
  )
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "default", size = "md", className, type = "button", ...props },
  ref,
) {
  return <button ref={ref} type={type} className={buttonClass(variant, size, className)} {...props} />
})
