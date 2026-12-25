"""Линейный автоматический прогон миссии «Маринер-9» в KSP через kRPC.

Запускается с нуля на стартовом столе (без загрузок сохранений и автоскриншотов):
  1. Промотка на стартовом столе к окну Гомана Кербин → Дюна;
  2. Выведение на опорную орбиту 100 км по параболическому закону тангажа;
  3. Подбор 3D-узла встречи с Дюной, разгон TDI, отделение АМС и раскрытие СБ;
  4. Перелёт до SOI Дюны (+ TCM-1 при необходимости) и торможение DOI;
  5. Запись 1 полного витка вокруг Дюны и сохранение телеметрии в telemetry/.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mariner9.autopilot import (
    coast_and_capture,
    launch_to_orbit,
    plan_and_burn_transfer,
    warp_to_window_on_pad,
)
from mariner9.telemetry import TelemetryLogger

TELEMETRY_DIR = ROOT / "telemetry"


def _record_duna_orbit(conn, vessel, out_csv: Path, n_points: int = 60) -> dict[str, float]:
    """Записывает один полный виток установившейся орбиты вокруг Дюны."""
    period_s = float(vessel.orbit.period)
    t_start = float(conn.space_center.ut)
    with TelemetryLogger(out_csv) as logger:
        logger.log(conn, vessel, "DUNA_ORBIT")
        for i in range(1, n_points + 1):
            target_ut = t_start + period_s * (i / n_points)
            if target_ut > float(conn.space_center.ut) + 5.0:
                conn.space_center.warp_to(target_ut)
            time.sleep(0.05)
            logger.log(conn, vessel, "DUNA_ORBIT")

    orb = vessel.orbit
    return {
        "duna_periapsis_m": float(orb.periapsis_altitude),
        "duna_apoapsis_m": float(orb.apoapsis_altitude),
        "duna_semi_major_axis_m": float(orb.semi_major_axis),
        "duna_eccentricity": float(orb.eccentricity),
        "duna_inclination_deg": math.degrees(float(orb.inclination)),
        "duna_period_s": float(orb.period),
        "duna_period_hours": float(orb.period) / 3600.0,
        "duna_final_mass_kg": float(vessel.mass),
    }


def _wait_for_krpc(timeout_s: float = 180.0):
    import krpc

    deadline = time.monotonic() + timeout_s
    last_print = 0.0
    while time.monotonic() < deadline:
        try:
            conn = krpc.connect(name="Mariner9Mission", address="127.0.0.1", rpc_port=50000, stream_port=50001)
            print("[kRPC] Подключено к KSP!")
            return conn
        except Exception:
            if time.monotonic() - last_print >= 5.0:
                print("[kRPC] Ожидание запуска KSP и сервера kRPC (127.0.0.1:50000)...")
                last_print = time.monotonic()
            time.sleep(1.0)
    raise TimeoutError("Не удалось подключиться к kRPC.")


def run_mission() -> dict:
    conn = _wait_for_krpc()
    vessel = conn.space_center.active_vessel
    meta: dict = {}

    print("[1/5] Ожидание стартового окна на стартовом столе...")
    warp_to_window_on_pad(conn, lead_hours=2.0)

    print("[2/5] Выведение на опорную орбиту Кербина (100 км, парабола)...")
    with TelemetryLogger(TELEMETRY_DIR / "ksp_ascent.csv") as log:
        meta["ascent"] = launch_to_orbit(conn, vessel, logger=log)

    print("[3/5] Поиск 3D-узла встречи с Дюной и разгон TDI...")
    with TelemetryLogger(TELEMETRY_DIR / "ksp_tdi_burn.csv") as log:
        meta["transfer_plan"], meta["tdi_burn"] = plan_and_burn_transfer(conn, vessel, logger=log)

    print("[4/5] Перелёт до SOI Дюны (+ TCM-1) и торможение захвата DOI...")
    with (
        TelemetryLogger(TELEMETRY_DIR / "ksp_transfer.csv") as log_tr,
        TelemetryLogger(TELEMETRY_DIR / "ksp_capture.csv") as log_cap,
    ):
        tcm_info, cap_info, tr_days = coast_and_capture(conn, vessel, transfer_logger=log_tr, capture_logger=log_cap)
        if tcm_info is not None:
            meta["tcm1"] = tcm_info
        meta["capture_burn"] = cap_info
        meta["transfer_duration_days"] = tr_days

    print("[5/5] Запись одного полного витка вокруг Дюны...")
    meta["duna_orbit"] = _record_duna_orbit(conn, vessel, TELEMETRY_DIR / "ksp_duna_orbit.csv")

    meta_path = TELEMETRY_DIR / "ksp_mission_meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Полёт завершён! Метаданные сохранены в {meta_path}")
    return meta


if __name__ == "__main__":
    run_mission()
