from __future__ import annotations

import math

G0 = 9.80665


def circularization_delta_v(mu: float, apoapsis_radius: float, semi_major_axis: float) -> float:
    if mu <= 0 or apoapsis_radius <= 0 or semi_major_axis <= 0:
        raise ValueError("Orbital parameters must be positive")
    before = math.sqrt(mu * (2 / apoapsis_radius - 1 / semi_major_axis))
    after = math.sqrt(mu / apoapsis_radius)
    return after - before


def hohmann_transfer(mu: float, origin_radius: float, target_radius: float) -> tuple[float, float]:
    if mu <= 0 or origin_radius <= 0 or target_radius <= origin_radius:
        raise ValueError("Expected an outward transfer between positive orbital radii")
    transfer_axis = (origin_radius + target_radius) / 2
    departure_speed = math.sqrt(mu * (2 / origin_radius - 1 / transfer_axis))
    circular_speed = math.sqrt(mu / origin_radius)
    transfer_time = math.pi * math.sqrt(transfer_axis**3 / mu)
    return departure_speed - circular_speed, transfer_time


def phase_angle(mu: float, target_radius: float, transfer_time: float) -> float:
    if mu <= 0 or target_radius <= 0 or transfer_time <= 0:
        raise ValueError("Orbital parameters must be positive")
    target_motion = math.sqrt(mu / target_radius**3) * transfer_time
    return (math.pi - target_motion) % (2 * math.pi)


def parking_escape_delta_v(mu: float, parking_radius: float, excess_speed: float) -> float:
    if mu <= 0 or parking_radius <= 0 or excess_speed < 0:
        raise ValueError("Invalid departure parameters")
    return math.sqrt(excess_speed**2 + 2 * mu / parking_radius) - math.sqrt(mu / parking_radius)


def capture_delta_v(mu: float, periapsis_radius: float, current_axis: float, target_apoapsis_radius: float) -> float:
    if mu <= 0 or periapsis_radius <= 0 or target_apoapsis_radius < periapsis_radius:
        raise ValueError("Invalid capture orbit")
    current_speed = math.sqrt(mu * (2 / periapsis_radius - 1 / current_axis))
    target_axis = (periapsis_radius + target_apoapsis_radius) / 2
    target_speed = math.sqrt(mu * (2 / periapsis_radius - 1 / target_axis))
    return target_speed - current_speed


def burn_duration(delta_v: float, thrust: float, isp_seconds: float, mass: float) -> float:
    if delta_v < 0 or thrust <= 0 or isp_seconds <= 0 or mass <= 0:
        raise ValueError("Burn requires positive thrust, Isp and mass")
    exhaust_speed = isp_seconds * G0
    final_mass = mass * math.exp(-delta_v / exhaust_speed)
    return (mass - final_mass) * exhaust_speed / thrust
