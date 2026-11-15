from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

from .flight import coast_to_duna, execute_node, launch_to_orbit, plan_capture, plan_transfer
from .telemetry import record, sample


def _analyze(path: Path, output: Path) -> None:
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
    axes[0].plot(time_hours, altitude_km)
    axes[0].set_ylabel("Высота над телом, км")
    axes[1].plot(time_hours, orbital_speed)
    axes[1].set_ylabel("Орбитальная скорость, м/с")
    axes[1].set_xlabel("Время от начала записи, часы")
    for ax in axes:
        ax.grid(True)
    fig.suptitle("Маринер-9 в KSP: телеметрия")
    fig.tight_layout()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160)
    plt.close(fig)
    print(f"Chart saved to {output}")
    print(f"Samples: {len(data)}; bodies: {', '.join(bodies)}")
    print(f"Maximum altitude: {max(altitude_km):.1f} km; maximum orbital speed: {max(orbital_speed):.1f} m/s")
    if len(masses) >= 2:
        print(f"Recorded mass change: {masses[0] - masses[-1]:.1f} kg")
    last = data[-1]
    circular_rows = [r for r in data if r.get("eccentricity") and r.get("body_mu_m3_s2")
                     and r.get("body_radius_m") and float(r["eccentricity"]) < 0.05]
    if circular_rows:
        errors = []
        for row in circular_rows:
            radius = float(row["body_radius_m"]) + float(row["altitude_m"])
            expected = math.sqrt(float(row["body_mu_m3_s2"]) / radius)
            errors.append(abs(float(row["orbital_speed_m_s"]) - expected))
        print(f"Circular-orbit samples: {len(errors)}; mean |measured - sqrt(mu/r)|: {sum(errors) / len(errors):.2f} m/s")
    if last["body"] == "Duna" and last.get("eccentricity"):
        eccentricity = float(last["eccentricity"])
        periapsis = float(last["periapsis_altitude_m"])
        atmosphere = float(last["body_atmosphere_depth_m"])
        print("Stable Duna orbit achieved" if eccentricity < 1 and periapsis > atmosphere
              else "Duna capture or safe periapsis not yet achieved")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mariner 9 inspired Kerbin–Duna mission")
    sub = parser.add_subparsers(dest="command", required=True)
    launch = sub.add_parser("launch", help="Automatic Kerbin launch and circularization")
    launch.add_argument("--altitude-km", type=float, default=100)
    launch.add_argument("--max-auto-stages", type=int, default=0)
    transfer = sub.add_parser("plan-transfer", help="Create an approximate Duna transfer node")
    transfer.add_argument("--search-days", type=float, default=1000)
    sub.add_parser("burn-transfer", help="Execute next node only if Duna encounter is predicted")
    sub.add_parser("coast-to-duna", help="Warp to Duna through predicted SOI transitions")
    sub.add_parser("burn-node", help="Execute the next maneuver node")
    capture = sub.add_parser("plan-capture", help="Create a Duna capture node")
    capture.add_argument("--apoapsis-km", type=float, default=2000)
    rec = sub.add_parser("record", help="Record read-only telemetry")
    rec.add_argument("--out", type=Path, default=Path("data/telemetry.csv"))
    rec.add_argument("--interval", type=float, default=1)
    rec.add_argument("--duration", type=float, default=3600)
    analyze = sub.add_parser("analyze", help="Plot a recorded CSV without KSP")
    analyze.add_argument("csv", type=Path)
    analyze.add_argument("--out", type=Path, default=Path("data/telemetry.png"))
    sub.add_parser("status", help="Print current active-vessel telemetry")
    args = parser.parse_args(argv)

    if args.command == "analyze":
        _analyze(args.csv, args.out)
        return 0

    import krpc

    try:
        conn = krpc.connect(name="Mariner 9 - Kerbin to Duna")
    except ValueError as exc:
        if "invalid type" in str(exc).lower():
            raise RuntimeError(
                "The Python kRPC client is incompatible with the kRPC server. "
                "Activate .venv and run: python -m pip install --upgrade "
                "\"krpc>=0.7,<0.8\""
            ) from exc
        raise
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
        elif args.command == "plan-capture":
            plan_capture(conn, vessel, args.apoapsis_km * 1000)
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
                vessel.auto_pilot.engaged = False
            except Exception:
                pass
        conn.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, TimeoutError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
