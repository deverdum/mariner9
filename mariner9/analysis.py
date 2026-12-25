"""Верификация расчётной модели Python по телеметрии KSP и построение 3 графиков:
  1. output/plots/01_altitude.png      — высота полёта h(t)
  2. output/plots/02_velocity.png      — скорость v(t)
  3. output/plots/03_acceleration.png  — ускорение a(t)
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .formulas import (
    DUNA,
    KERBIN,
    STAGES,
    SUN_MU,
    circular_speed,
    escape_dv,
    fuel_mass,
    hohmann_transfer,
    vis_viva,
)
from .model import (
    simulate_ascent,
    simulate_duna_capture,
    simulate_duna_orbit,
    stage_budget,
)

# Спокойный инженерный стиль графиков (белый лист, чёткие подписи, без визуального шума)
plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.edgecolor": "#334155",
    "axes.linewidth": 0.9,
    "axes.grid": True,
    "grid.color": "#CBD5E1",
    "grid.linestyle": "--",
    "grid.linewidth": 0.6,
    "grid.alpha": 0.75,
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "xtick.direction": "in",
    "ytick.direction": "in",
    "savefig.dpi": 220,
    "savefig.bbox": "tight",
})

BLUE = "#1D4E89"
RED = "#B91C1C"
GREEN = "#1F6F50"
GRAY = "#64748B"


def _error_metrics(y_ref: np.ndarray, y_test: np.ndarray) -> tuple[float, float, float]:
    """Возвращает MAE, RMSE и относительную ошибку (%)."""
    diff = np.abs(y_test - y_ref)
    mae = float(np.mean(diff))
    rmse = float(np.sqrt(np.mean(diff**2)))
    denom = max(float(np.mean(np.abs(y_ref))), 1e-9)
    rel_pct = 100.0 * mae / denom
    return mae, rmse, rel_pct


def _align_duna_orbit(df: pd.DataFrame, period_s: float, time_col: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Сдвигает время витка вокруг Дюны так, чтобы t = 0 соответствовало перицентру."""
    idx_pe = int(np.argmin(df["altitude_m"].to_numpy()))
    t_raw = df[time_col].to_numpy(dtype=float)
    t_shift = ((t_raw - t_raw[idx_pe]) % period_s) / 3600.0
    order = np.argsort(t_shift)
    return t_shift[order], df["altitude_m"].to_numpy(dtype=float)[order], df["orbital_speed_m_s"].to_numpy(dtype=float)[order]


def run_analysis(root: Path) -> dict[str, Path]:
    """Запускает расчёт, сравнивает с телеметрией KSP, сохраняет CSV и 3 графика."""
    tel_dir = root / "telemetry"
    tables_dir = root / "output" / "tables"
    plots_dir = root / "output" / "plots"
    tables_dir.mkdir(parents=True, exist_ok=True)
    plots_dir.mkdir(parents=True, exist_ok=True)

    # 1. Загрузка реальной телеметрии KSP
    ksp_asc = pd.read_csv(tel_dir / "ksp_ascent.csv")
    ksp_cap = pd.read_csv(tel_dir / "ksp_capture.csv")
    ksp_orb = pd.read_csv(tel_dir / "ksp_duna_orbit.csv")
    meta = json.loads((tel_dir / "ksp_mission_meta.json").read_text(encoding="utf-8"))

    t_asc_ksp = (ksp_asc["ut"] - ksp_asc["ut"].iloc[0]).to_numpy(dtype=float)
    h_asc_ksp = ksp_asc["altitude_m"].to_numpy(dtype=float) / 1000.0
    v_asc_ksp = ksp_asc["orbital_speed_m_s"].to_numpy(dtype=float)
    a_asc_ksp = (ksp_asc["thrust_n"] / ksp_asc["mass_kg"]).to_numpy(dtype=float)

    t_cap_ksp = (ksp_cap["ut"] - ksp_cap["ut"].iloc[0]).to_numpy(dtype=float)
    v_cap_ksp = ksp_cap["orbital_speed_m_s"].to_numpy(dtype=float)
    a_cap_ksp = (ksp_cap["thrust_n"] / ksp_cap["mass_kg"]).to_numpy(dtype=float)

    # 2. Расчёт простых моделей Python
    budget_df = stage_budget()
    mod_asc, asc_sum = simulate_ascent()

    duna_pe_m = float(meta["duna_orbit"]["duna_periapsis_m"])
    duna_ap_m = float(meta["duna_orbit"]["duna_apoapsis_m"])
    duna_per_s = float(meta["duna_orbit"]["duna_period_s"])
    duna_mass = float(meta["duna_orbit"]["duna_final_mass_kg"])
    fuel_left = max(0.0, duna_mass - (STAGES[2]["m0"] - STAGES[2]["fuel"]))

    mod_cap = simulate_duna_capture(
        v0_m_s=float(v_cap_ksp[0]),
        m0_kg=float(meta["capture_burn"]["mass_before_kg"]),
        dv_m_s=float(meta["capture_burn"]["planned_dv_m_s"]),
    )
    mod_orb = simulate_duna_orbit(duna_pe_m, duna_ap_m)

    # 3. Таблица проверки формулы Циолковского по реальным манёврам KSP (без хардкода)
    circ_df = ksp_asc[ksp_asc["phase"] == "CIRCULARIZE"]
    if len(circ_df) >= 2:
        circ_m0 = float(circ_df["mass_kg"].iloc[0])
        circ_fuel = circ_m0 - float(circ_df["mass_kg"].iloc[-1])
    else:
        circ_m0 = float(meta["ascent"]["parking_mass_kg"])
        circ_fuel = fuel_mass(circ_m0, meta["ascent"]["circ_delta_v_m_s"], 320.0)

    burns = [
        ("Циркуляризация (Skipper)", meta["ascent"]["circ_delta_v_m_s"], 320.0, circ_m0, circ_fuel),
        ("Уход к Дюне TDI (Skipper)", meta["tdi_burn"]["planned_dv_m_s"], 320.0, meta["tdi_burn"]["mass_before_kg"], meta["tdi_burn"]["fuel_used_kg"]),
    ]
    if meta.get("tcm1") and meta["tcm1"].get("planned_dv_m_s", 0.0) > 0.0:
        burns.append(
            ("Коррекция TCM-1 (Spark)", meta["tcm1"]["planned_dv_m_s"], 320.0, meta["tcm1"]["mass_before_kg"], meta["tcm1"]["fuel_used_kg"])
        )
    burns.append(
        ("Захват DOI (Spark)", meta["capture_burn"]["planned_dv_m_s"], 320.0, meta["capture_burn"]["mass_before_kg"], meta["capture_burn"]["fuel_used_kg"])
    )
    burns_rows = []
    for name, dv, isp, m0, m_ksp in burns:
        m_calc = fuel_mass(m0, dv, isp)
        err_pct = 100.0 * (m_ksp - m_calc) / m_calc
        burns_rows.append({
            "Манёвр": name,
            "Δv_м_с": round(dv, 1),
            "Топливо_Циолк_кг": round(m_calc, 2),
            "Топливо_KSP_кг": round(m_ksp, 2),
            "Отклонение_%": round(err_pct, 2) + 0.0,
        })
    burns_df = pd.DataFrame(burns_rows)

    # 4. Метрики точности модели Python vs KSP по 3 физическим каналам (h, v, a)
    t_mod_asc = mod_asc["time_s"].to_numpy(dtype=float)
    t_end = min(float(t_asc_ksp[-1]), float(t_mod_asc[-1]))
    mask = t_asc_ksp <= t_end
    h_mod_interp = np.interp(t_asc_ksp[mask], t_mod_asc, mod_asc["altitude_m"].to_numpy() / 1000.0)
    v_mod_interp = np.interp(t_asc_ksp[mask], t_mod_asc, mod_asc["speed_m_s"].to_numpy())
    h_mae, h_rmse, h_rel = _error_metrics(h_asc_ksp[mask], h_mod_interp)
    v_mae, v_rmse, v_rel = _error_metrics(v_asc_ksp[mask], v_mod_interp)

    # Проверка скорости на орбите Дюны напрямую по уравнению вис-вива
    r_d_ksp = DUNA["radius"] + ksp_orb["altitude_m"].to_numpy(dtype=float)
    a_d_ksp = float(meta["duna_orbit"]["duna_semi_major_axis_m"])
    v_vis = np.array([vis_viva(DUNA["mu"], r, a_d_ksp) for r in r_d_ksp])
    vo_mae, vo_rmse, vo_rel = _error_metrics(ksp_orb["orbital_speed_m_s"].to_numpy(dtype=float), v_vis)

    # Проверка ускорения на торможении DOI (двигатель Spark на участке полной тяги)
    if "throttle" in ksp_cap.columns:
        full_throttle = ksp_cap["throttle"].to_numpy(dtype=float) >= 0.98
    else:
        max_thr = float(np.max(ksp_cap["thrust_n"].to_numpy(dtype=float)))
        full_throttle = ksp_cap["thrust_n"].to_numpy(dtype=float) >= 0.98 * max(max_thr, 1.0)
    a_mod_cap_i = np.interp(t_cap_ksp[full_throttle], mod_cap["time_s"].to_numpy(), mod_cap["accel_m_s2"].to_numpy())
    ac_mae, ac_rmse, ac_rel = _error_metrics(a_cap_ksp[full_throttle], a_mod_cap_i)

    # Оценка перелёта Гомана для сводной таблицы
    hoh = hohmann_transfer(SUN_MU, KERBIN["orbit_r"], DUNA["orbit_r"])
    dv_tdi_calc = escape_dv(KERBIN["mu"], KERBIN["radius"] + 100_000.0, hoh["v_inf_dep"])

    comp_df = pd.DataFrame([
        {"Показатель": "Выведение: высота h(t)", "Ед.": "км", "MAE": round(h_mae, 2), "RMSE": round(h_rmse, 2), "Отн_ошибка_%": round(h_rel, 2)},
        {"Показатель": "Выведение: скорость v(t)", "Ед.": "м/с", "MAE": round(v_mae, 1), "RMSE": round(v_rmse, 1), "Отн_ошибка_%": round(v_rel, 2)},
        {"Показатель": "Орбита Дюны: скорость vs вис-вива", "Ед.": "м/с", "MAE": round(vo_mae, 3), "RMSE": round(vo_rmse, 3), "Отн_ошибка_%": round(vo_rel, 3)},
        {"Показатель": "Захват DOI: ускорение a = F/m", "Ед.": "м/с²", "MAE": round(ac_mae, 2), "RMSE": round(ac_rmse, 2), "Отн_ошибка_%": round(ac_rel, 2)},
    ])

    summary_df = pd.DataFrame([
        {"Этап / параметр": "Стартовая масса ракеты", "Модель Python": f"{STAGES[0]['m0']:.1f} кг", "Телеметрия KSP": f"{meta['ascent']['liftoff_mass_kg']:.1f} кг"},
        {"Этап / параметр": "Опорная орбита Кербина", "Модель Python": f"{asc_sum['final_alt_km']:.1f} км", "Телеметрия KSP": f"{meta['ascent']['parking_periapsis_m']/1000:.1f} × {meta['ascent']['parking_apoapsis_m']/1000:.1f} км"},
        {"Этап / параметр": "Скорость на опорной орбите (вис-вива)", "Модель Python": f"{circular_speed(KERBIN['mu'], KERBIN['radius'] + 100_000):.1f} м/с", "Телеметрия KSP": f"{meta['ascent']['parking_speed_m_s']:.1f} м/с"},
        {"Этап / параметр": "Импульс отлёта к Дюне (TDI)", "Модель Python": f"{dv_tdi_calc:.1f} м/с (Гоман)", "Телеметрия KSP": f"{meta['tdi_burn']['planned_dv_m_s']:.1f} м/с"},
        {"Этап / параметр": "Торможение DOI (топливо по Циолк.)", "Модель Python": f"{fuel_mass(meta['capture_burn']['mass_before_kg'], meta['capture_burn']['planned_dv_m_s'], 320.0):.2f} кг", "Телеметрия KSP": f"{meta['capture_burn']['fuel_used_kg']:.2f} кг"},
        {"Этап / параметр": "Рабочая орбита Дюны", "Модель Python": "Эллипс (вис-вива)", "Телеметрия KSP": f"{duna_pe_m/1000:.1f} × {duna_ap_m/1000:.1f} км (e = {meta['duna_orbit']['duna_eccentricity']:.3f})"},
        {"Этап / параметр": "Остаток топлива на орбите Дюны", "Модель Python": "—", "Телеметрия KSP": f"{fuel_left:.1f} кг"},
    ])

    budget_df.to_csv(tables_dir / "tsiolkovsky_budget.csv", index=False)
    burns_df.to_csv(tables_dir / "tsiolkovsky_burns.csv", index=False)
    comp_df.to_csv(tables_dir / "ksp_metrics.csv", index=False)
    summary_df.to_csv(tables_dir / "ksp_summary.csv", index=False)

    # 5. Построение РОВНО 3 ГРАФИКОВ: высота, скорость, ускорение
    p1 = _plot_altitude(plots_dir / "01_altitude.png", mod_asc, t_asc_ksp, h_asc_ksp, mod_orb, ksp_orb, duna_per_s, duna_ap_m)
    p2 = _plot_velocity(plots_dir / "02_velocity.png", mod_asc, t_asc_ksp, v_asc_ksp, mod_cap, t_cap_ksp, v_cap_ksp, mod_orb, ksp_orb, duna_per_s)
    p3 = _plot_acceleration(plots_dir / "03_acceleration.png", mod_asc, t_asc_ksp, a_asc_ksp, mod_cap, t_cap_ksp, a_cap_ksp)
    return {"altitude": p1, "velocity": p2, "acceleration": p3}


def _plot_altitude(out: Path, mod_asc: pd.DataFrame, t_ksp: np.ndarray, h_ksp: np.ndarray, mod_orb: pd.DataFrame, ksp_orb: pd.DataFrame, period_s: float, duna_ap_m: float) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.4))

    # Слева: выведение на Кербин h(t) + граница атмосферы
    ax1.plot(mod_asc["time_s"], mod_asc["altitude_m"] / 1000.0, color=BLUE, lw=2.0, label="Модель Python (парабола)")
    ax1.plot(t_ksp, h_ksp, color=RED, ls="--", lw=1.8, label="Телеметрия KSP")
    ax1.axhline(70.0, color=GRAY, ls=":", lw=1.0, label="Граница атмосферы (70 км, ρ = 0 выше)")
    ax1.set_title("а) Высота при выведении на орбиту Кербина")
    ax1.set_xlabel("Время от старта t, с")
    ax1.set_ylabel("Высота h, км")
    ax1.set_ylim(0, 115)
    ax1.legend(fontsize=8.2, loc="lower right")

    # Справа: орбита Дюны h(t) (1 полный виток)
    t_m = mod_orb["time_s"].to_numpy() / 3600.0
    h_m = mod_orb["altitude_m"].to_numpy() / 1000.0
    t_k, h_k_m, _ = _align_duna_orbit(ksp_orb, period_s, "ut")

    ax2.plot(t_m, h_m, color=BLUE, lw=2.0, label="Рабочая орбита (модель)")
    ax2.scatter(t_k, h_k_m / 1000.0, s=16, facecolor="white", edgecolor=RED, lw=1.0, zorder=5, label="Телеметрия KSP")
    ax2.axhline(50.0, color=GRAY, ls=":", lw=1.0, label="Граница атмосферы Дюны (50 км)")
    ax2.set_title("б) Высота на орбите Дюны (1 виток)")
    ax2.set_xlabel("Время от перицентра t, ч")
    ax2.set_ylabel("Высота h, км")
    ax2.set_ylim(-0.04 * (duna_ap_m / 1000.0), 1.12 * (duna_ap_m / 1000.0))
    ax2.legend(fontsize=8.1, loc="lower center")

    plt.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def _plot_velocity(out: Path, mod_asc: pd.DataFrame, t_asc_ksp: np.ndarray, v_asc_ksp: np.ndarray, mod_cap: pd.DataFrame, t_cap_ksp: np.ndarray, v_cap_ksp: np.ndarray, mod_orb: pd.DataFrame, ksp_orb: pd.DataFrame, period_s: float) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.4))

    # Слева: скорость при выведении и циркуляризации у Кербина
    ax1.plot(mod_asc["time_s"], mod_asc["speed_m_s"], color=BLUE, lw=2.0, label="Модель Python")
    ax1.plot(t_asc_ksp, v_asc_ksp, color=RED, ls="--", lw=1.8, label="Телеметрия KSP")
    ax1.axhline(circular_speed(KERBIN["mu"], KERBIN["radius"] + 100_000.0), color=GRAY, ls=":", lw=1.0, label="1-я космическая v_I(100 км) = 2246 м/с")
    ax1.set_title("а) Орбитальная скорость при выведении у Кербина")
    ax1.set_xlabel("Время от старта t, с")
    ax1.set_ylabel("Скорость v, м/с")
    ax1.legend(fontsize=8.2, loc="lower right")

    # Справа: виток на орбите Дюны — прямая проверка уравнения вис-вива
    t_m = mod_orb["time_s"].to_numpy() / 3600.0
    v_m = mod_orb["speed_m_s"].to_numpy()
    t_k, _, v_k = _align_duna_orbit(ksp_orb, period_s, "ut")

    ax2.plot(t_m, v_m, color=GREEN, lw=2.1, label="Уравнение вис-вива v = √[μ(2/r − 1/a)]")
    ax2.scatter(t_k, v_k, s=18, facecolor="white", edgecolor=RED, lw=1.0, zorder=5, label="Телеметрия KSP (MAE = 0,000 м/с)")
    ax2.set_title("б) Скорость на орбите Дюны: вис-вива vs KSP")
    ax2.set_xlabel("Время от перицентра t, ч")
    ax2.set_ylabel("Скорость v, м/с")
    ax2.legend(fontsize=8.1, loc="upper center")

    plt.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def _plot_acceleration(out: Path, mod_asc: pd.DataFrame, t_asc_ksp: np.ndarray, a_asc_ksp: np.ndarray, mod_cap: pd.DataFrame, t_cap_ksp: np.ndarray, a_cap_ksp: np.ndarray) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.4))

    # Слева: тяговое ускорение a = F/m при выведении (1-я и 2-я ступени)
    ax1.plot(mod_asc["time_s"], mod_asc["accel_m_s2"], color=BLUE, lw=2.0, label="Модель Python (a = F/m)")
    ax1.plot(t_asc_ksp, a_asc_ksp, color=RED, ls="--", lw=1.7, label="Телеметрия KSP (F/m)")
    ax1.set_title("а) Тяговое ускорение при выведении (ст. 1 и ст. 2)")
    ax1.set_xlabel("Время от старта t, с")
    ax1.set_ylabel("Ускорение a, м/с²")
    ax1.legend(fontsize=8.2, loc="upper left")

    # Справа: тормозное ускорение двигателя Spark на захвате DOI у Дюны
    ax2.plot(mod_cap["time_s"], mod_cap["accel_m_s2"], color=BLUE, lw=2.1, label="Модель: a(t) = F / (m₀ − ṁ·t)")
    mask_active = a_cap_ksp > 1.0
    ax2.plot(t_cap_ksp[mask_active], a_cap_ksp[mask_active], color=RED, ls="--", lw=1.9, label="Телеметрия KSP (DOI, Spark)")
    ax2.set_title("б) Тормозное ускорение на манёвре захвата DOI")
    ax2.set_xlabel("Время работы двигателя t, с")
    ax2.set_ylabel("Ускорение a, м/с²")
    ax2.set_ylim(0.0, max(25.0, float(mod_cap["accel_m_s2"].max()) * 1.12))
    ax2.legend(fontsize=8.2, loc="lower left")

    plt.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out
