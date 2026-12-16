"""Запись и чтение телеметрии KSP через kRPC для миссии «Маринер-9»."""

from __future__ import annotations

import csv
import math
import time
from pathlib import Path
from typing import Any

FIELDS = (
    "ut",
    "phase",
    "body",
    "altitude_m",
    "surface_speed_m_s",
    "orbital_speed_m_s",
    "apoapsis_altitude_m",
    "periapsis_altitude_m",
    "semi_major_axis_m",
    "eccentricity",
    "inclination_deg",
    "mass_kg",
    "thrust_n",
    "throttle",
    "pitch_deg",
    "sun_x_m",
    "sun_y_m",
    "sun_z_m",
    "sun_dist_m",
    "situation",
    "body_mu_m3_s2",
    "body_radius_m",
    "body_atmosphere_depth_m",
)


def _safe_float(val: Any) -> float | str:
    try:
        f = float(val)
        return f if math.isfinite(f) else ""
    except Exception:
        return ""


def sample(conn, vessel, phase: str = "") -> dict[str, Any]:
    """Снимает расширенный кадр телеметрии активного аппарата (включая гелиоцентрические координаты)."""
    sc = conn.space_center
    orbit = vessel.orbit
    body = orbit.body
    flight = vessel.flight(body.reference_frame)
    flight_srf = vessel.flight()

    # Гелиоцентрические координаты (в инерциальной СК Солнца) для наложения на 2D/3D карту перелёта
    sun_x = sun_y = sun_z = sun_dist = float("nan")
    try:
        sun = sc.bodies["Sun"]
        pos = vessel.position(sun.non_rotating_reference_frame)
        # В KSP плоскость эклиптики — (x, z), ось y направлена на север; переводим в (x, y_ecl, z_north)
        sun_x, sun_y, sun_z = float(pos[0]), float(pos[2]), float(pos[1])
        sun_dist = math.sqrt(sun_x**2 + sun_y**2 + sun_z**2)
    except Exception:
        pass

    thrust_n = 0.0
    try:
        thrust_n = float(vessel.thrust)
    except Exception:
        pass

    pitch_deg = 0.0
    try:
        pitch_deg = float(flight_srf.pitch)
    except Exception:
        pass

    return {
        "ut": float(sc.ut),
        "phase": phase,
        "body": body.name,
        "altitude_m": float(flight.mean_altitude),
        "surface_speed_m_s": float(flight.speed),
        "orbital_speed_m_s": float(orbit.speed),
        "apoapsis_altitude_m": float(orbit.apoapsis_altitude),
        "periapsis_altitude_m": float(orbit.periapsis_altitude),
        "semi_major_axis_m": float(orbit.semi_major_axis),
        "eccentricity": float(orbit.eccentricity),
        "inclination_deg": math.degrees(float(orbit.inclination)),
        "mass_kg": float(vessel.mass),
        "thrust_n": thrust_n,
        "throttle": float(vessel.control.throttle),
        "pitch_deg": pitch_deg,
        "sun_x_m": sun_x,
        "sun_y_m": sun_y,
        "sun_z_m": sun_z,
        "sun_dist_m": sun_dist,
        "situation": str(vessel.situation).split(".")[-1].lower(),
        "body_mu_m3_s2": float(body.gravitational_parameter),
        "body_radius_m": float(body.equatorial_radius),
        "body_atmosphere_depth_m": float(body.atmosphere_depth),
    }


class TelemetryLogger:
    """Потоковый регистратор телеметрии в CSV-файл для всех фаз миссии."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = self.path.open("w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._handle, fieldnames=FIELDS)
        self._writer.writeheader()
        self.count = 0

    def log(self, conn, vessel, phase: str = "") -> dict[str, Any]:
        row = sample(conn, vessel, phase=phase)
        self._writer.writerow(
            {
                key: (_safe_float(val) if isinstance(val, float) else val)
                for key, val in row.items()
            }
        )
        self._handle.flush()
        self.count += 1
        return row

    def close(self) -> None:
        try:
            self._handle.close()
        except Exception:
            pass

    def __enter__(self) -> "TelemetryLogger":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


def record(conn, vessel, path: Path, interval: float, duration: float, phase: str = "RECORD") -> None:
    if interval <= 0 or duration <= 0:
        raise ValueError("Interval and duration must be positive")
    end = time.monotonic() + duration
    with TelemetryLogger(path) as logger:
        while time.monotonic() < end:
            row = logger.log(conn, vessel, phase=phase)
            print(
                f"UT {row['ut']:.0f}  {row['body']}  h={row['altitude_m']:.0f} m  "
                f"v={row['orbital_speed_m_s']:.1f} m/s  m={row['mass_kg']:.0f} kg"
            )
            time.sleep(interval)
