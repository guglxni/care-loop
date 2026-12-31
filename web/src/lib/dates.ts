const LOCALE = "en-IN"
const TIME_ZONE = "Asia/Kolkata"

function toDate(value: string | number): Date {
  // A bare date means that day in the clinic's time zone.
  return new Date(typeof value === "string" && value.length === 10 ? `${value}T00:00:00+05:30` : value)
}

function format(value: string | number, options: Intl.DateTimeFormatOptions): string {
  const date = toDate(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return new Intl.DateTimeFormat(LOCALE, { timeZone: TIME_ZONE, ...options }).format(date)
}

/** 15 Nov 2026 */
export function formatDay(value: string): string {
  return format(value, { day: "numeric", month: "short", year: "numeric" })
}

/** Sunday, 15 November */
export function formatLongDay(value: string): string {
  return format(value, { weekday: "long", day: "numeric", month: "long" })
}

/** 15 Nov 2026, 7:20 am */
export function formatWhen(value: string | number): string {
  return format(value, { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" })
}

export function formatWeekday(value: string): string {
  return format(value, { weekday: "short" })
}

export function formatDayNumber(value: string): string {
  return format(value, { day: "numeric" })
}

/** "08:00" to 8:00 am */
export function formatClock(clock: string): string {
  return format(`2026-01-01T${clock}:00+05:30`, { hour: "numeric", minute: "2-digit" })
}
