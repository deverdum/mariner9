"""Построение инженерных схем и научных графиков для отчёта и презентации «Маринер-9»."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np

from .compare import FullComparisonReport
from .constants import AU_M, DUNA, EARTH, KERBIN, MARS, NASA_REF

plt.rcParams.update(
    {
        "figure.dpi": 160,
        "savefig.dpi": 240,
        "font.size": 9.8,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.8,
        "axes.grid": True,
        "grid.alpha": 0.32,
        "grid.linestyle": "--",
        "legend.framealpha": 0.92,
    }
)

NAVY = "#163A6B"
BLUE = "#1F5FA8"
ORANGE = "#E65100"
RED = "#C62828"
TEAL = "#00695C"
PURPLE = "#6A1B9A"
SLATE = "#37474F"


def draw_spacecraft_diagram(out_path: Path) -> Path:
    """Инженерная схема конструкции АМС «Маринер-9» (NASA 1971) и модели `Mariner-9.craft` (KSP)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 6.4), dpi=220)
    fig.suptitle(
        "Конструкция АМС «Маринер-9» (1971) и её виртуальный аналог в Kerbal Space Program",
        fontsize=13,
        fontweight="bold",
        color=NAVY,
    )

    # --- Левая панель: реальная АМС NASA Mariner 9 ---
    ax1.set_xlim(-5.2, 5.2)
    ax1.set_ylim(-3.8, 4.4)
    ax1.axis("off")
    ax1.set_title("АМС NASA «Маринер-9» (m₀ = 997,9 кг, сухая 558,8 кг)", fontsize=11, color=NAVY, pad=6)

    # 4 солнечные панели (крест 6.89 м)
    panel_coords = [
        (-4.3, -0.32, 3.2, 0.64),
        (1.1, -0.32, 3.2, 0.64),
        (-0.32, 1.05, 0.64, 2.35),
        (-0.32, -3.15, 0.64, 2.15),
    ]
    for x, y, w, h in panel_coords:
        ax1.add_patch(patches.Rectangle((x, y), w, h, facecolor="#1565C0", edgecolor="#0D47A1", lw=1.4))
        # Ячейки
        if w > h:
            for xi in np.linspace(x + 0.4, x + w - 0.4, 5):
                ax1.plot([xi, xi], [y, y + h], color="#90CAF9", lw=0.7)
        else:
            for yi in np.linspace(y + 0.35, y + h - 0.35, 4):
                ax1.plot([x, x + w], [yi, yi], color="#90CAF9", lw=0.7)

    # Восьмиугольный магниевый корпус
    octo = patches.RegularPolygon((0, 0), numVertices=8, radius=1.08, facecolor="#CFD8DC", edgecolor="#263238", lw=2.0, zorder=4)
    ax1.add_patch(octo)
    ax1.text(0, 0, "Корпус\n8-гран.\nØ 1,38 м", ha="center", va="center", fontsize=8.5, fontweight="bold", color="#263238", zorder=5)

    # Антенна HGA (тарелка сбоку сверху)
    dish = patches.Wedge((0.75, 0.85), 0.72, 15, 130, facecolor="#ECEFF1", edgecolor="#37474F", lw=1.5, zorder=5)
    ax1.add_patch(dish)
    # Маршевый двигатель 1334 Н (в центре/сверху)
    nozzle = patches.Polygon([(-0.22, -1.05), (0.22, -1.05), (0.34, -1.55), (-0.34, -1.55)], facecolor="#546E7A", edgecolor="#263238", lw=1.4, zorder=5)
    ax1.add_patch(nozzle)
    # Сканирующая платформа (ТВ камеры + ИК/УФ спектрометры)
    plat = patches.Rectangle((-0.95, -1.25), 0.55, 0.42, facecolor="#FFB300", edgecolor="#E65100", lw=1.3, zorder=5)
    ax1.add_patch(plat)

    callouts_nasa = [
        ((2.6, 0.35), (2.3, 1.85), "4 панели СБ (размах 6,89 м)\n800 Вт у Земли / 500 Вт у Марса"),
        ((0.95, 1.45), (1.75, 3.65), "Параболическая антенна HGA\nØ 1,0 м (S-диапазон)"),
        ((-0.8, -1.15), (-4.9, -2.55), "Сканирующая платформа:\n2 ТВ-камеры, IRIS, IRR, UVS"),
        ((0.32, -1.35), (1.5, -2.55), "Маршевая ДУ: 1334,5 Н (300 lbf)\nN₂O₄/MMH, I_уд ≈ 286 с, топл. 439 кг"),
        ((-3.2, 0.35), (-4.9, 2.75), "РН: Atlas SLV-3C / Centaur D\nЗапуск: 30 мая 1971 г."),
    ]
    for p_from, p_to, txt in callouts_nasa:
        ax1.annotate(
            txt,
            xy=p_from,
            xytext=p_to,
            fontsize=8.3,
            color="#1A237E",
            va="center",
            arrowprops=dict(arrowstyle="->", color="#546E7A", lw=1.0),
        )

    # --- Правая панель: 3-ступенчатая ракета Mariner-9.craft (KSP 1.12.5) ---
    ax2.set_xlim(-4.8, 7.8)
    ax2.set_ylim(-0.6, 10.6)
    ax2.axis("off")
    ax2.set_title("Модель Mariner-9.craft в KSP (21 деталь stock, m₀ = 63,4 т)", fontsize=11, color=NAVY, pad=6)

    # 1-я ступень (Jumbo-64 + Vector)
    ax2.add_patch(patches.Rectangle((-0.65, 0.9), 1.30, 3.0, facecolor="#E65100", edgecolor="#263238", lw=1.6))
    ax2.text(0.0, 2.4, "Ступень 1\nJumbo-64\n32 т топл.", ha="center", va="center", fontsize=8.2, color="white", fontweight="bold")
    ax2.add_patch(patches.Polygon([(-0.35, 0.9), (0.35, 0.9), (0.48, 0.25), (-0.48, 0.25)], facecolor="#455A64", edgecolor="#263238", lw=1.5))
    # Стартовые опоры
    for sx in (-1.25, 0.85):
        ax2.add_patch(patches.Rectangle((sx, 0.1), 0.40, 0.65, facecolor="#B71C1C", edgecolor="#263238", lw=1.1))

    # Разделитель 1/2
    ax2.add_patch(patches.Rectangle((-0.65, 3.9), 1.30, 0.22, facecolor="#90A4AE", edgecolor="#263238", lw=1.2))

    # 2-я ступень (X200-32 + Skipper)
    ax2.add_patch(patches.Polygon([(-0.38, 4.7), (0.38, 4.7), (0.52, 4.12), (-0.52, 4.12)], facecolor="#546E7A", edgecolor="#263238", lw=1.4))
    ax2.add_patch(patches.Rectangle((-0.65, 4.7), 1.30, 1.95, facecolor="#ECEFF1", edgecolor="#263238", lw=1.6))
    ax2.text(0.0, 5.68, "Ступень 2\nX200-32\n16 т топл.", ha="center", va="center", fontsize=8.1, color="#263238", fontweight="bold")

    # Обтекатель AE-FF2 (пунктирный контур поверх АМС)
    fairing_poly = patches.Polygon(
        [(-0.68, 6.65), (0.68, 6.65), (0.68, 8.75), (0.30, 9.75), (0.0, 10.1), (-0.30, 9.75), (-0.68, 8.75)],
        facecolor="#E3F2FD",
        edgecolor="#1565C0",
        linestyle="--",
        lw=1.4,
        alpha=0.45,
    )
    ax2.add_patch(fairing_poly)

    # АМС Маринер-9 внутри обтекателя
    ax2.add_patch(patches.Polygon([(-0.18, 7.25), (0.18, 7.25), (0.24, 6.95), (-0.24, 6.95)], facecolor="#546E7A", edgecolor="#263238", lw=1.2))
    ax2.add_patch(patches.Rectangle((-0.38, 7.25), 0.76, 0.55, facecolor="#CFD8DC", edgecolor="#263238", lw=1.3))
    ax2.add_patch(patches.RegularPolygon((0.0, 8.12), numVertices=8, radius=0.35, facecolor="#90A4AE", edgecolor="#263238", lw=1.4))
    # Раскрытые солнечные панели (пунктир — положение в космосе)
    for sx in (-2.05, 0.42):
        ax2.add_patch(patches.Rectangle((sx, 7.98), 1.63, 0.28, facecolor="#1565C0", edgecolor="#0D47A1", lw=1.0, alpha=0.85))
    # Антенна RA-15
    ax2.add_patch(patches.Wedge((0.0, 8.65), 0.42, 20, 160, facecolor="#FFFFFF", edgecolor="#263238", lw=1.3))

    callouts_ksp = [
        ((0.35, 9.15), (2.35, 9.65), "Антенна RA-15 (300 кг) + 2×Z-200\nСвязь с Кербином на орбите Дюны"),
        ((2.05, 8.12), (2.35, 8.20), "АМС «Маринер-9» (1182,5 кг):\nOKTO + 4×OX-4L + FL-T100 (500 кг)\nЖРД Spark (20 кН, I_уд=320 с, Δv=1725 м/с)"),
        ((0.68, 7.05), (2.35, 6.80), "Обтекатель AE-FF2 (сброс > 60 км)\n+ разделитель TS-25"),
        ((0.68, 5.65), (2.35, 5.45), "Ступень 2 (аналог Centaur D):\nRE-I5 «Skipper» (650 кН, I_уд=320 с)\nДовыведение + импульс TDI"),
        ((0.68, 2.35), (2.35, 2.35), "Ступень 1 (аналог Atlas SLV-3C):\nS3 KS-25 «Vector» (1000 кН, I_уд=315 с)\nTWR ≈ 1,51; суммарный Δv ≈ 7,66 км/с"),
        ((-1.25, 0.42), (-4.6, 0.65), "4 × стартовые опоры\nTT18-A (сброс при старте)"),
    ]
    for p_from, p_to, txt in callouts_ksp:
        ax2.annotate(
            txt,
            xy=p_from,
            xytext=p_to,
            fontsize=8.2,
            color="#1A237E",
            va="center",
            arrowprops=dict(arrowstyle="->", color="#546E7A", lw=1.0),
        )

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def draw_mission_profile_diagram(out_path: Path) -> Path:
    """Блок-схема этапов полёта и сопряжённых конических сечений (Patched Conics)."""
    fig, ax = plt.subplots(figsize=(12.6, 5.2), dpi=220)
    ax.set_xlim(0, 12.6)
    ax.set_ylim(0, 5.4)
    ax.axis("off")

    ax.text(
        6.3,
        5.05,
        "Схема полёта АМС «Маринер-9» и архитектура сопряжённых конических сечений (Patched Conics)",
        ha="center",
        va="center",
        fontsize=12.5,
        fontweight="bold",
        color=NAVY,
    )

    stages = [
        (0.3, 2.8, 1.9, 1.65, BLUE, "1. Выведение", "Старт с Кербина/Земли\nГрав. разворот\nОпорная орбита\n100 км / 185 км"),
        (2.5, 2.8, 1.95, 1.65, ORANGE, "2. Отлёт (TDI/TMI)", "Окно Ламберта/Гомана\nУгол эжекции β\nГипербол. избыток v∞₁\nΔv ≈ 1043 / 3645 м/с"),
        (4.75, 2.8, 2.05, 1.65, TEAL, "3. Перелёт + TCM-1", "Отделение АМС + СБ\nГелиоц. дуга (RK4)\nКоррекция курса TCM-1\n67,5 сут / 167,1 сут"),
        (7.1, 2.8, 2.05, 1.65, RED, "4. Захват (DOI/MOI)", "Вход в SOI Дюны/Марса\nРетроград. импульс\nу перицентра (RK4)\nΔv ≈ 415 / 1514 м/с"),
        (9.45, 2.8, 2.85, 1.65, PURPLE, "5. Орбита и верификация", "Эллипт. орбита e ≈ 0,633\n130×1680 км / 1398×17916 км\nТелеметрия KSP ↔ Python RK4\n↔ данные NASA 1971"),
    ]

    for x, y, w, h, col, title, body in stages:
        box = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.06", facecolor="#FFFFFF", edgecolor=col, lw=2.0
        )
        ax.add_patch(box)
        bar = patches.Rectangle((x, y + h - 0.36), w, 0.36, facecolor=col, edgecolor=col)
        ax.add_patch(bar)
        ax.text(x + w / 2, y + h - 0.18, title, ha="center", va="center", color="white", fontsize=8.8, fontweight="bold")
        ax.text(x + w / 2, y + (h - 0.36) / 2, body, ha="center", va="center", color="#1E293B", fontsize=8.1)

    for x_arr in (2.23, 4.48, 6.83, 9.18):
        ax.annotate("", xy=(x_arr + 0.25, 3.62), xytext=(x_arr, 3.62), arrowprops=dict(arrowstyle="-|>,head_width=0.25,head_length=0.35", color=NAVY, lw=2.0))

    # Нижняя панель — единый расчётный контур
    lower = patches.FancyBboxPatch((0.3, 0.35), 12.0, 1.95, boxstyle="round,pad=0.06", facecolor="#F1F5F9", edgecolor=NAVY, lw=1.6)
    ax.add_patch(lower)
    ax.text(6.3, 2.02, "Единый вычислительный и экспериментальный контур проекта", ha="center", va="center", fontsize=10.2, fontweight="bold", color=NAVY)

    sub_boxes = [
        (0.55, 0.55, 3.6, 1.2, BLUE, "Математическая модель (Python)", "ОДУ переменной массы (RK4)\nРешатель Ламберта + Кеплер\nЗемля–Марс 1971 и Кербин–Дюна"),
        (4.5, 0.55, 3.6, 1.2, ORANGE, "Симуляция KSP 1.12.5 + kRPC", "Модель Mariner-9.craft (21 дет.)\nАвтопилот + запись CSV телеметрии\nСкриншоты и запись видео полёта"),
        (8.45, 0.55, 3.6, 1.2, TEAL, "Верификация и подобие", "Погрешности MAE / MaxAE / RMSE\nКритерии подобия a₂/a₁, r_p/R, e\nОтчёт DOCX + Презентация PPTX"),
    ]
    for x, y, w, h, col, title, body in sub_boxes:
        b = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04", facecolor="white", edgecolor=col, lw=1.5)
        ax.add_patch(b)
        ax.text(x + w / 2, y + h - 0.22, title, ha="center", va="center", fontsize=8.6, fontweight="bold", color=col)
        ax.text(x + w / 2, y + 0.45, body, ha="center", va="center", fontsize=8.0, color="#1E293B")

    for xa in (4.18, 8.13):
        ax.annotate("", xy=(xa + 0.30, 1.15), xytext=(xa, 1.15), arrowprops=dict(arrowstyle="<->", color=SLATE, lw=1.6))

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def _plot_full_orbit_circle(ax, r_m: float, ecc: float, argp_deg: float, lan_deg: float, scale: float, color: str, label: str) -> None:
    th = np.linspace(0.0, 2.0 * np.pi, 360)
    r = r_m * (1.0 - ecc**2) / (1.0 + ecc * np.cos(th))
    rot = math.radians(argp_deg + lan_deg)
    x = r * np.cos(th + rot) / scale
    y = r * np.sin(th + rot) / scale
    ax.plot(x, y, color=color, lw=1.2, ls="--", alpha=0.7, label=label)


def plot_earth_mars_1971(report: FullComparisonReport, out_path: Path) -> Path:
    """График расчётной траектории исторической миссии NASA Mariner 9 (Земля → Марс, 1971)."""
    em = report.earth_mars_model
    tr = em.transfer_df
    cap = em.capture_df

    fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.6))
    fig.suptitle(
        f"Математическая модель NASA «Маринер-9» (Земля → Марс, 30.05–14.11.1971, {em.transfer_time_days:.1f} сут)",
        fontsize=12.8,
        fontweight="bold",
        color=NAVY,
    )

    # 1. Гелиоцентрическая траектория (в а.е.)
    ax = axes[0, 0]
    _plot_full_orbit_circle(ax, EARTH.semi_major_axis_m, EARTH.eccentricity, EARTH.arg_periapsis_deg, EARTH.lan_deg, AU_M, BLUE, "Орбита Земли")
    _plot_full_orbit_circle(ax, MARS.semi_major_axis_m, MARS.eccentricity, MARS.arg_periapsis_deg, MARS.lan_deg, AU_M, RED, "Орбита Марса")
    ax.scatter([0], [0], color="#F9A825", edgecolor="#E65100", s=110, zorder=5, label="Солнце")
    ax.plot(tr["x_m"] / AU_M, tr["y_m"] / AU_M, color=TEAL, lw=2.3, label="Траектория Маринер-9 (RK4)")
    ax.scatter([tr["x_m"].iloc[0] / AU_M], [tr["y_m"].iloc[0] / AU_M], color=BLUE, s=65, edgecolor="black", zorder=6, label="Старт (30.05.1971)")
    ax.scatter([tr["x_m"].iloc[-1] / AU_M], [tr["y_m"].iloc[-1] / AU_M], color=RED, s=65, edgecolor="black", zorder=6, label="Захват у Марса (14.11.1971)")
    ax.set_aspect("equal", "box")
    ax.set_title("Гелиоцентрическая траектория (эклиптика, а.е.)")
    ax.set_xlabel("X, а.е.")
    ax.set_ylabel("Y, а.е.")
    ax.legend(fontsize=7.6, loc="upper left")

    # 2. Расстояния до Солнца, Земли и Марса
    ax = axes[0, 1]
    ax.plot(tr["day"], tr["r_sun_m"] / AU_M, color=ORANGE, lw=2.0, label="До Солнца r_⊙(t)")
    ax.plot(tr["day"], tr["dist_origin_m"] / AU_M, color=BLUE, lw=1.7, ls="--", label="До Земли")
    ax.plot(tr["day"], tr["dist_target_m"] / AU_M, color=RED, lw=1.8, ls="-.", label="До Марса")
    ax.set_title("Расстояние АМС до Солнца, Земли и Марса")
    ax.set_xlabel("Время полёта, сут")
    ax.set_ylabel("Расстояние, а.е.")
    ax.legend(fontsize=8.3)

    # 3. Гелиоцентрическая скорость
    ax = axes[1, 0]
    ax.plot(tr["day"], tr["v_sun_m_s"] / 1000.0, color=NAVY, lw=2.1)
    ax.set_title(f"Гелиоцентрическая скорость (путь {em.heliocentric_path_km/1e6:.1f} млн км vs NASA 398 млн км)")
    ax.set_xlabel("Время полёта, сут")
    ax.set_ylabel("Скорость, км/с")

    # 4. Тормозной манёвр у Марса (MOI, ~15 минут)
    ax = axes[1, 1]
    ax.plot(cap["t_s"] / 60.0, cap["orbital_speed_m_s"] / 1000.0, color=RED, lw=2.1, label="Скорость v(t), км/с")
    ax2 = ax.twinx()
    ax2.plot(cap["t_s"] / 60.0, cap["mass_kg"], color=TEAL, lw=2.0, ls="--", label="Масса АМС m(t), кг")
    ax2.grid(False)
    ax.set_title(f"Торможение MOI у Марса (Δv={em.capture_delta_v_finite_m_s:.0f} м/с, t={em.capture_burn_duration_s:.0f} с)")
    ax.set_xlabel("Время от перицентра, мин")
    ax.set_ylabel("Скорость у Марса, км/с", color=RED)
    ax2.set_ylabel("Масса АМС, кг", color=TEAL)
    lines1, lbls1 = ax.get_legend_handles_labels()
    lines2, lbls2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, lbls1 + lbls2, fontsize=8.2, loc="upper right")

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_kerbin_duna_trajectory(report: FullComparisonReport, out_path: Path) -> Path:
    """Траектория перелёта Кербин → Дюна (Python RK4 + наложение реальных данных KSP)."""
    kd = report.kerbin_duna_model
    tr = kd.transfer_df
    cap = kd.capture_df
    scale = 1e9  # млн км (1e9 м = 1 млн км)

    fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.6))
    fig.suptitle(
        f"Миссия «Маринер-9» в системе Кербол (Кербин → Дюна, перелёт {kd.transfer_time_days:.1f} земн. сут)",
        fontsize=12.8,
        fontweight="bold",
        color=NAVY,
    )

    # 1. Гелиоцентрическая карта (Кербол, Кербин, Дюна, Python RK4 + KSP)
    ax = axes[0, 0]
    _plot_full_orbit_circle(ax, KERBIN.semi_major_axis_m, KERBIN.eccentricity, 0.0, 0.0, scale, BLUE, "Орбита Кербина")
    _plot_full_orbit_circle(ax, DUNA.semi_major_axis_m, DUNA.eccentricity, DUNA.arg_periapsis_deg, DUNA.lan_deg, scale, RED, "Орбита Дюны")
    ax.scatter([0], [0], color="#F9A825", edgecolor="#E65100", s=110, zorder=5, label="Кербол")
    ax.plot(tr["x_m"] / scale, tr["y_m"] / scale, color=TEAL, lw=2.3, label="Модель Python (RK4)")
    if report.ksp_transfer_df is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["sun_x_m", "sun_y_m"])
        if len(ks) > 1:
            ax.scatter(ks["sun_x_m"] / scale, ks["sun_y_m"] / scale, color=ORANGE, s=26, edgecolor="black", lw=0.5, zorder=6, label="Телеметрия KSP")
    ax.scatter([tr["x_m"].iloc[0] / scale], [tr["y_m"].iloc[0] / scale], color=BLUE, s=60, edgecolor="black", zorder=7)
    ax.scatter([tr["x_m"].iloc[-1] / scale], [tr["y_m"].iloc[-1] / scale], color=RED, s=60, edgecolor="black", zorder=7)
    ax.set_aspect("equal", "box")
    ax.set_title("Гелиоцентрическая траектория Кербин → Дюна")
    ax.set_xlabel("X, млн км")
    ax.set_ylabel("Y, млн км")
    ax.legend(fontsize=7.8, loc="lower right")

    # 2. Расстояние до Кербола r_⊙(t)
    ax = axes[0, 1]
    ax.plot(tr["day"], tr["r_sun_m"] / scale, color=BLUE, lw=2.1, label="Модель Python (RK4)")
    if report.ksp_transfer_df is not None and report.ksp_meta is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["sun_dist_m"])
        if len(ks) > 1:
            dep_ut = float(report.ksp_meta.get("tdi_burn", {}).get("burn_end_ut", ks["ut"].iloc[0]))
            ax.plot((ks["ut"] - dep_ut) / 86400.0, ks["sun_dist_m"] / scale, color=ORANGE, ls="--", marker="o", ms=3.5, lw=1.7, label="Телеметрия KSP")
    ax.set_title("Гелиоцентрическое расстояние r_⊙(t)")
    ax.set_xlabel("Время перелёта, земн. сут")
    ax.set_ylabel("Расстояние до Кербола, млн км")
    ax.legend(fontsize=8.4)

    # 3. Гелиоцентрическая скорость v(t)
    ax = axes[1, 0]
    ax.plot(tr["day"], tr["v_sun_m_s"] / 1000.0, color=NAVY, lw=2.1, label="Модель Python (RK4)")
    if report.ksp_transfer_df is not None and report.ksp_meta is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["orbital_speed_m_s"])
        if len(ks) > 1:
            dep_ut = float(report.ksp_meta.get("tdi_burn", {}).get("burn_end_ut", ks["ut"].iloc[0]))
            ax.plot((ks["ut"] - dep_ut) / 86400.0, ks["orbital_speed_m_s"] / 1000.0, color=ORANGE, ls="--", marker="o", ms=3.5, lw=1.7, label="Телеметрия KSP")
    ax.set_title("Гелиоцентрическая скорость в перелёте")
    ax.set_xlabel("Время перелёта, земн. сут")
    ax.set_ylabel("Скорость, км/с")
    ax.legend(fontsize=8.4)

    # 4. Тормозной манёвр у Дюны (DOI, двигатель 48-7S Spark)
    ax = axes[1, 1]
    ax.plot(cap["t_s"], cap["orbital_speed_m_s"], color=BLUE, lw=2.1, label="Скорость (Python RK4)")
    ax2 = ax.twinx()
    ax2.plot(cap["t_s"], cap["mass_kg"], color=TEAL, lw=1.9, ls="--", label="Масса АМС (Python RK4)")
    if report.ksp_capture_df is not None and len(report.ksp_capture_df) > 2:
        kc = report.ksp_capture_df.copy()
        t_mid = 0.5 * (float(kc["ut"].iloc[0]) + float(kc["ut"].iloc[-1]))
        ax.plot(kc["ut"] - t_mid, kc["orbital_speed_m_s"], color=ORANGE, lw=1.9, ls=":", label="Скорость (KSP)")
        ax2.plot(kc["ut"] - t_mid, kc["mass_kg"], color=RED, lw=1.7, ls="-.", label="Масса (KSP)")
    ax2.grid(False)
    ax.set_title(f"Торможение DOI у Дюны (Spark, Δv={kd.capture_delta_v_finite_m_s:.0f} м/с)")
    ax.set_xlabel("Время относительно середины импульса, с")
    ax.set_ylabel("Орбитальная скорость, м/с", color=BLUE)
    ax2.set_ylabel("Масса зонда, кг", color=TEAL)
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, fontsize=7.6, loc="upper right")

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_kerbin_ascent_comparison(report: FullComparisonReport, out_path: Path) -> Path:
    """График выведения `Mariner-9.craft` с Кербина на опорную орбиту (Python RK4 vs KSP)."""
    m_df = report.ascent_model.telemetry
    k_df = report.ksp_ascent_df

    fig, axes = plt.subplots(2, 2, figsize=(12.6, 8.2))
    title = "Выведение ракеты «Маринер-9» с Кербина: модель RK4 vs KSP" if k_df is not None else "Численная модель выведения «Маринер-9» с Кербина (RK4)"
    fig.suptitle(title, fontsize=12.8, fontweight="bold", color=NAVY)

    t_k = None
    if k_df is not None and len(k_df) > 2:
        t_k = k_df["ut"].to_numpy(dtype=float) - float(k_df["ut"].iloc[0])

    # 1. Высота h(t)
    ax = axes[0, 0]
    ax.plot(m_df["time_s"], m_df["altitude_m"] / 1000.0, color=BLUE, lw=2.1, label="Модель Python (RK4)")
    if k_df is not None and t_k is not None:
        ax.plot(t_k, k_df["altitude_m"] / 1000.0, color=ORANGE, ls="--", lw=1.9, label="Телеметрия KSP")
    ax.axhline(70.0, color=RED, ls=":", lw=1.1, label="Граница атмосферы (70 км)")
    ax.set_title("Высота полёта h(t)")
    ax.set_xlabel("Время от старта, с")
    ax.set_ylabel("Высота, км")
    ax.legend(fontsize=8.3)

    # 2. Орбитальная скорость v(t)
    ax = axes[0, 1]
    ax.plot(m_df["time_s"], m_df["orbital_speed_m_s"], color=BLUE, lw=2.1, label="Модель Python (RK4)")
    if k_df is not None and t_k is not None:
        ax.plot(t_k, k_df["orbital_speed_m_s"], color=ORANGE, ls="--", lw=1.9, label="Телеметрия KSP")
    ax.set_title("Орбитальная скорость v(t)")
    ax.set_xlabel("Время от старта, с")
    ax.set_ylabel("Скорость, м/с")
    ax.legend(fontsize=8.3)

    # 3. Масса ракеты m(t) по ступеням
    ax = axes[1, 0]
    ax.plot(m_df["time_s"], m_df["mass_kg"] / 1000.0, color=TEAL, lw=2.1, label="Модель Python (RK4)")
    if k_df is not None and t_k is not None:
        ax.plot(t_k, k_df["mass_kg"] / 1000.0, color=ORANGE, ls="--", lw=1.9, label="Телеметрия KSP")
    ax.set_title("Масса ракеты-носителя m(t) (ступень 1 → ступень 2)")
    ax.set_xlabel("Время от старта, с")
    ax.set_ylabel("Масса, т")
    ax.legend(fontsize=8.3)

    # 4. Тангаж / Профиль гравитационного разворота
    ax = axes[1, 1]
    ax.plot(m_df["time_s"], m_df["pitch_deg"], color=PURPLE, lw=2.1, label="Угол тангажа (Python)")
    if k_df is not None and t_k is not None and "pitch_deg" in k_df.columns:
        ax.plot(t_k, k_df["pitch_deg"], color=ORANGE, ls="--", lw=1.8, label="Угол тангажа (KSP)")
    ax.set_title("Профиль гравитационного разворота θ(t)")
    ax.set_xlabel("Время от старта, с")
    ax.set_ylabel("Тангаж над горизонтом, град")
    ax.legend(fontsize=8.3)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_duna_orbit_comparison(report: FullComparisonReport, out_path: Path) -> Path:
    """Сравнение установившейся орбиты вокруг Дюны (Python RK4 vs KSP) и масштабного подобия с Марсом."""
    kd = report.kerbin_duna_model
    em = report.earth_mars_model
    mo = kd.target_orbit_df
    ko = report.ksp_duna_orbit_df

    fig, axes = plt.subplots(1, 3, figsize=(14.2, 4.9))
    fig.suptitle(
        "Орбита АМС «Маринер-9» вокруг Дюны: верификация RK4/KSP и геометрическое подобие орбите у Марса",
        fontsize=12.0,
        fontweight="bold",
        color=NAVY,
    )

    # 1. Безразмерная геометрия орбит (в радиусах планеты R_пл!)
    ax = axes[0]
    th = np.linspace(0, 2 * np.pi, 360)
    # Планета единичного радиуса
    ax.fill(np.cos(th), np.sin(th), color="#D84315", alpha=0.85, label="Планета (R = 1)")
    # Реальная орбита Mariner 9 вокруг Марса (в R_Mars)
    rp_m = (MARS.radius_m + NASA_REF.capture_periapsis_km * 1000.0) / MARS.radius_m
    ra_m = (MARS.radius_m + NASA_REF.capture_apoapsis_km * 1000.0) / MARS.radius_m
    a_m, e_m = 0.5 * (rp_m + ra_m), (ra_m - rp_m) / (ra_m + rp_m)
    r_m_orb = a_m * (1.0 - e_m**2) / (1.0 + e_m * np.cos(th))
    ax.plot(r_m_orb * np.cos(th), r_m_orb * np.sin(th), color=RED, lw=2.3, label=f"NASA 1971 Марс (e={e_m:.3f})")

    # Модель Дюны (в R_Duna)
    ax.plot(mo["x_m"] / DUNA.radius_m, mo["y_m"] / DUNA.radius_m, color=BLUE, lw=2.0, ls="--", label=f"Python Дюна (e={kd.capture_eccentricity:.3f})")

    if report.ksp_meta and "duna_orbit" in report.ksp_meta:
        d_orb = report.ksp_meta["duna_orbit"]
        rp_k = (DUNA.radius_m + float(d_orb["duna_periapsis_m"])) / DUNA.radius_m
        ra_k = (DUNA.radius_m + float(d_orb["duna_apoapsis_m"])) / DUNA.radius_m
        a_k, e_k = 0.5 * (rp_k + ra_k), (ra_k - rp_k) / (ra_k + rp_k)
        r_k_orb = a_k * (1.0 - e_k**2) / (1.0 + e_k * np.cos(th))
        ax.plot(r_k_orb * np.cos(th), r_k_orb * np.sin(th), color=ORANGE, lw=1.8, ls=":", label=f"KSP Дюна (e={e_k:.3f})")

    ax.set_aspect("equal", "box")
    ax.set_title("Безразмерная орбита (в радиусах R_пл)")
    ax.set_xlabel("X / R_пл")
    ax.set_ylabel("Y / R_пл")
    ax.legend(fontsize=7.6, loc="upper left")

    # 2. Высота h(t) на 1 витке вокруг Дюны (выровнено по перицентру)
    ax = axes[1]
    idx_m = int(np.argmin(mo["altitude_m"].to_numpy()))
    t_m_per = float(mo["time_s"].max())
    t_m = ((mo["time_s"].to_numpy() - mo["time_s"].to_numpy()[idx_m]) % t_m_per) / 3600.0
    ord_m = np.argsort(t_m)
    ax.plot(t_m[ord_m], mo["altitude_m"].to_numpy()[ord_m] / 1000.0, color=BLUE, lw=2.2, label="Модель Python (RK4)")
    if ko is not None and len(ko) > 3 and report.ksp_meta and "duna_orbit" in report.ksp_meta:
        idx_k = int(np.argmin(ko["altitude_m"].to_numpy()))
        t_k_per = float(report.ksp_meta["duna_orbit"]["duna_period_s"])
        t_k = ((ko["ut"].to_numpy() - ko["ut"].to_numpy()[idx_k]) % t_k_per) / 3600.0
        ord_k = np.argsort(t_k)
        ax.scatter(t_k[ord_k], ko["altitude_m"].to_numpy()[ord_k] / 1000.0, color=ORANGE, s=18, edgecolor="black", lw=0.4, zorder=5, label="Телеметрия KSP")
    ax.set_title("Высота над Дюной h(t) на 1 витке")
    ax.set_xlabel("Время от перицентра, ч")
    ax.set_ylabel("Высота, км")
    ax.legend(fontsize=8.2)

    # 3. Орбитальная скорость v(t) на 1 витке (RK4 vs KSP)
    ax = axes[2]
    ax.plot(t_m[ord_m], mo["orbital_speed_m_s"].to_numpy()[ord_m], color=TEAL, lw=2.2, label="Модель Python (RK4 / вис-вива)")
    if ko is not None and len(ko) > 3 and report.ksp_meta and "duna_orbit" in report.ksp_meta:
        ax.scatter(t_k[ord_k], ko["orbital_speed_m_s"].to_numpy()[ord_k], color=ORANGE, s=18, edgecolor="black", lw=0.4, zorder=5, label="Телеметрия KSP")
    ax.set_title("Орбитальная скорость у Дюны v(t)")
    ax.set_xlabel("Время от перицентра, ч")
    ax.set_ylabel("Орбитальная скорость, м/с")
    ax.legend(fontsize=8.2)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_verification_and_similarity(report: FullComparisonReport, out_path: Path) -> Path:
    """Сводная диаграмма: отклонения модели от NASA 1971 + сравнение безразмерных критериев подобия."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4))
    fig.suptitle(
        "Верификация расчётов: сравнение с реальной миссией NASA (1971) и безразмерное подобие",
        fontsize=12.5,
        fontweight="bold",
        color=NAVY,
    )

    # Левая панель: относительные отклонения Python RK4 от NASA 1971
    df_n = report.nasa_table
    labels = [
        "Время перелёта",
        "Энергия C₃",
        "v∞ отлёта",
        "Δv_TMI",
        "Гелиоц. путь",
        "v∞ у Марса",
        "Δv_MOI",
        "Длит. MOI",
        "Топливо MOI",
        "Перицентр",
        "Апоцентр",
        "Эксцентриситет",
        "Период T",
    ]
    errs = df_n["Отклонение_%"].to_numpy(dtype=float)
    y_pos = np.arange(len(labels))
    bar_colors = [TEAL if abs(e) <= 2.0 else (BLUE if abs(e) <= 4.0 else ORANGE) for e in errs]
    ax1.barh(y_pos, errs, color=bar_colors, edgecolor="#263238", linewidth=0.6)
    ax1.axvline(0.0, color="#263238", lw=1.0)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(labels, fontsize=8.6)
    ax1.invert_yaxis()
    ax1.set_xlabel("Относительное отклонение модели от NASA 1971, %")
    ax1.set_title("Точность модели Python (Земля → Марс 1971)")
    for i, val in enumerate(errs):
        offset = 0.18 if val >= 0 else -0.18
        ha = "left" if val >= 0 else "right"
        ax1.text(val + offset, i, f"{val:+.2f}%", va="center", ha=ha, fontsize=8.0, fontweight="bold")
    ax1.set_xlim(min(-7.5, float(np.min(errs)) - 1.5), max(6.5, float(np.max(errs)) + 1.5))

    # Правая панель: безразмерные критерии подобия (NASA 1971 vs Python Дюна vs KSP Дюна)
    em = report.earth_mars_model
    kd = report.kerbin_duna_model
    ratio_solar = MARS.semi_major_axis_m / EARTH.semi_major_axis_m
    ratio_ksp = DUNA.semi_major_axis_m / KERBIN.semi_major_axis_m
    rp_nasa = (MARS.radius_m + NASA_REF.capture_periapsis_km * 1000.0) / MARS.radius_m
    rp_kd = (DUNA.radius_m + kd.capture_periapsis_m) / DUNA.radius_m
    ra_nasa = (MARS.radius_m + NASA_REF.capture_apoapsis_km * 1000.0) / MARS.radius_m / 4.0  # масштаб 1/4 для наглядности
    ra_kd = (DUNA.radius_m + kd.capture_apoapsis_m) / DUNA.radius_m / 4.0
    fuel_nasa = NASA_REF.propellant_mass_kg / NASA_REF.wet_mass_kg
    fuel_ksp = 500.0 / 1182.5

    crit_names = ["a₂ / a₁\n(орбиты)", "r_p / R_пл\n(перицентр)", "r_a / (4·R_пл)\n(апоцентр)", "e\n(орбиты)", "m_топл / m₀\n(зонд)"]
    vals_nasa = [ratio_solar, rp_nasa, ra_nasa, NASA_REF.capture_eccentricity, fuel_nasa]
    vals_py = [ratio_ksp, rp_kd, ra_kd, kd.capture_eccentricity, fuel_ksp]

    x = np.arange(len(crit_names))
    if report.ksp_meta and "duna_orbit" in report.ksp_meta:
        d_orb = report.ksp_meta["duna_orbit"]
        rp_k = (DUNA.radius_m + float(d_orb["duna_periapsis_m"])) / DUNA.radius_m
        ra_k = (DUNA.radius_m + float(d_orb["duna_apoapsis_m"])) / DUNA.radius_m / 4.0
        e_k = float(d_orb["duna_eccentricity"])
        vals_ksp = [ratio_ksp, rp_k, ra_k, e_k, fuel_ksp]
        w = 0.25
        ax2.bar(x - w, vals_nasa, w, color=RED, label="NASA 1971 (Марс)")
        ax2.bar(x, vals_py, w, color=BLUE, label="Модель Python (Дюна)")
        ax2.bar(x + w, vals_ksp, w, color=ORANGE, label="Эксперимент KSP (Дюна)")
    else:
        w = 0.34
        ax2.bar(x - w / 2, vals_nasa, w, color=RED, label="NASA 1971 (Марс)")
        ax2.bar(x + w / 2, vals_py, w, color=BLUE, label="Модель Python (Дюна)")

    ax2.set_xticks(x)
    ax2.set_xticklabels(crit_names, fontsize=8.8)
    ax2.set_ylabel("Безразмерное значение")
    ax2.set_title("Сравнение безразмерных критериев подобия")
    ax2.legend(fontsize=8.4)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def generate_all_plots(report: FullComparisonReport, root_dir: Path) -> list[Path]:
    """Генерирует полный комплект инженерных схем и графиков в `output/plots/`."""
    plots_dir = root_dir / "output" / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        draw_spacecraft_diagram(plots_dir / "diagram_mariner9_spacecraft.png"),
        draw_mission_profile_diagram(plots_dir / "diagram_mission_profile.png"),
        plot_earth_mars_1971(report, plots_dir / "model_earth_mars_1971.png"),
        plot_kerbin_duna_trajectory(report, plots_dir / "model_kerbin_duna_trajectory.png"),
        plot_kerbin_ascent_comparison(report, plots_dir / "compare_kerbin_ascent.png"),
        plot_duna_orbit_comparison(report, plots_dir / "compare_duna_orbit.png"),
        plot_verification_and_similarity(report, plots_dir / "compare_nasa_vs_ksp_similarity.png"),
    ]
    return paths
