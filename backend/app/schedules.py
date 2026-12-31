"""Dose times on a medication schedule, read in clinic time."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

CLINIC_TZ = ZoneInfo("Asia/Kolkata")
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def dose_times(schedule: object) -> list[time]:
    """Clock times on the schedule. Anything that is not HH:MM is left out."""
    raw = schedule.get("times") if isinstance(schedule, dict) else schedule
    times = []
    for item in raw if isinstance(raw, list) else []:
        try:
            times.append(datetime.strptime(item, "%H:%M").time())
        except (TypeError, ValueError):
            continue
    return times


def due_on(schedule: object, day: date) -> bool:
    days = schedule.get("weekdays") if isinstance(schedule, dict) else None
    if not isinstance(days, list) or not days:
        return True
    return _WEEKDAYS[day.weekday()] in {str(item).strip().lower() for item in days}


def dose_slots(medication, first_day: date, last_day: date) -> list[datetime]:
    """Every scheduled dose from first_day to last_day, oldest first."""
    slots = []
    day = max(first_day, medication.start_date)
    last_day = min(last_day, medication.end_date) if medication.end_date else last_day
    while day <= last_day:
        if due_on(medication.schedule, day):
            slots.extend(
                datetime.combine(day, clock, tzinfo=CLINIC_TZ)
                for clock in dose_times(medication.schedule)
            )
        day += timedelta(days=1)
    return sorted(slots)


def last_slot_before(medication, moment: datetime) -> datetime | None:
    """The dose a report at ``moment`` is about: the latest one due in the last 24 hours."""
    local_day = moment.astimezone(CLINIC_TZ).date()
    slots = [
        slot
        for slot in dose_slots(medication, local_day - timedelta(days=1), local_day)
        if timedelta(0) <= moment - slot < timedelta(days=1)
    ]
    return slots[-1] if slots else None
