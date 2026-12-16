"""CLI-интерфейс проекта «Маринер-9» (моделирование, полёт в KSP, верификация, анимация)."""

from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

from .animate import generate_trajectory_animation
from .compare import run_comparison
from .flight import (
    coast_to_duna,
    execute_node,
    launch_to_orbit,
    plan_capture,
    plan_deorbit,
    plan_transfer,
    separate_probe_and_deploy_solar,
)
from .model import run_all_models
from .plots import generate_all_plots
from .telemetry import record, sample

ROOT = Path(__file__).resolve().parent.parent


def _analyze(path: Path, output: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("Telemetry file is empty")
    data = [r for r in rows if r.get("ut") and r.get("altitude_m") and r.get("orbital_speed_m_s")]
    if not data:
        raise ValueError("No valid telemetry rows")
    start_ut = float(data[0]["ut"])
    time_hours = [(float(r["ut"]) - start_ut) / 3600 for r in data]
    altitude_km = [float(r["altitude_m"]) / 1000 for r in data]
    orbital_speed = [float(r["orbital_speed_m_s"]) for r in data]
    masses = [float(r["mass_kg"]) for r in data if r.get("mass_kg")]
    bodies = sorted({r["body"] for r in data})

    fig, axes = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
    axes[0].plot(time_hours, altitude_km, color="#1F5FA8", lw=2.0)
    axes[0].set_ylabel("Высота над телом, км")
    axes[1].plot(time_hours, orbital_speed, color="#E65100", lw=2.0)
    axes[1].set_ylabel("Орбитальная скорость, м/с")
    axes[1].set_xlabel("Время от начала записи, часы")
    for ax in axes:
        ax.grid(True, linestyle="--", alpha=0.35)
    fig.suptitle("Маринер-9 в KSP: анализ записанной телеметрии")
    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180)
    plt.close(fig)
    print(f"Chart saved to {output}")
    print(f"Samples: {len(data)}; bodies: {', '.join(bodies)}")
    print(f"Maximum altitude: {max(altitude_km):.1f} km; maximum orbital speed: {max(orbital_speed):.1f} m/s")
    if len(masses) >= 2:
        print(f"Recorded mass change: {masses[0] - masses[-1]:.1f} kg")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mariner 9: Python numerical model + KSP kRPC mission")
    sub = parser.add_subparsers(dest="command", required=True)

    # Оффлайн-команды (без KSP)
    sub.add_parser("simulate", help="Run all Python RK4 numerical models (Earth-Mars 1971 & Kerbin-Duna)")
    sub.add_parser("compare", help="Compare Python model, KSP telemetry, and NASA 1971 data + generate plots")
    anim = sub.add_parser("animate", help="Generate dual-panel interplanetary trajectory GIF animation")
    anim.add_argument("--out", type=Path, default=ROOT / "output" / "video" / "mariner9_trajectory.gif")
    anim.add_argument("--frames", type=int, default=90)
    analyze = sub.add_parser("analyze", help="Plot a recorded CSV without KSP")
    analyze.add_argument("csv", type=Path)
    analyze.add_argument("--out", type=Path, default=Path("output/plots/telemetry_custom.png"))

    # KSP kRPC команды
    launch = sub.add_parser("launch", help="Automatic Kerbin launch and circularization")
    launch.add_argument("--altitude-km", type=float, default=100)
    launch.add_argument("--max-auto-stages", type=int, default=2)
    transfer = sub.add_parser("plan-transfer", help="Plan and refine a Duna transfer node")
    transfer.add_argument("--search-days", type=float, default=1000)
    sub.add_parser("burn-transfer", help="Execute next node only if Duna encounter is predicted")
    sub.add_parser("separate-probe", help="Separate Mariner-9 probe and deploy solar panels")
    sub.add_parser("coast-to-duna", help="Warp to Duna through predicted SOI transitions")
    sub.add_parser("burn-node", help="Execute the next maneuver node")
    capture = sub.add_parser("plan-capture", help="Create a Duna capture node")
    capture.add_argument("--apoapsis-km", type=float, default=1680)
    deorbit = sub.add_parser("plan-deorbit", help="Create a Duna deorbit node at apoapsis using deorbit formula")
    deorbit.add_argument("--entry-km", type=float, default=20.0)
    rec = sub.add_parser("record", help="Record read-only telemetry")
    rec.add_argument("--out", type=Path, default=Path("telemetry/telemetry.csv"))
    rec.add_argument("--interval", type=float, default=1)
    rec.add_argument("--duration", type=float, default=3600)
    sub.add_parser("status", help="Print current active-vessel telemetry")

    args = parser.parse_args(argv)

    if args.command == "simulate":
        ascent, em, kd = run_all_models(ROOT)
        print(f"Kerbin ascent: {ascent.final_periapsis_m/1000:.1f}x{ascent.final_apoapsis_m/1000:.1f} km, total dv={ascent.total_delta_v_used_m_s:.1f} m/s")
        print(f"Earth->Mars 1971: TOF={em.transfer_time_days:.2f} d, C3={em.c3_km2_s2:.2f}, MOI dv={em.capture_delta_v_finite_m_s:.1f} m/s, fuel={em.probe_fuel_used_kg:.1f} kg")
        print(f"Kerbin->Duna:     TOF={kd.transfer_time_days:.2f} d, TDI dv={kd.delta_v_departure_m_s:.1f} m/s, DOI dv={kd.capture_delta_v_finite_m_s:.1f} m/s, e={kd.capture_eccentricity:.4f}")
        return 0

    if args.command == "compare":
        report = run_comparison(ROOT)
        plots = generate_all_plots(report, ROOT)
        print(f"Generated {len(plots)} figures in {ROOT / 'output' / 'plots'}")
        print(f"KSP telemetry integrated: {'YES' if report.has_ksp else 'NO (model + NASA only)'}")
        return 0

    if args.command == "animate":
        report = run_comparison(ROOT)
        gif_path = generate_trajectory_animation(report, args.out, n_frames=args.frames)
        print(f"Animation saved to {gif_path}")
        return 0

    if args.command == "analyze":
        _analyze(args.csv, args.out)
        return 0

    import krpc

    conn = krpc.connect(name="Mariner 9 - Kerbin to Duna")
    try:
        vessel = conn.space_center.active_vessel
        if vessel is None:
            raise RuntimeError("No active vessel in flight scene")
        if args.command == "launch":
            launch_to_orbit(conn, vessel, args.altitude_km * 1000, args.max_auto_stages)
        elif args.command == "plan-transfer":
            plan_transfer(conn, vessel, args.search_days)
        elif args.command in ("burn-node", "burn-transfer"):
            nodes = vessel.control.nodes
            if not nodes:
                raise RuntimeError("No maneuver node on the active vessel")
            execute_node(conn, vessel, nodes[0], require_duna_encounter=args.command == "burn-transfer")
        elif args.command == "separate-probe":
            separate_probe_and_deploy_solar(conn, vessel)
        elif args.command == "plan-capture":
            plan_capture(conn, vessel, args.apoapsis_km * 1000)
        elif args.command == "plan-deorbit":
            plan_deorbit(conn, vessel, args.entry_km * 1000)
        elif args.command == "coast-to-duna":
            coast_to_duna(conn, vessel)
        elif args.command == "record":
            record(conn, vessel, args.out, args.interval, args.duration)
        elif args.command == "status":
            for key, value in sample(conn, vessel).items():
                print(f"{key}: {value}")
        return 0
    finally:
        if args.command in ("launch", "burn-node", "burn-transfer"):
            try:
                vessel.control.throttle = 0
                if hasattr(vessel.auto_pilot, "disengage"):
                    vessel.auto_pilot.disengage()
            except Exception:
                pass
        conn.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, TimeoutError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
