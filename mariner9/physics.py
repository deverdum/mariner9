"""Основные формулы орбитальной механики и ракетодинамики проекта «Маринер-9».

Базовые аналитические зависимости:
  1. Формула Циолковского: Δv = I_уд · g₀ · ln(m₀ / m_k).
  2. Уравнение вис-вива (интеграл живых сил): v = √(μ · (2/r − 1/a)).
  3. Параболическая траектория выведения на опорную орбиту:
       h(x) = h_a · [1 − (1 − x / x_a)²],  θ(h) = arctg((2·h_a / x_a) · √(1 − h / h_a)).
  4. Гомановский перелёт, гиперболический уход с опорной орбиты и захват у планеты назначения.
  5. Формула схода с орбиты (деорбитирование в апоцентре для входа в атмосферу):
       Δv_сход = √(μ · (2/r_a − 2/(r_a + r_вх))) − √(μ · (2/r_a − 1/a_исх)).
  6. Решатели уравнения Кеплера и задачи Ламберта (для учёта эллиптичности орбиты Дюны).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

G0 = 9.80665


# =============================================================================
# 1. УРАВНЕНИЕ ВИС-ВИВА И КОСМИЧЕСКИЕ СКОРОСТИ
# =============================================================================
def vis_viva_speed(mu: float, radius: float, semi_major_axis: float) -> float:
    """Орбитальная скорость по уравнению вис-вива: v = sqrt(mu * (2/r - 1/a)), м/с."""
    if mu <= 0 or radius <= 0 or semi_major_axis == 0:
        raise ValueError("Invalid parameters for vis-viva equation")
    val = mu * (2.0 / radius - 1.0 / semi_major_axis)
    if val < 0:
        raise ValueError("Negative squared speed in vis-viva equation")
    return math.sqrt(val)


def circular_speed(mu: float, radius: float) -> float:
    """Круговая (первая космическая) скорость на радиусе r: v_кр = sqrt(mu / r), м/с."""
    if mu <= 0 or radius <= 0:
        raise ValueError("Orbital parameters must be positive")
    return math.sqrt(mu / radius)


def escape_speed(mu: float, radius: float) -> float:
    """Параболическая (вторая космическая) скорость на радиусе r: v_пар = sqrt(2 * mu / r), м/с."""
    if mu <= 0 or radius <= 0:
        raise ValueError("Orbital parameters must be positive")
    return math.sqrt(2.0 * mu / radius)


# =============================================================================
# 2. ФОРМУЛА ЦИОЛКОВСКОГО И РАСХОД ТОПЛИВА
# =============================================================================
def tsiolkovsky_delta_v(isp_seconds: float, initial_mass: float, final_mass: float) -> float:
    """Характеристическая скорость по формуле Циолковского: Δv = I_уд · g₀ · ln(m₀ / m_k), м/с."""
    if isp_seconds <= 0 or initial_mass <= 0 or final_mass <= 0 or final_mass > initial_mass:
        raise ValueError("Invalid Tsiolkovsky parameters")
    return isp_seconds * G0 * math.log(initial_mass / final_mass)


def propellant_mass_for_delta_v(delta_v: float, isp_seconds: float, initial_mass: float) -> float:
    """Потребная масса топлива по формуле Циолковского: m_топл = m₀ · (1 − exp(−Δv / (I_уд · g₀))), кг."""
    if delta_v < 0 or isp_seconds <= 0 or initial_mass <= 0:
        raise ValueError("Invalid propellant parameters")
    exhaust_speed = isp_seconds * G0
    return initial_mass * (1.0 - math.exp(-delta_v / exhaust_speed))


def burn_duration(delta_v: float, thrust: float, isp_seconds: float, mass: float) -> float:
    """Длительность работы ЖРД постоянной тяги для набора Δv с учётом убыли массы, с."""
    if delta_v < 0 or thrust <= 0 or isp_seconds <= 0 or mass <= 0:
        raise ValueError("Burn requires positive thrust, Isp and mass")
    exhaust_speed = isp_seconds * G0
    final_mass = mass * math.exp(-delta_v / exhaust_speed)
    return (mass - final_mass) * exhaust_speed / thrust


# =============================================================================
# 3. ПАРАБОЛИЧЕСКИЙ ВЫХОД НА ОРБИТУ И ЦИРКУЛЯРИЗАЦИЯ
# =============================================================================
def parabolic_ascent_altitude(downrange_m: float, target_downrange_m: float, target_altitude_m: float) -> float:
    """Высота на параболической траектории выведения с вершиной в апоцентре (x_a, h_a):
       h(x) = h_a · [1 − (1 − x / x_a)²].
    """
    if target_downrange_m <= 0 or target_altitude_m <= 0:
        raise ValueError("Target downrange and altitude must be positive")
    u = max(0.0, min(1.0, downrange_m / target_downrange_m))
    return target_altitude_m * (1.0 - (1.0 - u) ** 2)


def parabolic_ascent_pitch_deg(
    altitude_m: float,
    target_downrange_m: float,
    target_altitude_m: float,
    min_pitch_deg: float = 0.0,
) -> float:
    """Угол тангажа касательной к параболе выведения h(x) в функции текущей высоты h:
       tg(θ) = dh/dx = (2 · h_a / x_a) · sqrt(1 − h / h_a).
    При h = h_a (вершина параболы) угол θ = 0° (выход в горизонт).
    """
    if target_downrange_m <= 0 or target_altitude_m <= 0:
        raise ValueError("Target downrange and altitude must be positive")
    ratio = max(0.0, min(1.0, altitude_m / target_altitude_m))
    slope = (2.0 * target_altitude_m / target_downrange_m) * math.sqrt(1.0 - ratio)
    return max(min_pitch_deg, math.degrees(math.atan(slope)))


def circularization_delta_v(mu: float, apoapsis_radius: float, semi_major_axis: float) -> float:
    """Импульс циркуляризации в апоцентре (вершине параболы выведения) через уравнение вис-вива."""
    if mu <= 0 or apoapsis_radius <= 0 or semi_major_axis <= 0:
        raise ValueError("Orbital parameters must be positive")
    before = vis_viva_speed(mu, apoapsis_radius, semi_major_axis)
    after = circular_speed(mu, apoapsis_radius)
    return after - before


# =============================================================================
# 4. ГОМАНОВСКИЙ ПЕРЕЛЁТ, УХОД С ОПОРНОЙ ОРБИТЫ, ЗАХВАТ И СХОД С ОРБИТЫ
# =============================================================================
def hohmann_transfer(mu: float, origin_radius: float, target_radius: float) -> tuple[float, float]:
    """Гомановский перелёт между круговыми орбитами (через вис-вива).

    Возвращает `(v_inf_departure, transfer_time_s)`.
    """
    if mu <= 0 or origin_radius <= 0 or target_radius <= origin_radius:
        raise ValueError("Expected an outward transfer between positive orbital radii")
    transfer_axis = (origin_radius + target_radius) / 2.0
    departure_speed = vis_viva_speed(mu, origin_radius, transfer_axis)
    circ = circular_speed(mu, origin_radius)
    transfer_time = math.pi * math.sqrt(transfer_axis**3 / mu)
    return departure_speed - circ, transfer_time


def hohmann_arrival_excess(mu: float, origin_radius: float, target_radius: float) -> float:
    """Гиперболический избыток скорости при подлёте к внешней планете (Гоман), м/с."""
    if mu <= 0 or origin_radius <= 0 or target_radius <= origin_radius:
        raise ValueError("Expected an outward transfer between positive orbital radii")
    transfer_axis = (origin_radius + target_radius) / 2.0
    arrival_speed = vis_viva_speed(mu, target_radius, transfer_axis)
    target_circular = circular_speed(mu, target_radius)
    return abs(target_circular - arrival_speed)


def phase_angle(mu: float, target_radius: float, transfer_time: float) -> float:
    """Угол опережения внешней планеты в момент старта (рад)."""
    if mu <= 0 or target_radius <= 0 or transfer_time <= 0:
        raise ValueError("Orbital parameters must be positive")
    target_motion = math.sqrt(mu / target_radius**3) * transfer_time
    return (math.pi - target_motion) % (2.0 * math.pi)


def synodic_period(mu: float, r1: float, r2: float) -> float:
    """Синодический период повторения стартовых окон, с."""
    n1 = math.sqrt(mu / r1**3)
    n2 = math.sqrt(mu / r2**3)
    return 2.0 * math.pi / abs(n1 - n2)


def parking_escape_delta_v(mu: float, parking_radius: float, excess_speed: float) -> float:
    """Импульс гиперболического ухода с круговой опорной орбиты (через вис-вива), м/с."""
    if mu <= 0 or parking_radius <= 0 or excess_speed < 0:
        raise ValueError("Invalid departure parameters")
    return math.sqrt(excess_speed**2 + 2.0 * mu / parking_radius) - circular_speed(mu, parking_radius)


def hyperbolic_ejection_angle(mu: float, parking_radius: float, excess_speed: float) -> float:
    """Угол эжекции β = arccos(1 / e_гип) от вектора скорости планеты до перицентра ухода, рад."""
    if mu <= 0 or parking_radius <= 0 or excess_speed <= 0:
        raise ValueError("Invalid hyperbolic departure parameters")
    e_hyp = 1.0 + (parking_radius * excess_speed**2) / mu
    return math.acos(1.0 / e_hyp)


def capture_delta_v(mu: float, periapsis_radius: float, current_axis: float, target_apoapsis_radius: float) -> float:
    """Тормозной импульс захвата (< 0) в перицентре гиперболы по уравнению вис-вива, м/с."""
    if mu <= 0 or periapsis_radius <= 0 or target_apoapsis_radius < periapsis_radius:
        raise ValueError("Invalid capture orbit")
    current_speed = vis_viva_speed(mu, periapsis_radius, current_axis)
    target_axis = (periapsis_radius + target_apoapsis_radius) / 2.0
    target_speed = vis_viva_speed(mu, periapsis_radius, target_axis)
    return target_speed - current_speed


def capture_delta_v_from_vinf(
    mu: float,
    periapsis_radius: float,
    v_inf_arrival: float,
    target_apoapsis_radius: float,
) -> float:
    """Тормозной импульс захвата (< 0) при известном гиперболическом избытке подлёта v_∞, м/с."""
    if mu <= 0 or periapsis_radius <= 0 or v_inf_arrival < 0 or target_apoapsis_radius < periapsis_radius:
        raise ValueError("Invalid capture parameters")
    v_hyp_peri = math.sqrt(v_inf_arrival**2 + 2.0 * mu / periapsis_radius)
    a_target = 0.5 * (periapsis_radius + target_apoapsis_radius)
    v_ell_peri = vis_viva_speed(mu, periapsis_radius, a_target)
    return v_ell_peri - v_hyp_peri


def deorbit_delta_v(
    mu: float,
    burn_radius: float,
    initial_semi_major_axis: float,
    target_periapsis_radius: float,
) -> float:
    """Формула схода с орбиты (тормозной импульс Δv < 0 для снижения перицентра до r_вх).

    Выполняется в апоцентре r_ман = r_a (наиболее экономично), переводя аппарат на эллипс схода
    с большой полуосью a_сх = (r_ман + r_вх) / 2:
      Δv_сход = √(μ · (2/r_ман − 1/a_сх)) − √(μ · (2/r_ман − 1/a_исх)).
    В KSP отсутствует естественная деградация орбиты вне атмосферы, поэтому сход возможен
    только за счёт активного тормозного импульса.
    """
    if mu <= 0 or burn_radius <= 0 or initial_semi_major_axis <= 0 or target_periapsis_radius <= 0:
        raise ValueError("Deorbit parameters must be positive")
    if target_periapsis_radius > burn_radius:
        raise ValueError("Target periapsis radius must not exceed burn radius")
    v_before = vis_viva_speed(mu, burn_radius, initial_semi_major_axis)
    a_deorbit = 0.5 * (burn_radius + target_periapsis_radius)
    v_after = vis_viva_speed(mu, burn_radius, a_deorbit)
    return v_after - v_before


def deorbit_transfer_time(mu: float, burn_radius: float, target_periapsis_radius: float) -> float:
    """Время снижения по полуэллипсу схода от точки импульса (апоцентра) до перицентра входа, с."""
    if mu <= 0 or burn_radius <= 0 or target_periapsis_radius <= 0:
        raise ValueError("Deorbit parameters must be positive")
    a_deorbit = 0.5 * (burn_radius + target_periapsis_radius)
    return math.pi * math.sqrt(a_deorbit**3 / mu)


# =============================================================================
# 5. УРАВНЕНИЕ КЕПЛЕРА И УНИВЕРСАЛЬНЫЙ РЕШАТЕЛЬ ЛАМБЕРТА (ДЛЯ ЭЛЛИПТИЧЕСКОЙ ДЮНЫ)
# =============================================================================
def solve_kepler(mean_anomaly_rad: float, eccentricity: float, tol: float = 1e-12) -> float:
    """Решает уравнение Кеплера M = E − e·sin(E) методом Ньютона–Рафсона."""
    if not (0.0 <= eccentricity < 1.0):
        raise ValueError("Eccentricity must be in [0, 1)")
    m = mean_anomaly_rad % (2.0 * math.pi)
    e_anom = m if eccentricity < 0.8 else math.pi
    for _ in range(50):
        f = e_anom - eccentricity * math.sin(e_anom) - m
        df = 1.0 - eccentricity * math.cos(e_anom)
        step = f / df
        e_anom -= step
        if abs(step) < tol:
            break
    return e_anom


def orbital_state_from_elements(
    mu: float,
    a: float,
    e: float,
    inc_rad: float,
    lan_rad: float,
    argp_rad: float,
    mean_anomaly_rad: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Преобразует кеплеровы элементы в инерциальные 3D-векторы положения r (м) и скорости v (м/с)."""
    e_anom = solve_kepler(mean_anomaly_rad, e)
    cos_e = math.cos(e_anom)
    sin_e = math.sin(e_anom)
    sqrt_1_e2 = math.sqrt(1.0 - e * e)

    p_x = a * (cos_e - e)
    p_y = a * sqrt_1_e2 * sin_e
    r_mag = a * (1.0 - e * cos_e)
    n_factor = math.sqrt(mu * a) / r_mag
    v_px = -n_factor * sin_e
    v_py = n_factor * sqrt_1_e2 * cos_e

    c_o, s_o = math.cos(lan_rad), math.sin(lan_rad)
    c_i, s_i = math.cos(inc_rad), math.sin(inc_rad)
    c_w, s_w = math.cos(argp_rad), math.sin(argp_rad)

    r11 = c_o * c_w - s_o * s_w * c_i
    r12 = -c_o * s_w - s_o * c_w * c_i
    r21 = s_o * c_w + c_o * s_w * c_i
    r22 = -s_o * s_w + c_o * c_w * c_i
    r31 = s_w * s_i
    r32 = c_w * s_i

    r = np.array([r11 * p_x + r12 * p_y, r21 * p_x + r22 * p_y, r31 * p_x + r32 * p_y], dtype=float)
    v = np.array([r11 * v_px + r12 * v_py, r21 * v_px + r22 * v_py, r31 * v_px + r32 * v_py], dtype=float)
    return r, v


def _stumpff_c(z: float) -> float:
    if z > 1e-6:
        sz = math.sqrt(z)
        return (1.0 - math.cos(sz)) / z
    if z < -1e-6:
        sz = math.sqrt(-z)
        return (math.cosh(sz) - 1.0) / (-z)
    return 0.5 - z / 24.0 + z * z / 720.0


def _stumpff_s(z: float) -> float:
    if z > 1e-6:
        sz = math.sqrt(z)
        return (sz - math.sin(sz)) / (sz**3)
    if z < -1e-6:
        sz = math.sqrt(-z)
        return (math.sinh(sz) - sz) / (sz**3)
    return 1.0 / 6.0 - z / 120.0 + z * z / 5040.0


def solve_lambert_universal(
    r1: np.ndarray,
    r2: np.ndarray,
    tof: float,
    mu: float,
    prograde: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Решатель краевой задачи Ламберта для точного расчёта межпланетной дуги."""
    if tof <= 0 or mu <= 0:
        raise ValueError("Time of flight and gravitational parameter must be positive")
    r1 = np.asarray(r1, dtype=float)
    r2 = np.asarray(r2, dtype=float)
    r1_mag = float(np.linalg.norm(r1))
    r2_mag = float(np.linalg.norm(r2))
    cross_z = float(np.cross(r1, r2)[2])
    cos_dtheta = max(-1.0, min(1.0, float(np.dot(r1, r2)) / (r1_mag * r2_mag)))

    if prograde:
        dtheta = math.acos(cos_dtheta) if cross_z >= 0.0 else 2.0 * math.pi - math.acos(cos_dtheta)
    else:
        dtheta = math.acos(cos_dtheta) if cross_z < 0.0 else 2.0 * math.pi - math.acos(cos_dtheta)

    sin_dtheta = math.sin(dtheta)
    if abs(sin_dtheta) < 1e-10:
        raise ValueError("Degenerate 180-degree Lambert geometry")

    a_const = sin_dtheta * math.sqrt(r1_mag * r2_mag / (1.0 - cos_dtheta))
    sqrt_mu = math.sqrt(mu)

    def y_of_z(z: float) -> float:
        c = _stumpff_c(z)
        s = _stumpff_s(z)
        return r1_mag + r2_mag + a_const * (z * s - 1.0) / math.sqrt(c)

    def f_of_z(z: float) -> float:
        y = y_of_z(z)
        c = _stumpff_c(z)
        s = _stumpff_s(z)
        return ((y / c) ** 1.5) * s + a_const * math.sqrt(y) - sqrt_mu * tof

    def df_of_z(z: float) -> float:
        y = y_of_z(z)
        c = _stumpff_c(z)
        s = _stumpff_s(z)
        if abs(z) < 1e-6:
            y0 = y_of_z(0.0)
            return (math.sqrt(2.0) / 40.0) * (y0 ** 1.5) + (a_const / 8.0) * (
                math.sqrt(y0) + a_const * math.sqrt(0.5 / y0)
            )
        return ((y / c) ** 1.5) * (
            (1.0 / (2.0 * z)) * (c - 1.5 * s / c) + 0.75 * (s * s) / c
        ) + (a_const / 8.0) * (3.0 * (s / c) * math.sqrt(y) + a_const * math.sqrt(c / y))

    z_low = -4.0 * math.pi**2
    while y_of_z(z_low) <= 0.0:
        z_low += 0.5
        if z_low > 4.0 * math.pi**2:
            raise RuntimeError("Lambert solver could not find positive y(z)")

    z = 0.0
    if y_of_z(z) <= 0.0:
        z = z_low + 0.5
    while f_of_z(z) < 0.0:
        z += 0.1
        if z > 4.0 * math.pi**2:
            break

    for _ in range(80):
        fz = f_of_z(z)
        if abs(fz) < 1e-6:
            break
        dfz = df_of_z(z)
        if abs(dfz) < 1e-12:
            break
        z_next = z - fz / dfz
        if z_next <= z_low or y_of_z(z_next) <= 0.0:
            z_next = 0.5 * (z + z_low)
        if abs(z_next - z) < 1e-11:
            z = z_next
            break
        z = z_next

    y = y_of_z(z)
    f_lag = 1.0 - y / r1_mag
    g_lag = a_const * math.sqrt(y / mu)
    g_dot = 1.0 - y / r2_mag
    v1 = (r2 - f_lag * r1) / g_lag
    v2 = (g_dot * r2 - r1) / g_lag
    return v1, v2


@dataclass(frozen=True)
class OrbitSummary:
    semi_major_axis_m: float
    eccentricity: float
    periapsis_radius_m: float
    apoapsis_radius_m: float
    period_s: float
    specific_energy_j_kg: float


def orbital_elements_from_state(r: np.ndarray, v: np.ndarray, mu: float) -> OrbitSummary:
    """Вычисляет основные орбитальные параметры (a, e, r_p, r_a, T, ε) из 3D-состояния (r, v)."""
    r_mag = float(np.linalg.norm(r))
    v_mag = float(np.linalg.norm(v))
    energy = 0.5 * v_mag * v_mag - mu / r_mag
    a = -mu / (2.0 * energy)
    h_vec = np.cross(r, v)
    e_vec = np.cross(v, h_vec) / mu - r / r_mag
    e = float(np.linalg.norm(e_vec))
    rp = a * (1.0 - e)
    ra = a * (1.0 + e) if e < 1.0 else float("inf")
    period = 2.0 * math.pi * math.sqrt(a**3 / mu) if a > 0 and e < 1.0 else float("inf")
    return OrbitSummary(
        semi_major_axis_m=a,
        eccentricity=e,
        periapsis_radius_m=rp,
        apoapsis_radius_m=ra,
        period_s=period,
        specific_energy_j_kg=energy,
    )
