from __future__ import annotations

import csv
import math
import time
from pathlib import Path

FIELDS = (
    "ut", "body", "altitude_m", "surface_speed_m_s", "orbital_speed_m_s",
    "apoapsis_altitude_m", "periapsis_altitude_m", "eccentricity",
    "mass_kg", "throttle", "situation",
    "body_mu_m3_s2", "body_radius_m", "body_atmosphere_depth_m",
)


def sample(conn, vessel) -> dict:
    orbit = vessel.orbit
    body = orbit.body
    flight = vessel.flight(body.reference_frame)
    return {
        "ut": conn.space_center.ut,
        "body": body.name,
        "altitude_m": flight.mean_altitude,
        "surface_speed_m_s": flight.speed,
        "orbital_speed_m_s": orbit.speed,
        "apoapsis_altitude_m": orbit.apoapsis_altitude,
        "periapsis_altitude_m": orbit.periapsis_altitude,
        "eccentricity": orbit.eccentricity,
        "mass_kg": vessel.mass,
        "throttle": vessel.control.throttle,
        "situation": str(vessel.situation),
        "body_mu_m3_s2": body.gravitational_parameter,
        "body_radius_m": body.equatorial_radius,
        "body_atmosphere_depth_m": body.atmosphere_depth,
    }


def record(conn, vessel, path: Path, interval: float, duration: float) -> None:
    if interval <= 0 or duration <= 0:
        raise ValueError("Interval and duration must be positive")
    path.parent.mkdir(parents=True, exist_ok=True)
    end = time.monotonic() + duration
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        while time.monotonic() < end:
            row = sample(conn, vessel)
            writer.writerow({key: value if not isinstance(value, float) or math.isfinite(value) else "" for key, value in row.items()})
            handle.flush()
            print(f"UT {row['ut']:.0f}  {row['body']}  h={row['altitude_m']:.0f} m  v={row['orbital_speed_m_s']:.1f} m/s")
            time.sleep(interval)
