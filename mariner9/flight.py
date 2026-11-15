from __future__ import annotations

import math
import time

from .physics import (
    burn_duration,
    capture_delta_v,
    circularization_delta_v,
    hohmann_transfer,
    parking_escape_delta_v,
    phase_angle,
)


def _check_body(vessel, expected: str) -> None:
    actual = vessel.orbit.body.name
    if actual != expected:
        raise RuntimeError(f"Expected {expected} SOI; active vessel is in {actual} SOI")


def _wait_until(predicate, description: str, timeout: float, interval: float = 0.2) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Timed out waiting for {description}")
        time.sleep(interval)


def _attempt_stage(vessel, remaining: list[int]) -> None:
    if vessel.available_thrust >= 1:
        return
    if remaining[0] <= 0:
        raise RuntimeError("No thrust. Check staging or increase --max-auto-stages")
    vessel.control.throttle = 0
    vessel.control.activate_next_stage()
    remaining[0] -= 1
    time.sleep(1)
    vessel.control.throttle = 1
    if vessel.available_thrust < 1:
        raise RuntimeError("No thrust after staging; stopping the mission")


def _predicted_duna_orbit(node):
    orbit = node.orbit
    for _ in range(4):
        if orbit is None:
            return None
        if orbit.body.name == "Duna":
            return orbit
        orbit = orbit.next_orbit
    return None


def launch_to_orbit(conn, vessel, target_altitude: float, max_auto_stages: int) -> None:
    _check_body(vessel, "Kerbin")
    if target_altitude <= vessel.orbit.body.atmosphere_depth + 10000:
        raise ValueError("Parking orbit must be above Kerbin's atmosphere")
    if max_auto_stages < 0:
        raise ValueError("max_auto_stages must be nonnegative")

    control = vessel.control
    ap = vessel.auto_pilot
    ap.target_pitch_and_heading(90, 90)
    control.sas = False
    control.rcs = False
    ap.engaged = True
    control.throttle = 1
    print("Ignition and launch")
    control.activate_next_stage()
    time.sleep(1)
    remaining = [max_auto_stages]
    start = time.monotonic()
    turn_start, turn_end = 1000.0, 45000.0
    last_pitch = 90.0
    try:
        while vessel.orbit.apoapsis_altitude < target_altitude:
            if time.monotonic() - start > 1200:
                raise TimeoutError("Ascent did not reach the target apoapsis in 20 minutes")
            altitude = vessel.flight().mean_altitude
            if altitude > turn_start:
                fraction = min(1.0, max(0.0, (altitude - turn_start) / (turn_end - turn_start)))
                pitch = 90 - 85 * fraction
                if abs(pitch - last_pitch) >= 1:
                    ap.target_pitch_and_heading(pitch, 90)
                    last_pitch = pitch
            if vessel.orbit.apoapsis_altitude >= target_altitude * 0.9:
                control.throttle = 0.25
            else:
                control.throttle = 1
            _attempt_stage(vessel, remaining)
            time.sleep(0.2)
        control.throttle = 0
        print(f"Target apoapsis reached: {vessel.orbit.apoapsis_altitude / 1000:.1f} km")
        atmosphere_limit = vessel.orbit.body.atmosphere_depth + 1000
        _wait_until(lambda: vessel.flight().mean_altitude >= atmosphere_limit,
                    "leaving the atmosphere", 1200)
        orbit = vessel.orbit
        delta_v = circularization_delta_v(
            orbit.body.gravitational_parameter, orbit.apoapsis, orbit.semi_major_axis
        )
        if delta_v <= 0:
            raise RuntimeError("Circularization node is not prograde; inspect the orbit")
        node = control.add_node(conn.space_center.ut + orbit.time_to_apoapsis, prograde=delta_v)
        print(f"Circularization node: {delta_v:.1f} m/s")
        execute_node(conn, vessel, node)
        if vessel.orbit.periapsis_altitude <= vessel.orbit.body.atmosphere_depth:
            raise RuntimeError("Circularization ended below the atmosphere; adjust the craft or burn")
        print("Kerbin parking orbit reached")
    finally:
        control.throttle = 0


def execute_node(conn, vessel, node, *, require_duna_encounter: bool = False) -> None:
    if require_duna_encounter:
        encounter = _predicted_duna_orbit(node)
        if encounter is None:
            raise RuntimeError("Node does not predict a Duna SOI encounter; adjust it before burning")
        if encounter.periapsis_altitude <= encounter.body.atmosphere_depth + 10000:
            raise RuntimeError("Predicted Duna periapsis is too low for safe propulsive capture")
    if node.delta_v <= 0:
        raise ValueError("Node requires positive delta-v")
    vessel.control.throttle = 0
    thrust = vessel.available_thrust
    if thrust <= 0:
        raise RuntimeError("No available thrust for the maneuver")
    estimated = burn_duration(node.delta_v, thrust, vessel.specific_impulse, vessel.mass)
    ap = vessel.auto_pilot
    ap.reference_frame = node.reference_frame
    ap.target_direction = (0, 1, 0)
    ap.engaged = True
    _wait_until(lambda: ap.error <= 5, "maneuver alignment", 120)

    start_ut = node.ut - estimated / 2
    now = conn.space_center.ut
    if start_ut < now - 5:
        raise RuntimeError("Maneuver burn start has passed; replan the node")
    if start_ut - now > 40:
        conn.space_center.warp_to(start_ut - 30)
    _wait_until(lambda: conn.space_center.ut >= start_ut,
                "burn start", max(60, start_ut - conn.space_center.ut + 120))
    print(f"Burning {node.delta_v:.1f} m/s; estimated {estimated:.1f} s")
    wall_deadline = time.monotonic() + max(120, estimated * 4 + 60)
    previous_remaining = node.remaining_delta_v
    stalled_since = time.monotonic()
    try:
        while True:
            remaining = node.remaining_delta_v
            if remaining <= 1.0:
                break
            if time.monotonic() > wall_deadline:
                raise TimeoutError("Burn did not finish within the expected time")
            if vessel.available_thrust < 1:
                raise RuntimeError("Thrust lost during maneuver; check fuel and staging")
            if ap.error > 15:
                vessel.control.throttle = 0
                raise RuntimeError("Vessel lost maneuver alignment")
            acceleration = vessel.available_thrust / vessel.mass
            vessel.control.throttle = min(1.0, max(0.05, remaining / max(1.0, acceleration * 3)))
            if remaining < previous_remaining - 0.25:
                stalled_since = time.monotonic()
            if time.monotonic() - stalled_since > 20:
                raise RuntimeError("Remaining delta-v stopped decreasing")
            previous_remaining = remaining
            time.sleep(0.1)
    finally:
        vessel.control.throttle = 0
    node.remove()
    print("Maneuver complete")


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b) -> tuple[float, float, float]:
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _phase_at(kerbin, duna, ut: float, frame) -> float:
    k = kerbin.orbit.position_at(ut, frame)
    d = duna.orbit.position_at(ut, frame)
    future_k = kerbin.orbit.position_at(ut + 3600, frame)
    normal = _cross(k, future_k)
    return math.atan2(_dot(_cross(k, d), normal), _dot(k, d) * math.sqrt(_dot(normal, normal))) % (2 * math.pi)


def plan_transfer(conn, vessel, search_days: float = 1000) -> None:
    _check_body(vessel, "Kerbin")
    if vessel.orbit.periapsis_altitude <= vessel.orbit.body.atmosphere_depth:
        raise RuntimeError("A stable Kerbin parking orbit is required")
    if search_days <= 0:
        raise ValueError("search_days must be positive")
    bodies = conn.space_center.bodies
    kerbin, duna = bodies["Kerbin"], bodies["Duna"]
    sun = kerbin.orbit.body
    if duna.orbit.body.name != sun.name:
        raise RuntimeError("Kerbin and Duna must orbit the same star")
    mu = sun.gravitational_parameter
    v_inf, transfer_time = hohmann_transfer(mu, kerbin.orbit.semi_major_axis, duna.orbit.semi_major_axis)
    desired_phase = phase_angle(mu, duna.orbit.semi_major_axis, transfer_time)
    frame = sun.non_rotating_reference_frame
    now = conn.space_center.ut
    current_phase = _phase_at(kerbin, duna, now, frame)
    relative_rate = 2 * math.pi / kerbin.orbit.period - 2 * math.pi / duna.orbit.period
    if relative_rate <= 0:
        raise RuntimeError("Unexpected orbital periods for an outward transfer")
    approximate_window = now + (current_phase - desired_phase) % (2 * math.pi) / relative_rate
    if approximate_window - now > search_days * 86400:
        raise RuntimeError("Next transfer window lies outside --search-days")
    step = 21600.0
    best_ut, best_error = approximate_window, float("inf")
    for index in range(-80, 81):
        candidate = max(now, approximate_window + index * step)
        angle = _phase_at(kerbin, duna, candidate, frame)
        error = abs((angle - desired_phase + math.pi) % (2 * math.pi) - math.pi)
        if error < best_error:
            best_ut, best_error = candidate, error
    if best_error > math.radians(2):
        raise RuntimeError("No suitable transfer window found in the search interval")
    orbit = vessel.orbit
    peri_ut = now + orbit.time_to_periapsis
    revolutions = max(0, math.ceil((best_ut - peri_ut) / orbit.period))
    departure_ut = peri_ut + revolutions * orbit.period
    delta_v = parking_escape_delta_v(
        kerbin.gravitational_parameter, orbit.periapsis, v_inf
    )
    if vessel.control.nodes:
        raise RuntimeError("Remove or execute existing maneuver nodes before planning a transfer")
    node = vessel.control.add_node(departure_ut, prograde=delta_v)
    encounter = _predicted_duna_orbit(node)
    print(f"Approximate transfer node at UT {departure_ut:.0f}: {delta_v:.1f} m/s")
    print(f"Ideal transfer time: {transfer_time / 86400:.1f} Earth days")
    if encounter is not None and encounter.body.name == "Duna":
        print(f"Duna encounter predicted; periapsis altitude {encounter.periapsis_altitude / 1000:.1f} km")
    else:
        print("No Duna SOI encounter predicted. Adjust node time/direction and periapsis in KSP.")
        print("The transfer burn command will refuse this node until Duna encounter is predicted.")


def plan_capture(conn, vessel, target_apoapsis_altitude: float) -> None:
    _check_body(vessel, "Duna")
    orbit = vessel.orbit
    body = orbit.body
    if orbit.eccentricity < 1:
        raise RuntimeError("Vessel is already in a closed Duna orbit")
    if orbit.periapsis_altitude <= body.atmosphere_depth + 10000:
        raise RuntimeError("Periapsis is too low for a safe propulsive capture; correct the approach")
    target_radius = body.equatorial_radius + target_apoapsis_altitude
    delta_v = capture_delta_v(body.gravitational_parameter, orbit.periapsis,
                              orbit.semi_major_axis, target_radius)
    if delta_v >= 0:
        raise RuntimeError("Capture calculation did not produce a retrograde burn")
    if vessel.control.nodes:
        raise RuntimeError("Remove or execute existing maneuver nodes before planning capture")
    node = vessel.control.add_node(conn.space_center.ut + orbit.time_to_periapsis,
                                   prograde=delta_v)
    print(f"Duna capture node: {delta_v:.1f} m/s at periapsis")
    print(f"Target apoapsis: {target_apoapsis_altitude / 1000:.1f} km")
    print("Run burn-node to execute it")


def coast_to_duna(conn, vessel) -> None:
    if vessel.orbit.body.name not in ("Kerbin", "Sun", "Duna"):
        raise RuntimeError("Expected Kerbin, Sun or Duna SOI")
    for _ in range(3):
        orbit = vessel.orbit
        if orbit.body.name == "Duna":
            print(f"Entered Duna SOI; periapsis {orbit.periapsis_altitude / 1000:.1f} km")
            return
        next_orbit = orbit.next_orbit
        if next_orbit is None or next_orbit.body.name not in ("Sun", "Duna"):
            raise RuntimeError("No predicted path to Duna; correction maneuver needed")
        wait = orbit.time_to_soi_change
        if not math.isfinite(wait) or wait <= 0:
            raise RuntimeError("Invalid predicted SOI transition time")
        print(f"Coasting from {orbit.body.name} toward {next_orbit.body.name}; {wait / 86400:.1f} days")
        if wait > 180:
            conn.space_center.warp_to(conn.space_center.ut + wait - 120)
        _wait_until(lambda: vessel.orbit.body.name != orbit.body.name,
                    "SOI transition", 300, interval=1)
    raise RuntimeError("Did not enter Duna SOI after predicted transitions")
