import type { ReactNode } from "react"
import { Link } from "react-router-dom"
import { Wordmark } from "@/components/layout/Wordmark"
import { buttonClass } from "@/components/ui/button"

export const REPO_URL = "https://github.com/guglxni/care-loop"

const footerLink =
  "inline-flex min-h-11 items-center rounded text-on-deep-muted no-underline hover:text-on-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-on-deep"

/** Frame for the pages outside the app: dark top band, content, footer. */
export function PublicPage({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh overflow-x-clip bg-canvas text-ink">
      {/* The overlap hides a hairline between the two dark bands at fractional zoom. */}
      <header className="relative -mb-px bg-deep">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-4 md:px-8">
          <Wordmark onDeep />
          <Link to="/today" className={buttonClass("onDeepOutline", "sm")}>
            Open the demo
          </Link>
        </div>
      </header>
      <main>{children}</main>
      <footer className="bg-deep text-on-deep">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 md:flex-row md:items-end md:justify-between md:px-8">
          <div className="max-w-md">
            <Wordmark onDeep />
            <p className="mt-2 text-sm leading-6 text-on-deep-muted">
              A working prototype with fictional patients. Not medical advice, a medical device, or an emergency service.
            </p>
          </div>
          <nav aria-label="Footer" className="flex flex-wrap gap-x-6 text-sm">
            <Link className={footerLink} to="/family">
              Family update
            </Link>
            <Link className={footerLink} to="/demo">
              Call console
            </Link>
            <Link className={footerLink} to="/showcase">
              Build notes
            </Link>
            <a className={footerLink} href={REPO_URL}>
              Source code
            </a>
          </nav>
        </div>
      </footer>
    </div>
  )
}
