"""Простые расчётные модели этапов полёта «Маринер-9» в системе Кербин — Дюна.

Используются только базовые законы: второй закон Ньютона, формула Циолковского,
уравнение вис-вива и парабола выведения.
"""

from __future__ import annotations

import math
import numpy as np
import pandas as pd

from .formulas import (
    DUNA,
    G0,
    KERBIN,
    PARABOLA_RANGE_M,
    PARKING_ALT_M,
    STAGES,
    air_density,
    burn_time,
    circular_speed,
    parabola_pitch_deg,
    tsiolkovsky_dv,
)


def stage_budget() -> pd.DataFrame:
    """Бюджет Δv ракеты Mariner-9.craft по формуле Циолковского."""
    rows = []
    total_dv = 0.0
    for st in STAGES:
        mk = st["m0"] - st["fuel"]
        # Для 1-й ступени берём среднее между ASL и Vac, для 2-й и 3-й — вакуум
        isp = 0.5 * (st["isp_asl"] + st["isp_vac"]) if st is STAGES[0] else st["isp_vac"]
        dv = tsiolkovsky_dv(isp, st["m0"], mk)
        total_dv += dv
        rows.append({
            "Ступень": st["name"],
            "m0_кг": round(st["m0"], 1),
            "mk_кг": round(mk, 1),
            "Топливо_кг": round(st["fuel"], 1),
            "Isp_с": f"{st['isp_asl']:.0f}–{st['isp_vac']:.0f}" if st is STAGES[0] else f"{st['isp_vac']:.0f}",
            "Δv_м_с": round(dv, 1),
        })
    rows.append({
        "Ступень": "Итого (суммарный запас Δv)",
        "m0_кг": round(STAGES[0]["m0"], 1),
        "mk_кг": round(STAGES[-1]["m0"] - STAGES[-1]["fuel"], 1),
        "Топливо_кг": round(sum(s["fuel"] for s in STAGES), 1),
        "Isp_с": "—",
        "Δv_м_с": round(total_dv, 1),
    })
    return pd.DataFrame(rows)


def _drag_area_mach(v_srf: float, h_m: float) -> float:
    """Эффективная площадь сопротивления Cd·S(M) с учётом трансзвукового кризиса.

    На дозвуке (M < 0.8) обтекание гладкое (~4.5 м²). Вблизи скорости звука
    (M ≈ 1.0–1.3) возникает скачок волнового сопротивления (пик ~21 м²),
    затем в сверхзвуке Cd·S плавно спадает к ~8 м².
    """
    c_sound = max(295.0, 340.0 - 4.0 * (h_m / 1000.0))
    mach = v_srf / c_sound
    base = 4.5 + 3.5 / (1.0 + math.exp(-6.0 * (mach - 0.95)))
    wave = 14.5 * math.exp(-((mach - 1.15) / 0.28) ** 2)
    return base + wave


def simulate_ascent(dt: float = 0.25) -> tuple[pd.DataFrame, dict[str, float]]:
    """Пошаговая модель выведения на опорную орбиту 100 км по параболе h(x).

    Учитывает:
      - тягу F(h) = F_vac · Isp(h)/Isp_vac и расход топлива m_dot = F/(Isp·g0);
      - трансзвуковое волновое сопротивление 0.5·ρ(h)·v²·CdS(M);
      - полярные уравнения движения (центробежный член +vx²/r и кориолисов −vx·vy/r);
      - параболический закон тангажа θ(h), паузу разделения 0.4 с и сброс обтекателя;
      - циркуляризацию в апоцентре по уравнению вис-вива.
    """
    r_k, mu_k = KERBIN["radius"], KERBIN["mu"]
    st1, st2 = STAGES[0], STAGES[1]

    h = 80.0
    x = 0.0
    vx = KERBIN["rot_speed"]
    vy = 0.0
    m = st1["m0"]
    stage = 1
    fuel1_left = st1["fuel"]
    fuel2_left = st2["fuel"]
    phase = "ASCENT"
    t = 0.0
    meco_done = False
    fairing_dropped = False
    sep_pause = 0.0
    circ_dv = 0.0

    records = []
    while t <= 310.0:
        r = r_k + h
        v_orb = math.hypot(vx, vy)
        v_srf = math.hypot(vx - KERBIN["rot_speed"], vy)
        g = mu_k / (r * r)

        # Текущая высота апоцентра по вис-вива: 1/a = 2/r - v²/μ
        inv_a = 2.0 / r - (v_orb * v_orb) / mu_k
        if inv_a > 0:
            a_orb = 1.0 / inv_a
            h_ang = r * vx
            e_sq = max(0.0, 1.0 - (h_ang * h_ang) / (mu_k * a_orb))
            ap_alt = a_orb * (1.0 + math.sqrt(e_sq)) - r_k
        else:
            ap_alt = PARKING_ALT_M + 1.0

        # Сброс головного обтекателя выше 60 км (452 кг)
        if not fairing_dropped and h > 60_000.0:
            m -= 452.0
            fairing_dropped = True

        # Выбор тяги и угла тангажа по текущей фазе
        thrust = 0.0
        isp = st2["isp_vac"]
        pitch_deg = 0.0
        if phase == "ASCENT":
            if sep_pause > 0.0:
                sep_pause -= dt
                pitch_deg = parabola_pitch_deg(h, PARKING_ALT_M, PARABOLA_RANGE_M)
            else:
                if stage == 1 and fuel1_left <= 0.0:
                    stage = 2
                    m = st2["m0"]
                    sep_pause = 0.4
                elif ap_alt >= PARKING_ALT_M:
                    phase = "COAST"
                    meco_done = True
                else:
                    st = st1 if stage == 1 else st2
                    atm_frac = min(1.0, air_density(h, KERBIN["rho0"], KERBIN["scale_h"], KERBIN["atm_top"]) / KERBIN["rho0"])
                    isp = st["isp_vac"] - atm_frac * (st["isp_vac"] - st["isp_asl"])
                    thrust = st["thrust"] * (isp / st["isp_vac"])
                    if v_srf < 75.0:
                        pitch_deg = 90.0
                    elif v_srf < 150.0:
                        blend = (v_srf - 75.0) / 75.0
                        pitch_deg = 90.0 * (1.0 - blend) + parabola_pitch_deg(h, PARKING_ALT_M, PARABOLA_RANGE_M) * blend
                    else:
                        pitch_deg = parabola_pitch_deg(h, PARKING_ALT_M, PARABOLA_RANGE_M)
        elif phase == "COAST":
            pitch_deg = 0.0
            g_eff = max(1.0, g - (vx * vx) / r)
            t_to_ap = max(0.0, vy / g_eff)
            v_circ = circular_speed(mu_k, r)
            t_circ_est = burn_time(m, max(0.0, v_circ - v_orb), st2["thrust"], st2["isp_vac"])
            if meco_done and h >= 71_000.0 and t_to_ap <= 0.55 * t_circ_est:
                phase = "CIRCULARIZE"
                circ_dv = max(0.0, v_circ - v_orb)
        else:  # CIRCULARIZE
            pitch_deg = 0.0
            v_circ = circular_speed(mu_k, r)
            if v_orb >= v_circ or fuel2_left <= 0.0:
                records.append({"time_s": t, "altitude_m": h, "downrange_m": x, "speed_m_s": v_orb, "accel_m_s2": 0.0, "mass_kg": m, "phase": "ORBIT"})
                break
            thrust = st2["thrust"]
            isp = st2["isp_vac"]

        # Силы и ускорение в полярных координатах (r, θ)
        rho = air_density(h, KERBIN["rho0"], KERBIN["scale_h"], KERBIN["atm_top"])
        drag = 0.5 * rho * v_srf * v_srf * _drag_area_mach(v_srf, h)
        ax_drag = -drag * (vx - KERBIN["rot_speed"]) / (m * max(v_srf, 1e-6))
        ay_drag = -drag * vy / (m * max(v_srf, 1e-6))

        pitch_rad = math.radians(pitch_deg)
        a_thrust = thrust / m
        ax = a_thrust * math.cos(pitch_rad) + ax_drag - (vx * vy) / r
        ay = a_thrust * math.sin(pitch_rad) + ay_drag - g + (vx * vx) / r

        records.append({
            "time_s": t,
            "altitude_m": h,
            "downrange_m": x,
            "speed_m_s": v_orb,
            "accel_m_s2": a_thrust,
            "mass_kg": m,
            "phase": phase,
        })

        # Шаг интегрирования (метод полунеявного Эйлера — просто и устойчиво)
        vx += ax * dt
        vy += ay * dt
        h = max(0.0, h + vy * dt)
        x += (vx - KERBIN["rot_speed"]) * dt

        if thrust > 0.0:
            dm = (thrust / (isp * G0)) * dt
            if stage == 1:
                dm = min(dm, fuel1_left)
                fuel1_left -= dm
            else:
                dm = min(dm, fuel2_left)
                fuel2_left -= dm
            m -= dm
        t += dt

    df = pd.DataFrame(records)
    summary = {
        "final_alt_km": float(df["altitude_m"].iloc[-1]) / 1000.0,
        "final_speed_m_s": float(df["speed_m_s"].iloc[-1]),
        "circ_dv_m_s": circ_dv,
        "final_mass_kg": float(df["mass_kg"].iloc[-1]),
    }
    return df, summary


def simulate_duna_capture(v0_m_s: float, m0_kg: float, dv_m_s: float, n_points: int = 100) -> pd.DataFrame:
    """Аналитический расчёт торможения DOI двигателем Spark по формуле Циолковского."""
    spark = STAGES[2]
    thrust = spark["thrust"]
    isp = spark["isp_vac"]
    m_dot = thrust / (isp * G0)
    t_total = burn_time(m0_kg, dv_m_s, thrust, isp)

    t = np.linspace(0.0, t_total, n_points)
    m = m0_kg - m_dot * t
    a = thrust / m
    v = v0_m_s - isp * G0 * np.log(m0_kg / m)
    return pd.DataFrame({"time_s": t, "speed_m_s": v, "accel_m_s2": a, "mass_kg": m})


def simulate_duna_orbit(rp_alt_m: float, ra_alt_m: float, n_points: int = 180) -> pd.DataFrame:
    """Один виток на эллиптической орбите Дюны через уравнение Кеплера и вис-вива."""
    r_d, mu_d = DUNA["radius"], DUNA["mu"]
    rp = r_d + rp_alt_m
    ra = r_d + ra_alt_m
    a = 0.5 * (rp + ra)
    e = (ra - rp) / (ra + rp)
    period = 2.0 * math.pi * math.sqrt(a**3 / mu_d)

    # Равномерная сетка по эксцентрической аномалии E ∈ [0, 2π]
    E = np.linspace(0.0, 2.0 * math.pi, n_points)
    M = E - e * np.sin(E)
    t = M / (2.0 * math.pi) * period
    r = a * (1.0 - e * np.cos(E))
    alt = r - r_d
    speed = np.sqrt(mu_d * (2.0 / r - 1.0 / a))
    return pd.DataFrame({"time_s": t, "altitude_m": alt, "speed_m_s": speed})
