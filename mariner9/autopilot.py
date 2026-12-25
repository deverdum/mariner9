"""Компактный автопилот kRPC для автоматического полёта Mariner-9.craft в KSP."""

from __future__ import annotations

import math
import time

from .formulas import (
    DUNA,
    DUNA_TARGET_AP_M,
    DUNA_TARGET_PE_M,
    KERBIN,
    PARABOLA_RANGE_M,
    PARKING_ALT_M,
    SUN_MU,
    burn_time,
    capture_dv,
    circular_speed,
    escape_dv,
    hohmann_transfer,
    parabola_pitch_deg,
)


def _limit_gimbal(vessel, limit: float = 0.15) -> None:
    """Ограничивает угол отклонения сопла, чтобы убрать раскачку по тангажу в атмосфере."""
    for eng in vessel.parts.engines:
        if eng.gimballed:
            eng.gimbal_limit = limit


def _phase_angle_deg(conn, body_from, body_to, ut: float | None = None) -> float:
    """Фазовый угол между планетами вокруг Солнца (град), > 0 если цель впереди."""
    sc = conn.space_center
    sun_rf = sc.bodies["Sun"].non_rotating_reference_frame
    if ut is None:
        p1 = body_from.position(sun_rf)
        p2 = body_to.position(sun_rf)
    else:
        p1 = body_from.orbit.position_at(ut, sun_rf)
        p2 = body_to.orbit.position_at(ut, sun_rf)
    a1 = math.atan2(p1[2], p1[0])
    a2 = math.atan2(p2[2], p2[0])
    return (math.degrees(a2 - a1) + 360.0) % 360.0


def _predicted_body_orbit(node_or_orbit, body_name: str):
    """Ищет участок прогнозируемой орбиты, относящийся к телу body_name."""
    orb = node_or_orbit.orbit if hasattr(node_or_orbit, "orbit") else node_or_orbit
    seen = set()
    while orb is not None and id(orb) not in seen:
        seen.add(id(orb))
        if orb.body.name == body_name:
            return orb
        orb = orb.next_orbit
    return None


def _dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a) -> float:
    return math.sqrt(_dot(a, a))


def _unit(a) -> tuple[float, float, float]:
    n = max(_norm(a), 1e-9)
    return (a[0] / n, a[1] / n, a[2] / n)


def _find_ejection_ut(vessel_orbit, kerbin, sun_frame, base_ut: float, v_inf: float) -> float:
    """Момент на опорной орбите, когда гипербола ухода выводит аппарат вдоль орбиты Кербина."""
    mu_k = float(kerbin.gravitational_parameter)
    r_park = float(vessel_orbit.semi_major_axis)
    period = float(vessel_orbit.period)
    e_hyp = 1.0 + r_park * (v_inf**2) / mu_k
    beta = math.acos(max(-1.0, min(1.0, 1.0 / e_hyp)))
    cos_b, sin_b = math.cos(beta), math.sin(beta)

    p1 = kerbin.orbit.position_at(base_ut, sun_frame)
    p2 = kerbin.orbit.position_at(base_ut + 60.0, sun_frame)
    u_des = _unit((p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]))
    k_frame = kerbin.non_rotating_reference_frame

    def alignment(ut_c: float) -> float:
        r_p = vessel_orbit.position_at(ut_c, k_frame)
        r_next = vessel_orbit.position_at(ut_c + 5.0, k_frame)
        u_r = _unit(r_p)
        u_v = _unit((r_next[0] - r_p[0], r_next[1] - r_p[1], r_next[2] - r_p[2]))
        s_inf = (-cos_b * u_r[0] + sin_b * u_v[0], -cos_b * u_r[1] + sin_b * u_v[1], -cos_b * u_r[2] + sin_b * u_v[2])
        return _dot(s_inf, u_des)

    best_ut, best_al = base_ut, -2.0
    for k in range(36):
        cand = base_ut + (k / 36.0) * period
        al = alignment(cand)
        if al > best_al:
            best_al, best_ut = al, cand

    step = period / 36.0
    for _ in range(4):
        step *= 0.4
        for sign in (-1.0, 1.0):
            cand = best_ut + sign * step
            al = alignment(cand)
            if al > best_al:
                best_al, best_ut = al, cand
    return best_ut


def _eval_node_score(node, duna, target_pe_m: float, sun_frame, tof_est_s: float) -> tuple[bool, float]:
    """Оценка узла: (есть_ли_SOI_Дюны, штраф_в_метрах)."""
    d_orb = _predicted_body_orbit(node, "Duna")
    if d_orb is not None:
        pe = float(d_orb.periapsis_altitude)
        if pe < 65_000.0:
            return True, 1e8 + (65_000.0 - pe) * 100.0
        return True, abs(pe - target_pe_m)

    sun_orb = _predicted_body_orbit(node, "Sun")
    if sun_orb is None:
        return False, 1e14

    try:
        d_api = float(sun_orb.distance_at_closest_approach(duna.orbit))
        if math.isfinite(d_api) and d_api > 0.0:
            return False, 1e9 + d_api
    except Exception:
        pass

    t0 = float(node.ut)
    min_d = 1e14
    for i in range(41):
        ut_c = t0 + tof_est_s * (0.55 + 0.80 * i / 40.0)
        try:
            ps = sun_orb.position_at(ut_c, sun_frame)
            pd_ = duna.orbit.position_at(ut_c, sun_frame)
            d = _norm((ps[0] - pd_[0], ps[1] - pd_[1], ps[2] - pd_[2]))
            if d < min_d:
                min_d = d
        except Exception:
            continue
    return False, 1e9 + min_d


def warp_to_window_on_pad(conn, lead_hours: float = 2.0) -> float:
    """Перематывает время прямо на стартовом столе (до 100 000x) к окну Гомана Кербин → Дюна."""
    sc = conn.space_center
    kerbin = sc.bodies["Kerbin"]
    duna = sc.bodies["Duna"]
    plan = hohmann_transfer(SUN_MU, KERBIN["orbit_r"], DUNA["orbit_r"])
    target_phase = plan["phase_deg"]

    now = float(sc.ut)
    phase_now = _phase_angle_deg(conn, kerbin, duna)
    w_k = math.degrees(math.sqrt(SUN_MU / KERBIN["orbit_r"] ** 3))
    w_d = math.degrees(math.sqrt(SUN_MU / DUNA["orbit_r"] ** 3))
    delta_deg = (phase_now - target_phase) % 360.0
    # Если уже находимся внутри стартового окна (±10° от расчётной фазы Гомана) — стартуем сразу
    if delta_deg > 350.0 or delta_deg < 10.0:
        print(f"[WINDOW] Уже в окне старта! UT = {sc.ut:.0f}, фаза = {phase_now:.1f}° (цель {target_phase:.1f}°)")
        return float(sc.ut)
    wait_s = delta_deg / (w_k - w_d)
    target_ut = now + max(0.0, wait_s - lead_hours * 3600.0)

    if target_ut - now > 120.0:
        print(f"[WINDOW] Фаза сейчас {phase_now:.1f}°, цель {target_phase:.1f}°. Промотка на стартовом столе на {(target_ut - now)/86400:.1f} сут...")
        sc.warp_to(target_ut)
        time.sleep(0.8)
    print(f"[WINDOW] Готово к старту! UT = {sc.ut:.0f}, фаза = {_phase_angle_deg(conn, kerbin, duna):.1f}°")
    return float(sc.ut)


def _wait_ap(ap, timeout_s: float = 90.0, tol_deg: float = 5.0, label: str = "align") -> None:
    deadline = time.monotonic() + timeout_s
    last_log = 0.0
    while time.monotonic() < deadline:
        try:
            err = float(ap.error)
            if err <= tol_deg:
                return
            if time.monotonic() - last_log > 5.0:
                print(f"[AP {label}] error={err:.1f}° (цель <= {tol_deg:.0f}°)")
                last_log = time.monotonic()
        except Exception:
            return
        time.sleep(0.15)


def execute_node(conn, vessel, node, logger=None, phase: str = "BURN") -> dict[str, float]:
    """Выполняет манёвренный узел KSP с длительностью по формуле Циолковского."""
    sc = conn.space_center
    vessel.control.throttle = 0.0
    dv = float(node.delta_v)
    thrust = float(vessel.available_thrust)
    isp = float(vessel.specific_impulse)
    m0 = float(vessel.mass)
    t_burn = burn_time(m0, dv, max(thrust, 1.0), max(isp, 1.0))

    ap = vessel.auto_pilot
    ap.reference_frame = node.reference_frame
    ap.target_direction = (0.0, 1.0, 0.0)
    ap.engage()
    _wait_ap(ap, timeout_s=90.0, tol_deg=5.0, label=f"{phase}_pre")

    start_ut = float(node.ut) - 0.5 * t_burn
    wait_s = start_ut - float(sc.ut)
    if wait_s > 35.0:
        print(f"[WAIT {phase}] Промотка {wait_s:.0f} с ({wait_s/3600:.2f} ч) до начала импульса...")
        sc.warp_to(start_ut - 25.0)
        ap.reference_frame = node.reference_frame
        ap.target_direction = (0.0, 1.0, 0.0)
        _wait_ap(ap, timeout_s=60.0, tol_deg=5.0, label=f"{phase}_post")
    while float(sc.ut) < start_ut:
        time.sleep(0.05)

    fl_s = vessel.flight(vessel.surface_reference_frame)
    print(f"[BURN {phase}] dv={dv:.1f} м/с, t_burn={t_burn:.1f} с, ap_err={float(ap.error):.1f}°, pitch={float(fl_s.pitch):.1f}°, hdg={float(fl_s.heading):.1f}°")
    t_start = float(sc.ut)
    rem_dv = dv
    while True:
        try:
            rem = float(node.remaining_delta_v)
        except Exception:
            time.sleep(0.1)
            try:
                rem = float(node.remaining_delta_v)
            except Exception:
                break
        rem_dv = rem
        if rem <= 0.5:
            break
        # Защита: не жжём двигатель, если ракета смотрит в сторону / назад!
        if float(ap.error) > 15.0 and rem > 5.0:
            vessel.control.throttle = 0.0
            _wait_ap(ap, timeout_s=45.0, tol_deg=5.0)
        vessel.control.throttle = 1.0 if rem > 25.0 else max(0.05, rem / 25.0)
        if logger:
            logger.log(conn, vessel, phase)
        time.sleep(0.05)

    vessel.control.throttle = 0.0
    ap.disengage()
    m_end = float(vessel.mass)
    t_end = float(sc.ut)
    try:
        rem_dv = float(node.remaining_delta_v)
    except Exception:
        pass
    try:
        node.remove()
    except Exception:
        pass
    return {
        "planned_dv_m_s": dv,
        "remaining_dv_m_s": rem_dv,
        "burn_start_ut": t_start,
        "burn_end_ut": t_end,
        "burn_duration_s": t_end - t_start,
        "estimated_duration_s": t_burn,
        "mass_before_kg": m0,
        "mass_after_kg": m_end,
        "fuel_used_kg": m0 - m_end,
    }


def launch_to_orbit(conn, vessel, logger=None) -> dict[str, float]:
    """Выведение на опорную орбиту 100 км по параболическому закону тангажа θ(h)."""
    sc = conn.space_center
    flight = vessel.flight(vessel.orbit.body.reference_frame)
    _limit_gimbal(vessel, 0.15)

    vessel.control.sas = False
    vessel.control.throttle = 1.0
    ap = vessel.auto_pilot
    ap.target_pitch_and_heading(90.0, 90.0)
    ap.engage()

    m0 = float(vessel.mass)
    t0 = float(sc.ut)
    if logger:
        logger.log(conn, vessel, "LAUNCH")
    vessel.control.activate_next_stage()  # запуск 1-й ступени (Vector, stage 4 -> 3)
    time.sleep(0.35)

    fairing_dropped = False
    stage_sep_done = False
    stage1_sep_t = 0.0
    stage1_sep_alt = 0.0
    fairing_sep_t = 0.0

    while float(vessel.orbit.apoapsis_altitude) < PARKING_ALT_M:
        alt = float(flight.mean_altitude)
        spd = float(flight.speed)
        pitch = 90.0 if spd < 90.0 else parabola_pitch_deg(alt, PARKING_ALT_M, PARABOLA_RANGE_M)
        ap.target_pitch_and_heading(pitch, 90.0)

        if not stage_sep_done and alt > 5_000.0 and float(vessel.available_thrust) < 1.0:
            stage1_sep_t = float(sc.ut) - t0
            stage1_sep_alt = alt
            vessel.control.activate_next_stage()  # stage 3 -> 2 (отделение ст. 1 + запуск Skipper)
            time.sleep(0.4)
            if float(vessel.available_thrust) < 1.0:
                vessel.control.activate_next_stage()
            stage_sep_done = True

        if not fairing_dropped and alt > 60_000.0:
            for f in vessel.parts.fairings:
                try:
                    f.jettison()
                except Exception:
                    pass
            fairing_sep_t = float(sc.ut) - t0
            fairing_dropped = True

        if logger:
            logger.log(conn, vessel, "ASCENT")
        time.sleep(0.1)

    meco_t = float(sc.ut) - t0
    vessel.control.throttle = 0.0
    # Начинаем плавно класть ракету к горизонту (0°, восток 90°) уже при наборе 37 -> 71 км!
    ap.reference_frame = vessel.surface_reference_frame
    ap.target_pitch_and_heading(0.0, 90.0)

    # Пассивный выход за атмосферу (71 км)
    while float(flight.mean_altitude) < KERBIN["atm_top"] + 1_000.0:
        if not fairing_dropped and float(flight.mean_altitude) > 60_000.0:
            for f in vessel.parts.fairings:
                try:
                    f.jettison()
                except Exception:
                    pass
            fairing_sep_t = float(sc.ut) - t0
            fairing_dropped = True
        if logger:
            logger.log(conn, vessel, "COAST_ASCENT")
        time.sleep(0.2)

    # Циркуляризация в апоцентре по уравнению вис-вива
    r_ap = KERBIN["radius"] + float(vessel.orbit.apoapsis_altitude)
    a_now = float(vessel.orbit.semi_major_axis)
    v_ap = math.sqrt(KERBIN["mu"] * (2.0 / r_ap - 1.0 / a_now))
    dv_circ = circular_speed(KERBIN["mu"], r_ap) - v_ap
    t_to_ap = float(vessel.orbit.time_to_apoapsis)
    node = vessel.control.add_node(float(sc.ut) + t_to_ap, prograde=dv_circ)
    print(f"[CIRC] Δv_circ = {dv_circ:.1f} м/с через {t_to_ap:.1f} с")
    # На 2-й ступени чуть больший лимит гимбала для уверенного разворота
    _limit_gimbal(vessel, 0.4)
    execute_node(conn, vessel, node, logger=logger, phase="CIRCULARIZE")

    # Сразу после выхода на орбиту (в вакууме!) раскрываем солнечные панели,
    # чтобы большой гиродин не посадил батарею во время ожидания TDI!
    for panel in vessel.parts.solar_panels:
        try:
            panel.deployed = True
        except Exception:
            pass
    print("[ORBIT] Опорная орбита достигнута, солнечные панели раскрыты!")

    return {
        "liftoff_ut": t0,
        "liftoff_mass_kg": m0,
        "stage1_sep_time_s": stage1_sep_t,
        "stage1_sep_altitude_m": stage1_sep_alt,
        "fairing_sep_time_s": fairing_sep_t,
        "meco_time_s": meco_t,
        "circ_delta_v_m_s": dv_circ,
        "parking_periapsis_m": float(vessel.orbit.periapsis_altitude),
        "parking_apoapsis_m": float(vessel.orbit.apoapsis_altitude),
        "parking_eccentricity": float(vessel.orbit.eccentricity),
        "parking_speed_m_s": float(vessel.orbit.speed),
        "parking_mass_kg": float(vessel.mass),
    }


def plan_and_burn_transfer(conn, vessel, logger=None) -> tuple[dict[str, float], dict[str, float]]:
    """Подбирает 3D-узел встречи с Дюной от оценки Гомана, выполняет TDI, отделяет АМС и раскрывает СБ."""
    sc = conn.space_center
    kerbin = sc.bodies["Kerbin"]
    duna = sc.bodies["Duna"]
    sun_frame = sc.bodies["Sun"].non_rotating_reference_frame
    now = float(sc.ut)

    plan = hohmann_transfer(SUN_MU, KERBIN["orbit_r"], DUNA["orbit_r"])
    tof_est = plan["tof_days"] * 86_400.0
    r_park = float(vessel.orbit.semi_major_axis)
    dv_base = escape_dv(KERBIN["mu"], r_park, plan["v_inf_dep"])

    def ej_ut(day_ut: float, dv_val: float) -> float:
        v_p = circular_speed(KERBIN["mu"], r_park) + dv_val
        v_inf = math.sqrt(max(100.0**2, v_p * v_p - 2.0 * KERBIN["mu"] / r_park))
        return _find_ejection_ut(vessel.orbit, kerbin, sun_frame, max(now + 600.0, day_ut), v_inf)

    node = vessel.control.add_node(ej_ut(now + 1200.0, dv_base), prograde=dv_base)
    best = (float(node.ut), dv_base, 0.0)
    best_score = float("inf")
    hit = False

    # 1. Грубая сетка вокруг текущего стартового окна (предпочитаем ближайшие 0..+6 сут, чтобы не ждать долго на низкой орбите)
    for d_shift in range(0, 11, 2):
        cand_day = max(now + 900.0, now + d_shift * 86_400.0)
        for dv_off in (-80.0, -30.0, 0.0, 40.0, 90.0):
            cp = dv_base + dv_off
            cu = ej_ut(cand_day, cp)
            node.ut, node.prograde, node.normal = cu, cp, 0.0
            h2, s2 = _eval_node_score(node, duna, DUNA_TARGET_PE_M, sun_frame, tof_est)
            if s2 < best_score:
                best_score, best, hit = s2, (cu, cp, 0.0), h2

    # 2. Локальное уточнение времени, проградной и нормальной компонент
    cu, cp, cn = best
    for day_step, dv_step, dn_step in ((2.0, 30.0, 15.0), (0.5, 10.0, 5.0), (0.15, 3.0, 2.0)):
        for _ in range(6):
            improved = False
            for du in (day_step * 86_400.0, -day_step * 86_400.0):
                nu = ej_ut(cu + du, cp)
                node.ut, node.prograde, node.normal = nu, cp, cn
                h2, s2 = _eval_node_score(node, duna, DUNA_TARGET_PE_M, sun_frame, tof_est)
                if s2 < best_score:
                    cu, best_score, hit, improved = nu, s2, h2, True
            for dp in (dv_step, -dv_step):
                np_ = max(900.0, min(1450.0, cp + dp))
                node.ut, node.prograde, node.normal = cu, np_, cn
                h2, s2 = _eval_node_score(node, duna, DUNA_TARGET_PE_M, sun_frame, tof_est)
                if s2 < best_score:
                    cp, best_score, hit, improved = np_, s2, h2, True
            for dn in (dn_step, -dn_step):
                nn = max(-90.0, min(90.0, cn + dn))
                node.ut, node.prograde, node.normal = cu, cp, nn
                h2, s2 = _eval_node_score(node, duna, DUNA_TARGET_PE_M, sun_frame, tof_est)
                if s2 < best_score:
                    cn, best_score, hit, improved = nn, s2, h2, True
            if not improved:
                break

    for dt_step, dv_step, dn_step in ((60.0, 10.0, 5.0), (15.0, 3.0, 2.0), (3.0, 0.6, 0.5)):
        for _ in range(8):
            improved = False
            for du, dp, dn in ((dt_step, 0, 0), (-dt_step, 0, 0), (0, dv_step, 0), (0, -dv_step, 0), (0, 0, dn_step), (0, 0, -dn_step)):
                nu = max(now + 400.0, cu + du)
                np_ = max(900.0, min(1450.0, cp + dp))
                nn = max(-90.0, min(90.0, cn + dn))
                node.ut, node.prograde, node.normal = nu, np_, nn
                h2, s2 = _eval_node_score(node, duna, DUNA_TARGET_PE_M, sun_frame, tof_est)
                if s2 < best_score:
                    cu, cp, cn, best_score, hit, improved = nu, np_, nn, s2, h2, True
            if not improved:
                break

    node.ut, node.prograde, node.normal = cu, cp, cn
    enc = _predicted_body_orbit(node, "Duna")
    plan_info = {
        "departure_ut": float(node.ut),
        "departure_phase_deg": _phase_angle_deg(conn, kerbin, duna, float(node.ut)),
        "transfer_dv_m_s": float(node.delta_v),
        "transfer_prograde_m_s": float(node.prograde),
        "transfer_normal_m_s": float(node.normal),
        "predicted_duna_periapsis_m": float(enc.periapsis_altitude) if enc is not None else float("nan"),
        "has_duna_encounter": 1.0 if enc is not None else 0.0,
    }
    print(f"[TDI] Фаза {plan_info['departure_phase_deg']:.1f}°, Δv = {plan_info['transfer_dv_m_s']:.1f} м/с, встреча с Дюной: {bool(enc)}")

    tdi_info = execute_node(conn, vessel, node, logger=logger, phase="TDI_BURN")

    # Отделение АМС «Маринер-9» от 2-й ступени (до стадии 0 со Spark) и раскрытие 4 панелей СБ
    for _ in range(3):
        if vessel.control.current_stage <= 0:
            break
        vessel.control.activate_next_stage()
        time.sleep(0.4)
    # Убеждаемся, что двигатель Spark активен (для TCM-1 и захвата DOI)
    for eng in vessel.parts.engines:
        if "Spark" in eng.part.title:
            eng.active = True
    panels = 0
    for panel in vessel.parts.solar_panels:
        try:
            if not panel.deployed:
                panel.deployed = True
            panels += 1
        except Exception:
            if panel.deployed:
                panels += 1
    tdi_info["probe_mass_kg"] = float(vessel.mass)
    tdi_info["panels_deployed"] = panels
    return plan_info, tdi_info


def _plan_tcm1(conn, vessel, target_pe_m: float = DUNA_TARGET_PE_M) -> dict[str, float] | None:
    """Коррекция курса TCM-1 в SOI Солнца для точного выставления перицентра у Дюны."""
    duna = conn.space_center.bodies["Duna"]
    sun_frame = conn.space_center.bodies["Sun"].non_rotating_reference_frame
    cur_enc = _predicted_body_orbit(vessel.orbit, "Duna")
    if cur_enc is not None and abs(float(cur_enc.periapsis_altitude) - target_pe_m) < 25_000.0:
        return None

    node = vessel.control.add_node(float(conn.space_center.ut) + 600.0)
    cp = cn = cr = 0.0
    _, best_score = _eval_node_score(node, duna, target_pe_m, sun_frame, 45.0 * 86_400.0)

    for step in (25.0, 8.0, 2.5, 0.8, 0.25, 0.08):
        for _ in range(10):
            improved = False
            for dp, dn, dr in ((step, 0, 0), (-step, 0, 0), (0, step, 0), (0, -step, 0), (0, 0, step), (0, 0, -step)):
                node.prograde, node.normal, node.radial = cp + dp, cn + dn, cr + dr
                _, s2 = _eval_node_score(node, duna, target_pe_m, sun_frame, 45.0 * 86_400.0)
                if s2 < best_score:
                    cp, cn, cr, best_score, improved = cp + dp, cn + dn, cr + dr, s2, True
            if not improved:
                break

    node.prograde, node.normal, node.radial = cp, cn, cr
    enc = _predicted_body_orbit(node, "Duna")
    if enc is None or float(node.delta_v) < 0.8:
        node.remove()
        return None
    print(f"[TCM-1] Δv = {node.delta_v:.2f} м/с → перицентр Дюны {enc.periapsis_altitude/1000:.1f} км")
    info = execute_node(conn, vessel, node, phase="TCM1")
    info["tcm_predicted_periapsis_m"] = float(enc.periapsis_altitude)
    return info


def coast_and_capture(conn, vessel, transfer_logger=None, capture_logger=None) -> tuple[dict[str, float] | None, dict[str, float], float]:
    """Перелёт до сферы влияния Дюны (+ TCM-1 при необходимости) и торможение DOI в перицентре."""
    sc = conn.space_center
    t_dep = float(sc.ut)
    tcm_info = None
    tcm_done = False

    while vessel.orbit.body.name != "Duna":
        if transfer_logger:
            transfer_logger.log(conn, vessel, "TRANSFER")
        if vessel.orbit.body.name == "Sun" and not tcm_done and (float(sc.ut) - t_dep) > 10.0 * 86_400.0:
            tcm_info = _plan_tcm1(conn, vessel)
            tcm_done = True
            if tcm_info and transfer_logger:
                transfer_logger.log(conn, vessel, "TCM1_DONE")
        # Прыгаем сразу к следующей смене SOI (или шагом до 2 сут для плотной телеметрии),
        # чтобы не тратить время на сотни коротких остановок варпа!
        dt_soi = float(vessel.orbit.time_to_soi_change)
        if not math.isfinite(dt_soi) or dt_soi <= 0.0:
            step = 172_800.0
        elif vessel.orbit.body.name == "Sun" and not tcm_done:
            step = min(max(300.0, 10.5 * 86_400.0 - (float(sc.ut) - t_dep)), dt_soi + 120.0)
        else:
            step = min(dt_soi + 120.0, 4 * 86_400.0)
        if vessel.orbit.body.name == "Sun" and vessel.orbit.next_orbit is not None and vessel.orbit.next_orbit.body.name == "Duna":
            step = dt_soi + 120.0
        print(f"[COAST] body={vessel.orbit.body.name}, +{(float(sc.ut)-t_dep)/86400:.1f} сут, warp {step/86400:.1f} сут (SOI через {dt_soi/86400:.1f} сут)")
        sc.warp_to(float(sc.ut) + step)
        time.sleep(0.1)

    transfer_days = (float(sc.ut) - t_dep) / 86_400.0
    if transfer_logger:
        transfer_logger.log(conn, vessel, "DUNA_SOI")

    rp = DUNA["radius"] + float(vessel.orbit.periapsis_altitude)
    ra_target = DUNA["radius"] + DUNA_TARGET_AP_M
    a_hyp = float(vessel.orbit.semi_major_axis)
    v_inf = math.sqrt(DUNA["mu"] / abs(a_hyp))
    dv_doi = capture_dv(DUNA["mu"], rp, ra_target, v_inf)

    node = vessel.control.add_node(float(sc.ut) + float(vessel.orbit.time_to_periapsis), prograde=-dv_doi)
    print(f"[DOI] Вход в SOI Дюны ({transfer_days:.1f} сут), v_inf = {v_inf:.1f} м/с, Δv_DOI = {dv_doi:.1f} м/с")
    cap_info = execute_node(conn, vessel, node, logger=capture_logger, phase="DOI_CAPTURE")
    cap_info["approach_sma_m"] = a_hyp
    cap_info["approach_v_inf_m_s"] = v_inf
    return tcm_info, cap_info, transfer_days
