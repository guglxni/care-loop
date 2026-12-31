/** One JSON request to the API. Throws the API's own message when it refuses. */
export async function send(path: string, init?: RequestInit): Promise<unknown> {
  const response = await fetch(path, {
    ...init,
    cache: "no-store",
    headers: { Accept: "application/json", ...(init?.body ? { "Content-Type": "application/json" } : {}) },
    signal: AbortSignal.timeout(15000),
  })
  if (!response.ok) throw new Error(await refusal(response))
  return response.json()
}

async function refusal(response: Response): Promise<string> {
  const fallback = `The API returned HTTP ${response.status}.`
  const body: unknown = await response.json().catch(() => null)
  const error = (body as { error?: { message?: unknown; details?: unknown } } | null)?.error
  if (!error || typeof error.message !== "string") return fallback
  const details = Array.isArray(error.details) ? error.details.filter((item) => typeof item === "string") : []
  return details.length > 0 ? `${details.join(". ")}.` : `${error.message.replace(/\.$/, "")}.`
}

export function reasonOf(cause: unknown): string {
  return cause instanceof Error ? cause.message : "The API did not answer."
}
