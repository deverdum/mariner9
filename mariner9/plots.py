"""Построение строгих инженерных схем и научных графиков проекта «Маринер-9».

Оформление выполнено в сдержанном академическом стиле (светлый фон, тонкие рамки,
математические обозначения mathtext, единая сдержанная палитра без декоративных плашек).
"""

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
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#222222",
        "axes.linewidth": 0.85,
        "font.family": "DejaVu Sans",
        "font.size": 9.2,
        "axes.titlesize": 10.2,
        "axes.titleweight": "semibold",
        "axes.labelsize": 9.2,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "axes.grid": True,
        "grid.color": "#94A3B8",
        "grid.alpha": 0.28,
        "grid.linestyle": ":",
        "grid.linewidth": 0.7,
        "legend.frameon": True,
        "legend.facecolor": "white",
        "legend.edgecolor": "#CBD5E1",
        "legend.framealpha": 0.95,
    }
)

# Сдержанная техническая палитра (как в публикациях по небесной механике)
INK = "#1E293B"
BLUE = "#1B4965"
RED = "#A61C1C"
TEAL = "#2D6A4F"
OCHRE = "#B45309"
GRAY = "#64748B"


def draw_spacecraft_diagram(out_path: Path) -> Path:
    """Технический эскиз-компоновка АМС «Маринер-9» (1971) и модели Mariner-9.craft (KSP)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.9), dpi=240)
    fig.patch.set_facecolor("white")

    # --- Левая панель: чертёж АМС NASA Mariner 9 (вид сверху) ---
    ax1.set_xlim(-5.4, 5.6)
    ax1.set_ylim(-4.2, 4.4)
    ax1.axis("off")
    ax1.set_title("а) Компоновка АМС NASA «Маринер-9» (1971), $m_0 = 997{,}9$ кг", fontsize=10.2, color=INK, pad=6)

    # 4 панели СБ (технический штриховой вид)
    panel_coords = [
        (-4.0, -0.30, 2.95, 0.60),
        (1.05, -0.30, 2.95, 0.60),
        (-0.30, 1.05, 0.60, 2.15),
        (-0.30, -3.20, 0.60, 2.15),
    ]
    for x, y, w, h in panel_coords:
        ax1.add_patch(patches.Rectangle((x, y), w, h, facecolor="#E2E8F0", edgecolor=INK, lw=1.1))
        if w > h:
            for xi in np.linspace(x + 0.45, x + w - 0.45, 5):
                ax1.plot([xi, xi], [y, y + h], color=GRAY, lw=0.55)
        else:
            for yi in np.linspace(y + 0.38, y + h - 0.38, 4):
                ax1.plot([x, x + w], [yi, yi], color=GRAY, lw=0.55)

    # Восьмиугольный магниевый корпус
    octo = patches.RegularPolygon((0, 0), numVertices=8, radius=1.05, facecolor="#F8FAFC", edgecolor=INK, lw=1.5, zorder=4)
    ax1.add_patch(octo)
    octo_in = patches.RegularPolygon((0, 0), numVertices=8, radius=0.72, facecolor="none", edgecolor=GRAY, lw=0.7, ls="--", zorder=4)
    ax1.add_patch(octo_in)
    ax1.text(0, 0, "Отсек БРЭО\n$\\varnothing 1{,}38$ м", ha="center", va="center", fontsize=8.0, color=INK, zorder=5)

    # Размерная линия размаха СБ (6.89 м)
    ax1.annotate("", xy=(-4.0, -3.75), xytext=(4.0, -3.75), arrowprops=dict(arrowstyle="<->", color=INK, lw=0.85))
    ax1.plot([-4.0, -4.0], [-0.35, -3.85], color=GRAY, lw=0.55, ls=":")
    ax1.plot([4.0, 4.0], [-0.35, -3.85], color=GRAY, lw=0.55, ls=":")
    ax1.text(0.0, -3.68, "Размах солнечных панелей 6,89 м (7,7 м²)", ha="center", va="bottom", fontsize=7.9, color=INK)

    # Антенна HGA, ДУ и сканирующая платформа
    ax1.add_patch(patches.Wedge((0.72, 0.80), 0.68, 15, 130, facecolor="#F1F5F9", edgecolor=INK, lw=1.1, zorder=5))
    ax1.add_patch(patches.Polygon([(-0.20, -1.03), (0.20, -1.03), (0.31, -1.50), (-0.31, -1.50)], facecolor="#CBD5E1", edgecolor=INK, lw=1.1, zorder=5))
    ax1.add_patch(patches.Rectangle((-0.90, -1.18), 0.50, 0.38, facecolor="#CBD5E1", edgecolor=INK, lw=1.0, zorder=5))

    callouts_nasa = [
        ((2.5, 0.32), (1.7, 1.95), "4 панели СБ\n800 Вт (Земля) / 500 Вт (Марс)"),
        ((0.92, 1.40), (1.35, 3.45), "Антенна HGA ($\\varnothing 1{,}0$ м,\nS-диапазон)"),
        ((-0.82, -1.10), (-5.2, -2.35), "Сканирующая платформа:\n2 ТВ-камеры, IRIS, IRR, UVS"),
        ((0.30, -1.32), (1.45, -2.25), "Маршевая ДУ: 1334,5 Н\n$N_2O_4$/MMH, $I_{\\mathrm{уд}}\\approx 286$ с\nтопливо 439,1 кг"),
        ((-3.0, 0.32), (-5.2, 2.75), "РН: Atlas SLV-3C / Centaur D\nСтарт: 30.05.1971"),
    ]
    for p_from, p_to, txt in callouts_nasa:
        ax1.annotate(
            txt,
            xy=p_from,
            xytext=p_to,
            fontsize=8.0,
            color=INK,
            va="center",
            arrowprops=dict(arrowstyle="-|>,head_width=0.18,head_length=0.35", color=GRAY, lw=0.8),
        )

    # --- Правая панель: схема 3-ступенчатой РН Mariner-9.craft в KSP ---
    ax2.set_xlim(-3.2, 7.6)
    ax2.set_ylim(-0.6, 10.7)
    ax2.axis("off")
    ax2.set_title("б) Модель Mariner-9.craft в KSP (21 деталь, $m_0 = 63{,}2$ т)", fontsize=10.2, color=INK, pad=6)

    # Размерная линия полной высоты (21.9 м)
    ax2.annotate("", xy=(-2.35, 0.25), xytext=(-2.35, 10.05), arrowprops=dict(arrowstyle="<->", color=INK, lw=0.85))
    ax2.plot([-2.45, -0.50], [0.25, 0.25], color=GRAY, lw=0.55, ls=":")
    ax2.plot([-2.45, -0.05], [10.05, 10.05], color=GRAY, lw=0.55, ls=":")
    ax2.text(-2.55, 5.15, "21,9 м", rotation=90, ha="right", va="center", fontsize=8.2, color=INK)

    # 1-я ступень
    ax2.add_patch(patches.Rectangle((-0.62, 0.90), 1.24, 3.00, facecolor="#E2E8F0", edgecolor=INK, lw=1.2))
    ax2.text(0.0, 2.40, "Ст. 1\nJumbo-64\n32 т", ha="center", va="center", fontsize=7.9, color=INK)
    ax2.add_patch(patches.Polygon([(-0.34, 0.90), (0.34, 0.90), (0.46, 0.25), (-0.46, 0.25)], facecolor="#CBD5E1", edgecolor=INK, lw=1.1))
    for sx in (-1.15, 0.80):
        ax2.add_patch(patches.Rectangle((sx, 0.12), 0.35, 0.62, facecolor="#F1F5F9", edgecolor=GRAY, lw=0.9))

    # Разделитель 1/2
    ax2.add_patch(patches.Rectangle((-0.62, 3.90), 1.24, 0.22, facecolor="#94A3B8", edgecolor=INK, lw=1.0))

    # 2-я ступень
    ax2.add_patch(patches.Polygon([(-0.36, 4.70), (0.36, 4.70), (0.50, 4.12), (-0.50, 4.12)], facecolor="#CBD5E1", edgecolor=INK, lw=1.1))
    ax2.add_patch(patches.Rectangle((-0.62, 4.70), 1.24, 1.95, facecolor="#F1F5F9", edgecolor=INK, lw=1.2))
    ax2.text(0.0, 5.68, "Ст. 2\nX200-32\n16 т", ha="center", va="center", fontsize=7.9, color=INK)

    # Обтекатель AE-FF2 (пунктир — контур при выведении)
    fairing_poly = patches.Polygon(
        [(-0.66, 6.65), (0.66, 6.65), (0.66, 8.75), (0.28, 9.72), (0.0, 10.05), (-0.28, 9.72), (-0.66, 8.75)],
        facecolor="none",
        edgecolor=BLUE,
        linestyle="--",
        lw=1.1,
    )
    ax2.add_patch(fairing_poly)

    # Зонд Mariner-9
    ax2.add_patch(patches.Polygon([(-0.18, 7.25), (0.18, 7.25), (0.24, 6.95), (-0.24, 6.95)], facecolor="#94A3B8", edgecolor=INK, lw=1.0))
    ax2.add_patch(patches.Rectangle((-0.36, 7.25), 0.72, 0.55, facecolor="#E2E8F0", edgecolor=INK, lw=1.1))
    ax2.add_patch(patches.RegularPolygon((0.0, 8.12), numVertices=8, radius=0.34, facecolor="#F8FAFC", edgecolor=INK, lw=1.2))
    for sx in (-1.95, 0.40):
        ax2.add_patch(patches.Rectangle((sx, 7.99), 1.55, 0.26, facecolor="#DBEAFE", edgecolor=BLUE, lw=0.9))
    ax2.add_patch(patches.Wedge((0.0, 8.64), 0.40, 20, 160, facecolor="#F8FAFC", edgecolor=INK, lw=1.1))

    callouts_ksp = [
        ((0.35, 9.15), (2.25, 9.65), "Антенна RA-15 (300 кг) + 2×Z-200\nСвязь с Кербином на всей трассе"),
        ((1.98, 8.12), (2.25, 8.20), "АМС «Маринер-9» (1182,5 кг, сух. 682,5 кг):\nOKTO + 4×OX-4L + FL-T100 (500 кг)\nЖРД Spark (20 кН, $I_{\\mathrm{уд}}=320$ с, $\\Delta v=1725$ м/с)"),
        ((0.66, 7.05), (2.25, 6.75), "Обтекатель AE-FF2 (сброс > 60 км)\nи разделитель TS-25"),
        ((0.64, 5.65), (2.25, 5.45), "Ступень 2 (аналог Centaur D):\nRE-I5 Skipper (650 кН, $I_{\\mathrm{уд}}=320$ с)\nДовыведение и импульс ухода TDI"),
        ((0.64, 2.35), (2.25, 2.35), "Ступень 1 (аналог Atlas SLV-3C):\nS3 KS-25 Vector (1000 кН, $I_{\\mathrm{уд}}=315$ с)\nСтартовая TWR = 1,51; $\\Sigma\\Delta v \\approx 7{,}6$ км/с"),
        ((-1.15, 0.42), (-1.95, -0.35), "4 опоры TT18-A"),
    ]
    for p_from, p_to, txt in callouts_ksp:
        ax2.annotate(
            txt,
            xy=p_from,
            xytext=p_to,
            fontsize=8.0,
            color=INK,
            va="center",
            arrowprops=dict(arrowstyle="-|>,head_width=0.18,head_length=0.35", color=GRAY, lw=0.8),
        )

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def draw_mission_profile_diagram(out_path: Path) -> Path:
    """Классическая расчётная схема метода сопряжённых конических сечений (Patched Conics)."""
    fig = plt.figure(figsize=(12.6, 5.4), dpi=240)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.35, 1.0], wspace=0.20, hspace=0.34)
    ax_hel = fig.add_subplot(gs[:, 0])
    ax_dep = fig.add_subplot(gs[0, 1])
    ax_arr = fig.add_subplot(gs[1, 1])

    # --- А) Гелиоцентрический участок ---
    ax_hel.set_aspect("equal", "box")
    ax_hel.set_xlim(-1.82, 1.82)
    ax_hel.set_ylim(-1.78, 1.82)
    ax_hel.axis("off")
    ax_hel.set_title("а) Гелиоцентрический перелёт (задача Ламберта / Гомана)", fontsize=10.0, color=INK)

    th = np.linspace(0, 2 * np.pi, 360)
    r1, r2 = 1.0, 1.524
    ax_hel.plot(r1 * np.cos(th), r1 * np.sin(th), color=BLUE, lw=1.0, ls="--")
    ax_hel.plot(r2 * np.cos(th), r2 * np.sin(th), color=RED, lw=1.0, ls="--")
    ax_hel.scatter([0], [0], s=110, color="#D97706", edgecolor=INK, lw=0.8, zorder=5)
    ax_hel.text(0.08, -0.14, "Солнце\n(Кербол)", fontsize=8.0, color=INK)

    # Дуга перелёта (полуэллипс от θ = -90° до +75° — тип I, как у Маринера-9)
    a_tr = 0.5 * (r1 + 1.56)
    e_tr = (1.56 - r1) / (1.56 + r1)
    nu = np.linspace(0.0, math.radians(158.0), 200)
    r_tr = a_tr * (1 - e_tr**2) / (1 + e_tr * np.cos(nu))
    rot = -math.pi / 2.0
    x_tr = r_tr * np.cos(nu + rot)
    y_tr = r_tr * np.sin(nu + rot)
    ax_hel.plot(x_tr, y_tr, color=INK, lw=2.0, zorder=4)

    # Точка старта P1 и точка встречи P2
    p1 = (x_tr[0], y_tr[0])
    p2 = (x_tr[-1], y_tr[-1])
    # Положение планеты 2 в момент старта (опережение на фазовый угол φ ≈ 40°)
    phi_rad = math.radians(40.0)
    p2_dep = (r2 * math.cos(rot + phi_rad), r2 * math.sin(rot + phi_rad))

    ax_hel.scatter([p1[0]], [p1[1]], s=55, color=BLUE, edgecolor=INK, zorder=6)
    ax_hel.scatter([p2[0]], [p2[1]], s=55, color=RED, edgecolor=INK, zorder=6)
    ax_hel.scatter([p2_dep[0]], [p2_dep[1]], s=38, facecolor="white", edgecolor=RED, lw=1.2, zorder=6)

    # Радиус-векторы и дуга фазового угла φ
    ax_hel.plot([0, p1[0]], [0, p1[1]], color=GRAY, lw=0.8, ls=":")
    ax_hel.plot([0, p2_dep[0]], [0, p2_dep[1]], color=GRAY, lw=0.8, ls=":")
    arc_t = np.linspace(rot, rot + phi_rad, 40)
    ax_hel.plot(0.45 * np.cos(arc_t), 0.45 * np.sin(arc_t), color=OCHRE, lw=1.3)
    ax_hel.text(0.22, -0.58, "$\\varphi$", fontsize=10.5, color=OCHRE, fontweight="bold")

    # Векторы скоростей в P1 и P2
    ax_hel.annotate("", xy=(p1[0] + 0.55, p1[1]), xytext=p1, arrowprops=dict(arrowstyle="-|>,head_width=0.18", color=BLUE, lw=1.4))
    ax_hel.text(p1[0] + 0.25, p1[1] + 0.12, "$\\mathbf{v}_1$", fontsize=8.8, color=BLUE, fontweight="bold")
    ax_hel.text(p1[0] - 0.14, p1[1] - 0.18, "Старт $P_1(t_1)$", fontsize=8.0, color=INK, ha="right")
    ax_hel.text(p2_dep[0] + 0.12, p2_dep[1] - 0.08, "Планета 2\nпри старте", fontsize=7.6, color=RED)
    ax_hel.text(p2[0] - 0.12, p2[1] + 0.14, "Встреча $P_2(t_2)$\n(MOI / DOI)", fontsize=8.0, color=RED, ha="right")

    # Точка TCM-1 на дуге
    mid = 55
    ax_hel.scatter([x_tr[mid]], [y_tr[mid]], s=32, color=OCHRE, edgecolor=INK, zorder=6)
    ax_hel.annotate("Коррекция\nTCM-1", xy=(x_tr[mid], y_tr[mid]), xytext=(1.32, -0.35), fontsize=7.8, color=OCHRE, arrowprops=dict(arrowstyle="->", color=OCHRE, lw=0.8))

    # --- Б) Сфера влияния планеты старта (гиперболический уход) ---
    ax_dep.set_aspect("equal", "box")
    ax_dep.set_xlim(-2.4, 3.6)
    ax_dep.set_ylim(-1.85, 1.65)
    ax_dep.axis("off")
    ax_dep.set_title("б) Уход из SOI планеты 1 (угол эжекции $\\beta$)", fontsize=9.8, color=INK)

    ax_dep.add_patch(patches.Circle((0, 0), 0.36, facecolor="#CBD5E1", edgecolor=INK, lw=1.0))
    ax_dep.add_patch(patches.Circle((0, 0), 0.70, facecolor="none", edgecolor=BLUE, lw=1.0, ls="--"))
    # Гипербола ухода
    e_h = 1.65
    rp_h = 0.70
    p_h = rp_h * (1 + e_h)
    nu_h = np.linspace(-0.2, 1.95, 160)
    r_h = p_h / (1 + e_h * np.cos(nu_h))
    beta = math.acos(1.0 / e_h)
    rot_h = -(math.pi - beta)
    xh = r_h * np.cos(nu_h + rot_h)
    yh = r_h * np.sin(nu_h + rot_h)
    mask = (xh < 3.3) & (yh > -1.4) & (yh < 1.5)
    ax_dep.plot(xh[mask], yh[mask], color=INK, lw=1.8)

    ax_dep.annotate("", xy=(3.2, 0.0), xytext=(0.45, 0.0), arrowprops=dict(arrowstyle="-|>,head_width=0.16", color=GRAY, lw=1.0, ls="--"))
    ax_dep.text(2.55, -0.28, "$\\mathbf{v}_{\\mathrm{пл1}}$", fontsize=8.5, color=GRAY)
    ax_dep.annotate("", xy=(3.15, 0.72), xytext=(2.05, 0.72), arrowprops=dict(arrowstyle="-|>,head_width=0.18", color=BLUE, lw=1.4))
    ax_dep.text(2.35, 0.90, "$\\mathbf{v}_{\\infty,1}$", fontsize=8.8, color=BLUE)

    xp, yp = rp_h * math.cos(rot_h), rp_h * math.sin(rot_h)
    ax_dep.scatter([xp], [yp], s=35, color=OCHRE, edgecolor=INK, zorder=6)
    ax_dep.plot([0, xp], [0, yp], color=OCHRE, lw=0.9)
    ax_dep.annotate(
        "Импульс $\\Delta v_{\\mathrm{TDI/TMI}}$\n(орбита $r_{\\mathrm{park}}$)",
        xy=(xp, yp),
        xytext=(-1.95, -1.45),
        fontsize=7.6,
        color=INK,
        arrowprops=dict(arrowstyle="->", color=GRAY, lw=0.8),
    )
    ax_dep.text(-0.52, -0.26, "$\\beta$", fontsize=9.5, color=OCHRE, fontweight="bold")

    # --- В) Сфера влияния планеты назначения (захват MOI / DOI) ---
    ax_arr.set_aspect("equal", "box")
    ax_arr.set_xlim(-3.8, 2.3)
    ax_arr.set_ylim(-1.85, 1.85)
    ax_arr.axis("off")
    ax_arr.set_title("в) Подлёт и захват в SOI планеты 2 (MOI / DOI)", fontsize=9.8, color=INK)

    ax_arr.add_patch(patches.Circle((0, 0), 0.34, facecolor="#E2C4B8", edgecolor=RED, lw=1.0))
    rp_c = 0.58
    e_c = 0.63
    a_c = rp_c / (1 - e_c)
    rc = a_c * (1 - e_c**2) / (1 + e_c * np.cos(th))
    ax_arr.plot(rc * np.cos(th), rc * np.sin(th), color=TEAL, lw=1.7)

    e_in = 2.1
    p_in = rp_c * (1 + e_in)
    nu_in = np.linspace(-1.75, 0.45, 160)
    r_in = p_in / (1 + e_in * np.cos(nu_in))
    xin, yin = r_in * np.cos(nu_in), r_in * np.sin(nu_in)
    m2 = (xin > -3.5) & (xin < 1.9) & (yin > -1.45) & (yin < 1.45)
    ax_arr.plot(xin[m2], yin[m2], color=RED, lw=1.5, ls="--")

    ax_arr.scatter([rp_c], [0], s=38, color=OCHRE, edgecolor=INK, zorder=6)
    ax_arr.annotate("", xy=(rp_c, -0.82), xytext=(rp_c, -0.06), arrowprops=dict(arrowstyle="-|>,head_width=0.18", color=RED, lw=1.5))
    ax_arr.text(rp_c + 0.16, -0.58, "$\\Delta v_{\\mathrm{cap}}$\n(торможение)", fontsize=7.8, color=RED)
    ax_arr.text(-1.55, 1.38, "Эллипс захвата ($e \\approx 0{,}60\\text{–}0{,}63$)", fontsize=7.8, color=TEAL, ha="center")
    ax_arr.text(-1.20, -1.62, "Подлётная гипербола ($v_{\\infty,2}$)", fontsize=7.8, color=RED, ha="center")

    fig.subplots_adjust(left=0.03, right=0.97, top=0.91, bottom=0.04, wspace=0.18, hspace=0.32)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def _plot_full_orbit_circle(ax, r_m: float, ecc: float, argp_deg: float, lan_deg: float, scale: float, color: str, label: str) -> None:
    th = np.linspace(0.0, 2.0 * np.pi, 360)
    r = r_m * (1.0 - ecc**2) / (1.0 + ecc * np.cos(th))
    rot = math.radians(argp_deg + lan_deg)
    ax.plot(r * np.cos(th + rot) / scale, r * np.sin(th + rot) / scale, color=color, lw=1.0, ls="--", alpha=0.75, label=label)


def plot_earth_mars_1971(report: FullComparisonReport, out_path: Path) -> Path:
    """Расчётная траектория исторической миссии NASA «Маринер-9» (Земля → Марс, 1971)."""
    em = report.earth_mars_model
    tr = em.transfer_df
    cap = em.capture_df

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.2))

    # 1. Гелиоцентрическая траектория
    ax = axes[0, 0]
    _plot_full_orbit_circle(ax, EARTH.semi_major_axis_m, EARTH.eccentricity, EARTH.arg_periapsis_deg, EARTH.lan_deg, AU_M, BLUE, "Орбита Земли")
    _plot_full_orbit_circle(ax, MARS.semi_major_axis_m, MARS.eccentricity, MARS.arg_periapsis_deg, MARS.lan_deg, AU_M, RED, "Орбита Марса")
    ax.scatter([0], [0], color="#D97706", edgecolor=INK, s=75, zorder=5, label="Солнце")
    ax.plot(tr["x_m"] / AU_M, tr["y_m"] / AU_M, color=INK, lw=2.0, label="Маринер-9 (RK4)")
    ax.scatter([tr["x_m"].iloc[0] / AU_M], [tr["y_m"].iloc[0] / AU_M], color=BLUE, s=48, edgecolor="black", zorder=6, label="30.05.1971")
    ax.scatter([tr["x_m"].iloc[-1] / AU_M], [tr["y_m"].iloc[-1] / AU_M], color=RED, s=48, edgecolor="black", zorder=6, label="14.11.1971")
    ax.set_aspect("equal", "box")
    ax.set_title("а) Гелиоцентрическая траектория (1971)")
    ax.set_xlabel("$X$, а.е.")
    ax.set_ylabel("$Y$, а.е.")
    ax.legend(fontsize=7.6, loc="upper left")

    # 2. Расстояния
    ax = axes[0, 1]
    ax.plot(tr["day"], tr["r_sun_m"] / AU_M, color=INK, lw=1.8, label="До Солнца $r_\\odot(t)$")
    ax.plot(tr["day"], tr["dist_origin_m"] / AU_M, color=BLUE, lw=1.5, ls="--", label="До Земли")
    ax.plot(tr["day"], tr["dist_target_m"] / AU_M, color=RED, lw=1.5, ls="-.", label="До Марса")
    ax.set_title("б) Расстояния до Солнца, Земли и Марса")
    ax.set_xlabel("Время полёта $t$, сут")
    ax.set_ylabel("Расстояние, а.е.")
    ax.legend(fontsize=8.2)

    # 3. Гелиоцентрическая скорость
    ax = axes[1, 0]
    ax.plot(tr["day"], tr["v_sun_m_s"] / 1000.0, color=BLUE, lw=1.9)
    ax.set_title(f"в) Гелиоцентрическая скорость (путь {em.heliocentric_path_km/1e6:.1f} млн км)")
    ax.set_xlabel("Время полёта $t$, сут")
    ax.set_ylabel("Скорость $v$, км/с")

    # 4. Тормозной манёвр MOI
    ax = axes[1, 1]
    ax.plot(cap["t_s"] / 60.0, cap["orbital_speed_m_s"] / 1000.0, color=RED, lw=1.9, label="Скорость $v(t)$, км/с")
    ax2 = ax.twinx()
    ax2.plot(cap["t_s"] / 60.0, cap["mass_kg"], color=BLUE, lw=1.7, ls="--", label="Масса $m(t)$, кг")
    ax2.grid(False)
    ax2.tick_params(direction="in")
    ax.set_title(f"г) Торможение MOI ($\\Delta v={em.capture_delta_v_finite_m_s:.0f}$ м/с, $t={em.capture_burn_duration_s:.0f}$ с)")
    ax.set_xlabel("Время от перицентра, мин")
    ax.set_ylabel("Скорость у Марса, км/с", color=RED)
    ax2.set_ylabel("Масса АМС, кг", color=BLUE)
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, fontsize=8.0, loc="upper right")

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_kerbin_duna_trajectory(report: FullComparisonReport, out_path: Path) -> Path:
    """Перелёт Кербин → Дюна и захват DOI: численная модель Python (RK4) и телеметрия KSP."""
    kd = report.kerbin_duna_model
    tr = kd.transfer_df
    cap = kd.capture_df
    scale = 1e9

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.2))

    # 1. Гелиоцентрическая траектория
    ax = axes[0, 0]
    _plot_full_orbit_circle(ax, KERBIN.semi_major_axis_m, KERBIN.eccentricity, 0.0, 0.0, scale, BLUE, "Орбита Кербина")
    _plot_full_orbit_circle(ax, DUNA.semi_major_axis_m, DUNA.eccentricity, DUNA.arg_periapsis_deg, DUNA.lan_deg, scale, RED, "Орбита Дюны")
    ax.scatter([0], [0], color="#D97706", edgecolor=INK, s=75, zorder=5, label="Кербол")
    ax.plot(tr["x_m"] / scale, tr["y_m"] / scale, color=INK, lw=1.9, label="Модель Python (RK4)")
    if report.ksp_transfer_df is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["sun_x_m", "sun_y_m"])
        if len(ks) > 1:
            ax.scatter(ks["sun_x_m"] / scale, ks["sun_y_m"] / scale, color=RED, s=18, marker="o", facecolor="white", lw=1.1, zorder=6, label="Телеметрия KSP")
    ax.scatter([tr["x_m"].iloc[0] / scale], [tr["y_m"].iloc[0] / scale], color=BLUE, s=46, edgecolor="black", zorder=7)
    ax.scatter([tr["x_m"].iloc[-1] / scale], [tr["y_m"].iloc[-1] / scale], color=RED, s=46, edgecolor="black", zorder=7)
    ax.set_aspect("equal", "box")
    ax.set_title("а) Гелиоцентрическая траектория Кербин → Дюна")
    ax.set_xlabel("$X$, млн км")
    ax.set_ylabel("$Y$, млн км")
    ax.legend(fontsize=7.6, loc="lower right")

    # 2. Расстояние до Кербола
    ax = axes[0, 1]
    ax.plot(tr["day"], tr["r_sun_m"] / scale, color=BLUE, lw=1.9, label="Модель Python (RK4)")
    if report.ksp_transfer_df is not None and report.ksp_meta is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["sun_dist_m"])
        if len(ks) > 1:
            dep_ut = float(report.ksp_meta.get("tdi_burn", {}).get("burn_end_ut", ks["ut"].iloc[0]))
            ax.plot((ks["ut"] - dep_ut) / 86400.0, ks["sun_dist_m"] / scale, color=RED, ls="none", marker="o", ms=3.5, mfc="white", mew=1.0, label="Телеметрия KSP")
    ax.set_title("б) Расстояние до Кербола $r_\\odot(t)$")
    ax.set_xlabel("Время перелёта $t$, земн. сут")
    ax.set_ylabel("$r_\\odot$, млн км")
    ax.legend(fontsize=8.2)

    # 3. Гелиоцентрическая скорость
    ax = axes[1, 0]
    ax.plot(tr["day"], tr["v_sun_m_s"] / 1000.0, color=BLUE, lw=1.9, label="Модель Python (RK4)")
    if report.ksp_transfer_df is not None and report.ksp_meta is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["orbital_speed_m_s"])
        if len(ks) > 1:
            dep_ut = float(report.ksp_meta.get("tdi_burn", {}).get("burn_end_ut", ks["ut"].iloc[0]))
            ax.plot((ks["ut"] - dep_ut) / 86400.0, ks["orbital_speed_m_s"] / 1000.0, color=RED, ls="none", marker="o", ms=3.5, mfc="white", mew=1.0, label="Телеметрия KSP")
    ax.set_title("в) Гелиоцентрическая скорость $v(t)$")
    ax.set_xlabel("Время перелёта $t$, земн. сут")
    ax.set_ylabel("Скорость $v$, км/с")
    ax.legend(fontsize=8.2)

    # 4. Тормозной манёвр у Дюны
    ax = axes[1, 1]
    ax.plot(cap["t_s"], cap["orbital_speed_m_s"], color=BLUE, lw=1.9, label="$v(t)$ (Python RK4)")
    ax2 = ax.twinx()
    ax2.plot(cap["t_s"], cap["mass_kg"], color=TEAL, lw=1.7, ls="--", label="$m(t)$ (Python RK4)")
    if report.ksp_capture_df is not None and len(report.ksp_capture_df) > 2:
        kc = report.ksp_capture_df.copy()
        t_mid = 0.5 * (float(kc["ut"].iloc[0]) + float(kc["ut"].iloc[-1]))
        ax.plot(kc["ut"] - t_mid, kc["orbital_speed_m_s"], color=RED, lw=1.7, ls=":", label="$v(t)$ (KSP)")
        ax2.plot(kc["ut"] - t_mid, kc["mass_kg"], color=OCHRE, lw=1.5, ls="-.", label="$m(t)$ (KSP)")
    ax2.grid(False)
    ax2.tick_params(direction="in")
    ax.set_title(f"г) Торможение DOI у Дюны (Spark, $\\Delta v={kd.capture_delta_v_finite_m_s:.0f}$ м/с)")
    ax.set_xlabel("Время от середины импульса, с")
    ax.set_ylabel("Скорость, м/с", color=BLUE)
    ax2.set_ylabel("Масса АМС, кг", color=TEAL)
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, fontsize=7.6, loc="upper right")

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_kerbin_ascent_comparison(report: FullComparisonReport, out_path: Path) -> Path:
    """Выведение Mariner-9.craft с Кербина: сравнение модели RK4 и телеметрии KSP."""
    m_df = report.ascent_model.telemetry
    k_df = report.ksp_ascent_df

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.0))
    t_k = None
    if k_df is not None and len(k_df) > 2:
        t_k = k_df["ut"].to_numpy(dtype=float) - float(k_df["ut"].iloc[0])

    ax = axes[0, 0]
    ax.plot(m_df["time_s"], m_df["altitude_m"] / 1000.0, color=BLUE, lw=1.9, label="Модель Python (RK4)")
    if k_df is not None and t_k is not None:
        ax.plot(t_k, k_df["altitude_m"] / 1000.0, color=RED, ls="--", lw=1.7, label="Телеметрия KSP")
    ax.axhline(70.0, color=GRAY, ls=":", lw=1.0, label="Граница атмосферы (70 км)")
    ax.set_title("а) Высота полёта $h(t)$")
    ax.set_xlabel("Время от старта $t$, с")
    ax.set_ylabel("Высота $h$, км")
    ax.legend(fontsize=8.0)

    ax = axes[0, 1]
    ax.plot(m_df["time_s"], m_df["orbital_speed_m_s"], color=BLUE, lw=1.9, label="Модель Python (RK4)")
    if k_df is not None and t_k is not None:
        ax.plot(t_k, k_df["orbital_speed_m_s"], color=RED, ls="--", lw=1.7, label="Телеметрия KSP")
    ax.set_title("б) Орбитальная скорость $v(t)$")
    ax.set_xlabel("Время от старта $t$, с")
    ax.set_ylabel("Скорость $v$, м/с")
    ax.legend(fontsize=8.0)

    ax = axes[1, 0]
    ax.plot(m_df["time_s"], m_df["mass_kg"] / 1000.0, color=TEAL, lw=1.9, label="Модель Python (RK4)")
    if k_df is not None and t_k is not None:
        ax.plot(t_k, k_df["mass_kg"] / 1000.0, color=RED, ls="--", lw=1.7, label="Телеметрия KSP")
    ax.set_title("в) Масса носителя $m(t)$ (ступени 1 и 2)")
    ax.set_xlabel("Время от старта $t$, с")
    ax.set_ylabel("Масса $m$, т")
    ax.legend(fontsize=8.0)

    ax = axes[1, 1]
    ax.plot(m_df["time_s"], m_df["pitch_deg"], color=INK, lw=1.9, label="Тангаж $\\theta(t)$ (Python)")
    if k_df is not None and t_k is not None and "pitch_deg" in k_df.columns:
        ax.plot(t_k, k_df["pitch_deg"], color=RED, ls="--", lw=1.6, label="Тангаж $\\theta(t)$ (KSP)")
    ax.set_title("г) Профиль тангажа (гравитационный разворот)")
    ax.set_xlabel("Время от старта $t$, с")
    ax.set_ylabel("Тангаж $\\theta$, град")
    ax.legend(fontsize=8.0)

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_duna_orbit_comparison(report: FullComparisonReport, out_path: Path) -> Path:
    """Установившаяся орбита Дюны (RK4 vs KSP) и безразмерное сравнение с орбитой Марса."""
    kd = report.kerbin_duna_model
    mo = kd.target_orbit_df
    ko = report.ksp_duna_orbit_df

    fig, axes = plt.subplots(1, 3, figsize=(13.6, 4.5))

    # 1. Безразмерная геометрия орбит (в радиусах планеты R_пл)
    ax = axes[0]
    th = np.linspace(0, 2 * np.pi, 360)
    ax.fill(np.cos(th), np.sin(th), color="#D6CCC2", edgecolor=INK, lw=0.9, label="Планета ($R = 1$)")

    rp_m = (MARS.radius_m + NASA_REF.capture_periapsis_km * 1000.0) / MARS.radius_m
    ra_m = (MARS.radius_m + NASA_REF.capture_apoapsis_km * 1000.0) / MARS.radius_m
    a_m, e_m = 0.5 * (rp_m + ra_m), (ra_m - rp_m) / (ra_m + rp_m)
    r_m_orb = a_m * (1.0 - e_m**2) / (1.0 + e_m * np.cos(th))
    ax.plot(r_m_orb * np.cos(th), r_m_orb * np.sin(th), color=RED, lw=1.9, label=f"NASA Марс ($e={e_m:.3f}$)")
    ax.plot(mo["x_m"] / DUNA.radius_m, mo["y_m"] / DUNA.radius_m, color=BLUE, lw=1.7, ls="--", label=f"Python Дюна ($e={kd.capture_eccentricity:.3f}$)")

    if report.ksp_meta and "duna_orbit" in report.ksp_meta:
        d_orb = report.ksp_meta["duna_orbit"]
        rp_k = (DUNA.radius_m + float(d_orb["duna_periapsis_m"])) / DUNA.radius_m
        ra_k = (DUNA.radius_m + float(d_orb["duna_apoapsis_m"])) / DUNA.radius_m
        a_k, e_k = 0.5 * (rp_k + ra_k), (ra_k - rp_k) / (ra_k + rp_k)
        r_k_orb = a_k * (1.0 - e_k**2) / (1.0 + e_k * np.cos(th))
        ax.plot(r_k_orb * np.cos(th), r_k_orb * np.sin(th), color=INK, lw=1.5, ls=":", label=f"KSP Дюна ($e={e_k:.3f}$)")

    ax.set_aspect("equal", "box")
    ax.set_title("а) Безразмерная орбита ($X/R$, $Y/R$)")
    ax.set_xlabel("$X / R_{\\mathrm{пл}}$")
    ax.set_ylabel("$Y / R_{\\mathrm{пл}}$")
    ax.legend(fontsize=7.3, loc="upper left")

    # 2. Высота h(t) на 1 витке
    ax = axes[1]
    idx_m = int(np.argmin(mo["altitude_m"].to_numpy()))
    t_m_per = float(mo["time_s"].max())
    t_m = ((mo["time_s"].to_numpy() - mo["time_s"].to_numpy()[idx_m]) % t_m_per) / 3600.0
    ord_m = np.argsort(t_m)
    ax.plot(t_m[ord_m], mo["altitude_m"].to_numpy()[ord_m] / 1000.0, color=BLUE, lw=1.9, label="Модель Python (RK4)")
    if ko is not None and len(ko) > 3 and report.ksp_meta and "duna_orbit" in report.ksp_meta:
        idx_k = int(np.argmin(ko["altitude_m"].to_numpy()))
        t_k_per = float(report.ksp_meta["duna_orbit"]["duna_period_s"])
        t_k = ((ko["ut"].to_numpy() - ko["ut"].to_numpy()[idx_k]) % t_k_per) / 3600.0
        ord_k = np.argsort(t_k)
        ax.scatter(t_k[ord_k], ko["altitude_m"].to_numpy()[ord_k] / 1000.0, color=RED, s=16, facecolor="white", lw=1.0, zorder=5, label="Телеметрия KSP")
    ax.set_title("б) Высота над Дюной $h(t)$")
    ax.set_xlabel("Время от перицентра, ч")
    ax.set_ylabel("Высота $h$, км")
    ax.legend(fontsize=8.0)

    # 3. Орбитальная скорость v(t)
    ax = axes[2]
    ax.plot(t_m[ord_m], mo["orbital_speed_m_s"].to_numpy()[ord_m], color=TEAL, lw=1.9, label="Python (RK4 / вис-вива)")
    if ko is not None and len(ko) > 3 and report.ksp_meta and "duna_orbit" in report.ksp_meta:
        ax.scatter(t_k[ord_k], ko["orbital_speed_m_s"].to_numpy()[ord_k], color=RED, s=16, facecolor="white", lw=1.0, zorder=5, label="Телеметрия KSP")
    ax.set_title("в) Орбитальная скорость $v(t)$")
    ax.set_xlabel("Время от перицентра, ч")
    ax.set_ylabel("Скорость $v$, м/с")
    ax.legend(fontsize=8.0)

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_verification_and_similarity(report: FullComparisonReport, out_path: Path) -> Path:
    """Отклонения модели от данных NASA 1971 и сравнение безразмерных критериев подобия."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.1))

    df_n = report.nasa_table
    labels = [
        "Время перелёта",
        "Энергия $C_3$",
        "$v_{\\infty,1}$ отлёта",
        "$\\Delta v_{\\mathrm{TMI}}$",
        "Гелиоц. путь",
        "$v_{\\infty,2}$ у Марса",
        "$\\Delta v_{\\mathrm{MOI}}$",
        "Длительность MOI",
        "Топливо MOI",
        "Перицентр $h_p$",
        "Апоцентр $h_a$",
        "Эксцентриситет $e$",
        "Период $T$",
    ]
    errs = df_n["Отклонение_%"].to_numpy(dtype=float)
    y_pos = np.arange(len(labels))
    bar_colors = [BLUE if abs(e) <= 1.0 else (GRAY if abs(e) <= 3.8 else RED) for e in errs]
    ax1.barh(y_pos, errs, height=0.62, color=bar_colors, edgecolor=INK, linewidth=0.6)
    ax1.axvline(0.0, color=INK, lw=0.9)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(labels, fontsize=8.4)
    ax1.invert_yaxis()
    ax1.set_xlabel("Отклонение расчёта от данных NASA 1971, %")
    ax1.set_title("а) Погрешность модели Python (Земля → Марс 1971)")
    for i, val in enumerate(errs):
        offset = 0.16 if val >= 0 else -0.16
        ha = "left" if val >= 0 else "right"
        ax1.text(val + offset, i, f"{val:+.2f}%", va="center", ha=ha, fontsize=7.8, color=INK)
    ax1.set_xlim(min(-7.2, float(np.min(errs)) - 1.5), max(6.0, float(np.max(errs)) + 1.5))

    kd = report.kerbin_duna_model
    em = report.earth_mars_model
    ratio_solar = MARS.semi_major_axis_m / EARTH.semi_major_axis_m
    ratio_ksp = DUNA.semi_major_axis_m / KERBIN.semi_major_axis_m
    rp_nasa = (MARS.radius_m + NASA_REF.capture_periapsis_km * 1000.0) / MARS.radius_m
    rp_kd = (DUNA.radius_m + kd.capture_periapsis_m) / DUNA.radius_m
    ra_nasa = (MARS.radius_m + NASA_REF.capture_apoapsis_km * 1000.0) / MARS.radius_m / 4.0
    ra_kd = (DUNA.radius_m + kd.capture_apoapsis_m) / DUNA.radius_m / 4.0
    tof_nasa = em.transfer_time_days / em.hohmann_transfer_days
    tof_kd = kd.transfer_time_days / kd.hohmann_transfer_days
    fuel_nasa = NASA_REF.propellant_mass_kg / NASA_REF.wet_mass_kg
    fuel_ksp = 500.0 / 1182.5

    crit_names = [
        "$a_2 / a_1$",
        "$r_p / R_{\\mathrm{пл}}$",
        "$r_a / (4 R_{\\mathrm{пл}})$",
        "$T_{\\mathrm{пер}} / T_H$",
        "$e$",
        "$m_{\\mathrm{топл}} / m_0$",
    ]
    vals_nasa = [ratio_solar, rp_nasa, ra_nasa, tof_nasa, NASA_REF.capture_eccentricity, fuel_nasa]
    vals_py = [ratio_ksp, rp_kd, ra_kd, tof_kd, kd.capture_eccentricity, fuel_ksp]

    x = np.arange(len(crit_names))
    if report.ksp_meta and "duna_orbit" in report.ksp_meta:
        d_orb = report.ksp_meta["duna_orbit"]
        rp_k = (DUNA.radius_m + float(d_orb["duna_periapsis_m"])) / DUNA.radius_m
        ra_k = (DUNA.radius_m + float(d_orb["duna_apoapsis_m"])) / DUNA.radius_m / 4.0
        e_k = float(d_orb["duna_eccentricity"])
        tof_k = float(report.ksp_meta.get("transfer_duration_days", kd.transfer_time_days)) / kd.hohmann_transfer_days
        vals_ksp = [ratio_ksp, rp_k, ra_k, tof_k, e_k, fuel_ksp]
        w = 0.25
        ax2.bar(x - w, vals_nasa, w, color=RED, edgecolor=INK, lw=0.5, label="NASA 1971 (Марс)")
        ax2.bar(x, vals_py, w, color=BLUE, edgecolor=INK, lw=0.5, label="Python RK4 (Дюна)")
        ax2.bar(x + w, vals_ksp, w, color="#94A3B8", edgecolor=INK, lw=0.5, label="KSP 1.12.5 (Дюна)")
    else:
        w = 0.34
        ax2.bar(x - w / 2, vals_nasa, w, color=RED, edgecolor=INK, lw=0.5, label="NASA 1971 (Марс)")
        ax2.bar(x + w / 2, vals_py, w, color=BLUE, edgecolor=INK, lw=0.5, label="Python RK4 (Дюна)")

    ax2.set_xticks(x)
    ax2.set_xticklabels(crit_names, fontsize=8.8)
    ax2.set_ylabel("Безразмерная величина")
    ax2.set_title("б) Безразмерные критерии подобия миссий")
    ax2.legend(fontsize=8.2)

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def generate_all_plots(report: FullComparisonReport, root_dir: Path) -> list[Path]:
    plots_dir = root_dir / "output" / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)
    return [
        draw_spacecraft_diagram(plots_dir / "diagram_mariner9_spacecraft.png"),
        draw_mission_profile_diagram(plots_dir / "diagram_mission_profile.png"),
        plot_earth_mars_1971(report, plots_dir / "model_earth_mars_1971.png"),
        plot_kerbin_duna_trajectory(report, plots_dir / "model_kerbin_duna_trajectory.png"),
        plot_kerbin_ascent_comparison(report, plots_dir / "compare_kerbin_ascent.png"),
        plot_duna_orbit_comparison(report, plots_dir / "compare_duna_orbit.png"),
        plot_verification_and_similarity(report, plots_dir / "compare_nasa_vs_ksp_similarity.png"),
    ]
