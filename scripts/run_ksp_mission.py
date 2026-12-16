"""Полностью автоматический сквозной прогон миссии «Маринер-9» в KSP 1.12.5 через kRPC.

Этапы автоматического полёта (`craft/Mariner-9.craft`):
  1. Установка `Mariner-9` на стартовый стол (LaunchPad), запуск записи экрана (`screencapture -v`).
  2. Старт с Кербина, гравитационный разворот, отделение 1-й ступени (`Vector` -> `Skipper`),
     сброс обтекателя AE-FF2 на h > 60 км, выход на круговую опорную орбиту 100 км (`ksp_ascent.csv`).
  3. Расчёт и оптимизация стартового окна Кербин → Дюна (автопоиск встречи с Дюной, перицентр ~130 км),
     выполнение разгонного импульса TDI 2-й ступенью (`Skipper`).
  4. Отделение АМС «Маринер-9» от разгонного блока, активация двигателя `48-7S Spark`,
     раскрытие 4 солнечных панелей `OX-4L 1×6`.
  5. Межпланетный перелёт в SOI Солнца с записью гелиоцентрической телеметрии (`ksp_transfer.csv`)
     и автоматической коррекцией траектории TCM-1.
  6. Вход в сферу влияния Дюны, планирование и выполнение тормозного манёвра захвата (DOI)
     в перицентре Дюны на эллиптическую орбиту ~130 × 1680 км (e ≈ 0.633, масштабный аналог Mariner 9)
     с записью `ksp_capture.csv`.
  7. Запись 1 полного витка на установившейся орбите Дюны (`ksp_duna_orbit.csv`) и сохранение
     метаданных миссии (`telemetry/ksp_mission_meta.json`), скриншотов и видео.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mariner9.constants import (
    KSP_DUNA_TARGET_APOAPSIS_M,
    KSP_DUNA_TARGET_PERIAPSIS_M,
    KSP_PARKING_ALTITUDE_M,
)
from mariner9.flight import (
    coast_to_duna,
    execute_node,
    launch_to_orbit,
    plan_capture,
    plan_transfer,
    separate_probe_and_deploy_solar,
    warp_to_duna_window_on_pad,
)
from mariner9.telemetry import TelemetryLogger

KSP_BASE = Path("/Users/egor/Library/Application Support/Steam/steamapps/common/Kerbal Space Program")
CRAFT_SRC = ROOT / "craft" / "Mariner-9.craft"
TELEMETRY_DIR = ROOT / "telemetry"
SCREENSHOTS_DIR = ROOT / "screenshots"
VIDEO_DIR = ROOT / "output" / "video"


def install_craft_to_ksp() -> list[Path]:
    """Копирует `craft/Mariner-9.craft` в VAB-папки KSP (глобальную и во все сохранения)."""
    copied: list[Path] = []
    if not CRAFT_SRC.exists() or not KSP_BASE.exists():
        return copied

    targets = [KSP_BASE / "Ships" / "VAB"]
    saves_dir = KSP_BASE / "saves"
    if saves_dir.exists():
        for save in saves_dir.iterdir():
            vab = save / "Ships" / "VAB"
            if vab.exists():
                targets.append(vab)

    for dest_dir in targets:
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            dst = dest_dir / CRAFT_SRC.name
            shutil.copy2(CRAFT_SRC, dst)
            copied.append(dst)
        except Exception as exc:
            print(f"[WARN] Не удалось скопировать в {dest_dir}: {exc}")
    return copied


def _wait_for_krpc(timeout_s: float = 180.0):
    import krpc

    deadline = time.monotonic() + timeout_s
    last_msg = 0.0
    while time.monotonic() < deadline:
        try:
            conn = krpc.connect(name="Mariner9MissionRunner", address="127.0.0.1", rpc_port=50000, stream_port=50001)
            print("[kRPC] Успешно подключено к KSP!")
            return conn
        except Exception:
            if time.monotonic() - last_msg >= 5.0:
                print("[kRPC] Ожидание подключения к kRPC (127.0.0.1:50000)...")
                last_msg = time.monotonic()
            time.sleep(1.0)
    raise TimeoutError("Не удалось подключиться к kRPC за отведённое время.")


def _wait_for_flight_scene(conn, timeout_s: float = 60.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            if str(conn.krpc.current_game_scene).endswith("flight"):
                v = conn.space_center.active_vessel
                _ = v.mass
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise TimeoutError("Сцена полёта не загрузилась вовремя.")


def _take_screenshot(name: str) -> None:
    try:
        SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        path = SCREENSHOTS_DIR / name
        subprocess.run(["screencapture", "-x", str(path)], check=False, timeout=5)
        print(f"[SHOT] Сохранён скриншот: {path.name}")
    except Exception as exc:
        print(f"[WARN] Скриншот {name} не создан: {exc}")


def _start_video_recording(mov_path: Path) -> subprocess.Popen | None:
    try:
        mov_path.parent.mkdir(parents=True, exist_ok=True)
        if mov_path.exists():
            mov_path.unlink()
        proc = subprocess.Popen(
            ["screencapture", "-v", "-x", str(mov_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"[VIDEO] Запущена запись экрана -> {mov_path}")
        return proc
    except Exception as exc:
        print(f"[WARN] Не удалось запустить запись экрана: {exc}")
        return None


def _stop_video_recording(proc: subprocess.Popen | None, mov_path: Path, mp4_path: Path) -> None:
    if proc is None:
        return
    try:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=15)
        print(f"[VIDEO] Запись экрана остановлена ({mov_path})")
    except Exception:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            pass

    # Сжимаем .mov в компактный .mp4 с помощью штатного macOS avconvert
    if mov_path.exists() and mov_path.stat().st_size > 10_000:
        try:
            if mp4_path.exists():
                mp4_path.unlink()
            subprocess.run(
                [
                    "/usr/bin/avconvert",
                    "--source",
                    str(mov_path),
                    "--output",
                    str(mp4_path),
                    "--preset",
                    "Preset1280x720",
                    "--replace",
                ],
                check=False,
                timeout=180,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if mp4_path.exists() and mp4_path.stat().st_size > 10_000:
                print(f"[VIDEO] Сконвертировано в MP4: {mp4_path} ({mp4_path.stat().st_size / 1e6:.1f} МБ)")
                mov_path.unlink(missing_ok=True)
        except Exception as exc:
            print(f"[WARN] Конвертация avconvert не выполнена: {exc}")


def _record_duna_orbit(conn, vessel, out_csv: Path) -> dict[str, float]:
    """Записывает 1 полный виток установившейся орбиты АМС «Маринер-9» вокруг Дюны."""
    orbit = vessel.orbit
    period_s = float(orbit.period)
    if not math.isfinite(period_s) or period_s <= 0:
        raise RuntimeError("Vessel is not in a closed Duna orbit")

    n_samples = 60
    t_start = float(conn.space_center.ut)
    print(f"[ORBIT] Запись полного витка вокруг Дюны (T = {period_s / 3600.0:.2f} ч, {n_samples} точек)...")

    with TelemetryLogger(out_csv) as logger:
        logger.log(conn, vessel, phase="DUNA_ORBIT")
        for idx in range(1, n_samples + 1):
            target_ut = t_start + period_s * (idx / n_samples)
            if target_ut > float(conn.space_center.ut) + 5.0:
                conn.space_center.warp_to(target_ut)
            time.sleep(0.05)
            logger.log(conn, vessel, phase="DUNA_ORBIT")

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


def run_mission(
    *,
    launch_new: bool = True,
    record_video: bool = True,
    resume_save: str | None = None,
) -> dict[str, Any]:
    copied = install_craft_to_ksp()
    print(f"[CRAFT] Скопировано Mariner-9.craft в {len(copied)} каталогов KSP.")

    conn = _wait_for_krpc(timeout_s=240.0)
    sc = conn.space_center
    meta: dict[str, Any] = {}

    mov_path = VIDEO_DIR / ("ksp_mariner9_transfer.mov" if resume_save else "ksp_mariner9_flight.mov")
    mp4_path = VIDEO_DIR / ("02_ksp_duna_transfer_capture_720p.mp4" if resume_save else "ksp_mariner9_flight.mp4")
    video_proc: subprocess.Popen | None = None

    # Если продолжаем с контрольной точки после старта, подтягиваем уже записанные метрики выведения
    ascent_csv = TELEMETRY_DIR / "ksp_ascent.csv"
    if resume_save and ascent_csv.exists():
        import pandas as pd

        adf = pd.read_csv(ascent_csv)
        if len(adf) > 5:
            t0 = float(adf["ut"].iloc[0])
            # Ищем резкий скачок массы при отделении 1-й ступени (> 5000 кг между соседними точками)
            dm = adf["mass_kg"].diff()
            sep_idx = int(dm.idxmin()) if dm.min() < -4000.0 else 0
            meta["ascent"] = {
                "liftoff_ut": t0,
                "liftoff_mass_kg": float(adf["mass_kg"].iloc[0]),
                "stage1_sep_time_s": float(adf["ut"].iloc[sep_idx] - t0) if sep_idx > 0 else 0.0,
                "stage1_sep_altitude_m": float(adf["altitude_m"].iloc[sep_idx]) if sep_idx > 0 else 0.0,
                "parking_periapsis_m": float(adf["periapsis_altitude_m"].iloc[-1]),
                "parking_apoapsis_m": float(adf["apoapsis_altitude_m"].iloc[-1]),
                "parking_eccentricity": float(adf["eccentricity"].iloc[-1]),
                "parking_speed_m_s": float(adf["orbital_speed_m_s"].iloc[-1]),
                "parking_mass_kg": float(adf["mass_kg"].iloc[-1]),
            }

    try:
        if resume_save:
            print(f"[SAVE] Загрузка контрольного сохранения '{resume_save}'...")
            sc.load(resume_save)
            _wait_for_flight_scene(conn, timeout_s=60.0)
            time.sleep(1.0)
        elif launch_new:
            print("[LAUNCH] Вывод Mariner-9 на стартовый стол (LaunchPad)...")
            sc.launch_vessel("VAB", "Mariner-9", "LaunchPad", recover=True, crew=[], flag_url="")
            _wait_for_flight_scene(conn, timeout_s=60.0)
            time.sleep(2.0)
            # Перематываем время на стартовом столе (100 000x!) прямо в стартовое окно Кербин -> Дюна
            # ДО включения записи видео — чтобы сразу после выхода на орбиту Кербина лететь к Дюне!
            warp_to_duna_window_on_pad(conn, lead_hours=4.0)
            time.sleep(1.0)

        vessel = sc.active_vessel
        if record_video:
            video_proc = _start_video_recording(mov_path)
            time.sleep(0.5)

        # === ЭТАП 1: СТАРТ С КЕРБИНА И ВЫХОД НА ОПОРНУЮ ОРБИТУ 100 КМ ===
        if vessel.orbit.body.name == "Kerbin" and vessel.orbit.periapsis_altitude < 70_000.0:
            _take_screenshot("01_launch_pad.png")
            ascent_shot_taken = False

            with TelemetryLogger(TELEMETRY_DIR / "ksp_ascent.csv") as ascent_log:
                def _on_ascent_tick(phase: str) -> None:
                    nonlocal ascent_shot_taken
                    row = ascent_log.log(conn, vessel, phase=phase)
                    if not ascent_shot_taken and phase == "ASCENT" and float(row["altitude_m"]) > 12_000.0:
                        _take_screenshot("02_ascent_kerbin.png")
                        ascent_shot_taken = True

                meta["ascent"] = launch_to_orbit(
                    conn,
                    vessel,
                    target_altitude=KSP_PARKING_ALTITUDE_M,
                    max_auto_stages=2,
                    telemetry_cb=_on_ascent_tick,
                )

            try:
                sc.save("m9_parking")
                print("[SAVE] Контрольная точка m9_parking сохранена.")
            except Exception:
                pass

        # === ЭТАП 2: ПЛАНИРОВАНИЕ И ВЫПОЛНЕНИЕ ПЕРЕЛЁТНОГО ИМПУЛЬСА (TDI) ===
        if vessel.orbit.body.name == "Kerbin":
            # Чистим старые узлы, если остались
            for old_node in list(vessel.control.nodes):
                old_node.remove()

            transfer_plan = plan_transfer(
                conn,
                vessel,
                search_days=1000.0,
                target_periapsis_m=KSP_DUNA_TARGET_PERIAPSIS_M,
                auto_refine=True,
            )
            meta["transfer_plan"] = transfer_plan

            if not vessel.control.nodes or transfer_plan.get("has_duna_encounter", 0.0) < 0.5:
                raise RuntimeError("Автопланировщик не смог гарантировать встречу с Дюной.")

            with TelemetryLogger(TELEMETRY_DIR / "ksp_tdi_burn.csv") as tdi_log:
                meta["tdi_burn"] = execute_node(
                    conn,
                    vessel,
                    vessel.control.nodes[0],
                    require_duna_encounter=True,
                    telemetry_cb=lambda ph: tdi_log.log(conn, vessel, phase=ph),
                    phase_label="TDI_BURN",
                )

            # Отделяем зонд «Маринер-9» от 2-й ступени Skipper и раскрываем 4 солнечные панели!
            meta["probe_separation"] = separate_probe_and_deploy_solar(conn, vessel)
            _take_screenshot("03_mariner9_deployed.png")

            try:
                sc.save("m9_transfer")
                print("[SAVE] Контрольная точка m9_transfer сохранена.")
            except Exception:
                pass

        # === ЭТАП 3: МЕЖПЛАНЕТНЫЙ ПЕРЕЛЁТ К ДЮНЕ + КОРРЕКЦИЯ КУРСА TCM-1 ===
        if vessel.orbit.body.name in ("Kerbin", "Sun"):
            t_dep = float(meta.get("tdi_burn", {}).get("burn_end_ut", sc.ut))
            with TelemetryLogger(TELEMETRY_DIR / "ksp_transfer.csv") as tr_log:
                tr_log.log(conn, vessel, phase="TRANSFER_START")
                tcm_stats = coast_to_duna(
                    conn,
                    vessel,
                    telemetry_cb=lambda ph: tr_log.log(conn, vessel, phase=ph),
                    tcm_target_periapsis_m=KSP_DUNA_TARGET_PERIAPSIS_M,
                )
                tr_log.log(conn, vessel, phase="DUNA_SOI_ENTRY")
            meta["tcm1"] = tcm_stats
            meta["duna_soi_entry_ut"] = float(sc.ut)
            meta["transfer_duration_s"] = float(sc.ut) - t_dep
            meta["transfer_duration_days"] = (float(sc.ut) - t_dep) / 86_400.0

            try:
                sc.save("m9_duna_approach")
                print("[SAVE] Контрольная точка m9_duna_approach сохранена.")
            except Exception:
                pass

        # === ЭТАП 4: ТОРМОЗНОЙ МАНЁВР ВЫХОДА НА ОРБИТУ ДЮНЫ (DOI) ===
        if vessel.orbit.body.name == "Duna" and vessel.orbit.eccentricity >= 1.0:
            for old_node in list(vessel.control.nodes):
                old_node.remove()
            meta["capture_plan"] = plan_capture(
                conn,
                vessel,
                target_apoapsis_altitude=KSP_DUNA_TARGET_APOAPSIS_M,
            )
            cap_shot_taken = False
            with TelemetryLogger(TELEMETRY_DIR / "ksp_capture.csv") as cap_log:
                def _on_cap_tick(ph: str) -> None:
                    nonlocal cap_shot_taken
                    cap_log.log(conn, vessel, phase=ph)
                    if not cap_shot_taken:
                        _take_screenshot("04_duna_capture_burn.png")
                        cap_shot_taken = True

                meta["capture_burn"] = execute_node(
                    conn,
                    vessel,
                    vessel.control.nodes[0],
                    telemetry_cb=_on_cap_tick,
                    phase_label="DOI_CAPTURE",
                )

            _take_screenshot("05_duna_orbit.png")
            try:
                sc.save("m9_duna_orbit")
                print("[SAVE] Контрольная точка m9_duna_orbit сохранена.")
            except Exception:
                pass

        # === ЭТАП 5: ЗАПИСЬ 1 ПОЛНОГО ВИТКА НА ОРБИТЕ ДЮНЫ ===
        if vessel.orbit.body.name == "Duna" and vessel.orbit.eccentricity < 1.0:
            meta["duna_orbit"] = _record_duna_orbit(conn, vessel, TELEMETRY_DIR / "ksp_duna_orbit.csv")

        TELEMETRY_DIR.mkdir(parents=True, exist_ok=True)
        meta_path = TELEMETRY_DIR / "ksp_mission_meta.json"
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n[DONE] Миссия Маринер-9 в KSP завершена! Метаданные сохранены в {meta_path}")
        return meta
    finally:
        _stop_video_recording(video_proc, mov_path, mp4_path)
        try:
            conn.close()
        except Exception:
            pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Полностью автоматический прогон Mariner-9 в KSP")
    parser.add_argument("--no-launch", action="store_true", help="Использовать уже активный аппарат")
    parser.add_argument("--no-video", action="store_true", help="Не записывать видео экрана")
    parser.add_argument("--resume", type=str, default=None, help="Загрузить квиксейв перед продолжением")
    args = parser.parse_args()
    run_mission(
        launch_new=not args.no_launch,
        record_video=not args.no_video,
        resume_save=args.resume,
    )


if __name__ == "__main__":
    main()
