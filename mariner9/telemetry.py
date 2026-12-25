"""Простой регистратор телеметрии KSP в CSV-файл."""

from __future__ import annotations

import csv
import math
from pathlib import Path

FIELDS = (
    "ut",
    "phase",
    "body",
    "altitude_m",
    "surface_speed_m_s",
    "orbital_speed_m_s",
    "apoapsis_altitude_m",
    "periapsis_altitude_m",
    "eccentricity",
    "mass_kg",
    "thrust_n",
    "pitch_deg",
)


class TelemetryLogger:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file = self.path.open("w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._file, fieldnames=FIELDS)
        self._writer.writeheader()

    def log(self, conn, vessel, phase: str) -> None:
        orbit = vessel.orbit
        body = orbit.body
        flight = vessel.flight(body.reference_frame)
        row = {
            "ut": float(conn.space_center.ut),
            "phase": phase,
            "body": body.name,
            "altitude_m": float(flight.mean_altitude),
            "surface_speed_m_s": float(flight.speed),
            "orbital_speed_m_s": float(orbit.speed),
            "apoapsis_altitude_m": float(orbit.apoapsis_altitude),
            "periapsis_altitude_m": float(orbit.periapsis_altitude),
            "eccentricity": float(orbit.eccentricity),
            "mass_kg": float(vessel.mass),
            "thrust_n": float(vessel.thrust),
            "pitch_deg": float(vessel.flight().pitch),
        }
        self._writer.writerow({k: (v if not isinstance(v, float) or math.isfinite(v) else "") for k, v in row.items()})
        self._file.flush()

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> TelemetryLogger:
        return self

    def __exit__(self, *args) -> None:
        self.close()
