import { Download } from "lucide-react"
import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { reasonOf } from "@/lib/api"
import { loadFhirBundle } from "@/lib/careTeam"

export function ExportChart() {
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState<{ text: string; failed: boolean } | null>(null)

  async function download() {
    setPending(true)
    setMessage(null)
    try {
      const bundle = await loadFhirBundle()
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(bundle, null, 2)], { type: "application/fhir+json" }),
      )
      const link = document.createElement("a")
      link.href = url
      link.download = "care-loop-chart.fhir.json"
      link.click()
      URL.revokeObjectURL(url)
      setMessage({ text: `Exported ${bundle.entry.length} records.`, failed: false })
    } catch (cause) {
      setMessage({ text: `The chart was not exported. ${reasonOf(cause)}`, failed: true })
    } finally {
      setPending(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Share with a clinic system</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col items-start gap-4">
        <p className="text-sm leading-6 text-muted">
          Downloads the last 90 days as a FHIR R4 file. Each record keeps whether it was measured, reported, or
          unconfirmed.
        </p>
        <Button size="sm" disabled={pending} aria-busy={pending} onClick={() => void download()}>
          <Download aria-hidden="true" className="size-4" />
          {pending ? "Preparing file" : "Download chart"}
        </Button>
        <p role={message?.failed ? "alert" : "status"} className={message?.failed ? "text-sm text-amber" : "text-sm text-muted"}>
          {message?.text}
        </p>
      </CardContent>
    </Card>
  )
}
