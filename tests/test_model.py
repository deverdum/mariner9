"""Модульные тесты численных моделей выведения и межпланетного перелёта АМС «Маринер-9»."""

from __future__ import annotations

import math

import numpy as np

from mariner9.constants import DUNA, EARTH, KERBIN, KERBOL_MU, MARS, NASA_REF, SUN_MU
from mariner9.model import (
    compute_tsiolkovsky_stage_budget,
    deorbit_parametric_table,
    simulate_duna_deorbit,
    simulate_earth_mars_1971,
    simulate_kerbin_ascent,
    simulate_kerbin_duna,
)
from mariner9.physics import (
    circular_speed,
    deorbit_delta_v,
    escape_speed,
    hyperbolic_ejection_angle,
    orbital_state_from_elements,
    parabolic_ascent_altitude,
    parabolic_ascent_pitch_deg,
    solve_kepler,
    solve_lambert_universal,
    tsiolkovsky_delta_v,
)


def test_kepler_solver_roundtrip():
    for e in (0.0, 0.0934, 0.6334, 0.85):
        for m in (0.1, 1.2, 3.14, 5.5):
            ea = solve_kepler(m, e)
            reconstructed = (ea - e * math.sin(ea)) % (2 * math.pi)
            assert abs(reconstructed - m) < 1e-10


def test_lambert_matches_hohmann_for_circular_coplanar_transfer():
    r1 = np.array([KERBIN.semi_major_axis_m, 0.0, 0.0])
    # Почти 180° (175°), чтобы избежать вырожденного случая 180°
    ang = math.radians(175.0)
    r2 = DUNA.semi_major_axis_m * np.array([math.cos(ang), math.sin(ang), 0.0])
    a_tr = 0.5 * (KERBIN.semi_major_axis_m + DUNA.semi_major_axis_m)
    tof = math.pi * math.sqrt(a_tr**3 / KERBOL_MU) * (175.0 / 180.0)
    v1, v2 = solve_lambert_universal(r1, r2, tof, KERBOL_MU, prograde=True)
    v_circ_k = math.sqrt(KERBOL_MU / KERBIN.semi_major_axis_m)
    v_inf = float(np.linalg.norm(v1 - np.array([0.0, v_circ_k, 0.0])))
    assert 700.0 < v_inf < 1300.0
    assert np.linalg.norm(v2) > 5000.0


def test_ejection_angle_and_tsiolkovsky():
    beta = hyperbolic_ejection_angle(KERBIN.mu, KERBIN.radius_m + 100_000.0, 900.0)
    assert 0.2 < beta < 1.5
    dv = tsiolkovsky_delta_v(320.0, 1182.5, 682.5)
    assert 1700.0 < dv < 1750.0


def test_kerbin_ascent_reaches_parking_orbit_with_large_stage2_margin():
    asc = simulate_kerbin_ascent()
    assert 98_000.0 <= asc.final_apoapsis_m <= 105_000.0
    assert 2200.0 <= asc.final_orbital_speed_m_s <= 2300.0
    assert 3100.0 <= asc.total_delta_v_used_m_s <= 3700.0
    # 2-я ступень Skipper должна иметь большой запас Δv для ТДИ (> 1500 м/с)
    assert asc.stage2_remaining_dv_m_s > 1500.0
    assert len(asc.telemetry) > 100


def test_earth_mars_1971_matches_nasa_reference():
    em = simulate_earth_mars_1971()
    # Проверяем совпадение с историческими данными NASA Mariner 9 (1971)
    assert abs(em.transfer_time_days - NASA_REF.transfer_days) < 0.2
    assert abs(em.c3_km2_s2 - NASA_REF.c3_km2_s2) / NASA_REF.c3_km2_s2 < 0.05
    assert abs(em.heliocentric_path_km - NASA_REF.heliocentric_distance_km) / NASA_REF.heliocentric_distance_km < 0.02
    assert abs(em.probe_fuel_used_kg - NASA_REF.moi_fuel_used_kg) / NASA_REF.moi_fuel_used_kg < 0.03
    assert abs(em.capture_period_hours - NASA_REF.capture_period_hours) / NASA_REF.capture_period_hours < 0.02
    assert em.rk4_energy_rel_error < 1e-10
    assert em.rk4_arrival_position_error_km < 5.0


def test_kerbin_duna_mission_matches_mariner9_dimensionless_geometry():
    kd = simulate_kerbin_duna()
    assert 55.0 <= kd.transfer_time_days <= 85.0
    assert 950.0 <= kd.delta_v_departure_m_s <= 1250.0
    assert 300.0 <= kd.capture_delta_v_finite_m_s <= 700.0
    # Безразмерное подобие целевой орбиты Дюны с орбитой Mariner 9 (e ≈ 0.633)
    assert abs(kd.capture_eccentricity - NASA_REF.capture_eccentricity) < 0.02
    assert kd.probe_fuel_used_kg < 500.0  # Зонд FL-T100 укладывается с запасом
    assert kd.rk4_energy_rel_error < 1e-10
    assert kd.rk4_arrival_position_error_km < 5.0


def test_similarity_ratio_mars_earth_vs_duna_kerbin():
    ratio_solar = MARS.semi_major_axis_m / EARTH.semi_major_axis_m
    ratio_ksp = DUNA.semi_major_axis_m / KERBIN.semi_major_axis_m
    assert abs(ratio_solar - ratio_ksp) / ratio_solar < 0.001


def test_parabolic_ascent_geometry():
    assert parabolic_ascent_altitude(0.0, 135_000.0, 100_000.0) == 0.0
    assert abs(parabolic_ascent_altitude(135_000.0, 135_000.0, 100_000.0) - 100_000.0) < 1e-6
    assert abs(parabolic_ascent_altitude(67_500.0, 135_000.0, 100_000.0) - 75_000.0) < 1e-6
    # В вершине параболы угол тангажа равен 0° (выход в горизонт)
    assert parabolic_ascent_pitch_deg(100_000.0, 135_000.0, 100_000.0) == 0.0
    assert 40.0 < parabolic_ascent_pitch_deg(0.0, 135_000.0, 100_000.0) < 70.0


def test_tsiolkovsky_budget_and_cosmic_speeds():
    v1 = circular_speed(KERBIN.mu, KERBIN.radius_m + 100_000.0)
    v2 = escape_speed(KERBIN.mu, KERBIN.radius_m + 100_000.0)
    assert abs(v2 / v1 - math.sqrt(2.0)) < 1e-12
    df = compute_tsiolkovsky_stage_budget()
    assert len(df) == 4
    total_dv = float(df["Δv_Циолковского_м_с"].iloc[-1])
    assert 7200.0 < total_dv < 8000.0


def test_duna_deorbit_formula_and_simulation():
    r_p = DUNA.radius_m + 229_937.0
    r_a = DUNA.radius_m + 1_687_220.0
    a0 = 0.5 * (r_p + r_a)
    dv = deorbit_delta_v(DUNA.mu, r_a, a0, DUNA.radius_m + 20_000.0)
    assert dv < 0.0
    assert 30.0 < abs(dv) < 90.0

    res = simulate_duna_deorbit()
    assert res.fuel_required_kg < 40.0
    assert res.fuel_remaining_after_kg > 150.0
    assert float(res.trajectory_df["altitude_m"].min()) <= 21_000.0

    tbl = deorbit_parametric_table()
    assert len(tbl) == 5
    # Чем глубже вход в атмосферу (ниже h_входа), тем больше Δv схода
    assert tbl["Δv_схода_м_с"].iloc[-1] > tbl["Δv_схода_м_с"].iloc[0]
