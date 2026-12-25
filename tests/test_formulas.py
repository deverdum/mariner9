"""Короткие модульные тесты базовых формул и расчётной модели «Маринер-9»."""

from __future__ import annotations

import math

from mariner9.formulas import (
    DUNA,
    KERBIN,
    SUN_MU,
    air_density,
    burn_time,
    capture_dv,
    circular_speed,
    escape_dv,
    escape_speed,
    fuel_mass,
    hohmann_transfer,
    parabola_altitude,
    parabola_pitch_deg,
    tsiolkovsky_dv,
    vis_viva,
)
from mariner9.model import simulate_ascent, simulate_duna_capture, stage_budget


def test_tsiolkovsky_roundtrip():
    dv = tsiolkovsky_dv(320.0, 1182.5, 682.5)
    assert math.isclose(dv, 1724.8, abs_tol=1.0)
    used = fuel_mass(1182.5, dv, 320.0)
    assert math.isclose(used, 500.0, abs_tol=1e-6)


def test_cosmic_speeds_and_vis_viva():
    r = KERBIN["radius"] + 100_000.0
    v1 = circular_speed(KERBIN["mu"], r)
    v2 = escape_speed(KERBIN["mu"], r)
    assert math.isclose(v1, 2246.1, abs_tol=1.0)
    assert math.isclose(v2 / v1, math.sqrt(2.0), rel_tol=1e-9)
    assert math.isclose(vis_viva(KERBIN["mu"], r, r), v1, rel_tol=1e-9)


def test_parabola_ascent_boundaries():
    assert math.isclose(parabola_altitude(0.0, 135_000.0, 100_000.0), 0.0, abs_tol=1e-9)
    assert math.isclose(parabola_altitude(135_000.0, 135_000.0, 100_000.0), 100_000.0, abs_tol=1e-9)
    assert math.isclose(parabola_pitch_deg(100_000.0, 100_000.0, 135_000.0), 0.0, abs_tol=1e-9)
    assert parabola_pitch_deg(10_000.0, 100_000.0, 135_000.0) > parabola_pitch_deg(80_000.0, 100_000.0, 135_000.0)


def test_atmosphere_cutoff_in_ksp():
    assert air_density(0.0, KERBIN["rho0"], KERBIN["scale_h"], KERBIN["atm_top"]) == KERBIN["rho0"]
    assert air_density(70_000.0, KERBIN["rho0"], KERBIN["scale_h"], KERBIN["atm_top"]) == 0.0
    assert air_density(50_000.0, DUNA["rho0"], DUNA["scale_h"], DUNA["atm_top"]) == 0.0


def test_hohmann_escape_and_capture():
    h = hohmann_transfer(SUN_MU, KERBIN["orbit_r"], DUNA["orbit_r"])
    assert 40.0 < h["phase_deg"] < 50.0
    dv_esc = escape_dv(KERBIN["mu"], KERBIN["radius"] + 100_000.0, h["v_inf_dep"])
    dv_cap = capture_dv(DUNA["mu"], DUNA["radius"] + 230_000.0, DUNA["radius"] + 1_680_000.0, h["v_inf_arr"])
    assert 950.0 < dv_esc < 1200.0
    assert 350.0 < dv_cap < 850.0


def test_stage_budget_and_models():
    b = stage_budget()
    assert b["Δv_м_с"].iloc[-1] > 7500.0
    asc_df, asc_sum = simulate_ascent()
    assert 85.0 <= asc_sum["final_alt_km"] <= 115.0
    assert 2200.0 <= asc_sum["final_speed_m_s"] <= 2300.0
    cap_df = simulate_duna_capture(1732.1, 1171.75, 805.5)
    assert math.isclose(cap_df["time_s"].iloc[-1], burn_time(1171.75, 805.5, 20_000.0, 320.0), rel_tol=1e-6)
    assert cap_df["accel_m_s2"].iloc[-1] > cap_df["accel_m_s2"].iloc[0]
