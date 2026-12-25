"""Базовые физические константы KSP и простые расчётные формулы миссии «Маринер-9».

Все расчёты сведены к прозрачным аналитическим формулам:
  - формула Циолковского (Δv, расход топлива, время работы двигателя);
  - уравнение вис-вива и 1-я / 2-я космические скорости;
  - выход на опорную орбиту по параболе h(x);
  - перелёт Гомана, гиперболический уход и захват DOI.
"""

from __future__ import annotations

import math

G0 = 9.80665  # стандартное ускорение свободного падения, м/с²

# Планетная система KSP (масштаб ~1:10 к Солнечной системе, Patched Conics, без J2)
SUN_MU = 1.1723328e18

KERBIN = {
    "mu": 3.5316000e12,       # м³/с²
    "radius": 600_000.0,      # м
    "atm_top": 70_000.0,      # выше 70 км плотность ρ ≡ 0 (деградации нет)
    "rho0": 1.225,            # кг/м³
    "scale_h": 5_600.0,       # м
    "orbit_r": 13_599_840_256.0,
    "rot_speed": 2 * math.pi * 600_000.0 / 21_549.425,  # ~174.9 м/с на экваторе
}

DUNA = {
    "mu": 3.0136321e11,       # м³/с²
    "radius": 320_000.0,      # м
    "atm_top": 50_000.0,      # выше 50 км плотность ρ ≡ 0 (деградации нет)
    "rho0": 0.145,            # кг/м³
    "scale_h": 5_700.0,       # м
    "orbit_r": 20_726_155_264.0,
}

# Параметры ступеней ракеты Mariner-9.craft (26 деталей с большим гиродином, KSP 1.12.5)
STAGES = [
    {"name": "Ст. 1 (Vector + Jumbo-64)", "m0": 63_429.7, "fuel": 32_000.0, "thrust": 1_000_000.0, "isp_asl": 295.0, "isp_vac": 315.0},
    {"name": "Ст. 2 (Skipper + X200-32 + гиродин)", "m0": 23_008.4, "fuel": 16_000.0, "thrust": 650_000.0, "isp_asl": 280.0, "isp_vac": 320.0},
    {"name": "Ст. 3 — АМС «Маринер-9» (Spark)", "m0": 1_182.5, "fuel": 500.0, "thrust": 20_000.0, "isp_asl": 265.0, "isp_vac": 320.0},
]

# Целевые параметры миссии в KSP
PARKING_ALT_M = 100_000.0
PARABOLA_RANGE_M = 120_000.0
DUNA_TARGET_PE_M = 230_000.0
DUNA_TARGET_AP_M = 1_680_000.0


# --- 1. Формула Циолковского ---

def tsiolkovsky_dv(isp_s: float, m0_kg: float, mk_kg: float) -> float:
    """Δv = I_уд * g0 * ln(m0 / mk)."""
    return isp_s * G0 * math.log(m0_kg / mk_kg)


def fuel_mass(m0_kg: float, dv_m_s: float, isp_s: float) -> float:
    """m_топл = m0 * (1 - exp(-Δv / (I_уд * g0)))."""
    return m0_kg * (1.0 - math.exp(-abs(dv_m_s) / (isp_s * G0)))


def burn_time(m0_kg: float, dv_m_s: float, thrust_n: float, isp_s: float) -> float:
    """Время работы двигателя с постоянной тягой по формуле Циолковского."""
    m_fuel = fuel_mass(m0_kg, dv_m_s, isp_s)
    m_dot = thrust_n / (isp_s * G0)
    return m_fuel / m_dot


# --- 2. Уравнение вис-вива и космические скорости ---

def vis_viva(mu: float, r_m: float, a_m: float) -> float:
    """v(r) = sqrt(μ * (2/r - 1/a))."""
    return math.sqrt(mu * (2.0 / r_m - 1.0 / a_m))


def circular_speed(mu: float, r_m: float) -> float:
    """Первая космическая скорость v_I = sqrt(μ / r)."""
    return math.sqrt(mu / r_m)


def escape_speed(mu: float, r_m: float) -> float:
    """Вторая космическая скорость v_II = sqrt(2μ / r)."""
    return math.sqrt(2.0 * mu / r_m)


# --- 3. Выход на орбиту по параболе ---

def parabola_altitude(x_m: float, x_a_m: float, h_a_m: float) -> float:
    """Парабола выведения с вершиной в точке (x_a, h_a): h(x) = h_a * [1 - (1 - x/x_a)^2]."""
    ratio = max(0.0, min(1.0, x_m / x_a_m))
    return h_a_m * (1.0 - (1.0 - ratio) ** 2)


def parabola_pitch_deg(h_m: float, h_a_m: float, x_a_m: float) -> float:
    """Угол тангажа вдоль параболы: tan(θ) = dh/dx = (2*h_a / x_a) * sqrt(1 - h/h_a)."""
    rem = max(0.0, 1.0 - h_m / h_a_m)
    return math.degrees(math.atan((2.0 * h_a_m / x_a_m) * math.sqrt(rem)))


# --- 4. Межпланетный перелёт (Гоман + вис-вива) ---

def hohmann_transfer(mu_sun: float, r1_m: float, r2_m: float) -> dict[str, float]:
    """Оценка гелиоцентрического перелёта между круговыми орбитами r1 и r2."""
    a_tr = 0.5 * (r1_m + r2_m)
    v1_planet = circular_speed(mu_sun, r1_m)
    v2_planet = circular_speed(mu_sun, r2_m)
    v_inf_dep = abs(vis_viva(mu_sun, r1_m, a_tr) - v1_planet)
    v_inf_arr = abs(v2_planet - vis_viva(mu_sun, r2_m, a_tr))
    t_flight_s = math.pi * math.sqrt(a_tr**3 / mu_sun)
    omega2 = math.sqrt(mu_sun / r2_m**3)
    phase_deg = math.degrees(math.pi - omega2 * t_flight_s)
    return {
        "a_m": a_tr,
        "v_inf_dep": v_inf_dep,
        "v_inf_arr": v_inf_arr,
        "tof_days": t_flight_s / 86_400.0,
        "phase_deg": phase_deg,
    }


def escape_dv(mu: float, r_park_m: float, v_inf: float) -> float:
    """Импульс ухода из SOI планеты с круговой орбиты r_park (эффект Оберта)."""
    v_hyp = math.sqrt(v_inf**2 + 2.0 * mu / r_park_m)
    return v_hyp - circular_speed(mu, r_park_m)


def capture_dv(mu: float, rp_m: float, ra_m: float, v_inf: float) -> float:
    """Тормозной импульс захвата DOI в перицентре rp на эллипс (rp, ra)."""
    v_hyp = math.sqrt(v_inf**2 + 2.0 * mu / rp_m)
    v_ell = vis_viva(mu, rp_m, 0.5 * (rp_m + ra_m))
    return v_hyp - v_ell


def air_density(alt_m: float, rho0: float, scale_h: float, atm_top: float) -> float:
    """Плотность атмосферы в KSP: экспонента ниже atm_top и строго 0 выше границы."""
    if alt_m >= atm_top:
        return 0.0
    return rho0 * math.exp(-max(0.0, alt_m) / scale_h)
