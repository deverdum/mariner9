"""Автопилот и планировщик манёвров миссии «Маринер-9» (Кербин → Дюна) через kRPC.

Поддерживает как отдельные CLI-команды (`launch`, `plan-transfer`, `burn-transfer`,
`coast-to-duna`, `plan-capture`, `burn-node`), так и полностью автоматический сквозной
перелёт с отделением зонда, раскрытием 4 солнечных панелей, коррекцией курса TCM-1,
выходом на эллиптическую орбиту Дюны (аналог орбиты Mariner 9, e ≈ 0.63) и записью телеметрии.
"""

from __future__ import annotations

import math
import time
from typing import Callable

from .constants import KSP_DUNA_TARGET_APOAPSIS_M, KSP_DUNA_TARGET_PERIAPSIS_M
from .physics import (
    burn_duration,
    capture_delta_v,
    circularization_delta_v,
    deorbit_delta_v,
    hohmann_transfer,
    parabolic_ascent_pitch_deg,
    parking_escape_delta_v,
    phase_angle,
)


def _engage_ap(ap) -> None:
    if hasattr(ap, "engage") and callable(ap.engage):
        ap.engage()
    else:
        ap.engaged = True


def _disengage_ap(ap) -> None:
    if hasattr(ap, "disengage") and callable(ap.disengage):
        ap.disengage()
    else:
        ap.engaged = False


def _check_body(vessel, expected: str) -> None:
    actual = vessel.orbit.body.name
    if actual != expected:
        raise RuntimeError(f"Expected {expected} SOI; active vessel is in {actual} SOI")


def _wait_until(
    predicate,
    description: str,
    timeout: float,
    interval: float = 0.2,
    tick_cb: Callable[[], None] | None = None,
) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if tick_cb is not None:
            tick_cb()
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Timed out waiting for {description}")
        time.sleep(interval)


def _attempt_stage(vessel, remaining: list[int]) -> bool:
    if vessel.available_thrust >= 1:
        return False
    if remaining[0] <= 0:
        raise RuntimeError("No thrust. Check staging or increase --max-auto-stages")
    vessel.control.throttle = 0
    vessel.control.activate_next_stage()
    remaining[0] -= 1
    time.sleep(0.8)
    vessel.control.throttle = 1
    if vessel.available_thrust < 1:
        raise RuntimeError("No thrust after staging; stopping the mission")
    return True


def _jettison_fairings(vessel) -> bool:
    """Безопасно сбрасывает створки обтекателя AE-FF2 без случайного разделения зонда."""
    jettisoned = False
    try:
        for fairing in vessel.parts.fairings:
            if not fairing.jettisoned:
                fairing.jettison()
                jettisoned = True
    except Exception:
        pass
    return jettisoned


def _deploy_solar_panels(vessel) -> int:
    """Раскрывает все раскладные солнечные панели (4 × OX-4L 1×6) зонда Маринер-9."""
    deployed = 0
    try:
        for panel in vessel.parts.solar_panels:
            if panel.deployable and not panel.deployed:
                panel.deployed = True
                deployed += 1
    except Exception:
        try:
            vessel.control.solar_panels = True
        except Exception:
            pass
    return deployed


def separate_probe_and_deploy_solar(conn, vessel) -> dict[str, float | int]:
    """Отделяет АМС «Маринер-9» от разгонного блока (аналог Centaur), включает Spark и раскрывает панели."""
    vessel.control.throttle = 0.0
    mass_before = float(vessel.mass)

    # Активируем оставшиеся ступени до отделения зонда (stage 0: Separator.2 + Spark)
    separated = False
    try:
        for sep in vessel.parts.decouplers:
            # Ищем разделитель, соединяющий зонд с баком 2-й ступени
            if not sep.decoupled:
                sep.decouple()
                separated = True
                time.sleep(0.6)
                break
    except Exception:
        pass

    if not separated:
        while vessel.control.current_stage > 0:
            vessel.control.activate_next_stage()
            time.sleep(0.6)

    # Гарантируем, что двигатель 48-7S «Spark» на зонде активирован (при throttle = 0)
    try:
        for eng in vessel.parts.engines:
            if not eng.active and eng.has_fuel:
                eng.active = True
    except Exception:
        pass

    time.sleep(0.5)
    panels_count = _deploy_solar_panels(vessel)
    time.sleep(1.5)
    mass_after = float(vessel.mass)
    print(
        f"Mariner-9 separated: mass {mass_before:.1f} -> {mass_after:.1f} kg; "
        f"solar panels deployed: {panels_count}; thrust={vessel.available_thrust:.0f} N"
    )
    return {
        "mass_before_sep_kg": mass_before,
        "mass_after_sep_kg": mass_after,
        "panels_deployed": panels_count,
        "probe_thrust_n": float(vessel.available_thrust),
        "probe_isp_s": float(vessel.specific_impulse or vessel.vacuum_specific_impulse),
    }


def _predicted_body_orbit(node_or_orbit, body_name: str):
    orbit = node_or_orbit.orbit if hasattr(node_or_orbit, "orbit") else node_or_orbit
    for _ in range(5):
        if orbit is None:
            return None
        if orbit.body.name == body_name:
            return orbit
        orbit = orbit.next_orbit
    return None


def _predicted_duna_orbit(node):
    return _predicted_body_orbit(node, "Duna")


def launch_to_orbit(
    conn,
    vessel,
    target_altitude: float,
    max_auto_stages: int = 2,
    telemetry_cb: Callable[[str], None] | None = None,
) -> dict[str, float]:
    """Автоматический старт `Mariner-9` с Кербина, гравитационный разворот, сброс обтекателя и циркуляризация."""
    _check_body(vessel, "Kerbin")
    if target_altitude <= vessel.orbit.body.atmosphere_depth + 10000:
        raise ValueError("Parking orbit must be above Kerbin's atmosphere")
    if max_auto_stages < 0:
        raise ValueError("max_auto_stages must be nonnegative")

    control = vessel.control
    ap = vessel.auto_pilot
    ap.reference_frame = vessel.surface_reference_frame
    ap.target_pitch_and_heading(90, 90)
    try:
        ap.target_roll = 0.0
        ap.stopping_time = (1.2, 1.2, 1.2)
        ap.time_to_peak = (1.5, 1.5, 1.5)
    except Exception:
        pass
    control.sas = False
    control.rcs = False
    _engage_ap(ap)

    # Ограничиваем угол отклонения вектора тяги (gimbal) мощного двигателя Vector до 15%,
    # чтобы полностью исключить раскачку высокой ракеты в атмосфере
    try:
        for eng in vessel.parts.engines:
            if eng.gimballed:
                eng.gimbal_limit = 0.15
    except Exception:
        pass

    control.throttle = 1.0

    liftoff_mass = float(vessel.mass)
    liftoff_ut = float(conn.space_center.ut)
    print(f"Ignition and launch (m0 = {liftoff_mass:.1f} kg)")
    if telemetry_cb:
        telemetry_cb("LAUNCH")
    control.activate_next_stage()
    time.sleep(0.5)

    remaining = [max_auto_stages]
    start = time.monotonic()
    last_pitch = 90.0
    fairing_dropped = False
    stage1_sep_ut = 0.0
    stage1_sep_alt = 0.0
    fairing_sep_ut = 0.0
    meco_ut = 0.0

    srf_frame = vessel.orbit.body.reference_frame
    flight_srf = vessel.flight(srf_frame)

    try:
        while vessel.orbit.apoapsis_altitude < target_altitude:
            if time.monotonic() - start > 1200:
                raise TimeoutError("Ascent did not reach the target apoapsis in 20 minutes")
            altitude = float(flight_srf.mean_altitude)
            v_srf = float(flight_srf.speed)
            v_vert = float(flight_srf.vertical_speed)

            if not fairing_dropped and altitude >= 60_000.0:
                if _jettison_fairings(vessel):
                    fairing_dropped = True
                    fairing_sep_ut = float(conn.space_center.ut)
                    print(f"Fairing jettisoned at h = {altitude / 1000:.1f} km")

            # Выход на опорную орбиту по параболическому закону тангажа с защитой от большого угла атаки
            if altitude < 800.0 or v_srf < 55.0:
                desired_pitch = 90.0
            elif altitude < 4_500.0:
                p_parab = parabolic_ascent_pitch_deg(altitude, 135_000.0, target_altitude, min_pitch_deg=3.0)
                blend = (altitude - 800.0) / 3_700.0
                desired_pitch = 90.0 * (1.0 - blend) + p_parab * blend
            elif altitude < 38_000.0:
                p_parab = parabolic_ascent_pitch_deg(altitude, 135_000.0, target_altitude, min_pitch_deg=3.0)
                prograde_pitch = math.degrees(math.asin(max(-1.0, min(1.0, v_vert / max(v_srf, 1.0)))))
                # В плотной атмосфере придерживаемся параболы в пределах ±3° от вектора скорости
                desired_pitch = max(prograde_pitch - 3.0, min(prograde_pitch + 2.0, p_parab))
            else:
                desired_pitch = parabolic_ascent_pitch_deg(altitude, 135_000.0, target_altitude, min_pitch_deg=3.0)

            # Ограничиваем скорость изменения тангажа (не более ~0.6° за шаг 0.25 с) для максимальной плавности
            pitch = max(last_pitch - 0.8, min(last_pitch + 0.8, desired_pitch))
            if abs(pitch - last_pitch) >= 0.25:
                ap.target_pitch_and_heading(pitch, 90)
                last_pitch = pitch

            # Полная тяга при выведении (лишь мягкий потолок перегрузки 32 м/с² в плотной атмосфере)
            if vessel.orbit.apoapsis_altitude >= target_altitude * 0.96:
                control.throttle = 0.45
            elif altitude < 22_000.0 and vessel.available_thrust > 1.0:
                max_a = 32.0
                control.throttle = min(1.0, max(0.70, max_a * float(vessel.mass) / float(vessel.available_thrust)))
            else:
                control.throttle = 1.0

            if _attempt_stage(vessel, remaining):
                stage1_sep_ut = float(conn.space_center.ut)
                stage1_sep_alt = altitude
                # После отделения 1-й ступени возвращаем нормальный gimbal 2-й ступени Skipper (35%)
                try:
                    for eng in vessel.parts.engines:
                        if eng.gimballed:
                            eng.gimbal_limit = 0.35
                except Exception:
                    pass
                print(f"Stage 1 separated at h = {altitude / 1000:.1f} km, m = {vessel.mass:.1f} kg")

            if telemetry_cb:
                telemetry_cb("ASCENT")
            time.sleep(0.25)

        control.throttle = 0.0
        meco_ut = float(conn.space_center.ut)
        print(f"Target apoapsis reached: {vessel.orbit.apoapsis_altitude / 1000:.1f} km")

        atmosphere_limit = vessel.orbit.body.atmosphere_depth + 1000.0
        ap.target_pitch_and_heading(0, 90)
        _wait_until(
            lambda: vessel.flight().mean_altitude >= atmosphere_limit,
            "leaving the atmosphere",
            1200,
            interval=0.4,
            tick_cb=(lambda: telemetry_cb("COAST_ASCENT")) if telemetry_cb else None,
        )
        if not fairing_dropped:
            if _jettison_fairings(vessel):
                fairing_dropped = True
                fairing_sep_ut = float(conn.space_center.ut)

        orbit = vessel.orbit
        delta_v = circularization_delta_v(
            orbit.body.gravitational_parameter, orbit.apoapsis, orbit.semi_major_axis
        )
        if delta_v <= 0:
            raise RuntimeError("Circularization node is not prograde; inspect the orbit")
        node = control.add_node(conn.space_center.ut + orbit.time_to_apoapsis, prograde=delta_v)
        print(f"Circularization node: {delta_v:.1f} m/s")
        execute_node(conn, vessel, node, telemetry_cb=telemetry_cb, phase_label="CIRCULARIZE")

        if vessel.orbit.periapsis_altitude <= vessel.orbit.body.atmosphere_depth:
            raise RuntimeError("Circularization ended below the atmosphere; adjust the craft or burn")
        print(
            f"Kerbin parking orbit reached: {vessel.orbit.periapsis_altitude/1000:.1f} x "
            f"{vessel.orbit.apoapsis_altitude/1000:.1f} km, m = {vessel.mass:.1f} kg"
        )
        return {
            "liftoff_ut": liftoff_ut,
            "liftoff_mass_kg": liftoff_mass,
            "stage1_sep_time_s": (stage1_sep_ut - liftoff_ut) if stage1_sep_ut > 0 else 0.0,
            "stage1_sep_altitude_m": stage1_sep_alt,
            "fairing_sep_time_s": (fairing_sep_ut - liftoff_ut) if fairing_sep_ut > 0 else 0.0,
            "meco_time_s": meco_ut - liftoff_ut,
            "circ_delta_v_m_s": float(delta_v),
            "parking_periapsis_m": float(vessel.orbit.periapsis_altitude),
            "parking_apoapsis_m": float(vessel.orbit.apoapsis_altitude),
            "parking_eccentricity": float(vessel.orbit.eccentricity),
            "parking_speed_m_s": float(vessel.orbit.speed),
            "parking_mass_kg": float(vessel.mass),
        }
    finally:
        control.throttle = 0.0


def execute_node(
    conn,
    vessel,
    node,
    *,
    require_duna_encounter: bool = False,
    telemetry_cb: Callable[[str], None] | None = None,
    phase_label: str = "BURN",
) -> dict[str, float]:
    """Исполняет манёвренный узел в KSP с точным дожиганием остаточного Δv и контролем выравнивания."""
    if require_duna_encounter:
        encounter = _predicted_duna_orbit(node)
        if encounter is None:
            raise RuntimeError("Node does not predict a Duna SOI encounter; adjust it before burning")
        if encounter.periapsis_altitude <= encounter.body.atmosphere_depth + 10000:
            raise RuntimeError("Predicted Duna periapsis is too low for safe propulsive capture")
    if node.delta_v <= 0:
        raise ValueError("Node requires positive delta-v")

    vessel.control.throttle = 0.0
    thrust = float(vessel.available_thrust)
    if thrust <= 0:
        raise RuntimeError("No available thrust for the maneuver")
    isp = float(vessel.specific_impulse or getattr(vessel, "vacuum_specific_impulse", 320.0))
    mass_before = float(vessel.mass)
    planned_dv = float(node.delta_v)
    estimated = burn_duration(planned_dv, thrust, isp, mass_before)

    ap = vessel.auto_pilot
    ap.reference_frame = node.reference_frame
    ap.target_direction = (0, 1, 0)
    _engage_ap(ap)
    _wait_until(lambda: ap.error <= 5.0, "maneuver alignment", 120)

    start_ut = float(node.ut) - estimated / 2.0
    now = float(conn.space_center.ut)
    if start_ut < now - 5.0:
        raise RuntimeError("Maneuver burn start has passed; replan the node")
    if start_ut - now > 45.0:
        conn.space_center.warp_to(start_ut - 30.0)
        # Повторное выравнивание после ускорения времени
        _wait_until(lambda: ap.error <= 3.0, "post-warp alignment", 60, interval=0.1)

    _wait_until(
        lambda: conn.space_center.ut >= start_ut,
        "burn start",
        max(60.0, start_ut - float(conn.space_center.ut) + 120.0),
        interval=0.1,
    )

    burn_start_ut = float(conn.space_center.ut)
    print(f"Burning {planned_dv:.1f} m/s; estimated {estimated:.1f} s")
    wall_deadline = time.monotonic() + max(180.0, estimated * 4.0 + 90.0)
    previous_remaining = float(node.remaining_delta_v)
    stalled_since = time.monotonic()
    try:
        while True:
            remaining = float(node.remaining_delta_v)
            if remaining <= 0.45:
                break
            if time.monotonic() > wall_deadline:
                raise TimeoutError("Burn did not finish within the expected time")
            if vessel.available_thrust < 1:
                raise RuntimeError("Thrust lost during maneuver; check fuel and staging")
            if ap.error > 20.0 and remaining > 3.0:
                vessel.control.throttle = 0.0
                _wait_until(lambda: ap.error <= 5.0, "re-alignment", 30, interval=0.1)
            acceleration = float(vessel.available_thrust) / float(vessel.mass)
            vessel.control.throttle = min(1.0, max(0.03, remaining / max(1.0, acceleration * 2.5)))
            if remaining < previous_remaining - 0.15:
                stalled_since = time.monotonic()
            if time.monotonic() - stalled_since > 25.0:
                if remaining < 5.0:
                    break
                raise RuntimeError("Remaining delta-v stopped decreasing")
            previous_remaining = remaining
            if telemetry_cb:
                telemetry_cb(phase_label)
            time.sleep(0.1)
    finally:
        vessel.control.throttle = 0.0

    burn_end_ut = float(conn.space_center.ut)
    mass_after = float(vessel.mass)
    rem_dv = float(node.remaining_delta_v)
    node.remove()
    print(
        f"Maneuver complete: {planned_dv:.1f} m/s (rem {rem_dv:.2f} m/s), "
        f"duration {burn_end_ut - burn_start_ut:.1f} s, fuel {mass_before - mass_after:.1f} kg"
    )
    return {
        "planned_dv_m_s": planned_dv,
        "remaining_dv_m_s": rem_dv,
        "burn_start_ut": burn_start_ut,
        "burn_end_ut": burn_end_ut,
        "burn_duration_s": burn_end_ut - burn_start_ut,
        "estimated_duration_s": estimated,
        "mass_before_kg": mass_before,
        "mass_after_kg": mass_after,
        "fuel_used_kg": mass_before - mass_after,
    }


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(a) -> float:
    return math.sqrt(_dot(a, a))


def _sub(a, b) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _phase_at(kerbin, duna, ut: float, frame) -> float:
    k = kerbin.orbit.position_at(ut, frame)
    d = duna.orbit.position_at(ut, frame)
    future_k = kerbin.orbit.position_at(ut + 3600, frame)
    normal = _cross(k, future_k)
    return math.atan2(_dot(_cross(k, d), normal), _dot(k, d) * math.sqrt(_dot(normal, normal))) % (2 * math.pi)


def _find_ejection_ut(
    vessel_orbit,
    kerbin,
    sun_frame,
    base_ut: float,
    desired_vinf_dir: tuple[float, float, float],
    v_inf_mag: float,
) -> float:
    """Находит точный момент UT на витке опорной орбиты, когда асимптота гиперболы ухода
    s_∞(t) = −cos(β)·r̂(t) + sin(β)·v̂(t) максимально сонаправлена с требуемым вектором v_∞."""
    mu_k = float(kerbin.gravitational_parameter)
    r_park = float(vessel_orbit.semi_major_axis)
    period = float(vessel_orbit.period)
    e_hyp = 1.0 + r_park * (v_inf_mag ** 2) / mu_k
    beta = math.acos(max(-1.0, min(1.0, 1.0 / e_hyp)))
    cos_b, sin_b = math.cos(beta), math.sin(beta)

    k_frame = kerbin.non_rotating_reference_frame
    # Единичный вектор желаемой асимптоты (в инерциальной СК Кербина оси параллельны СК Солнца!)
    dn = max(_norm(desired_vinf_dir), 1e-9)
    u_des = (desired_vinf_dir[0] / dn, desired_vinf_dir[1] / dn, desired_vinf_dir[2] / dn)

    def alignment(ut_c: float) -> float:
        r_p = vessel_orbit.position_at(ut_c, k_frame)
        r_next = vessel_orbit.position_at(ut_c + 5.0, k_frame)
        v_p = _sub(r_next, r_p)
        rn = max(_norm(r_p), 1e-9)
        vn = max(_norm(v_p), 1e-9)
        u_r = (r_p[0] / rn, r_p[1] / rn, r_p[2] / rn)
        u_v = (v_p[0] / vn, v_p[1] / vn, v_p[2] / vn)
        s_inf = (
            -cos_b * u_r[0] + sin_b * u_v[0],
            -cos_b * u_r[1] + sin_b * u_v[1],
            -cos_b * u_r[2] + sin_b * u_v[2],
        )
        return _dot(s_inf, u_des)

    best_ut = base_ut
    best_al = -2.0
    for k in range(36):
        cand = base_ut + (k / 36.0) * period
        al = alignment(cand)
        if al > best_al:
            best_al = al
            best_ut = cand

    # Уточнение золотым/сетчатым поиском до ±1 с
    step = period / 36.0
    for _ in range(5):
        step *= 0.4
        for mult in (-1.0, 1.0):
            cand = best_ut + mult * step
            al = alignment(cand)
            if al > best_al:
                best_al = al
                best_ut = cand
    return best_ut


def _closest_duna_distance_sampled(sun_orb, duna, t_dep: float, tof_est: float, sun_frame) -> float:
    """Быстрая оценка минимального сближения перелётной орбиты с Дюной в 3D (в метрах)."""
    try:
        d_api = float(sun_orb.distance_at_closest_approach(duna.orbit))
        if math.isfinite(d_api) and d_api > 0.0:
            return d_api
    except Exception:
        pass
    min_d = 1e14
    t_lo = t_dep + 0.55 * tof_est
    t_hi = t_dep + 1.35 * tof_est
    for i in range(41):
        ut_c = t_lo + (t_hi - t_lo) * (i / 40.0)
        try:
            p_sc = sun_orb.position_at(ut_c, sun_frame)
            p_du = duna.orbit.position_at(ut_c, sun_frame)
            d = _norm(_sub(p_sc, p_du))
            if d < min_d:
                min_d = d
        except Exception:
            continue
    return min_d


def _evaluate_transfer_node(
    node,
    duna,
    target_periapsis_m: float,
    sun_frame,
    tof_est: float = 68.0 * 86_400.0,
) -> tuple[bool, float]:
    """Оценивает качество узла вылета к Дюне: (есть_ли_встреча_с_Дюной, штраф_в_метрах)."""
    duna_orb = _predicted_duna_orbit(node)
    if duna_orb is not None:
        peri_alt = float(duna_orb.periapsis_altitude)
        if peri_alt < 70_000.0:
            return True, 1e8 + (70_000.0 - peri_alt) * 100.0
        return True, abs(peri_alt - target_periapsis_m)

    sun_orb = _predicted_body_orbit(node, "Sun")
    if sun_orb is None:
        return False, 1e14

    dist = _closest_duna_distance_sampled(sun_orb, duna, float(node.ut), tof_est, sun_frame)
    return False, 1e9 + dist


def warp_to_duna_window_on_pad(conn, lead_hours: float = 4.0) -> float:
    """Перематывает игровое время на стартовом столе (до 100 000x!) прямо ко дню оптимального
    стартового окна Кербин → Дюна (как реальный запуск NASA 30 мая 1971 г.)."""
    from .model import find_optimal_kerbin_duna_window

    sc = conn.space_center
    now = float(sc.ut)
    # Ищем оптимальное окно Ламберта начиная с текущего UT (с запасом 1 сутки вперёд)
    dep_ut, tof_s, _ = find_optimal_kerbin_duna_window(start_ut_s=now + 86_400.0)
    target_pad_ut = max(now, dep_ut - lead_hours * 3600.0)
    delta_days = (target_pad_ut - now) / 86_400.0
    if delta_days > 0.2:
        print(
            f"[WINDOW] Оптимальное окно Ламберта: UT {dep_ut:.0f} (перелёт {tof_s/86400:.1f} земн. сут). "
            f"Перемотка на стартовом столе на {delta_days:.1f} земн. сут..."
        )
        sc.warp_to(target_pad_ut)
        time.sleep(1.0)
    print(f"[WINDOW] Готово к старту в стартовое окно! Текущее UT = {sc.ut:.0f}")
    return dep_ut


def plan_transfer(
    conn,
    vessel,
    search_days: float = 1000,
    target_periapsis_m: float = KSP_DUNA_TARGET_PERIAPSIS_M,
    auto_refine: bool = True,
) -> dict[str, float]:
    """Находит оптимальное окно Ламберта к Дюне с точным 3D углом эжекции и автоматически доводит узел до встречи с Дюной."""
    from .model import find_optimal_kerbin_duna_window

    _check_body(vessel, "Kerbin")
    if vessel.orbit.periapsis_altitude <= vessel.orbit.body.atmosphere_depth:
        raise RuntimeError("A stable Kerbin parking orbit is required")
    if search_days <= 0:
        raise ValueError("search_days must be positive")
    if vessel.control.nodes:
        raise RuntimeError("Remove or execute existing maneuver nodes before planning a transfer")

    bodies = conn.space_center.bodies
    kerbin, duna = bodies["Kerbin"], bodies["Duna"]
    sun = kerbin.orbit.body
    if duna.orbit.body.name != sun.name:
        raise RuntimeError("Kerbin and Duna must orbit the same star")

    mu_sun = float(sun.gravitational_parameter)
    v_inf_hoh, transfer_time = hohmann_transfer(mu_sun, kerbin.orbit.semi_major_axis, duna.orbit.semi_major_axis)
    frame = sun.non_rotating_reference_frame
    now = float(conn.space_center.ut)

    # Используем точный решатель Ламберта (учитывает эксцентриситет Дюны e = 0.051!)
    # Ищем ближайшее окно начиная с (now - 10 сут), если мы уже находимся внутри стартового окна
    lam_dep_ut, lam_tof_s, _ = find_optimal_kerbin_duna_window(start_ut_s=max(0.0, now - 8.0 * 86_400.0))
    if lam_dep_ut < now + 900.0:
        # Мы уже находимся прямо в окне старта — стартуем на ближайших витках!
        best_day_ut = now + 1_200.0
    else:
        best_day_ut = lam_dep_ut
    if best_day_ut - now > search_days * 86400:
        raise RuntimeError("Next transfer window lies outside --search-days")

    orbit = vessel.orbit
    period = float(orbit.period)
    delta_v_base = parking_escape_delta_v(float(kerbin.gravitational_parameter), float(orbit.semi_major_axis), v_inf_hoh)

    def kerbin_vel_at(ut_c: float) -> tuple[float, float, float]:
        p1 = kerbin.orbit.position_at(ut_c, frame)
        p2 = kerbin.orbit.position_at(ut_c + 60.0, frame)
        return ((p2[0] - p1[0]) / 60.0, (p2[1] - p1[1]) / 60.0, (p2[2] - p1[2]) / 60.0)

    def ej_ut_for_day(ut_day: float, dv_val: float) -> float:
        vk = kerbin_vel_at(ut_day)
        mu_k = float(kerbin.gravitational_parameter)
        r_p = float(orbit.semi_major_axis)
        v_p = math.sqrt(mu_k / r_p) + dv_val
        v_inf_sq = max(100.0**2, v_p * v_p - 2.0 * mu_k / r_p)
        return _find_ejection_ut(orbit, kerbin, frame, max(now + 600.0, ut_day), vk, math.sqrt(v_inf_sq))

    init_ut = ej_ut_for_day(best_day_ut, delta_v_base)
    node = vessel.control.add_node(init_ut, prograde=delta_v_base)

    if auto_refine:
        # Этап 1: Сетка по ближайшим дням (если уже в окне — от 0 до +12 сут, иначе ±14 сут) и Δv
        best_score = float("inf")
        best_params = (init_ut, delta_v_base, 0.0)
        day_shifts = list(range(0, 15, 2)) if (best_day_ut - now) < 3.0 * 86_400.0 else list(range(-14, 15, 2))
        for day_shift in day_shifts:
            cand_day = max(now + 900.0, best_day_ut + day_shift * 86_400.0)
            for dv_off in (-80.0, -30.0, 0.0, 40.0, 90.0):
                cand_pro = delta_v_base + dv_off
                cand_ut = ej_ut_for_day(cand_day, cand_pro)
                node.ut = cand_ut
                node.prograde = cand_pro
                node.normal = 0.0
                hit, score = _evaluate_transfer_node(node, duna, target_periapsis_m, frame, lam_tof_s)
                if score < best_score:
                    best_score = score
                    best_params = (cand_ut, cand_pro, 0.0)

        # Этап 2: Сдвиг по дням с сохранением угла эжекции + тонкий локальный спуск на орбите
        cur_ut, cur_pro, cur_nor = best_params
        node.ut, node.prograde, node.normal = cur_ut, cur_pro, cur_nor
        hit, cur_score = _evaluate_transfer_node(node, duna, target_periapsis_m, frame, lam_tof_s)

        for day_step in (2.0, 0.5, 0.15):
            for _ in range(8):
                improved = False
                for d_sign in (1.0, -1.0):
                    cand_day = max(now + 600.0, cur_ut + d_sign * day_step * 86_400.0)
                    cand_ut = ej_ut_for_day(cand_day, cur_pro)
                    node.ut, node.prograde, node.normal = cand_ut, cur_pro, cur_nor
                    h2, s2 = _evaluate_transfer_node(node, duna, target_periapsis_m, frame, lam_tof_s)
                    if s2 < cur_score:
                        cur_ut, cur_score, hit = cand_ut, s2, h2
                        improved = True
                for dp in (25.0, -25.0, 8.0, -8.0):
                    cand_pro = max(850.0, min(1450.0, cur_pro + dp))
                    node.ut, node.prograde, node.normal = cur_ut, cand_pro, cur_nor
                    h2, s2 = _evaluate_transfer_node(node, duna, target_periapsis_m, frame, lam_tof_s)
                    if s2 < cur_score:
                        cur_pro, cur_score, hit = cand_pro, s2, h2
                        improved = True
                for dn in (15.0, -15.0, 5.0, -5.0):
                    cand_nor = max(-90.0, min(90.0, cur_nor + dn))
                    node.ut, node.prograde, node.normal = cur_ut, cur_pro, cand_nor
                    h2, s2 = _evaluate_transfer_node(node, duna, target_periapsis_m, frame, lam_tof_s)
                    if s2 < cur_score:
                        cur_nor, cur_score, hit = cand_nor, s2, h2
                        improved = True
                if not improved:
                    break
            if hit and cur_score < 100_000.0:
                break

        for dt_step, dv_step, dn_step in (
            (90.0, 15.0, 8.0),
            (30.0, 5.0, 3.0),
            (10.0, 1.5, 1.0),
            (3.0, 0.4, 0.3),
        ):
            for _ in range(10):
                improved = False
                for delta_u, delta_p, delta_n in (
                    (dt_step, 0.0, 0.0),
                    (-dt_step, 0.0, 0.0),
                    (0.0, dv_step, 0.0),
                    (0.0, -dv_step, 0.0),
                    (0.0, 0.0, dn_step),
                    (0.0, 0.0, -dn_step),
                ):
                    cand_u = max(now + 400.0, cur_ut + delta_u)
                    cand_p = max(850.0, min(1450.0, cur_pro + delta_p))
                    cand_n = max(-90.0, min(90.0, cur_nor + delta_n))
                    node.ut, node.prograde, node.normal = cand_u, cand_p, cand_n
                    h2, s2 = _evaluate_transfer_node(node, duna, target_periapsis_m, frame, lam_tof_s)
                    if s2 < cur_score:
                        cur_ut, cur_pro, cur_nor = cand_u, cand_p, cand_n
                        cur_score, hit = s2, h2
                        improved = True
                if not improved:
                    break

        node.ut, node.prograde, node.normal = cur_ut, cur_pro, cur_nor

    encounter = _predicted_duna_orbit(node)
    dep_phase_deg = math.degrees(_phase_at(kerbin, duna, float(node.ut), frame))
    print(
        f"Transfer node at UT {node.ut:.0f} (phase {dep_phase_deg:.1f} deg): "
        f"dv={node.delta_v:.1f} m/s (pro={node.prograde:.1f}, norm={node.normal:.1f})"
    )
    print(f"Lambert/Hohmann transfer time: {lam_tof_s / 86400:.1f} / {transfer_time / 86400:.1f} Earth days")
    if encounter is not None:
        print(f"Duna encounter predicted! Periapsis altitude: {encounter.periapsis_altitude / 1000:.1f} km")
    else:
        print("No Duna SOI encounter predicted. Adjust node time/direction in KSP.")

    return {
        "departure_ut": float(node.ut),
        "departure_phase_deg": dep_phase_deg,
        "transfer_dv_m_s": float(node.delta_v),
        "transfer_prograde_m_s": float(node.prograde),
        "transfer_normal_m_s": float(node.normal),
        "predicted_duna_periapsis_m": float(encounter.periapsis_altitude) if encounter is not None else float("nan"),
        "has_duna_encounter": 1.0 if encounter is not None else 0.0,
    }


def plan_midcourse_correction(
    conn,
    vessel,
    target_periapsis_m: float = KSP_DUNA_TARGET_PERIAPSIS_M,
) -> dict[str, float] | None:
    """Планирует коррекцию траектории TCM-1 в межпланетном пространстве (SOI Солнца)."""
    _check_body(vessel, "Sun")
    if vessel.control.nodes:
        raise RuntimeError("Remove existing nodes before planning TCM-1")

    duna = conn.space_center.bodies["Duna"]
    sun = conn.space_center.bodies["Sun"]
    frame = sun.non_rotating_reference_frame
    now = float(conn.space_center.ut)

    # Проверяем, есть ли уже точный вход в Дюну
    cur_enc = _predicted_body_orbit(vessel.orbit, "Duna")
    if cur_enc is not None and abs(float(cur_enc.periapsis_altitude) - target_periapsis_m) < 25_000.0:
        print(
            f"TCM-1 not strictly required: Duna periapsis already "
            f"{cur_enc.periapsis_altitude / 1000:.1f} km"
        )
        return None

    # Ставим узел TCM-1 через 600 с от текущего момента
    node = vessel.control.add_node(now + 600.0, prograde=0.0, normal=0.0, radial=0.0)
    cur_p, cur_n, cur_r = 0.0, 0.0, 0.0
    hit, cur_score = _evaluate_transfer_node(node, duna, target_periapsis_m, frame)

    for step in (25.0, 8.0, 2.5, 0.8, 0.25, 0.08):
        for _ in range(12):
            improved = False
            for dp, dn, dr in (
                (step, 0.0, 0.0),
                (-step, 0.0, 0.0),
                (0.0, step, 0.0),
                (0.0, -step, 0.0),
                (0.0, 0.0, step),
                (0.0, 0.0, -step),
            ):
                node.prograde = cur_p + dp
                node.normal = cur_n + dn
                node.radial = cur_r + dr
                h2, s2 = _evaluate_transfer_node(node, duna, target_periapsis_m, frame)
                if s2 < cur_score:
                    cur_p, cur_n, cur_r = cur_p + dp, cur_n + dn, cur_r + dr
                    cur_score = s2
                    hit = h2
                    improved = True
            if not improved:
                break

    node.prograde, node.normal, node.radial = cur_p, cur_n, cur_r
    enc = _predicted_duna_orbit(node)
    if node.delta_v < 0.8 or enc is None:
        node.remove()
        return None

    print(
        f"TCM-1 planned: dv={node.delta_v:.2f} m/s -> Duna periapsis "
        f"{enc.periapsis_altitude / 1000:.1f} km"
    )
    return {
        "tcm_ut": float(node.ut),
        "tcm_dv_m_s": float(node.delta_v),
        "tcm_predicted_periapsis_m": float(enc.periapsis_altitude),
    }


def plan_capture(
    conn,
    vessel,
    target_apoapsis_altitude: float = KSP_DUNA_TARGET_APOAPSIS_M,
) -> dict[str, float]:
    """Планирует тормозной манёвр выхода на орбиту Дюны (DOI) у перицентра."""
    _check_body(vessel, "Duna")
    orbit = vessel.orbit
    body = orbit.body
    if orbit.eccentricity < 1:
        raise RuntimeError("Vessel is already in a closed Duna orbit")
    if orbit.periapsis_altitude <= body.atmosphere_depth + 10000:
        raise RuntimeError("Periapsis is too low for a safe propulsive capture; correct the approach")
    target_radius = body.equatorial_radius + target_apoapsis_altitude
    delta_v = capture_delta_v(
        body.gravitational_parameter, orbit.periapsis, orbit.semi_major_axis, target_radius
    )
    if delta_v >= 0:
        raise RuntimeError("Capture calculation did not produce a retrograde burn")
    if vessel.control.nodes:
        raise RuntimeError("Remove or execute existing maneuver nodes before planning capture")
    node_ut = float(conn.space_center.ut) + float(orbit.time_to_periapsis)
    vessel.control.add_node(node_ut, prograde=delta_v)
    print(f"Duna capture node: {delta_v:.1f} m/s at periapsis ({orbit.periapsis_altitude / 1000:.1f} km)")
    print(f"Target apoapsis: {target_apoapsis_altitude / 1000:.1f} km")
    return {
        "capture_node_ut": node_ut,
        "capture_planned_dv_m_s": abs(float(delta_v)),
        "approach_periapsis_m": float(orbit.periapsis_altitude),
        "approach_eccentricity": float(orbit.eccentricity),
        "approach_sma_m": float(orbit.semi_major_axis),
    }


def plan_deorbit(
    conn,
    vessel,
    target_periapsis_altitude: float = 20_000.0,
) -> dict[str, float]:
    """Планирует тормозной импульс схода с орбиты Дюны в апоцентре по формуле схода.

    Поскольку в KSP нет естественной деградации орбиты вне атмосферы (h > 50 км),
    утилизация/сход станции выполняется активным торможением в апоцентре.
    """
    _check_body(vessel, "Duna")
    orbit = vessel.orbit
    body = orbit.body
    if orbit.eccentricity >= 1.0:
        raise RuntimeError("Vessel must be in a closed Duna orbit before deorbiting")
    if vessel.control.nodes:
        raise RuntimeError("Remove or execute existing maneuver nodes before planning deorbit")
    target_rp = float(body.equatorial_radius) + target_periapsis_altitude
    delta_v = deorbit_delta_v(
        float(body.gravitational_parameter),
        float(orbit.apoapsis),
        float(orbit.semi_major_axis),
        target_rp,
    )
    node_ut = float(conn.space_center.ut) + float(orbit.time_to_apoapsis)
    vessel.control.add_node(node_ut, prograde=delta_v)
    print(
        f"Duna deorbit node at apoapsis ({orbit.apoapsis_altitude / 1000:.1f} km): "
        f"{delta_v:.2f} m/s -> target entry periapsis {target_periapsis_altitude / 1000:.1f} km"
    )
    return {
        "deorbit_node_ut": node_ut,
        "deorbit_delta_v_m_s": abs(float(delta_v)),
        "target_entry_altitude_m": float(target_periapsis_altitude),
    }


def coast_to_duna(
    conn,
    vessel,
    telemetry_cb: Callable[[str], None] | None = None,
    tcm_target_periapsis_m: float | None = None,
) -> dict[str, float]:
    """Ускорение времени через переходы сфер влияния до входа в SOI Дюны (с опциональной TCM-1 и телеметрией)."""
    if vessel.orbit.body.name not in ("Kerbin", "Sun", "Duna"):
        raise RuntimeError("Expected Kerbin, Sun or Duna SOI")

    tcm_done = False
    tcm_stats: dict[str, float] = {}

    for _ in range(5):
        orbit = vessel.orbit
        if orbit.body.name == "Duna":
            print(f"Entered Duna SOI; periapsis {orbit.periapsis_altitude / 1000:.1f} km")
            if telemetry_cb:
                telemetry_cb("DUNA_APPROACH")
            return tcm_stats

        # Если вышли в SOI Солнца и включена TCM-1 — делаем коррекцию курса на ~15% пути
        if orbit.body.name == "Sun" and tcm_target_periapsis_m is not None and not tcm_done:
            tcm_done = True
            next_orb = orbit.next_orbit
            wait_t = float(orbit.time_to_soi_change) if next_orb is not None else 15.0 * 86_400.0
            if math.isfinite(wait_t) and wait_t > 5.0 * 86_400.0:
                tcm_warp_ut = float(conn.space_center.ut) + min(12.0 * 86_400.0, 0.2 * wait_t)
                conn.space_center.warp_to(tcm_warp_ut)
                if telemetry_cb:
                    telemetry_cb("TRANSFER")
            tcm_plan = plan_midcourse_correction(conn, vessel, target_periapsis_m=tcm_target_periapsis_m)
            if tcm_plan is not None and vessel.control.nodes:
                tcm_exec = execute_node(
                    conn, vessel, vessel.control.nodes[0], telemetry_cb=telemetry_cb, phase_label="TCM1"
                )
                tcm_stats = {**tcm_plan, **tcm_exec}
                continue

        next_orbit = orbit.next_orbit
        if next_orbit is None or next_orbit.body.name not in ("Sun", "Duna"):
            raise RuntimeError("No predicted path to Duna; correction maneuver needed")
        wait = float(orbit.time_to_soi_change)
        if not math.isfinite(wait) or wait <= 0:
            raise RuntimeError("Invalid predicted SOI transition time")

        print(f"Coasting from {orbit.body.name} toward {next_orbit.body.name}; {wait / 86400:.2f} Earth days")
        # Записываем точки телеметрии вдоль перелётной дуги (через промежуточные прыжки warp_to)
        if orbit.body.name == "Sun" and telemetry_cb is not None and wait > 86_400.0:
            n_chunks = 20
            t_start = float(conn.space_center.ut)
            t_target = t_start + wait - 180.0
            for idx in range(1, n_chunks + 1):
                t_chunk = t_start + (t_target - t_start) * (idx / n_chunks)
                if t_chunk > float(conn.space_center.ut) + 30.0:
                    conn.space_center.warp_to(t_chunk)
                telemetry_cb("TRANSFER")
                if vessel.orbit.body.name != "Sun":
                    break
        elif wait > 180.0:
            conn.space_center.warp_to(float(conn.space_center.ut) + wait - 120.0)

        prev_body = orbit.body.name
        _wait_until(
            lambda: vessel.orbit.body.name != prev_body,
            "SOI transition",
            300,
            interval=1.0,
            tick_cb=(lambda: telemetry_cb("TRANSFER")) if telemetry_cb else None,
        )
    raise RuntimeError("Did not enter Duna SOI after predicted transitions")
