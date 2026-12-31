"""Glucose over the last 14 days, with sensor time and finger-stick readings kept apart.

A sensor reads all day, so its share of readings in range stands for time in range.
Finger-stick readings are taken when someone chooses to, so they are only counted.
The two are never averaged together.

Ranges follow the international consensus on time in range (Battelino et al., 2019).
The estimated A1C (GMI) follows Bergenstal et al., 2018, and the range
shares are given only when the sensor covered enough of the period to support them.
"""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import HealthReading
from app.services.patient_service import get_patient
from app.timeutil import to_iso

MG_PER_MMOL = 18.016
PERIOD_DAYS = 14
MIN_COVERAGE = 70
BIN_MINUTES = 15
_BINS = PERIOD_DAYS * 24 * 60 // BIN_MINUTES


def glucose_summary(session: Session, patient_id: str, as_of: datetime) -> dict:
    patient = get_patient(session, patient_id)
    since = as_of - timedelta(days=PERIOD_DAYS)
    rows = session.scalars(
        select(HealthReading)
        .where(
            HealthReading.patient_id == patient.id,
            HealthReading.measurement_type == "blood_glucose",
            HealthReading.data_quality == "valid",
            HealthReading.measured_at > since,
            HealthReading.measured_at <= as_of,
        )
        .order_by(HealthReading.measured_at.asc())
    ).all()
    sensor = [row for row in rows if row.source == "cgm"]
    meter = [row for row in rows if row.source != "cgm"]
    return {
        "from": to_iso(since),
        "to": to_iso(as_of),
        "days": PERIOD_DAYS,
        "sensor": _sensor(sensor, since),
        "meter": _meter(meter),
    }


def _sensor(rows: list[HealthReading], since: datetime) -> dict | None:
    if not rows:
        return None
    values = [mg_per_dl(row) for row in rows]
    bins = {int((row.measured_at - since).total_seconds() // (BIN_MINUTES * 60)) for row in rows}
    coverage = min(100, round(100 * len(bins) / _BINS))
    enough = coverage >= MIN_COVERAGE
    mean = sum(values) / len(values)
    return {
        "count": len(values),
        "coverage_percent": coverage,
        "enough_data": enough,
        "minimum_coverage_percent": MIN_COVERAGE,
        "synthetic": any("synthetic" in (row.support or "") for row in rows),
        "mean_mg_dl": round(mean),
        "estimated_a1c_percent": round(3.31 + 0.02392 * mean, 1) if enough else None,
        # One reading is not "100% in range", so shares need the same coverage.
        "ranges": _ranges(values) if enough else None,
    }


def _ranges(values: list[float]) -> dict[str, float]:
    return {
        "very_low": _share(values, lambda value: value < 54),
        "low": _share(values, lambda value: 54 <= value < 70),
        "in_range": _share(values, lambda value: 70 <= value <= 180),
        "high": _share(values, lambda value: 180 < value <= 250),
        "very_high": _share(values, lambda value: value > 250),
    }


def _meter(rows: list[HealthReading]) -> dict | None:
    if not rows:
        return None
    values = [mg_per_dl(row) for row in rows]
    return {
        "count": len(values),
        "below_70": sum(value < 70 for value in values),
        "in_range": sum(70 <= value <= 180 for value in values),
        "above_180": sum(value > 180 for value in values),
        "lowest_mg_dl": round(min(values)),
        "highest_mg_dl": round(max(values)),
        "latest_at": to_iso(rows[-1].measured_at),
    }


def mg_per_dl(row: HealthReading) -> float:
    value = float(row.value)
    # One decimal place, as meters round. 70 mg/dL stored as 3.9 mmol/L stays in range.
    return round(value * MG_PER_MMOL, 1) if row.unit == "mmol/L" else value


def _share(values: list[float], test) -> float:
    return round(100 * sum(map(test, values)) / len(values), 1)
