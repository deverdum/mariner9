"""Численные физико-математические модели полёта АМС «Маринер-9» (RK4).

Реализует три взаимосвязанных численных расчёта:
  1. `simulate_kerbin_ascent`: 2D численное моделирование выведения ракеты `Mariner-9.craft`
     с Кербина на круговую опорную орбиту (атмосфера, тяга с высотной характеристикой,
     гравитационный разворот, разделение ступеней, сброс обтекателя, циркуляризация).
  2. `simulate_earth_mars_1971`: численный расчёт исторической миссии NASA Mariner 9
     (30 мая 1971 — 14 ноября 1971, задача Ламберта + RK4 гелиоцентрический перелёт +
     конечный тормозной манёвр MOI длительностью ~915 с и 1 виток на орбите Марса).
  3. `simulate_kerbin_duna`: численный расчёт игровой миссии Кербин → Дюна для
     `Mariner-9.craft` (точное стартовое окно с учётом эксцентриситета Дюны e = 0.051,
     RK4 перелёт, торможение двигателем 48-7S «Spark» и 1 виток на орбите Дюны).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from .constants import (
    AU_M,
    DAY_S,
    DUNA,
    EARTH,
    FAIRING_SHELL_MASS_KG,
    G0,
    KERBIN,
    KERBOL_MU,
    KSP_DUNA_TARGET_APOAPSIS_M,
    KSP_DUNA_TARGET_PERIAPSIS_M,
    KSP_PARKING_ALTITUDE_M,
    MARS,
    NASA_REF,
    STAGE_1_ATLAS,
    STAGE_2_CENTAUR,
    STAGE_PROBE,
    SUN_MU,
    BodyConstants,
)
from .physics import (
    burn_duration,
    capture_delta_v_from_vinf,
    circularization_delta_v,
    deorbit_delta_v,
    deorbit_transfer_time,
    hohmann_arrival_excess,
    hohmann_transfer,
    hyperbolic_ejection_angle,
    orbital_elements_from_state,
    orbital_state_from_elements,
    parabolic_ascent_altitude,
    parabolic_ascent_pitch_deg,
    parking_escape_delta_v,
    phase_angle,
    propellant_mass_for_delta_v,
    solve_lambert_universal,
    synodic_period,
    tsiolkovsky_delta_v,
    vis_viva_speed,
)


def rk4_step(
    f: Callable[[float, np.ndarray], np.ndarray],
    t: float,
    y: np.ndarray,
    dt: float,
) -> np.ndarray:
    """Классический шаг интегрирования Рунге–Кутты 4-го порядка."""
    k1 = f(t, y)
    k2 = f(t + 0.5 * dt, y + 0.5 * dt * k1)
    k3 = f(t + 0.5 * dt, y + 0.5 * dt * k2)
    k4 = f(t + dt, y + dt * k3)
    return y + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)


# =============================================================================
# ЭФЕМЕРИДЫ ПЛАНЕТ (СОЛНЕЧНАЯ СИСТЕМА 1971 И СИСТЕМА КЕРБОЛ KSP 1.12.5)
# =============================================================================
def julian_date_utc(dt_utc: datetime) -> float:
    """Юлианская дата (JD) для момента UTC."""
    y = dt_utc.year
    m = dt_utc.month
    d = dt_utc.day + (dt_utc.hour + (dt_utc.minute + dt_utc.second / 60.0) / 60.0) / 24.0
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + b - 1524.5


def solar_planet_state(planet: str, jd: float) -> tuple[np.ndarray, np.ndarray]:
    """Гелиоцентрический вектор состояния (r, v) Земли или Марса на юлианскую дату JD.

    Используются средние кеплеровы элементы JPL Standish (1800–2050 AD) с вековыми скоростями
    относительно эпохи J2000.0 (JD 2451545.0).
    """
    t_centuries = (jd - 2451545.0) / 36525.0
    if planet == "Earth":
        a_au = 1.00000261 + 0.00000562 * t_centuries
        e = 0.01671123 - 0.00004392 * t_centuries
        inc = -0.00001531 - 0.01294668 * t_centuries
        lon_mean = 100.46457166 + 35999.37244981 * t_centuries
        lon_peri = 102.93768193 + 0.32327364 * t_centuries
        lan = 0.0
    elif planet == "Mars":
        a_au = 1.52371034 + 0.00001847 * t_centuries
        e = 0.09339410 + 0.00007882 * t_centuries
        inc = 1.84969142 - 0.00813131 * t_centuries
        lon_mean = -4.55343205 + 19140.30268499 * t_centuries
        lon_peri = -23.94362959 + 0.44441088 * t_centuries
        lan = 49.55953891 - 0.29257343 * t_centuries
    else:
        raise ValueError(f"Unknown solar planet: {planet}")

    argp = lon_peri - lan
    mean_anom = (lon_mean - lon_peri) % 360.0
    return orbital_state_from_elements(
        mu=SUN_MU,
        a=a_au * AU_M,
        e=e,
        inc_rad=math.radians(inc),
        lan_rad=math.radians(lan),
        argp_rad=math.radians(argp),
        mean_anomaly_rad=math.radians(mean_anom),
    )


def ksp_body_state(body: BodyConstants, ut_s: float) -> tuple[np.ndarray, np.ndarray]:
    """Гелиоцентрический вектор состояния (r, v) планеты системы Кербол в момент UT (с)."""
    mean_motion = math.sqrt(KERBOL_MU / (body.semi_major_axis_m ** 3))
    mean_anomaly = body.mean_anomaly_epoch_rad + mean_motion * ut_s
    return orbital_state_from_elements(
        mu=KERBOL_MU,
        a=body.semi_major_axis_m,
        e=body.eccentricity,
        inc_rad=math.radians(body.inclination_deg),
        lan_rad=math.radians(body.lan_deg),
        argp_rad=math.radians(body.arg_periapsis_deg),
        mean_anomaly_rad=mean_anomaly,
    )


# =============================================================================
# 1. ЧИСЛЕННАЯ МОДЕЛЬ ВЫВЕДЕНИЯ `Mariner-9.craft` С КЕРБИНА (RK4)
# =============================================================================
@dataclass
class AscentSimulationResult:
    telemetry: pd.DataFrame
    target_altitude_m: float
    final_apoapsis_m: float
    final_periapsis_m: float
    final_orbital_speed_m_s: float
    liftoff_mass_kg: float
    orbit_mass_kg: float
    stage1_sep_time_s: float
    stage1_sep_altitude_m: float
    fairing_sep_time_s: float
    meco_time_s: float
    circ_delta_v_m_s: float
    circ_burn_time_s: float
    total_delta_v_used_m_s: float
    gravity_loss_m_s: float
    drag_loss_m_s: float
    stage2_remaining_fuel_kg: float
    stage2_remaining_dv_m_s: float


def simulate_kerbin_ascent(
    target_altitude_m: float = KSP_PARKING_ALTITUDE_M,
    dt_s: float = 0.25,
    turn_start_m: float = 800.0,
    target_downrange_m: float = 135_000.0,
    cd_area_m2: float = 1.85,
) -> AscentSimulationResult:
    """Численное 2D-моделирование выведения Mariner-9.craft на опорную орбиту Кербина по параболе.

    На участке набора высоты вектор тяги отслеживает касательную к параболе
    h(x) = h_a · [1 − (1 − x/x_a)²] с вершиной в апоцентре (x_a, h_a), после чего в апоцентре
    выполняется импульс циркуляризации по уравнению вис-вива и расчёт расхода топлива по Циолковскому.
    """
    r_k = KERBIN.radius_m
    mu_k = KERBIN.mu
    omega_k = 2.0 * math.pi / KERBIN.rotation_period_s

    probe_wet = STAGE_PROBE.dry_mass_kg + STAGE_PROBE.propellant_mass_kg
    s2_dry_total = probe_wet + STAGE_2_CENTAUR.dry_mass_kg
    s1_dry_total = s2_dry_total + FAIRING_SHELL_MASS_KG + STAGE_2_CENTAUR.propellant_mass_kg + STAGE_1_ATLAS.dry_mass_kg
    m0 = s1_dry_total + STAGE_1_ATLAS.propellant_mass_kg

    # Состояние: [x, y, vx, vy, m] в инерциальной экваториальной СК Кербина
    y = np.array([0.0, r_k, omega_k * r_k, 0.0, m0], dtype=float)
    downrange_m = 0.0

    stage = 1
    fairing_attached = True
    stage1_sep_time = 0.0
    stage1_sep_alt = 0.0
    fairing_sep_time = 0.0
    meco_time = 0.0

    dv_ideal = 0.0
    dv_grav = 0.0
    dv_drag = 0.0

    records: list[dict[str, float | int]] = []
    t = 0.0
    coast_mode = False

    def atm_pressure_ratio(h: float) -> float:
        if h >= KERBIN.atmosphere_depth_m:
            return 0.0
        return math.exp(-max(0.0, h) / KERBIN.scale_height_m)

    def current_pitch_rad(h: float) -> float:
        if h <= turn_start_m:
            return 0.5 * math.pi
        # Параболический закон выведения: tg(θ) = (2·h_a / x_a) · sqrt(1 − h / h_a)
        pitch_deg = parabolic_ascent_pitch_deg(
            altitude_m=h,
            target_downrange_m=target_downrange_m,
            target_altitude_m=target_altitude_m,
            min_pitch_deg=3.0,
        )
        # Плавное сопряжение вертикального старта с касательной к параболе на 0.8–5 км
        if h < 5_000.0:
            blend = (h - turn_start_m) / (5_000.0 - turn_start_m)
            pitch_deg = 90.0 * (1.0 - blend) + pitch_deg * blend
        return math.radians(pitch_deg)

    for _ in range(int(900.0 / dt_s)):
        pos = y[:2]
        vel = y[2:4]
        mass = float(y[4])
        r_mag = float(np.linalg.norm(pos))
        h = r_mag - r_k
        v_orb = float(np.linalg.norm(vel))

        # Локальные орты: радиальный вверх (u_r) и касательный на восток (u_t)
        u_r = pos / r_mag
        u_t = np.array([u_r[1], -u_r[0]])

        # Скорость относительно вращающейся атмосферы
        v_atm = omega_k * r_mag * u_t
        v_rel_vec = vel - v_atm
        v_srf = float(np.linalg.norm(v_rel_vec))

        # Текущие орбитальные апоцентр/перицентр
        energy = 0.5 * v_orb * v_orb - mu_k / r_mag
        h_ang = pos[0] * vel[1] - pos[1] * vel[0]
        ecc_sq = max(0.0, 1.0 + 2.0 * energy * (h_ang**2) / (mu_k**2))
        ecc = math.sqrt(ecc_sq)
        if energy < 0.0:
            sma = -mu_k / (2.0 * energy)
            apo_alt = sma * (1.0 + ecc) - r_k
            peri_alt = sma * (1.0 - ecc) - r_k
        else:
            sma = -mu_k / (2.0 * energy)
            apo_alt = float("inf")
            peri_alt = r_mag - r_k

        # Сброс обтекателя выше 60 км
        if fairing_attached and h >= 60_000.0:
            fairing_attached = False
            mass -= FAIRING_SHELL_MASS_KG
            y[4] = mass
            fairing_sep_time = t

        # Отделение 1-й ступени при выгорании топлива
        s1_cutoff_mass = s1_dry_total - (0.0 if fairing_attached else FAIRING_SHELL_MASS_KG)
        if stage == 1 and mass <= s1_cutoff_mass + 1.0:
            stage = 2
            mass -= STAGE_1_ATLAS.dry_mass_kg
            y[4] = mass
            stage1_sep_time = t
            stage1_sep_alt = h

        # Проверка достижения целевого апоцентра
        if not coast_mode and apo_alt >= target_altitude_m:
            coast_mode = True
            meco_time = t

        p_ratio = atm_pressure_ratio(h)
        rho = KERBIN.sea_level_density_kg_m3 * p_ratio
        q_dyn = 0.5 * rho * v_srf * v_srf
        f_drag = q_dyn * (cd_area_m2 if fairing_attached else cd_area_m2 * 0.72)

        if coast_mode:
            throttle = 0.0
            f_thrust = 0.0
            isp = STAGE_2_CENTAUR.isp_vac_s
            pitch = math.atan2(float(np.dot(vel, u_r)), float(np.dot(vel, u_t)))
        else:
            throttle = 0.30 if apo_alt >= target_altitude_m * 0.92 else 1.0
            spec = STAGE_1_ATLAS if stage == 1 else STAGE_2_CENTAUR
            isp = spec.isp_vac_s - (spec.isp_vac_s - spec.isp_asl_s) * p_ratio
            f_max = spec.thrust_vac_n - (spec.thrust_vac_n - spec.thrust_asl_n) * p_ratio
            f_thrust = throttle * f_max
            pitch = current_pitch_rad(h)

        # Записываем кадр телеметрии (1 Гц для компактности)
        if abs(t - round(t)) < 0.5 * dt_s or t == 0.0:
            records.append(
                {
                    "time_s": round(t, 2),
                    "downrange_m": round(downrange_m, 1),
                    "altitude_m": round(h, 2),
                    "parabola_altitude_m": round(parabolic_ascent_altitude(downrange_m, target_downrange_m, target_altitude_m), 2),
                    "orbital_speed_m_s": round(v_orb, 3),
                    "surface_speed_m_s": round(v_srf, 3),
                    "apoapsis_altitude_m": round(min(apo_alt, 500_000.0), 2),
                    "periapsis_altitude_m": round(max(peri_alt, -600_000.0), 2),
                    "mass_kg": round(mass, 2),
                    "thrust_n": round(f_thrust, 1),
                    "drag_n": round(f_drag, 1),
                    "dynamic_pressure_pa": round(q_dyn, 1),
                    "pitch_deg": round(math.degrees(pitch), 2),
                    "stage": stage,
                }
            )

        # Остановка после выхода из атмосферы и достижения апоцентра (v_r <= 0)
        if coast_mode and h > KERBIN.atmosphere_depth_m + 1_000.0 and float(np.dot(vel, u_r)) <= 0.0:
            break

        v_horiz_srf = max(0.0, float(np.dot(v_rel_vec, u_t)))
        downrange_m += v_horiz_srf * dt_s

        # ОДУ для шага RK4
        def rhs(_t: float, st: np.ndarray) -> np.ndarray:
            p = st[:2]
            v = st[2:4]
            m = float(st[4])
            rm = float(np.linalg.norm(p))
            hh = rm - r_k
            ur = p / rm
            ut = np.array([ur[1], -ur[0]])

            pr = atm_pressure_ratio(hh)
            rh = KERBIN.sea_level_density_kg_m3 * pr
            vr = v - omega_k * rm * ut
            vs = float(np.linalg.norm(vr))
            area = cd_area_m2 if fairing_attached else cd_area_m2 * 0.72
            a_drag = (-0.5 * rh * vs * area / m) * vr if vs > 1e-6 else np.zeros(2)
            a_grav = -(mu_k / (rm**3)) * p

            if coast_mode:
                a_thr = np.zeros(2)
                dm = 0.0
            else:
                sp = STAGE_1_ATLAS if stage == 1 else STAGE_2_CENTAUR
                isp_loc = sp.isp_vac_s - (sp.isp_vac_s - sp.isp_asl_s) * pr
                f_loc = throttle * (sp.thrust_vac_n - (sp.thrust_vac_n - sp.thrust_asl_n) * pr)
                ang = current_pitch_rad(hh)
                t_dir = math.sin(ang) * ur + math.cos(ang) * ut
                a_thr = (f_loc / m) * t_dir
                dm = -f_loc / (isp_loc * G0)

            return np.array([v[0], v[1], a_grav[0] + a_drag[0] + a_thr[0], a_grav[1] + a_drag[1] + a_thr[1], dm])

        if not coast_mode:
            dv_ideal += (f_thrust / mass) * dt_s
            dv_grav += (mu_k / (r_mag**2)) * math.sin(pitch) * dt_s
            dv_drag += (f_drag / mass) * dt_s

        y = rk4_step(rhs, t, y, dt_s)
        t += dt_s

    # Расчёт и моделирование манёвра циркуляризации в апоцентре (2-я ступень Skipper)
    pos = y[:2]
    vel = y[2:4]
    mass_before_circ = float(y[4])
    r_apo = float(np.linalg.norm(pos))
    v_before = float(np.linalg.norm(vel))
    energy = 0.5 * v_before**2 - mu_k / r_apo
    sma_sub = -mu_k / (2.0 * energy)
    dv_circ = circularization_delta_v(mu_k, r_apo, sma_sub)
    t_circ = burn_duration(dv_circ, STAGE_2_CENTAUR.thrust_vac_n, STAGE_2_CENTAUR.isp_vac_s, mass_before_circ)
    fuel_circ = propellant_mass_for_delta_v(dv_circ, STAGE_2_CENTAUR.isp_vac_s, mass_before_circ)
    mass_after_circ = mass_before_circ - fuel_circ
    v_circ = math.sqrt(mu_k / r_apo)

    # Добавляем точки импульса циркуляризации в телеметрию
    n_burn_pts = max(4, int(round(t_circ)))
    for i in range(1, n_burn_pts + 1):
        frac = i / n_burn_pts
        t_pt = t + frac * t_circ
        m_pt = mass_before_circ - frac * fuel_circ
        v_pt = v_before + frac * dv_circ
        records.append(
            {
                "time_s": round(t_pt, 2),
                "downrange_m": round(downrange_m + frac * t_circ * (v_pt - omega_k * r_apo), 1),
                "altitude_m": round(r_apo - r_k, 2),
                "parabola_altitude_m": round(target_altitude_m, 2),
                "orbital_speed_m_s": round(v_pt, 3),
                "surface_speed_m_s": round(v_pt - omega_k * r_apo, 3),
                "apoapsis_altitude_m": round(r_apo - r_k, 2),
                "periapsis_altitude_m": round((r_apo - r_k) * frac, 2),
                "mass_kg": round(m_pt, 2),
                "thrust_n": STAGE_2_CENTAUR.thrust_vac_n if i < n_burn_pts else 0.0,
                "drag_n": 0.0,
                "dynamic_pressure_pa": 0.0,
                "pitch_deg": 0.0,
                "stage": 2,
            }
        )

    s2_rem_fuel = max(0.0, mass_after_circ - s2_dry_total)
    s2_rem_dv = STAGE_2_CENTAUR.isp_vac_s * G0 * math.log(mass_after_circ / s2_dry_total)

    return AscentSimulationResult(
        telemetry=pd.DataFrame(records),
        target_altitude_m=target_altitude_m,
        final_apoapsis_m=r_apo - r_k,
        final_periapsis_m=r_apo - r_k,
        final_orbital_speed_m_s=v_circ,
        liftoff_mass_kg=m0,
        orbit_mass_kg=mass_after_circ,
        stage1_sep_time_s=stage1_sep_time,
        stage1_sep_altitude_m=stage1_sep_alt,
        fairing_sep_time_s=fairing_sep_time,
        meco_time_s=meco_time,
        circ_delta_v_m_s=dv_circ,
        circ_burn_time_s=t_circ,
        total_delta_v_used_m_s=dv_ideal + dv_circ,
        gravity_loss_m_s=dv_grav,
        drag_loss_m_s=dv_drag,
        stage2_remaining_fuel_kg=s2_rem_fuel,
        stage2_remaining_dv_m_s=s2_rem_dv,
    )


# =============================================================================
# 2. МЕЖПЛАНЕТНЫЙ ПЕРЕЛЁТ И ЗАХВАТ НА ОРБИТУ (RK4 + ЛАМБЕРТ + КОНЕЧНЫЙ ИМПУЛЬС)
# =============================================================================
@dataclass
class InterplanetaryMissionResult:
    mission_name: str
    origin_body: BodyConstants
    target_body: BodyConstants
    star_mu: float
    departure_epoch_label: str
    arrival_epoch_label: str
    departure_ut_s: float
    arrival_ut_s: float
    transfer_time_days: float

    # Аналитика Гомана (для сравнения с Ламбертом/RK4)
    hohmann_v_inf_dep_m_s: float
    hohmann_v_inf_arr_m_s: float
    hohmann_transfer_days: float
    hohmann_phase_angle_deg: float
    synodic_period_days: float

    # Точный расчёт Ламберта + RK4
    departure_phase_angle_deg: float
    ejection_angle_deg: float
    v_inf_dep_m_s: float
    c3_km2_s2: float
    v_inf_arr_m_s: float
    delta_v_departure_m_s: float
    transfer_sma_m: float
    transfer_eccentricity: float
    heliocentric_path_km: float

    # Тормозной манёвр захвата у планеты назначения (конечный импульс RK4)
    capture_periapsis_m: float
    capture_apoapsis_m: float
    capture_eccentricity: float
    capture_period_hours: float
    capture_delta_v_impulse_m_s: float
    capture_delta_v_finite_m_s: float
    capture_gravity_loss_m_s: float
    capture_burn_duration_s: float
    probe_mass_initial_kg: float
    probe_mass_after_capture_kg: float
    probe_fuel_used_kg: float

    # Проверка точности численного интегрирования RK4
    rk4_energy_rel_error: float
    rk4_arrival_position_error_km: float

    # Траектории (DataFrame)
    transfer_df: pd.DataFrame
    capture_df: pd.DataFrame
    target_orbit_df: pd.DataFrame


def _propagate_heliocentric_rk4(
    r0: np.ndarray,
    v0: np.ndarray,
    tof_s: float,
    star_mu: float,
    origin_fn: Callable[[float], tuple[np.ndarray, np.ndarray]],
    target_fn: Callable[[float], tuple[np.ndarray, np.ndarray]],
    t0_s: float,
    n_steps: int = 1200,
) -> tuple[pd.DataFrame, float, np.ndarray]:
    """Численно интегрирует 3D гелиоцентрический перелёт методом RK4."""
    dt = tof_s / n_steps
    y = np.concatenate([r0, v0]).astype(float)

    def rhs(_t: float, st: np.ndarray) -> np.ndarray:
        r = st[:3]
        v = st[3:6]
        rm = float(np.linalg.norm(r))
        a = -(star_mu / (rm**3)) * r
        return np.concatenate([v, a])

    e0 = 0.5 * float(np.dot(v0, v0)) - star_mu / float(np.linalg.norm(r0))
    max_e_err = 0.0
    path_m = 0.0
    prev_r = r0.copy()

    rows: list[dict[str, float]] = []
    stride = max(1, n_steps // 400)
    for k in range(n_steps + 1):
        t_rel = k * dt
        t_abs = t0_s + t_rel
        r_sc = y[:3]
        v_sc = y[3:6]
        r_mag = float(np.linalg.norm(r_sc))
        v_mag = float(np.linalg.norm(v_sc))
        e_now = 0.5 * v_mag * v_mag - star_mu / r_mag
        max_e_err = max(max_e_err, abs((e_now - e0) / e0))

        if k > 0:
            path_m += float(np.linalg.norm(r_sc - prev_r))
            prev_r = r_sc.copy()

        if k % stride == 0 or k == n_steps:
            r_orig, _ = origin_fn(t_abs)
            r_targ, _ = target_fn(t_abs)
            rows.append(
                {
                    "day": t_rel / DAY_S,
                    "t_s": t_rel,
                    "x_m": float(r_sc[0]),
                    "y_m": float(r_sc[1]),
                    "z_m": float(r_sc[2]),
                    "r_sun_m": r_mag,
                    "v_sun_m_s": v_mag,
                    "dist_origin_m": float(np.linalg.norm(r_sc - r_orig)),
                    "dist_target_m": float(np.linalg.norm(r_sc - r_targ)),
                    "origin_x_m": float(r_orig[0]),
                    "origin_y_m": float(r_orig[1]),
                    "target_x_m": float(r_targ[0]),
                    "target_y_m": float(r_targ[1]),
                    "path_m": path_m,
                }
            )

        if k < n_steps:
            y = rk4_step(rhs, t_rel, y, dt)

    return pd.DataFrame(rows), max_e_err, y[:3].copy()


def _simulate_finite_capture_and_orbit_rk4(
    body: BodyConstants,
    v_inf_arr: float,
    periapsis_alt_m: float,
    target_apoapsis_alt_m: float,
    probe_wet_mass_kg: float,
    probe_dry_mass_kg: float,
    thrust_n: float,
    isp_s: float,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float]]:
    """Численно моделирует конечный тормозной импульс у планеты (RK4) и 1 виток на орбите захвата.

    Двигатель включается симметрично вокруг перицентра гиперболы (от −t_burn/2 до +t_burn/2)
    и выключается точно в момент достижения целевого апоцентра r_a (замкнутый критерий отсечки).
    """
    mu = body.mu
    r_p = body.radius_m + periapsis_alt_m
    r_a_target = body.radius_m + target_apoapsis_alt_m

    dv_imp = abs(capture_delta_v_from_vinf(mu, r_p, v_inf_arr, r_a_target))
    t_burn_est = burn_duration(dv_imp, thrust_n, isp_s, probe_wet_mass_kg)
    v_p_hyp = math.sqrt(v_inf_arr**2 + 2.0 * mu / r_p)

    # Начинаем за 1.2 * t_burn_est до перицентра (интегрируем гиперболу назад от перицентра!)
    pre_time = max(120.0, 0.55 * t_burn_est + 60.0)
    y_peri = np.array([r_p, 0.0, 0.0, v_p_hyp], dtype=float)

    def grav_rhs(_t: float, st: np.ndarray) -> np.ndarray:
        p = st[:2]
        v = st[2:4]
        rm = float(np.linalg.norm(p))
        return np.array([v[0], v[1], -mu * p[0] / (rm**3), -mu * p[1] / (rm**3)])

    n_back = max(200, int(pre_time / 1.0))
    dt_back = -pre_time / n_back
    y_start = y_peri.copy()
    for _ in range(n_back):
        y_start = rk4_step(grav_rhs, 0.0, y_start, dt_back)

    # Интегрируем вперёд: подлёт -> ретроградное торможение -> выход на целевую орбиту
    burn_start_t = pre_time - 0.50 * t_burn_est
    dt = min(1.0, max(0.1, t_burn_est / 400.0))
    y = np.array([y_start[0], y_start[1], y_start[2], y_start[3], probe_wet_mass_kg], dtype=float)

    cap_rows: list[dict[str, float]] = []
    t = 0.0
    burning = False
    burn_done = False
    actual_burn_time = 0.0
    dv_finite = 0.0
    max_t = pre_time + t_burn_est * 1.45 + 120.0
    stride = max(1, int(round(max_t / (dt * 350))))
    step_idx = 0

    while t <= max_t:
        p = y[:2]
        v = y[2:4]
        m = float(y[4])
        rm = float(np.linalg.norm(p))
        vm = float(np.linalg.norm(v))
        energy = 0.5 * vm * vm - mu / rm
        h_ang = p[0] * v[1] - p[1] * v[0]
        ecc = math.sqrt(max(0.0, 1.0 + 2.0 * energy * (h_ang**2) / (mu**2)))
        if energy < 0.0:
            sma = -mu / (2.0 * energy)
            ra_now = sma * (1.0 + ecc)
            rp_now = sma * (1.0 - ecc)
        else:
            sma = -mu / (2.0 * energy)
            ra_now = float("inf")
            rp_now = sma * (1.0 - ecc)

        if not burn_done and t >= burn_start_t:
            burning = True
        if burning:
            # Отсечка, когда апоцентр опустился до целевого (или кончилось топливо)
            if (energy < 0.0 and ra_now <= r_a_target) or m <= probe_dry_mass_kg + 0.5:
                burning = False
                burn_done = True

        f_now = thrust_n if burning else 0.0
        if step_idx % stride == 0 or (burn_done and step_idx % max(1, stride // 2) == 0):
            cap_rows.append(
                {
                    "t_s": round(t - pre_time, 2),
                    "x_m": float(p[0]),
                    "y_m": float(p[1]),
                    "altitude_m": float(rm - body.radius_m),
                    "orbital_speed_m_s": float(vm),
                    "mass_kg": float(m),
                    "thrust_n": float(f_now),
                    "eccentricity": float(ecc),
                    "apoapsis_alt_m": float(min(ra_now - body.radius_m, 20.0 * target_apoapsis_alt_m))
                    if math.isfinite(ra_now)
                    else float("nan"),
                    "periapsis_alt_m": float(rp_now - body.radius_m),
                }
            )

        if burn_done and t >= pre_time + 0.6 * t_burn_est + 60.0:
            break

        def burn_rhs(_t: float, st: np.ndarray) -> np.ndarray:
            pp = st[:2]
            vv = st[2:4]
            mm = float(st[4])
            r_loc = float(np.linalg.norm(pp))
            v_loc = float(np.linalg.norm(vv))
            a_g = -(mu / (r_loc**3)) * pp
            if burning and mm > probe_dry_mass_kg:
                a_t = -(thrust_n / mm) * (vv / max(v_loc, 1e-6))
                dm = -thrust_n / (isp_s * G0)
            else:
                a_t = np.zeros(2)
                dm = 0.0
            return np.array([vv[0], vv[1], a_g[0] + a_t[0], a_g[1] + a_t[1], dm])

        if burning:
            actual_burn_time += dt
            dv_finite += (thrust_n / m) * dt

        y = rk4_step(burn_rhs, t, y, dt)
        t += dt
        step_idx += 1

    # Итоговые параметры орбиты захвата
    r_fin = np.array([y[0], y[1], 0.0])
    v_fin = np.array([y[2], y[3], 0.0])
    m_fin = float(y[4])
    orb = orbital_elements_from_state(r_fin, v_fin, mu)

    # Интегрируем 1 полный виток на получившейся орбите захвата (для сравнения с телеметрией KSP)
    orb_rows: list[dict[str, float]] = []
    period_s = orb.period_s if math.isfinite(orb.period_s) else 36_000.0
    n_orb = 400
    dt_orb = period_s / n_orb
    y_orb = y[:4].copy()
    for k in range(n_orb + 1):
        tk = k * dt_orb
        rm = float(np.linalg.norm(y_orb[:2]))
        vm = float(np.linalg.norm(y_orb[2:4]))
        v_vis = vis_viva_speed(mu, rm, orb.semi_major_axis_m) if orb.semi_major_axis_m > 0 else vm
        orb_rows.append(
            {
                "time_s": tk,
                "time_hours": tk / 3600.0,
                "x_m": float(y_orb[0]),
                "y_m": float(y_orb[1]),
                "altitude_m": rm - body.radius_m,
                "orbital_speed_m_s": vm,
                "vis_viva_speed_m_s": v_vis,
                "mass_kg": m_fin,
                "eccentricity": orb.eccentricity,
            }
        )
        if k < n_orb:
            y_orb = rk4_step(grav_rhs, tk, y_orb, dt_orb)

    metrics = {
        "capture_periapsis_m": orb.periapsis_radius_m - body.radius_m,
        "capture_apoapsis_m": orb.apoapsis_radius_m - body.radius_m,
        "capture_eccentricity": orb.eccentricity,
        "capture_period_hours": period_s / 3600.0,
        "capture_delta_v_impulse_m_s": dv_imp,
        "capture_delta_v_finite_m_s": dv_finite,
        "capture_gravity_loss_m_s": max(0.0, dv_finite - dv_imp),
        "capture_burn_duration_s": actual_burn_time,
        "probe_mass_after_capture_kg": m_fin,
        "probe_fuel_used_kg": probe_wet_mass_kg - m_fin,
    }
    return pd.DataFrame(cap_rows), pd.DataFrame(orb_rows), metrics


def _phase_angle_2d(r_origin: np.ndarray, r_target: np.ndarray) -> float:
    """Фазовый угол (рад, [0, 2π)): угол опережения внешней планеты относительно внутренней."""
    ang1 = math.atan2(float(r_origin[1]), float(r_origin[0]))
    ang2 = math.atan2(float(r_target[1]), float(r_target[0]))
    return (ang2 - ang1) % (2.0 * math.pi)


def simulate_earth_mars_1971() -> InterplanetaryMissionResult:
    """Численный расчёт исторической миссии NASA «Маринер-9» (30.05.1971 → 14.11.1971)."""
    dt_launch = datetime(1971, 5, 30, 22, 23, 0, tzinfo=timezone.utc)
    dt_arrival = datetime(1971, 11, 14, 0, 18, 0, tzinfo=timezone.utc)
    jd_dep = julian_date_utc(dt_launch)
    jd_arr = julian_date_utc(dt_arrival)
    tof_s = (jd_arr - jd_dep) * DAY_S

    r1, v1_earth = solar_planet_state("Earth", jd_dep)
    r2, v2_mars = solar_planet_state("Mars", jd_arr)

    v1_sc, v2_sc = solve_lambert_universal(r1, r2, tof_s, SUN_MU, prograde=True)
    v_inf_dep = float(np.linalg.norm(v1_sc - v1_earth))
    v_inf_arr = float(np.linalg.norm(v2_sc - v2_mars))

    r_park = EARTH.radius_m + NASA_REF.parking_orbit_alt_km * 1000.0
    dv_dep = parking_escape_delta_v(EARTH.mu, r_park, v_inf_dep)
    ej_angle = hyperbolic_ejection_angle(EARTH.mu, r_park, v_inf_dep)
    orb_tr = orbital_elements_from_state(r1, v1_sc, SUN_MU)

    hoh_vinf_dep, hoh_tof = hohmann_transfer(SUN_MU, EARTH.semi_major_axis_m, MARS.semi_major_axis_m)
    hoh_vinf_arr = hohmann_arrival_excess(SUN_MU, EARTH.semi_major_axis_m, MARS.semi_major_axis_m)
    hoh_phase = phase_angle(SUN_MU, MARS.semi_major_axis_m, hoh_tof)
    syn_s = synodic_period(SUN_MU, EARTH.semi_major_axis_m, MARS.semi_major_axis_m)

    # Распространение гелиоцентрической дуги методом RK4
    transfer_df, e_err, r_end_rk4 = _propagate_heliocentric_rk4(
        r0=r1,
        v0=v1_sc,
        tof_s=tof_s,
        star_mu=SUN_MU,
        origin_fn=lambda t_abs: solar_planet_state("Earth", jd_dep + t_abs / DAY_S),
        target_fn=lambda t_abs: solar_planet_state("Mars", jd_dep + t_abs / DAY_S),
        t0_s=0.0,
        n_steps=1600,
    )
    pos_err_km = float(np.linalg.norm(r_end_rk4 - r2)) / 1000.0

    # Выход на орбиту Марса (MOI) с учётом реального двигателя 1334.5 Н и массы 997.9 кг (после TCM-1 ~2.3 кг)
    mass_before_moi = NASA_REF.wet_mass_kg - propellant_mass_for_delta_v(
        NASA_REF.tcm1_delta_v_m_s, NASA_REF.engine_isp_s, NASA_REF.wet_mass_kg
    )
    cap_df, orb_df, cap_m = _simulate_finite_capture_and_orbit_rk4(
        body=MARS,
        v_inf_arr=v_inf_arr,
        periapsis_alt_m=NASA_REF.capture_periapsis_km * 1000.0,
        target_apoapsis_alt_m=NASA_REF.capture_apoapsis_km * 1000.0,
        probe_wet_mass_kg=mass_before_moi,
        probe_dry_mass_kg=NASA_REF.dry_mass_kg,
        thrust_n=NASA_REF.engine_thrust_n,
        isp_s=NASA_REF.engine_isp_s,
    )

    return InterplanetaryMissionResult(
        mission_name="NASA Mariner 9 (Земля → Марс, 1971)",
        origin_body=EARTH,
        target_body=MARS,
        star_mu=SUN_MU,
        departure_epoch_label="30.05.1971 22:23 UTC",
        arrival_epoch_label="14.11.1971 00:18 UTC",
        departure_ut_s=0.0,
        arrival_ut_s=tof_s,
        transfer_time_days=tof_s / DAY_S,
        hohmann_v_inf_dep_m_s=hoh_vinf_dep,
        hohmann_v_inf_arr_m_s=hoh_vinf_arr,
        hohmann_transfer_days=hoh_tof / DAY_S,
        hohmann_phase_angle_deg=math.degrees(hoh_phase),
        synodic_period_days=syn_s / DAY_S,
        departure_phase_angle_deg=math.degrees(_phase_angle_2d(r1, r2_at_dep := solar_planet_state("Mars", jd_dep)[0])),
        ejection_angle_deg=math.degrees(ej_angle),
        v_inf_dep_m_s=v_inf_dep,
        c3_km2_s2=(v_inf_dep / 1000.0) ** 2,
        v_inf_arr_m_s=v_inf_arr,
        delta_v_departure_m_s=dv_dep,
        transfer_sma_m=orb_tr.semi_major_axis_m,
        transfer_eccentricity=orb_tr.eccentricity,
        heliocentric_path_km=float(transfer_df["path_m"].iloc[-1]) / 1000.0,
        capture_periapsis_m=cap_m["capture_periapsis_m"],
        capture_apoapsis_m=cap_m["capture_apoapsis_m"],
        capture_eccentricity=cap_m["capture_eccentricity"],
        capture_period_hours=cap_m["capture_period_hours"],
        capture_delta_v_impulse_m_s=cap_m["capture_delta_v_impulse_m_s"],
        capture_delta_v_finite_m_s=cap_m["capture_delta_v_finite_m_s"],
        capture_gravity_loss_m_s=cap_m["capture_gravity_loss_m_s"],
        capture_burn_duration_s=cap_m["capture_burn_duration_s"],
        probe_mass_initial_kg=NASA_REF.wet_mass_kg,
        probe_mass_after_capture_kg=cap_m["probe_mass_after_capture_kg"],
        probe_fuel_used_kg=NASA_REF.wet_mass_kg - cap_m["probe_mass_after_capture_kg"],
        rk4_energy_rel_error=e_err,
        rk4_arrival_position_error_km=pos_err_km,
        transfer_df=transfer_df,
        capture_df=cap_df,
        target_orbit_df=orb_df,
    )


def find_optimal_kerbin_duna_window(
    start_ut_s: float = 0.0,
    parking_alt_m: float = KSP_PARKING_ALTITUDE_M,
    target_periapsis_m: float = KSP_DUNA_TARGET_PERIAPSIS_M,
    target_apoapsis_m: float = KSP_DUNA_TARGET_APOAPSIS_M,
) -> tuple[float, float, float]:
    """Ищет оптимальное по суммарному Δv окно старта Кербин → Дюна (решение задачи Ламберта).

    Возвращает `(best_dep_ut_s, best_tof_s, best_total_dv_m_s)`.
    """
    _, hoh_tof = hohmann_transfer(KERBOL_MU, KERBIN.semi_major_axis_m, DUNA.semi_major_axis_m)
    syn_s = synodic_period(KERBOL_MU, KERBIN.semi_major_axis_m, DUNA.semi_major_axis_m)
    r_park = KERBIN.radius_m + parking_alt_m
    r_p_duna = DUNA.radius_m + target_periapsis_m
    r_a_duna = DUNA.radius_m + target_apoapsis_m

    # Грубый поиск по полному синодическому периоду (~227 земных дней)
    best_dep = start_ut_s
    best_tof = hoh_tof
    best_dv = float("inf")

    for d_idx in range(0, int(syn_s / DAY_S) + 5, 3):
        t_dep = start_ut_s + d_idx * DAY_S
        r1, v1_k = ksp_body_state(KERBIN, t_dep)
        for tof_frac in (0.78, 0.88, 0.96, 1.04, 1.12):
            tof = hoh_tof * tof_frac
            r2, v2_d = ksp_body_state(DUNA, t_dep + tof)
            try:
                v1_sc, v2_sc = solve_lambert_universal(r1, r2, tof, KERBOL_MU, prograde=True)
            except Exception:
                continue
            vinf1 = float(np.linalg.norm(v1_sc - v1_k))
            vinf2 = float(np.linalg.norm(v2_sc - v2_d))
            dv1 = parking_escape_delta_v(KERBIN.mu, r_park, vinf1)
            dv2 = abs(capture_delta_v_from_vinf(DUNA.mu, r_p_duna, vinf2, r_a_duna))
            if dv1 + dv2 < best_dv:
                best_dv = dv1 + dv2
                best_dep = t_dep
                best_tof = tof

    # Локальное уточнение (шаг 0.5 суток по дате старта и времени перелёта)
    c_dep, c_tof = best_dep, best_tof
    for dd in np.linspace(-4.0 * DAY_S, 4.0 * DAY_S, 17):
        t_dep = max(start_ut_s, c_dep + float(dd))
        r1, v1_k = ksp_body_state(KERBIN, t_dep)
        for dt_f in np.linspace(-6.0 * DAY_S, 6.0 * DAY_S, 25):
            tof = max(20.0 * DAY_S, c_tof + float(dt_f))
            r2, v2_d = ksp_body_state(DUNA, t_dep + tof)
            try:
                v1_sc, v2_sc = solve_lambert_universal(r1, r2, tof, KERBOL_MU, prograde=True)
            except Exception:
                continue
            vinf1 = float(np.linalg.norm(v1_sc - v1_k))
            vinf2 = float(np.linalg.norm(v2_sc - v2_d))
            dv1 = parking_escape_delta_v(KERBIN.mu, r_park, vinf1)
            dv2 = abs(capture_delta_v_from_vinf(DUNA.mu, r_p_duna, vinf2, r_a_duna))
            if dv1 + dv2 < best_dv:
                best_dv = dv1 + dv2
                best_dep = t_dep
                best_tof = tof

    return best_dep, best_tof, best_dv


def simulate_kerbin_duna(
    departure_ut_s: float | None = None,
    tof_s: float | None = None,
    parking_alt_m: float = KSP_PARKING_ALTITUDE_M,
    target_periapsis_m: float = KSP_DUNA_TARGET_PERIAPSIS_M,
    target_apoapsis_m: float = KSP_DUNA_TARGET_APOAPSIS_M,
) -> InterplanetaryMissionResult:
    """Численный расчёт миссии «Маринер-9» в системе Кербол (Кербин → Дюна, RK4 + Ламберт)."""
    if departure_ut_s is None or tof_s is None:
        departure_ut_s, tof_s, _ = find_optimal_kerbin_duna_window(
            start_ut_s=0.0 if departure_ut_s is None else departure_ut_s,
            parking_alt_m=parking_alt_m,
            target_periapsis_m=target_periapsis_m,
            target_apoapsis_m=target_apoapsis_m,
        )

    arrival_ut_s = departure_ut_s + tof_s
    r1, v1_k = ksp_body_state(KERBIN, departure_ut_s)
    r2, v2_d = ksp_body_state(DUNA, arrival_ut_s)
    r2_at_dep, _ = ksp_body_state(DUNA, departure_ut_s)

    v1_sc, v2_sc = solve_lambert_universal(r1, r2, tof_s, KERBOL_MU, prograde=True)
    v_inf_dep = float(np.linalg.norm(v1_sc - v1_k))
    v_inf_arr = float(np.linalg.norm(v2_sc - v2_d))

    r_park = KERBIN.radius_m + parking_alt_m
    dv_dep = parking_escape_delta_v(KERBIN.mu, r_park, v_inf_dep)
    ej_angle = hyperbolic_ejection_angle(KERBIN.mu, r_park, v_inf_dep)
    orb_tr = orbital_elements_from_state(r1, v1_sc, KERBOL_MU)

    hoh_vinf_dep, hoh_tof = hohmann_transfer(KERBOL_MU, KERBIN.semi_major_axis_m, DUNA.semi_major_axis_m)
    hoh_vinf_arr = hohmann_arrival_excess(KERBOL_MU, KERBIN.semi_major_axis_m, DUNA.semi_major_axis_m)
    hoh_phase = phase_angle(KERBOL_MU, DUNA.semi_major_axis_m, hoh_tof)
    syn_s = synodic_period(KERBOL_MU, KERBIN.semi_major_axis_m, DUNA.semi_major_axis_m)

    transfer_df, e_err, r_end_rk4 = _propagate_heliocentric_rk4(
        r0=r1,
        v0=v1_sc,
        tof_s=tof_s,
        star_mu=KERBOL_MU,
        origin_fn=lambda t_abs: ksp_body_state(KERBIN, t_abs),
        target_fn=lambda t_abs: ksp_body_state(DUNA, t_abs),
        t0_s=departure_ut_s,
        n_steps=1600,
    )
    pos_err_km = float(np.linalg.norm(r_end_rk4 - r2)) / 1000.0

    probe_wet = STAGE_PROBE.dry_mass_kg + STAGE_PROBE.propellant_mass_kg
    cap_df, orb_df, cap_m = _simulate_finite_capture_and_orbit_rk4(
        body=DUNA,
        v_inf_arr=v_inf_arr,
        periapsis_alt_m=target_periapsis_m,
        target_apoapsis_alt_m=target_apoapsis_m,
        probe_wet_mass_kg=probe_wet,
        probe_dry_mass_kg=STAGE_PROBE.dry_mass_kg,
        thrust_n=STAGE_PROBE.thrust_vac_n,
        isp_s=STAGE_PROBE.isp_vac_s,
    )

    return InterplanetaryMissionResult(
        mission_name="KSP Mariner-9 (Кербин → Дюна)",
        origin_body=KERBIN,
        target_body=DUNA,
        star_mu=KERBOL_MU,
        departure_epoch_label=f"UT = {departure_ut_s:.0f} с (День {departure_ut_s / 21600.0 + 1:.1f} KSP)",
        arrival_epoch_label=f"UT = {arrival_ut_s:.0f} с (День {arrival_ut_s / 21600.0 + 1:.1f} KSP)",
        departure_ut_s=departure_ut_s,
        arrival_ut_s=arrival_ut_s,
        transfer_time_days=tof_s / DAY_S,
        hohmann_v_inf_dep_m_s=hoh_vinf_dep,
        hohmann_v_inf_arr_m_s=hoh_vinf_arr,
        hohmann_transfer_days=hoh_tof / DAY_S,
        hohmann_phase_angle_deg=math.degrees(hoh_phase),
        synodic_period_days=syn_s / DAY_S,
        departure_phase_angle_deg=math.degrees(_phase_angle_2d(r1, r2_at_dep)),
        ejection_angle_deg=math.degrees(ej_angle),
        v_inf_dep_m_s=v_inf_dep,
        c3_km2_s2=(v_inf_dep / 1000.0) ** 2,
        v_inf_arr_m_s=v_inf_arr,
        delta_v_departure_m_s=dv_dep,
        transfer_sma_m=orb_tr.semi_major_axis_m,
        transfer_eccentricity=orb_tr.eccentricity,
        heliocentric_path_km=float(transfer_df["path_m"].iloc[-1]) / 1000.0,
        capture_periapsis_m=cap_m["capture_periapsis_m"],
        capture_apoapsis_m=cap_m["capture_apoapsis_m"],
        capture_eccentricity=cap_m["capture_eccentricity"],
        capture_period_hours=cap_m["capture_period_hours"],
        capture_delta_v_impulse_m_s=cap_m["capture_delta_v_impulse_m_s"],
        capture_delta_v_finite_m_s=cap_m["capture_delta_v_finite_m_s"],
        capture_gravity_loss_m_s=cap_m["capture_gravity_loss_m_s"],
        capture_burn_duration_s=cap_m["capture_burn_duration_s"],
        probe_mass_initial_kg=probe_wet,
        probe_mass_after_capture_kg=cap_m["probe_mass_after_capture_kg"],
        probe_fuel_used_kg=cap_m["probe_fuel_used_kg"],
        rk4_energy_rel_error=e_err,
        rk4_arrival_position_error_km=pos_err_km,
        transfer_df=transfer_df,
        capture_df=cap_df,
        target_orbit_df=orb_df,
    )


def run_all_models(root_dir: Path) -> tuple[AscentSimulationResult, InterplanetaryMissionResult, InterplanetaryMissionResult]:
    """Запускает все 3 численные модели и сохраняет расчётную телеметрию и сводные таблицы."""
    tel_dir = root_dir / "telemetry"
    tbl_dir = root_dir / "output" / "tables"
    tel_dir.mkdir(parents=True, exist_ok=True)
    tbl_dir.mkdir(parents=True, exist_ok=True)

    ascent = simulate_kerbin_ascent()
    earth_mars = simulate_earth_mars_1971()
    kerbin_duna = simulate_kerbin_duna()

    ascent.telemetry.to_csv(tel_dir / "model_kerbin_ascent.csv", index=False)
    earth_mars.transfer_df.to_csv(tel_dir / "model_earth_mars_transfer.csv", index=False)
    earth_mars.capture_df.to_csv(tel_dir / "model_earth_mars_capture.csv", index=False)
    earth_mars.target_orbit_df.to_csv(tel_dir / "model_mars_orbit.csv", index=False)
    kerbin_duna.transfer_df.to_csv(tel_dir / "model_kerbin_duna_transfer.csv", index=False)
    kerbin_duna.capture_df.to_csv(tel_dir / "model_kerbin_duna_capture.csv", index=False)
    kerbin_duna.target_orbit_df.to_csv(tel_dir / "model_duna_orbit.csv", index=False)

    summary_rows = [
        {
            "Миссия": earth_mars.mission_name,
            "Время_перелёта_сут": round(earth_mars.transfer_time_days, 2),
            "Фазовый_угол_град": round(earth_mars.departure_phase_angle_deg, 2),
            "v_inf_отлёт_м_с": round(earth_mars.v_inf_dep_m_s, 1),
            "Δv_отлёт_м_с": round(earth_mars.delta_v_departure_m_s, 1),
            "v_inf_подлёт_м_с": round(earth_mars.v_inf_arr_m_s, 1),
            "Δv_захват_имп_м_с": round(earth_mars.capture_delta_v_impulse_m_s, 1),
            "Δv_захват_RK4_м_с": round(earth_mars.capture_delta_v_finite_m_s, 1),
            "t_торм_с": round(earth_mars.capture_burn_duration_s, 1),
            "Топливо_зонда_кг": round(earth_mars.probe_fuel_used_kg, 1),
            "Перицентр_км": round(earth_mars.capture_periapsis_m / 1000.0, 1),
            "Апоцентр_км": round(earth_mars.capture_apoapsis_m / 1000.0, 1),
            "Эксцентриситет": round(earth_mars.capture_eccentricity, 4),
            "Период_ч": round(earth_mars.capture_period_hours, 2),
            "Ош_энергии_RK4": f"{earth_mars.rk4_energy_rel_error:.2e}",
        },
        {
            "Миссия": kerbin_duna.mission_name,
            "Время_перелёта_сут": round(kerbin_duna.transfer_time_days, 2),
            "Фазовый_угол_град": round(kerbin_duna.departure_phase_angle_deg, 2),
            "v_inf_отлёт_м_с": round(kerbin_duna.v_inf_dep_m_s, 1),
            "Δv_отлёт_м_с": round(kerbin_duna.delta_v_departure_m_s, 1),
            "v_inf_подлёт_м_с": round(kerbin_duna.v_inf_arr_m_s, 1),
            "Δv_захват_имп_м_с": round(kerbin_duna.capture_delta_v_impulse_m_s, 1),
            "Δv_захват_RK4_м_с": round(kerbin_duna.capture_delta_v_finite_m_s, 1),
            "t_торм_с": round(kerbin_duna.capture_burn_duration_s, 1),
            "Топливо_зонда_кг": round(kerbin_duna.probe_fuel_used_kg, 1),
            "Перицентр_км": round(kerbin_duna.capture_periapsis_m / 1000.0, 1),
            "Апоцентр_км": round(kerbin_duna.capture_apoapsis_m / 1000.0, 1),
            "Эксцентриситет": round(kerbin_duna.capture_eccentricity, 4),
            "Период_ч": round(kerbin_duna.capture_period_hours, 2),
            "Ош_энергии_RK4": f"{kerbin_duna.rk4_energy_rel_error:.2e}",
        },
    ]
    pd.DataFrame(summary_rows).to_csv(tbl_dir / "model_missions_summary.csv", index=False)
    return ascent, earth_mars, kerbin_duna


# =============================================================================
# 3. РАСЧЁТ СТУПЕНЕЙ ПО ФОРМУЛЕ ЦИОЛКОВСКОГО И СХОД С ОРБИТЫ ДЮНЫ ПО ФОРМУЛЕ СХОДА
# =============================================================================
def compute_tsiolkovsky_stage_budget() -> pd.DataFrame:
    """Точный пошаговый расчёт характеристической скорости ступеней Mariner-9.craft по формуле Циолковского."""
    m3_wet = STAGE_PROBE.dry_mass_kg + STAGE_PROBE.propellant_mass_kg
    m3_dry = STAGE_PROBE.dry_mass_kg
    dv3 = tsiolkovsky_delta_v(STAGE_PROBE.isp_vac_s, m3_wet, m3_dry)

    m2_dry = m3_wet + STAGE_2_CENTAUR.dry_mass_kg
    m2_wet = m2_dry + STAGE_2_CENTAUR.propellant_mass_kg
    dv2 = tsiolkovsky_delta_v(STAGE_2_CENTAUR.isp_vac_s, m2_wet, m2_dry)

    m1_dry = m2_wet + FAIRING_SHELL_MASS_KG + STAGE_1_ATLAS.dry_mass_kg
    m1_wet = m1_dry + STAGE_1_ATLAS.propellant_mass_kg
    isp1_eff = 0.5 * (STAGE_1_ATLAS.isp_asl_s + STAGE_1_ATLAS.isp_vac_s)
    dv1_asl = tsiolkovsky_delta_v(STAGE_1_ATLAS.isp_asl_s, m1_wet, m1_dry)
    dv1_vac = tsiolkovsky_delta_v(STAGE_1_ATLAS.isp_vac_s, m1_wet, m1_dry)
    dv1_eff = tsiolkovsky_delta_v(isp1_eff, m1_wet, m1_dry)

    rows = [
        {
            "Ступень": "Ступень 1 (Vector + Jumbo-64)",
            "m0_кг": round(m1_wet, 1),
            "mk_кг": round(m1_dry, 1),
            "Топливо_кг": round(STAGE_1_ATLAS.propellant_mass_kg, 1),
            "m0_к_mk": round(m1_wet / m1_dry, 3),
            "Isp_с": f"{STAGE_1_ATLAS.isp_asl_s:.0f}–{STAGE_1_ATLAS.isp_vac_s:.0f}",
            "Δv_Циолковского_м_с": round(dv1_eff, 1),
            "Примечание": f"ASL {dv1_asl:.0f} / Vac {dv1_vac:.0f} м/с",
        },
        {
            "Ступень": "Ступень 2 (Skipper + X200-32)",
            "m0_кг": round(m2_wet, 1),
            "mk_кг": round(m2_dry, 1),
            "Топливо_кг": round(STAGE_2_CENTAUR.propellant_mass_kg, 1),
            "m0_к_mk": round(m2_wet / m2_dry, 3),
            "Isp_с": f"{STAGE_2_CENTAUR.isp_vac_s:.0f}",
            "Δv_Циолковского_м_с": round(dv2, 1),
            "Примечание": "После сброса обтекателя",
        },
        {
            "Ступень": "Ступень 3 — АМС «Маринер-9» (Spark)",
            "m0_кг": round(m3_wet, 1),
            "mk_кг": round(m3_dry, 1),
            "Топливо_кг": round(STAGE_PROBE.propellant_mass_kg, 1),
            "m0_к_mk": round(m3_wet / m3_dry, 3),
            "Isp_с": f"{STAGE_PROBE.isp_vac_s:.0f}",
            "Δv_Циолковского_м_с": round(dv3, 1),
            "Примечание": "TCM-1, захват DOI и сход",
        },
        {
            "Ступень": "Итого (суммарный запас Δv)",
            "m0_кг": round(m1_wet, 1),
            "mk_кг": round(m3_dry, 1),
            "Топливо_кг": round(
                STAGE_1_ATLAS.propellant_mass_kg + STAGE_2_CENTAUR.propellant_mass_kg + STAGE_PROBE.propellant_mass_kg, 1
            ),
            "m0_к_mk": round(m1_wet / m3_dry, 2),
            "Isp_с": "—",
            "Δv_Циолковского_м_с": round(dv1_eff + dv2 + dv3, 1),
            "Примечание": "По формуле Циолковского",
        },
    ]
    return pd.DataFrame(rows)


@dataclass
class DeorbitSimulationResult:
    body: BodyConstants
    initial_periapsis_m: float
    initial_apoapsis_m: float
    target_entry_alt_m: float
    deorbit_delta_v_m_s: float
    burn_duration_s: float
    fuel_required_kg: float
    probe_mass_before_kg: float
    probe_mass_after_kg: float
    fuel_remaining_after_kg: float
    transfer_time_to_entry_min: float
    entry_speed_at_atm_m_s: float
    trajectory_df: pd.DataFrame


def simulate_duna_deorbit(
    initial_periapsis_m: float = 229_937.0,
    initial_apoapsis_m: float = 1_687_220.0,
    target_entry_alt_m: float = 20_000.0,
    probe_mass_kg: float = 906.56,
) -> DeorbitSimulationResult:
    """Расчёт и RK4-моделирование схода с орбиты Дюны по формуле схода (деорбитирование в апоцентре).

    В KSP отсутствует естественная деградация орбиты (выше 50 км атмосфера Дюны равна нулю,
    нет несферичности J₂ и возмущений N тел). Поэтому сход станции в конце миссии возможен только
    активным тормозным импульсом в апоцентре r_a по формуле схода.
    """
    mu = DUNA.mu
    r_d = DUNA.radius_m
    r_p0 = r_d + initial_periapsis_m
    r_a0 = r_d + initial_apoapsis_m
    a0 = 0.5 * (r_p0 + r_a0)
    r_entry = r_d + target_entry_alt_m

    dv_signed = deorbit_delta_v(mu, r_a0, a0, r_entry)
    dv_mag = abs(dv_signed)
    fuel_kg = propellant_mass_for_delta_v(dv_mag, STAGE_PROBE.isp_vac_s, probe_mass_kg)
    t_burn = burn_duration(dv_mag, STAGE_PROBE.thrust_vac_n, STAGE_PROBE.isp_vac_s, probe_mass_kg)
    m_after = probe_mass_kg - fuel_kg
    fuel_left = max(0.0, m_after - STAGE_PROBE.dry_mass_kg)
    t_half = deorbit_transfer_time(mu, r_a0, r_entry)

    # Интегрируем траекторию схода методом RK4 от апоцентра (-r_a0, 0) до входа в атмосферу Дюны (50 км) и перицентра
    v_a_after = vis_viva_speed(mu, r_a0, 0.5 * (r_a0 + r_entry))
    y = np.array([-r_a0, 0.0, 0.0, -v_a_after], dtype=float)

    def grav_rhs(_t: float, st: np.ndarray) -> np.ndarray:
        p = st[:2]
        v = st[2:4]
        rm = float(np.linalg.norm(p))
        return np.array([v[0], v[1], -mu * p[0] / (rm**3), -mu * p[1] / (rm**3)])

    n_steps = 400
    dt = t_half / n_steps
    rows: list[dict[str, float]] = []
    v_at_atm = float("nan")

    for k in range(n_steps + 1):
        tk = k * dt
        rm = float(np.linalg.norm(y[:2]))
        vm = float(np.linalg.norm(y[2:4]))
        alt = rm - r_d
        if math.isnan(v_at_atm) and alt <= DUNA.atmosphere_depth_m:
            v_at_atm = vm
        rows.append(
            {
                "time_s": tk,
                "time_min": tk / 60.0,
                "x_m": float(y[0]),
                "y_m": float(y[1]),
                "altitude_m": alt,
                "orbital_speed_m_s": vm,
            }
        )
        if k < n_steps:
            y = rk4_step(grav_rhs, tk, y, dt)

    if math.isnan(v_at_atm):
        v_at_atm = float(rows[-1]["orbital_speed_m_s"])

    return DeorbitSimulationResult(
        body=DUNA,
        initial_periapsis_m=initial_periapsis_m,
        initial_apoapsis_m=initial_apoapsis_m,
        target_entry_alt_m=target_entry_alt_m,
        deorbit_delta_v_m_s=dv_mag,
        burn_duration_s=t_burn,
        fuel_required_kg=fuel_kg,
        probe_mass_before_kg=probe_mass_kg,
        probe_mass_after_kg=m_after,
        fuel_remaining_after_kg=fuel_left,
        transfer_time_to_entry_min=t_half / 60.0,
        entry_speed_at_atm_m_s=v_at_atm,
        trajectory_df=pd.DataFrame(rows),
    )


def deorbit_parametric_table(
    initial_periapsis_m: float = 229_937.0,
    initial_apoapsis_m: float = 1_687_220.0,
    probe_mass_kg: float = 906.56,
    entry_altitudes_km: tuple[float, ...] = (40.0, 30.0, 20.0, 10.0, 0.0),
) -> pd.DataFrame:
    """Параметрический расчёт схода с орбиты Дюны для разных высот перицентра входа в атмосферу."""
    rows = []
    for h_km in entry_altitudes_km:
        res = simulate_duna_deorbit(
            initial_periapsis_m=initial_periapsis_m,
            initial_apoapsis_m=initial_apoapsis_m,
            target_entry_alt_m=h_km * 1000.0,
            probe_mass_kg=probe_mass_kg,
        )
        rows.append(
            {
                "h_входа_км": h_km,
                "Δv_схода_м_с": round(res.deorbit_delta_v_m_s, 2),
                "Длит_импульса_с": round(res.burn_duration_s, 2),
                "Топливо_Циолк_кг": round(res.fuel_required_kg, 2),
                "Остаток_топлива_кг": round(res.fuel_remaining_after_kg, 1),
                "Время_до_входа_мин": round(res.transfer_time_to_entry_min, 1),
                "Скорость_на_50км_м_с": round(res.entry_speed_at_atm_m_s, 1),
            }
        )
    return pd.DataFrame(rows)

