import { send } from "@/lib/api"

const PATH = "/api/v1/demo-access"

/**
 * True when this server asks for a passcode and this browser has not given one.
 * A server without DEMO_PASSCODE has no such route, and an API that is down is
 * reported by each page, so neither one blocks the app.
 */
export async function needsPasscode(): Promise<boolean> {
  try {
    const body = (await send(PATH)) as { signed_in?: unknown } | null
    return body?.signed_in === false
  } catch {
    return false
  }
}

export async function givePasscode(passcode: string): Promise<void> {
  await send(PATH, { method: "POST", body: JSON.stringify({ passcode }) })
}
