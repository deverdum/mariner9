"""Сравнение результатов математической модели (Python RK4), телеметрии KSP и реальных данных NASA (1971).

Рассчитывает:
  1. Верификацию модели Земля → Марс 1971 против исторических данных NASA «Маринер-9».
  2. Таблицу безразмерного физического подобия (Земля–Марс ↔ Кербин–Дюна ↔ KSP).
  3. Сравнение модели Кербин → Дюна с реальной телеметрией KSP (этапы выведения, перелёта,
     тормозного манёвра DOI и установившейся орбиты Дюны) с расчётом MAE, MaxAE и RMSE.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .constants import (
    DAY_S,
    DUNA,
    EARTH,
    KERBIN,
    KERBOL_MU,
    MARS,
    NASA_REF,
    STAGE_PROBE,
    SUN_MU,
)
from .model import (
    AscentSimulationResult,
    InterplanetaryMissionResult,
    simulate_earth_mars_1971,
    simulate_kerbin_ascent,
    simulate_kerbin_duna,
)
from .physics import vis_viva_speed


@dataclass
class ChannelError:
    name: str
    unit: str
    mae: float
    max_ae: float
    rmse: float
    rel_pct: float


@dataclass
class FullComparisonReport:
    ascent_model: AscentSimulationResult
    earth_mars_model: InterplanetaryMissionResult
    kerbin_duna_model: InterplanetaryMissionResult
    nasa_table: pd.DataFrame
    similarity_table: pd.DataFrame
    has_ksp: bool
    ksp_meta: dict[str, Any] | None = None
    ksp_ascent_df: pd.DataFrame | None = None
    ksp_transfer_df: pd.DataFrame | None = None
    ksp_capture_df: pd.DataFrame | None = None
    ksp_duna_orbit_df: pd.DataFrame | None = None
    ksp_summary_table: pd.DataFrame | None = None
    ksp_error_table: pd.DataFrame | None = None


def _rel_diff_pct(actual: float, ref: float) -> float:
    if abs(ref) < 1e-12:
        return 0.0
    return 100.0 * (actual - ref) / abs(ref)


def _compute_channel_error(name: str, unit: str, ref: np.ndarray, measured: np.ndarray) -> ChannelError:
    diff = np.abs(measured - ref)
    mae = float(np.mean(diff))
    max_ae = float(np.max(diff))
    rmse = float(np.sqrt(np.mean((measured - ref) ** 2)))
    scale = max(float(np.mean(np.abs(ref))), 1e-9)
    return ChannelError(
        name=name,
        unit=unit,
        mae=mae,
        max_ae=max_ae,
        rmse=rmse,
        rel_pct=100.0 * mae / scale,
    )


def build_nasa_comparison_table(em: InterplanetaryMissionResult) -> pd.DataFrame:
    """Сводная таблица сравнения модели Python (RK4 + Ламберт) и реальных данных NASA Mariner 9 (1971)."""
    rows = [
        ("Длительность перелёта", "сут", NASA_REF.transfer_days, em.transfer_time_days),
        ("Характеристическая энергия C₃", "км²/с²", NASA_REF.c3_km2_s2, em.c3_km2_s2),
        ("Избыток скорости отлёта v∞₁", "м/с", NASA_REF.v_inf_launch_m_s, em.v_inf_dep_m_s),
        ("Импульс отлёта с орбиты Δv_TMI", "м/с", NASA_REF.delta_v_tmi_m_s, em.delta_v_departure_m_s),
        ("Гелиоцентрический путь", "млн км", NASA_REF.heliocentric_distance_km / 1e6, em.heliocentric_path_km / 1e6),
        ("Избыток скорости у Марса v∞₂", "м/с", NASA_REF.v_inf_arrival_m_s, em.v_inf_arr_m_s),
        ("Тормозной импульс Δv_MOI", "м/с", NASA_REF.moi_delta_v_m_s, em.capture_delta_v_finite_m_s),
        ("Длительность работы ДУ (MOI)", "с", NASA_REF.moi_burn_duration_s, em.capture_burn_duration_s),
        ("Расход топлива на захват", "кг", NASA_REF.moi_fuel_used_kg, em.probe_fuel_used_kg),
        ("Перицентр орбиты захвата h_p", "км", NASA_REF.capture_periapsis_km, em.capture_periapsis_m / 1000.0),
        ("Апоцентр орбиты захвата h_a", "км", NASA_REF.capture_apoapsis_km, em.capture_apoapsis_m / 1000.0),
        ("Эксцентриситет орбиты захвата e", "—", NASA_REF.capture_eccentricity, em.capture_eccentricity),
        ("Период орбиты захвата T", "ч", NASA_REF.capture_period_hours, em.capture_period_hours),
    ]
    data = []
    for param, unit, nasa_val, mod_val in rows:
        err = _rel_diff_pct(mod_val, nasa_val)
        data.append(
            {
                "Параметр": param,
                "Ед.": unit,
                "NASA_1971": round(nasa_val, 4),
                "Модель_Python": round(mod_val, 4),
                "Отклонение_%": round(err, 2),
            }
        )
    return pd.DataFrame(data)


def build_similarity_table(
    em: InterplanetaryMissionResult,
    kd: InterplanetaryMissionResult,
    ksp_meta: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Безразмерные критерии физического подобия между NASA 1971, Python (Кербин–Дюна) и KSP."""
    ratio_solar = MARS.semi_major_axis_m / EARTH.semi_major_axis_m
    ratio_ksp = DUNA.semi_major_axis_m / KERBIN.semi_major_axis_m

    v1_mars = math.sqrt(MARS.mu / MARS.radius_m)
    v1_duna = math.sqrt(DUNA.mu / DUNA.radius_m)

    rp_ratio_nasa = (MARS.radius_m + NASA_REF.capture_periapsis_km * 1000.0) / MARS.radius_m
    ra_ratio_nasa = (MARS.radius_m + NASA_REF.capture_apoapsis_km * 1000.0) / MARS.radius_m

    rp_ratio_kd = (DUNA.radius_m + kd.capture_periapsis_m) / DUNA.radius_m
    ra_ratio_kd = (DUNA.radius_m + kd.capture_apoapsis_m) / DUNA.radius_m

    fuel_frac_nasa = NASA_REF.propellant_mass_kg / NASA_REF.wet_mass_kg
    fuel_frac_ksp_craft = STAGE_PROBE.propellant_mass_kg / (STAGE_PROBE.dry_mass_kg + STAGE_PROBE.propellant_mass_kg)

    ksp_rp_ratio = float("nan")
    ksp_ra_ratio = float("nan")
    ksp_ecc = float("nan")
    ksp_inc = float("nan")
    ksp_dv_norm = float("nan")
    ksp_phase = float("nan")
    ksp_tof_ratio = float("nan")
    if ksp_meta and "duna_orbit" in ksp_meta:
        d_orb = ksp_meta["duna_orbit"]
        ksp_rp_ratio = (DUNA.radius_m + float(d_orb["duna_periapsis_m"])) / DUNA.radius_m
        ksp_ra_ratio = (DUNA.radius_m + float(d_orb["duna_apoapsis_m"])) / DUNA.radius_m
        ksp_ecc = float(d_orb["duna_eccentricity"])
        ksp_inc = float(d_orb.get("duna_inclination_deg", float("nan")))
        if "capture_burn" in ksp_meta:
            ksp_dv_norm = float(ksp_meta["capture_burn"]["planned_dv_m_s"]) / v1_duna
        if "transfer_plan" in ksp_meta:
            ksp_phase = float(ksp_meta["transfer_plan"]["departure_phase_deg"])
        if "transfer_duration_days" in ksp_meta:
            ksp_tof_ratio = float(ksp_meta["transfer_duration_days"]) / kd.hohmann_transfer_days

    em_tof_ratio = em.transfer_time_days / em.hohmann_transfer_days
    kd_tof_ratio = kd.transfer_time_days / kd.hohmann_transfer_days

    rows = [
        ("Отношение орбит планет a₂ / a₁", f"{ratio_solar:.4f}", f"{ratio_ksp:.4f}", f"{ratio_ksp:.4f}" if ksp_meta else "—"),
        ("Гомановский фазовый угол φ_H, град", f"{em.hohmann_phase_angle_deg:.2f}°", f"{kd.hohmann_phase_angle_deg:.2f}°", f"{kd.hohmann_phase_angle_deg:.2f}°" if ksp_meta else "—"),
        ("Тип I перелёта (T_перел / T_Гомана)", f"{em_tof_ratio:.3f}", f"{kd_tof_ratio:.3f}", f"{ksp_tof_ratio:.3f}" if math.isfinite(ksp_tof_ratio) else "—"),
        ("Доля топлива АМС m_топл / m₀", f"{fuel_frac_nasa:.3f}", f"{fuel_frac_ksp_craft:.3f}", f"{fuel_frac_ksp_craft:.3f}" if ksp_meta else "—"),
        ("Безразмерный перицентр r_p / R_пл", f"{rp_ratio_nasa:.3f}", f"{rp_ratio_kd:.3f}", f"{ksp_rp_ratio:.3f}" if math.isfinite(ksp_rp_ratio) else "—"),
        ("Безразмерный апоцентр r_a / R_пл", f"{ra_ratio_nasa:.3f}", f"{ra_ratio_kd:.3f}", f"{ksp_ra_ratio:.3f}" if math.isfinite(ksp_ra_ratio) else "—"),
        ("Эксцентриситет орбиты захвата e", f"{NASA_REF.capture_eccentricity:.4f}", f"{kd.capture_eccentricity:.4f}", f"{ksp_ecc:.4f}" if math.isfinite(ksp_ecc) else "—"),
        ("Наклонение орбиты захвата i, град", f"{NASA_REF.capture_inclination_deg:.1f}°", "—", f"{ksp_inc:.1f}°" if math.isfinite(ksp_inc) else "—"),
    ]
    return pd.DataFrame(rows, columns=["Критерий подобия", "NASA 1971 (Марс)", "Модель Python (Дюна)", "Эксперимент KSP (Дюна)"])


def _compare_ksp_telemetry(
    root_dir: Path,
    ascent_model: AscentSimulationResult,
    kd_model: InterplanetaryMissionResult,
    ksp_meta: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.DataFrame | None], InterplanetaryMissionResult]:
    tel_dir = root_dir / "telemetry"
    dfs: dict[str, pd.DataFrame | None] = {}
    for key, fname in (
        ("ascent", "ksp_ascent.csv"),
        ("transfer", "ksp_transfer.csv"),
        ("capture", "ksp_capture.csv"),
        ("duna_orbit", "ksp_duna_orbit.csv"),
    ):
        p = tel_dir / fname
        dfs[key] = pd.read_csv(p) if p.exists() else None

    # Пересчитываем Python-модель Кербин → Дюна для фактического окна KSP (честное сравнение 1-к-1!)
    kd_matched = kd_model
    if "tdi_burn" in ksp_meta and "duna_soi_entry_ut" in ksp_meta and "duna_orbit" in ksp_meta:
        dep_ut = float(ksp_meta["tdi_burn"]["burn_end_ut"])
        tof_s = float(ksp_meta["duna_soi_entry_ut"]) - dep_ut
        if tof_s > 25.0 * DAY_S:
            d_orb = ksp_meta["duna_orbit"]
            p_alt = max(60_000.0, float(d_orb["duna_periapsis_m"]))
            a_alt = max(p_alt + 100_000.0, float(d_orb["duna_apoapsis_m"]))
            try:
                kd_matched = simulate_kerbin_duna(
                    departure_ut_s=dep_ut,
                    tof_s=tof_s,
                    parking_alt_m=float(ksp_meta.get("ascent", {}).get("parking_apoapsis_m", 100_000.0)),
                    target_periapsis_m=p_alt,
                    target_apoapsis_m=a_alt,
                )
            except Exception:
                kd_matched = kd_model

    # Сводная таблица ключевых событий миссии (Модель Python vs KSP)
    summary_rows = []
    if "ascent" in ksp_meta:
        ka = ksp_meta["ascent"]
        summary_rows.extend(
            [
                ("Стартовая масса ракеты m₀", "кг", ascent_model.liftoff_mass_kg, float(ka["liftoff_mass_kg"])),
                ("Опорная орбита Кербина (апоцентр)", "км", ascent_model.final_apoapsis_m / 1000.0, float(ka["parking_apoapsis_m"]) / 1000.0),
                ("Скорость на опорной орбите Кербина", "м/с", ascent_model.final_orbital_speed_m_s, float(ka["parking_speed_m_s"])),
                ("Масса на опорной орбите Кербина", "кг", ascent_model.orbit_mass_kg, float(ka["parking_mass_kg"])),
            ]
        )
    if "tdi_burn" in ksp_meta:
        summary_rows.append(
            ("Импульс отлёта к Дюне Δv_TDI", "м/с", kd_matched.delta_v_departure_m_s, float(ksp_meta["tdi_burn"]["planned_dv_m_s"]))
        )
    if "transfer_duration_days" in ksp_meta:
        summary_rows.append(
            ("Время перелёта Кербин → Дюна", "земн. сут", kd_matched.transfer_time_days, float(ksp_meta["transfer_duration_days"]))
        )
    if "capture_burn" in ksp_meta:
        kc = ksp_meta["capture_burn"]
        summary_rows.extend(
            [
                ("Тормозной импульс у Дюны Δv_DOI", "м/с", kd_matched.capture_delta_v_finite_m_s, float(kc["planned_dv_m_s"])),
                ("Длительность торможения (Spark)", "с", kd_matched.capture_burn_duration_s, float(kc["burn_duration_s"])),
                ("Расход топлива зонда на DOI", "кг", kd_matched.probe_fuel_used_kg, float(kc["fuel_used_kg"])),
            ]
        )
    if "duna_orbit" in ksp_meta:
        ko = ksp_meta["duna_orbit"]
        summary_rows.extend(
            [
                ("Перицентр орбиты Дюны h_p", "км", kd_matched.capture_periapsis_m / 1000.0, float(ko["duna_periapsis_m"]) / 1000.0),
                ("Апоцентр орбиты Дюны h_a", "км", kd_matched.capture_apoapsis_m / 1000.0, float(ko["duna_apoapsis_m"]) / 1000.0),
                ("Эксцентриситет орбиты Дюны e", "—", kd_matched.capture_eccentricity, float(ko["duna_eccentricity"])),
                ("Период орбиты Дюны T", "ч", kd_matched.capture_period_hours, float(ko["duna_period_hours"])),
                ("Конечная масса АМС на орбите Дюны", "кг", kd_matched.probe_mass_after_capture_kg, float(ko["duna_final_mass_kg"])),
            ]
        )

    summary_df = pd.DataFrame(
        [
            {
                "Параметр": p,
                "Ед.": u,
                "Модель_Python": round(mv, 3),
                "Эксперимент_KSP": round(kv, 3),
                "Δ_абс": round(kv - mv, 3),
                "Δ_отн_%": round(_rel_diff_pct(kv, mv), 2),
            }
            for p, u, mv, kv in summary_rows
        ]
    )

    # Поточечные погрешности MAE / MaxAE / RMSE по фазам телеметрии
    error_channels: list[ChannelError] = []

    # 1) Выведение с Кербина (участок активного подъёма до MECO)
    if dfs["ascent"] is not None and len(dfs["ascent"]) > 10:
        ka_df = dfs["ascent"].copy()
        t0 = float(ka_df["ut"].iloc[0])
        ka_df["t_rel"] = ka_df["ut"] - t0
        m_df = ascent_model.telemetry
        t_common = min(float(ka_df["t_rel"].max()), float(m_df["time_s"].max()))
        sub = ka_df[ka_df["t_rel"] <= t_common]
        if len(sub) > 5:
            t_grid = sub["t_rel"].to_numpy(dtype=float)
            h_mod = np.interp(t_grid, m_df["time_s"].to_numpy(), m_df["altitude_m"].to_numpy())
            v_mod = np.interp(t_grid, m_df["time_s"].to_numpy(), m_df["orbital_speed_m_s"].to_numpy())
            m_mod = np.interp(t_grid, m_df["time_s"].to_numpy(), m_df["mass_kg"].to_numpy())
            error_channels.append(_compute_channel_error("Выведение: высота h(t)", "км", h_mod / 1000.0, sub["altitude_m"].to_numpy() / 1000.0))
            error_channels.append(_compute_channel_error("Выведение: скорость v(t)", "м/с", v_mod, sub["orbital_speed_m_s"].to_numpy()))
            error_channels.append(_compute_channel_error("Выведение: масса m(t)", "т", m_mod / 1000.0, sub["mass_kg"].to_numpy() / 1000.0))

    # 2) Межпланетный перелёт (расстояние до Солнца r_sun и орбитальная скорость)
    if dfs["transfer"] is not None and len(dfs["transfer"]) > 5:
        kt_df = dfs["transfer"].copy()
        kt_sun = kt_df[kt_df["body"] == "Sun"].copy()
        if len(kt_sun) > 4:
            dep_ut = float(ksp_meta.get("tdi_burn", {}).get("burn_end_ut", kt_sun["ut"].iloc[0]))
            t_rel = kt_sun["ut"].to_numpy(dtype=float) - dep_ut
            mt_df = kd_matched.transfer_df
            valid = (t_rel >= 0.0) & (t_rel <= float(mt_df["t_s"].max()))
            if np.sum(valid) >= 4:
                tg = t_rel[valid]
                r_mod = np.interp(tg, mt_df["t_s"].to_numpy(), mt_df["r_sun_m"].to_numpy()) / 1e9
                v_mod = np.interp(tg, mt_df["t_s"].to_numpy(), mt_df["v_sun_m_s"].to_numpy())
                r_ksp = kt_sun["sun_dist_m"].to_numpy(dtype=float)[valid] / 1e9
                v_ksp = kt_sun["orbital_speed_m_s"].to_numpy(dtype=float)[valid]
                error_channels.append(_compute_channel_error("Перелёт: расстояние r_⊙(t)", "млн км", r_mod, r_ksp))
                error_channels.append(_compute_channel_error("Перелёт: гелиоц. скорость v(t)", "м/с", v_mod, v_ksp))

    # 3) Установившаяся орбита Дюны (проверка закона вис-вива и совпадения с RK4)
    if dfs["duna_orbit"] is not None and len(dfs["duna_orbit"]) > 5:
        ko_df = dfs["duna_orbit"].copy()
        mu_d = DUNA.mu
        r_d = DUNA.radius_m
        sma_d = float(ko_df["semi_major_axis_m"].median())
        r_vals = r_d + ko_df["altitude_m"].to_numpy(dtype=float)
        v_vis = np.array([vis_viva_speed(mu_d, rv, sma_d) for rv in r_vals])
        v_ksp = ko_df["orbital_speed_m_s"].to_numpy(dtype=float)
        error_channels.append(_compute_channel_error("Орбита Дюны: скорость vs вис-вива", "м/с", v_vis, v_ksp))

        # Сравнение высоты вдоль витка (с выравниванием по минимуму высоты — перицентру)
        mo_df = kd_matched.target_orbit_df
        idx_k = int(np.argmin(ko_df["altitude_m"].to_numpy()))
        idx_m = int(np.argmin(mo_df["altitude_m"].to_numpy()))
        t_k = (ko_df["ut"].to_numpy() - ko_df["ut"].to_numpy()[idx_k]) % float(ksp_meta["duna_orbit"]["duna_period_s"])
        order_k = np.argsort(t_k)
        t_k_sorted = t_k[order_k]
        h_k_sorted = ko_df["altitude_m"].to_numpy()[order_k] / 1000.0
        t_m = (mo_df["time_s"].to_numpy() - mo_df["time_s"].to_numpy()[idx_m]) % float(mo_df["time_s"].max())
        order_m = np.argsort(t_m)
        h_m_interp = np.interp(t_k_sorted, t_m[order_m], mo_df["altitude_m"].to_numpy()[order_m] / 1000.0)
        error_channels.append(_compute_channel_error("Орбита Дюны: высота h(t) vs RK4", "км", h_m_interp, h_k_sorted))

    error_df = pd.DataFrame(
        [
            {
                "Канал_сравнения": c.name,
                "Ед.": c.unit,
                "MAE": round(c.mae, 3),
                "MaxAE": round(c.max_ae, 3),
                "RMSE": round(c.rmse, 3),
                "Отн_ошибка_%": round(c.rel_pct, 3),
            }
            for c in error_channels
        ]
    )
    return summary_df, error_df, dfs, kd_matched


def run_comparison(root_dir: Path) -> FullComparisonReport:
    """Выполняет полный цикл моделирования и сравнения, сохраняя все CSV-таблицы в `output/tables/`."""
    tbl_dir = root_dir / "output" / "tables"
    tel_dir = root_dir / "telemetry"
    tbl_dir.mkdir(parents=True, exist_ok=True)
    tel_dir.mkdir(parents=True, exist_ok=True)

    ascent_model = simulate_kerbin_ascent()
    em_model = simulate_earth_mars_1971()
    kd_model = simulate_kerbin_duna()

    # Сохраняем расчётные телеметрии
    ascent_model.telemetry.to_csv(tel_dir / "model_kerbin_ascent.csv", index=False)
    em_model.transfer_df.to_csv(tel_dir / "model_earth_mars_transfer.csv", index=False)
    em_model.capture_df.to_csv(tel_dir / "model_earth_mars_capture.csv", index=False)
    em_model.target_orbit_df.to_csv(tel_dir / "model_mars_orbit.csv", index=False)

    meta_path = tel_dir / "ksp_mission_meta.json"
    ksp_meta: dict[str, Any] | None = None
    has_ksp = meta_path.exists()
    ksp_summary_df = None
    ksp_error_df = None
    ksp_dfs: dict[str, pd.DataFrame | None] = {"ascent": None, "transfer": None, "capture": None, "duna_orbit": None}

    if has_ksp:
        ksp_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        ksp_summary_df, ksp_error_df, ksp_dfs, kd_model = _compare_ksp_telemetry(
            root_dir, ascent_model, kd_model, ksp_meta
        )
        ksp_summary_df.to_csv(tbl_dir / "ksp_vs_model.csv", index=False)
        ksp_error_df.to_csv(tbl_dir / "ksp_error_metrics.csv", index=False)

    kd_model.transfer_df.to_csv(tel_dir / "model_kerbin_duna_transfer.csv", index=False)
    kd_model.capture_df.to_csv(tel_dir / "model_kerbin_duna_capture.csv", index=False)
    kd_model.target_orbit_df.to_csv(tel_dir / "model_duna_orbit.csv", index=False)

    nasa_df = build_nasa_comparison_table(em_model)
    sim_df = build_similarity_table(em_model, kd_model, ksp_meta)
    nasa_df.to_csv(tbl_dir / "nasa_vs_model.csv", index=False)
    sim_df.to_csv(tbl_dir / "similarity_table.csv", index=False)

    return FullComparisonReport(
        ascent_model=ascent_model,
        earth_mars_model=em_model,
        kerbin_duna_model=kd_model,
        nasa_table=nasa_df,
        similarity_table=sim_df,
        has_ksp=has_ksp,
        ksp_meta=ksp_meta,
        ksp_ascent_df=ksp_dfs["ascent"],
        ksp_transfer_df=ksp_dfs["transfer"],
        ksp_capture_df=ksp_dfs["capture"],
        ksp_duna_orbit_df=ksp_dfs["duna_orbit"],
        ksp_summary_table=ksp_summary_df,
        ksp_error_table=ksp_error_df,
    )
