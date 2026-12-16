"""Честное сравнение математической модели Python (Кербин → Дюна) и телеметрии KSP.

Реальная миссия NASA «Маринер-9» (1971) используется исключительно как исторический
ориентир постановки задачи и логики этапов; прямое численное сравнение абсолютных величин
между Солнечной системой и системой Кербол (масштаб ~1:10, отсутствие деградации орбиты в KSP)
не выполняется.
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
    KERBIN,
    NASA_REF,
    STAGE_2_CENTAUR,
    STAGE_PROBE,
)
from .model import (
    AscentSimulationResult,
    DeorbitSimulationResult,
    InterplanetaryMissionResult,
    compute_tsiolkovsky_stage_budget,
    deorbit_parametric_table,
    simulate_duna_deorbit,
    simulate_kerbin_ascent,
    simulate_kerbin_duna,
)
from .physics import (
    parabolic_ascent_altitude,
    propellant_mass_for_delta_v,
    vis_viva_speed,
)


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
    kerbin_duna_model: InterplanetaryMissionResult
    deorbit_model: DeorbitSimulationResult
    tsiolkovsky_budget_table: pd.DataFrame
    deorbit_table: pd.DataFrame
    nasa_orientation_table: pd.DataFrame
    has_ksp: bool
    ksp_meta: dict[str, Any] | None = None
    ksp_ascent_df: pd.DataFrame | None = None
    ksp_transfer_df: pd.DataFrame | None = None
    ksp_capture_df: pd.DataFrame | None = None
    ksp_duna_orbit_df: pd.DataFrame | None = None
    ksp_summary_table: pd.DataFrame | None = None
    ksp_error_table: pd.DataFrame | None = None
    tsiolkovsky_burns_table: pd.DataFrame | None = None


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


def build_nasa_orientation_table() -> pd.DataFrame:
    """Исторический ориентир миссии NASA «Маринер-9» (1971) — логика этапов без некорректного прямого сравнения."""
    rows = [
        ("1. Старт и выведение", "Atlas SLV-3C / Centaur D, 30.05.1971, опорная орбита ~185 км", "Mariner-9.craft (Vector + Skipper), выход по параболе на 100 км"),
        ("2. Отлёт к планете", "Разгон блоком Centaur, переход на гелиоцентрическую дугу (тип I)", "Разгон 2-й ступенью Skipper (TDI = 1097 м/с), дуга типа I"),
        ("3. Конфигурация АМС", "Отделение зонда (997,9 кг, 44% топл.), раскрытие 4 панелей СБ", "Отделение зонда (1182,5 кг, 42,3% топл.), раскрытие 4 панелей СБ"),
        ("4. Коррекция курса", "TCM-1 5 июня 1971 (Δv = 6,73 м/с) для уточнения подлёта", "TCM-1 в SOI Солнца (Δv = 29,1 м/с) для выставления перицентра"),
        ("5. Орбитальный захват", "MOI 14.11.1971, вытянутый эллипс (e = 0,633, i = 64,4°)", "DOI двигателем Spark, вытянутый эллипс (e = 0,570, i = 72,8°)"),
        ("6. Окончание миссии", "Естественная деградация орбиты за десятилетия (атмосфера, J₂)", "В KSP деградации нет → активный сход в апоцентре по формуле схода"),
    ]
    return pd.DataFrame(rows, columns=["Этап миссии", "Исторический ориентир (NASA 1971)", "Реализация в модели и KSP (Кербин → Дюна)"])


def _extract_ksp_downrange(ka_df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Восстанавливает горизонтальную дальность x(t) и высоту h(t) до апоцентра по телеметрии KSP."""
    t = ka_df["ut"].to_numpy(dtype=float) - float(ka_df["ut"].iloc[0])
    h = ka_df["altitude_m"].to_numpy(dtype=float)
    v_srf = ka_df["surface_speed_m_s"].to_numpy(dtype=float)
    idx_apo = int(np.argmax(h))
    t = t[: idx_apo + 1]
    h = h[: idx_apo + 1]
    v_srf = v_srf[: idx_apo + 1]

    dt = np.diff(t, prepend=0.0)
    dt[0] = 0.0
    dh_dt = np.gradient(h, np.maximum(t, 1e-6)) if len(t) > 2 else np.zeros_like(h)
    v_horiz = np.sqrt(np.maximum(0.0, v_srf**2 - dh_dt**2))
    x = np.cumsum(v_horiz * dt)
    return t, x, h


def _build_tsiolkovsky_burns_check(ksp_meta: dict[str, Any], ka_df: pd.DataFrame | None) -> pd.DataFrame:
    """Прямая проверка формулы Циолковского на реальных манёврах, записанных в KSP."""
    rows = []

    # 1. Циркуляризация (Skipper, Isp = 320 с)
    if "ascent" in ksp_meta and ka_df is not None and "phase" in ka_df.columns:
        circ_rows = ka_df[ka_df["phase"] == "CIRCULARIZE"]
        if len(circ_rows) >= 2:
            m0 = float(circ_rows["mass_kg"].iloc[0])
            mf = float(circ_rows["mass_kg"].iloc[-1])
            dv = float(ksp_meta["ascent"]["circ_delta_v_m_s"])
            fuel_calc = propellant_mass_for_delta_v(dv, STAGE_2_CENTAUR.isp_vac_s, m0)
            fuel_ksp = m0 - mf
            rows.append(("Циркуляризация у Кербина (Skipper)", dv, STAGE_2_CENTAUR.isp_vac_s, m0, fuel_calc, fuel_ksp))

    # 2. Разгон к Дюне TDI (Skipper, Isp = 320 с)
    if "tdi_burn" in ksp_meta:
        b = ksp_meta["tdi_burn"]
        m0 = float(b["mass_before_kg"])
        dv = float(b["planned_dv_m_s"]) - float(b.get("remaining_dv_m_s", 0.0))
        fuel_calc = propellant_mass_for_delta_v(dv, STAGE_2_CENTAUR.isp_vac_s, m0)
        fuel_ksp = float(b["fuel_used_kg"])
        rows.append(("Уход к Дюне TDI (Skipper)", dv, STAGE_2_CENTAUR.isp_vac_s, m0, fuel_calc, fuel_ksp))

    # 3. Коррекция TCM-1 (Spark, Isp = 320 с)
    if "tcm1" in ksp_meta and "mass_before_kg" in ksp_meta["tcm1"]:
        b = ksp_meta["tcm1"]
        m0 = float(b["mass_before_kg"])
        dv = float(b["planned_dv_m_s"]) - float(b.get("remaining_dv_m_s", 0.0))
        fuel_calc = propellant_mass_for_delta_v(dv, STAGE_PROBE.isp_vac_s, m0)
        fuel_ksp = float(b["fuel_used_kg"])
        rows.append(("Коррекция курса TCM-1 (Spark)", dv, STAGE_PROBE.isp_vac_s, m0, fuel_calc, fuel_ksp))

    # 4. Захват у Дюны DOI (Spark, Isp = 320 с)
    if "capture_burn" in ksp_meta:
        b = ksp_meta["capture_burn"]
        m0 = float(b["mass_before_kg"])
        dv = float(b["planned_dv_m_s"]) - float(b.get("remaining_dv_m_s", 0.0))
        fuel_calc = propellant_mass_for_delta_v(dv, STAGE_PROBE.isp_vac_s, m0)
        fuel_ksp = float(b["fuel_used_kg"])
        rows.append(("Торможение у Дюны DOI (Spark)", dv, STAGE_PROBE.isp_vac_s, m0, fuel_calc, fuel_ksp))

    return pd.DataFrame(
        [
            {
                "Манёвр": name,
                "Δv_м_с": round(dv, 1),
                "Isp_с": round(isp, 0),
                "m0_кг": round(m0, 1),
                "Топливо_Циолк_кг": round(fc, 2),
                "Топливо_KSP_кг": round(fk, 2),
                "Отклонение_%": round(_rel_diff_pct(fk, fc), 2),
            }
            for name, dv, isp, m0, fc, fk in rows
        ]
    )


def _compare_ksp_telemetry(
    root_dir: Path,
    ascent_model: AscentSimulationResult,
    kd_model: InterplanetaryMissionResult,
    ksp_meta: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, pd.DataFrame | None], InterplanetaryMissionResult]:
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

    # Пересчитываем Python-модель Кербин → Дюна для фактического окна KSP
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

    summary_rows = []
    if "ascent" in ksp_meta:
        ka = ksp_meta["ascent"]
        summary_rows.extend(
            [
                ("Стартовая масса ракеты m₀", "кг", ascent_model.liftoff_mass_kg, float(ka["liftoff_mass_kg"])),
                ("Опорная орбита Кербина (апоцентр)", "км", ascent_model.final_apoapsis_m / 1000.0, float(ka["parking_apoapsis_m"]) / 1000.0),
                ("Скорость на опорной орбите (вис-вива)", "м/с", ascent_model.final_orbital_speed_m_s, float(ka["parking_speed_m_s"])),
                ("Импульс циркуляризации Δv_circ", "м/с", ascent_model.circ_delta_v_m_s, float(ka["circ_delta_v_m_s"])),
            ]
        )
    if "tdi_burn" in ksp_meta:
        summary_rows.append(
            ("Импульс ухода к Дюне Δv_TDI", "м/с", kd_matched.delta_v_departure_m_s, float(ksp_meta["tdi_burn"]["planned_dv_m_s"]))
        )
    if "capture_burn" in ksp_meta:
        kc = ksp_meta["capture_burn"]
        summary_rows.extend(
            [
                ("Тормозной импульс у Дюны Δv_DOI", "м/с", kd_matched.capture_delta_v_finite_m_s, float(kc["planned_dv_m_s"])),
                ("Расход топлива на DOI (Циолковский)", "кг", kd_matched.probe_fuel_used_kg, float(kc["fuel_used_kg"])),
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

    burns_df = _build_tsiolkovsky_burns_check(ksp_meta, dfs["ascent"])

    error_channels: list[ChannelError] = []

    # 1) Выведение по параболе: сравнение h(x) KSP с аналитической параболой и RK4 h(t)
    if dfs["ascent"] is not None and len(dfs["ascent"]) > 10:
        ka_df = dfs["ascent"].copy()
        t_k, x_k, h_k = _extract_ksp_downrange(ka_df)
        x_apo = max(float(x_k[-1]), 1.0)
        h_apo = max(float(h_k[-1]), 1.0)
        h_parab = np.array([parabolic_ascent_altitude(xi, x_apo, h_apo) for xi in x_k])
        error_channels.append(_compute_channel_error("Выведение: профиль параболы h(x)", "км", h_parab / 1000.0, h_k / 1000.0))

        m_df = ascent_model.telemetry
        t_common = min(float(t_k[-1]), float(m_df["time_s"].max()))
        mask = t_k <= t_common
        if np.sum(mask) > 5:
            h_mod = np.interp(t_k[mask], m_df["time_s"].to_numpy(), m_df["altitude_m"].to_numpy())
            error_channels.append(_compute_channel_error("Выведение: высота h(t) vs RK4", "км", h_mod / 1000.0, h_k[mask] / 1000.0))

    # 2) Межпланетный перелёт (r_sun и гелиоцентрическая скорость)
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
                error_channels.append(_compute_channel_error("Перелёт: скорость v(t)", "м/с", v_mod, v_ksp))

    # 3) Установившаяся орбита Дюны: прямая проверка уравнения вис-вива и RK4
    if dfs["duna_orbit"] is not None and len(dfs["duna_orbit"]) > 5:
        ko_df = dfs["duna_orbit"].copy()
        sma_d = float(ko_df["semi_major_axis_m"].median())
        r_vals = DUNA.radius_m + ko_df["altitude_m"].to_numpy(dtype=float)
        v_vis = np.array([vis_viva_speed(DUNA.mu, rv, sma_d) for rv in r_vals])
        v_ksp = ko_df["orbital_speed_m_s"].to_numpy(dtype=float)
        error_channels.append(_compute_channel_error("Орбита Дюны: скорость vs вис-вива", "м/с", v_vis, v_ksp))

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
    return summary_df, error_df, burns_df, dfs, kd_matched


def run_comparison(root_dir: Path) -> FullComparisonReport:
    """Выполняет полный расчёт и честное сопоставление Python ↔ KSP, сохраняя CSV-таблицы."""
    tbl_dir = root_dir / "output" / "tables"
    tel_dir = root_dir / "telemetry"
    tbl_dir.mkdir(parents=True, exist_ok=True)
    tel_dir.mkdir(parents=True, exist_ok=True)

    ascent_model = simulate_kerbin_ascent()
    kd_model = simulate_kerbin_duna()
    tsiolkovsky_df = compute_tsiolkovsky_stage_budget()
    nasa_orient_df = build_nasa_orientation_table()

    ascent_model.telemetry.to_csv(tel_dir / "model_kerbin_ascent.csv", index=False)

    meta_path = tel_dir / "ksp_mission_meta.json"
    ksp_meta: dict[str, Any] | None = None
    has_ksp = meta_path.exists()
    ksp_summary_df = None
    ksp_error_df = None
    burns_df = None
    ksp_dfs: dict[str, pd.DataFrame | None] = {"ascent": None, "transfer": None, "capture": None, "duna_orbit": None}

    duna_rp_m = 229_937.0
    duna_ra_m = 1_687_220.0
    duna_mass_kg = 906.56

    if has_ksp:
        ksp_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        ksp_summary_df, ksp_error_df, burns_df, ksp_dfs, kd_model = _compare_ksp_telemetry(
            root_dir, ascent_model, kd_model, ksp_meta
        )
        ksp_summary_df.to_csv(tbl_dir / "ksp_vs_model.csv", index=False)
        ksp_error_df.to_csv(tbl_dir / "ksp_error_metrics.csv", index=False)
        burns_df.to_csv(tbl_dir / "tsiolkovsky_burns_check.csv", index=False)
        if "duna_orbit" in ksp_meta:
            duna_rp_m = float(ksp_meta["duna_orbit"]["duna_periapsis_m"])
            duna_ra_m = float(ksp_meta["duna_orbit"]["duna_apoapsis_m"])
            duna_mass_kg = float(ksp_meta["duna_orbit"]["duna_final_mass_kg"])

    deorbit_model = simulate_duna_deorbit(
        initial_periapsis_m=duna_rp_m,
        initial_apoapsis_m=duna_ra_m,
        target_entry_alt_m=20_000.0,
        probe_mass_kg=duna_mass_kg,
    )
    deorbit_df = deorbit_parametric_table(
        initial_periapsis_m=duna_rp_m,
        initial_apoapsis_m=duna_ra_m,
        probe_mass_kg=duna_mass_kg,
    )

    kd_model.transfer_df.to_csv(tel_dir / "model_kerbin_duna_transfer.csv", index=False)
    kd_model.capture_df.to_csv(tel_dir / "model_kerbin_duna_capture.csv", index=False)
    kd_model.target_orbit_df.to_csv(tel_dir / "model_duna_orbit.csv", index=False)
    deorbit_model.trajectory_df.to_csv(tel_dir / "model_duna_deorbit.csv", index=False)

    tsiolkovsky_df.to_csv(tbl_dir / "tsiolkovsky_budget.csv", index=False)
    deorbit_df.to_csv(tbl_dir / "duna_deorbit_table.csv", index=False)
    nasa_orient_df.to_csv(tbl_dir / "nasa_orientation.csv", index=False)

    # Удаляем старые неактуальные таблицы прямого сравнения с NASA, чтобы не было путаницы
    for stale in ("nasa_vs_model.csv", "similarity_table.csv"):
        p_stale = tbl_dir / stale
        if p_stale.exists():
            p_stale.unlink()

    return FullComparisonReport(
        ascent_model=ascent_model,
        kerbin_duna_model=kd_model,
        deorbit_model=deorbit_model,
        tsiolkovsky_budget_table=tsiolkovsky_df,
        deorbit_table=deorbit_df,
        nasa_orientation_table=nasa_orient_df,
        has_ksp=has_ksp,
        ksp_meta=ksp_meta,
        ksp_ascent_df=ksp_dfs["ascent"],
        ksp_transfer_df=ksp_dfs["transfer"],
        ksp_capture_df=ksp_dfs["capture"],
        ksp_duna_orbit_df=ksp_dfs["duna_orbit"],
        ksp_summary_table=ksp_summary_df,
        ksp_error_table=ksp_error_df,
        tsiolkovsky_burns_table=burns_df,
    )
