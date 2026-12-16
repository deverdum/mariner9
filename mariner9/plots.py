"""Строгие академические графики и инженерные схемы проекта «Маринер-9» (Кербин → Дюна).

Отражают расчёт по базовым формулам ракетодинамики и орбитальной механики:
  - формула Циолковского (запас Δv ступеней и расход топлива на каждом манёвре);
  - уравнение вис-вива (все орбитальные скорости, уход, захват и сход);
  - параболическая траектория выведения h(x) с циркуляризацией в вершине;
  - формула схода с орбиты Дюны (с учётом отсутствия деградации орбиты в KSP).
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np

from .compare import FullComparisonReport, _extract_ksp_downrange
from .constants import DUNA, KERBIN
from .physics import parabolic_ascent_altitude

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

INK = "#1E293B"
BLUE = "#1B4965"
RED = "#A61C1C"
TEAL = "#2D6A4F"
OCHRE = "#B45309"
GRAY = "#64748B"


def draw_spacecraft_diagram(out_path: Path) -> Path:
    """Компоновочный чертёж исторического ориентира «Маринер-9» (1971) и модели Mariner-9.craft (KSP)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.9), dpi=240)
    fig.patch.set_facecolor("white")

    # --- Левая панель: исторический ориентир NASA Mariner 9 ---
    ax1.set_xlim(-5.4, 5.6)
    ax1.set_ylim(-4.2, 4.4)
    ax1.axis("off")
    ax1.set_title("а) Исторический ориентир: АМС «Маринер-9» (1971)", fontsize=10.2, color=INK, pad=6)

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

    octo = patches.RegularPolygon((0, 0), numVertices=8, radius=1.05, facecolor="#F8FAFC", edgecolor=INK, lw=1.5, zorder=4)
    ax1.add_patch(octo)
    octo_in = patches.RegularPolygon((0, 0), numVertices=8, radius=0.72, facecolor="none", edgecolor=GRAY, lw=0.7, ls="--", zorder=4)
    ax1.add_patch(octo_in)
    ax1.text(0, 0, "Отсек БРЭО\n$\\varnothing 1{,}38$ м", ha="center", va="center", fontsize=8.0, color=INK, zorder=5)

    ax1.annotate("", xy=(-4.0, -3.75), xytext=(4.0, -3.75), arrowprops=dict(arrowstyle="<->", color=INK, lw=0.85))
    ax1.plot([-4.0, -4.0], [-0.35, -3.85], color=GRAY, lw=0.55, ls=":")
    ax1.plot([4.0, 4.0], [-0.35, -3.85], color=GRAY, lw=0.55, ls=":")
    ax1.text(0.0, -3.68, "Размах солнечных панелей 6,89 м", ha="center", va="bottom", fontsize=7.9, color=INK)

    ax1.add_patch(patches.Wedge((0.72, 0.80), 0.68, 15, 130, facecolor="#F1F5F9", edgecolor=INK, lw=1.1, zorder=5))
    ax1.add_patch(patches.Polygon([(-0.20, -1.03), (0.20, -1.03), (0.31, -1.50), (-0.31, -1.50)], facecolor="#CBD5E1", edgecolor=INK, lw=1.1, zorder=5))
    ax1.add_patch(patches.Rectangle((-0.90, -1.18), 0.50, 0.38, facecolor="#CBD5E1", edgecolor=INK, lw=1.0, zorder=5))

    callouts_nasa = [
        ((2.5, 0.32), (1.7, 1.95), "4 панели СБ (500–800 Вт)"),
        ((0.92, 1.40), (1.35, 3.45), "Антенна HGA ($\\varnothing 1{,}0$ м)"),
        ((-0.82, -1.10), (-5.2, -2.35), "Приборы (63 кг):\n2 ТВ-камеры, IRIS, IRR, UVS"),
        ((0.30, -1.32), (1.45, -2.25), "ДУ 1334,5 Н ($I_{\\mathrm{уд}}\\approx 286$ с)\n$m_0 = 997{,}9$ кг, топл. 439,1 кг"),
        ((-3.0, 0.32), (-5.2, 2.75), "РН Atlas-Centaur\nСтарт 30.05.1971"),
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

    # --- Правая панель: расчётная модель Mariner-9.craft в KSP ---
    ax2.set_xlim(-3.2, 7.6)
    ax2.set_ylim(-0.6, 10.7)
    ax2.axis("off")
    ax2.set_title("б) Модель Mariner-9.craft в KSP (21 деталь, $\\Sigma\\Delta v = 7630$ м/с)", fontsize=10.2, color=INK, pad=6)

    ax2.annotate("", xy=(-2.35, 0.25), xytext=(-2.35, 10.05), arrowprops=dict(arrowstyle="<->", color=INK, lw=0.85))
    ax2.plot([-2.45, -0.50], [0.25, 0.25], color=GRAY, lw=0.55, ls=":")
    ax2.plot([-2.45, -0.05], [10.05, 10.05], color=GRAY, lw=0.55, ls=":")
    ax2.text(-2.55, 5.15, "21,9 м", rotation=90, ha="right", va="center", fontsize=8.2, color=INK)

    ax2.add_patch(patches.Rectangle((-0.62, 0.90), 1.24, 3.00, facecolor="#E2E8F0", edgecolor=INK, lw=1.2))
    ax2.text(0.0, 2.40, "Ст. 1\nJumbo-64\n32 т", ha="center", va="center", fontsize=7.9, color=INK)
    ax2.add_patch(patches.Polygon([(-0.34, 0.90), (0.34, 0.90), (0.46, 0.25), (-0.46, 0.25)], facecolor="#CBD5E1", edgecolor=INK, lw=1.1))
    for sx in (-1.15, 0.80):
        ax2.add_patch(patches.Rectangle((sx, 0.12), 0.35, 0.62, facecolor="#F1F5F9", edgecolor=GRAY, lw=0.9))

    ax2.add_patch(patches.Rectangle((-0.62, 3.90), 1.24, 0.22, facecolor="#94A3B8", edgecolor=INK, lw=1.0))

    ax2.add_patch(patches.Polygon([(-0.36, 4.70), (0.36, 4.70), (0.50, 4.12), (-0.50, 4.12)], facecolor="#CBD5E1", edgecolor=INK, lw=1.1))
    ax2.add_patch(patches.Rectangle((-0.62, 4.70), 1.24, 1.95, facecolor="#F1F5F9", edgecolor=INK, lw=1.2))
    ax2.text(0.0, 5.68, "Ст. 2\nX200-32\n16 т", ha="center", va="center", fontsize=7.9, color=INK)

    fairing_poly = patches.Polygon(
        [(-0.66, 6.65), (0.66, 6.65), (0.66, 8.75), (0.28, 9.72), (0.0, 10.05), (-0.28, 9.72), (-0.66, 8.75)],
        facecolor="none",
        edgecolor=BLUE,
        linestyle="--",
        lw=1.1,
    )
    ax2.add_patch(fairing_poly)

    ax2.add_patch(patches.Polygon([(-0.18, 7.25), (0.18, 7.25), (0.24, 6.95), (-0.24, 6.95)], facecolor="#94A3B8", edgecolor=INK, lw=1.0))
    ax2.add_patch(patches.Rectangle((-0.36, 7.25), 0.72, 0.55, facecolor="#E2E8F0", edgecolor=INK, lw=1.1))
    ax2.add_patch(patches.RegularPolygon((0.0, 8.12), numVertices=8, radius=0.34, facecolor="#F8FAFC", edgecolor=INK, lw=1.2))
    for sx in (-1.95, 0.40):
        ax2.add_patch(patches.Rectangle((sx, 7.99), 1.55, 0.26, facecolor="#DBEAFE", edgecolor=BLUE, lw=0.9))
    ax2.add_patch(patches.Wedge((0.0, 8.64), 0.40, 20, 160, facecolor="#F8FAFC", edgecolor=INK, lw=1.1))

    callouts_ksp = [
        ((0.35, 9.15), (2.25, 9.65), "Антенна RA-15 (300 кг) + 2×Z-200"),
        ((1.98, 8.12), (2.25, 8.20), "Ступень 3 — АМС «Маринер-9» (1182,5 кг):\nOKTO + 4×OX-4L + FL-T100 (500 кг)\nSpark (20 кН, $I_{\\mathrm{уд}}=320$ с, $\\Delta v=1725$ м/с)"),
        ((0.66, 7.05), (2.25, 6.75), "Обтекатель AE-FF2 (сброс > 60 км)"),
        ((0.64, 5.65), (2.25, 5.45), "Ступень 2 (Skipper, 650 кН, $I_{\\mathrm{уд}}=320$ с):\n$m_{\\mathrm{топл}}=16$ т, $\\Delta v = 3802$ м/с"),
        ((0.64, 2.35), (2.25, 2.35), "Ступень 1 (Vector, 1000 кН, $I_{\\mathrm{уд}}=295\\text{–}315$ с):\n$m_{\\mathrm{топл}}=32$ т, $\\Delta v = 2103$ м/с"),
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
    """Расчётная схема всех четырёх участков миссии: парабола выведения, перелёт, уход, захват и сход."""
    fig, axes = plt.subplots(2, 2, figsize=(12.4, 7.6), dpi=240)
    (ax_p, ax_h), (ax_d, ax_c) = axes

    # а) Парабола выведения h(x) + циркуляризация
    ax_p.set_title("а) Выход на опорную орбиту по параболе $h(x)$", fontsize=9.8, color=INK)
    x_km = np.linspace(0, 135, 120)
    h_km = 100.0 * (1.0 - (1.0 - x_km / 135.0) ** 2)
    ax_p.plot(x_km, h_km, color=BLUE, lw=2.0, label="Парабола $h(x) = h_a[1-(1-x/x_a)^2]$")
    ax_p.axhline(70.0, color=GRAY, ls=":", lw=1.0, label="Граница атмосферы Кербина (70 км)")
    ax_p.axhline(100.0, color=TEAL, ls="--", lw=1.0, label="Опорная круговая орбита (100 км)")
    ax_p.scatter([135.0], [100.0], s=48, color=OCHRE, edgecolor=INK, zorder=5)
    ax_p.annotate("$\\Delta v_{\\mathrm{circ}}$ (вис-вива)\n$\\theta = 0^\\circ$", xy=(135.0, 100.0), xytext=(86.0, 56.0), fontsize=8.0, color=INK, arrowprops=dict(arrowstyle="->", color=INK, lw=0.9))
    ax_p.set_xlabel("Горизонтальная дальность $x$, км")
    ax_p.set_ylabel("Высота $h$, км")
    ax_p.set_xlim(-3, 150)
    ax_p.set_ylim(0, 118)
    ax_p.legend(fontsize=7.5, loc="lower right")

    # б) Гелиоцентрический перелёт Кербин -> Дюна
    ax_h.set_aspect("equal", "box")
    ax_h.set_xlim(-1.8, 1.8)
    ax_h.set_ylim(-1.75, 1.8)
    ax_h.axis("off")
    ax_h.set_title("б) Межпланетный перелёт (вис-вива / Гоман)", fontsize=9.8, color=INK)
    th = np.linspace(0, 2 * np.pi, 360)
    r1, r2 = 1.0, 1.524
    ax_h.plot(r1 * np.cos(th), r1 * np.sin(th), color=BLUE, lw=1.0, ls="--")
    ax_h.plot(r2 * np.cos(th), r2 * np.sin(th), color=RED, lw=1.0, ls="--")
    ax_h.scatter([0], [0], s=85, color="#D97706", edgecolor=INK, lw=0.8, zorder=5)
    a_tr = 0.5 * (r1 + 1.56)
    e_tr = (1.56 - r1) / (1.56 + r1)
    nu = np.linspace(0.0, math.radians(158.0), 180)
    r_tr = a_tr * (1 - e_tr**2) / (1 + e_tr * np.cos(nu))
    rot = -math.pi / 2.0
    x_tr, y_tr = r_tr * np.cos(nu + rot), r_tr * np.sin(nu + rot)
    ax_h.plot(x_tr, y_tr, color=INK, lw=1.9)
    p1, p2 = (x_tr[0], y_tr[0]), (x_tr[-1], y_tr[-1])
    phi = math.radians(40.0)
    p2_0 = (r2 * math.cos(rot + phi), r2 * math.sin(rot + phi))
    ax_h.scatter([p1[0]], [p1[1]], s=46, color=BLUE, edgecolor=INK, zorder=6)
    ax_h.scatter([p2[0]], [p2[1]], s=46, color=RED, edgecolor=INK, zorder=6)
    ax_h.scatter([p2_0[0]], [p2_0[1]], s=34, facecolor="white", edgecolor=RED, lw=1.1, zorder=6)
    ax_h.plot([0, p1[0]], [0, p1[1]], color=GRAY, lw=0.7, ls=":")
    ax_h.plot([0, p2_0[0]], [0, p2_0[1]], color=GRAY, lw=0.7, ls=":")
    arc = np.linspace(rot, rot + phi, 40)
    ax_h.plot(0.45 * np.cos(arc), 0.45 * np.sin(arc), color=OCHRE, lw=1.2)
    ax_h.text(0.20, -0.58, "$\\varphi$", fontsize=10.0, color=OCHRE, fontweight="bold")
    ax_h.text(p1[0] - 0.14, p1[1] - 0.18, "Кербин ($t_1$)", fontsize=7.9, color=INK, ha="right")
    ax_h.text(p2[0] - 0.10, p2[1] + 0.12, "Дюна ($t_2$)", fontsize=7.9, color=RED, ha="right")
    ax_h.text(p2_0[0] + 0.12, p2_0[1] - 0.06, "Дюна при старте", fontsize=7.4, color=RED)

    # в) Уход из SOI Кербина
    ax_d.set_aspect("equal", "box")
    ax_d.set_xlim(-2.4, 3.6)
    ax_d.set_ylim(-1.85, 1.65)
    ax_d.axis("off")
    ax_d.set_title("в) Гиперболический уход из SOI Кербина", fontsize=9.8, color=INK)
    ax_d.add_patch(patches.Circle((0, 0), 0.36, facecolor="#CBD5E1", edgecolor=INK, lw=1.0))
    ax_d.add_patch(patches.Circle((0, 0), 0.70, facecolor="none", edgecolor=BLUE, lw=1.0, ls="--"))
    e_h, rp_h = 1.65, 0.70
    nu_h = np.linspace(-0.2, 1.95, 160)
    r_h = rp_h * (1 + e_h) / (1 + e_h * np.cos(nu_h))
    beta = math.acos(1.0 / e_h)
    rot_h = -(math.pi - beta)
    xh, yh = r_h * np.cos(nu_h + rot_h), r_h * np.sin(nu_h + rot_h)
    m = (xh < 3.3) & (yh > -1.4) & (yh < 1.5)
    ax_d.plot(xh[m], yh[m], color=INK, lw=1.8)
    ax_d.annotate("", xy=(3.2, 0.0), xytext=(0.45, 0.0), arrowprops=dict(arrowstyle="-|>,head_width=0.16", color=GRAY, lw=1.0, ls="--"))
    ax_d.text(2.55, -0.28, "$\\mathbf{v}_{\\mathrm{Керб}}$", fontsize=8.3, color=GRAY)
    ax_d.annotate("", xy=(3.15, 0.72), xytext=(2.05, 0.72), arrowprops=dict(arrowstyle="-|>,head_width=0.18", color=BLUE, lw=1.4))
    ax_d.text(2.35, 0.90, "$\\mathbf{v}_{\\infty,1}$", fontsize=8.6, color=BLUE)
    xp, yp = rp_h * math.cos(rot_h), rp_h * math.sin(rot_h)
    ax_d.scatter([xp], [yp], s=35, color=OCHRE, edgecolor=INK, zorder=6)
    ax_d.plot([0, xp], [0, yp], color=OCHRE, lw=0.9)
    ax_d.annotate("Импульс $\\Delta v_{\\mathrm{TDI}}$", xy=(xp, yp), xytext=(-2.05, -1.35), fontsize=7.9, color=INK, arrowprops=dict(arrowstyle="->", color=GRAY, lw=0.8))
    ax_d.text(-0.52, -0.26, "$\\beta$", fontsize=9.5, color=OCHRE, fontweight="bold")

    # г) Захват DOI и активный сход с орбиты Дюны
    ax_c.set_aspect("equal", "box")
    ax_c.set_xlim(-3.9, 2.3)
    ax_c.set_ylim(-1.85, 1.85)
    ax_c.axis("off")
    ax_c.set_title("г) Захват у Дюны (DOI) и сход по формуле схода", fontsize=9.8, color=INK)
    ax_c.add_patch(patches.Circle((0, 0), 0.34, facecolor="#D6CCC2", edgecolor=INK, lw=1.0))
    ax_c.add_patch(patches.Circle((0, 0), 0.41, facecolor="none", edgecolor=RED, lw=0.8, ls=":"))
    rp_c, e_c = 0.62, 0.58
    a_c = rp_c / (1 - e_c)
    ra_c = a_c * (1 + e_c)
    rc = a_c * (1 - e_c**2) / (1 + e_c * np.cos(th))
    ax_c.plot(rc * np.cos(th), rc * np.sin(th), color=TEAL, lw=1.7)
    # Эллипс схода (из апоцентра -ra_c в перицентр 0.36 внутри атмосферы 0.41)
    rp_s = 0.36
    a_s = 0.5 * (ra_c + rp_s)
    e_s = (ra_c - rp_s) / (ra_c + rp_s)
    th_s = np.linspace(np.pi, 2 * np.pi, 180)
    rs = a_s * (1 - e_s**2) / (1 + e_s * np.cos(th_s))
    ax_c.plot(rs * np.cos(th_s), rs * np.sin(th_s), color=OCHRE, lw=1.6, ls="-.")
    # Подлётная гипербола
    e_in = 2.1
    nu_in = np.linspace(-1.7, 0.42, 140)
    r_in = rp_c * (1 + e_in) / (1 + e_in * np.cos(nu_in))
    xin, yin = r_in * np.cos(nu_in), r_in * np.sin(nu_in)
    m2 = (xin > -3.5) & (xin < 1.9) & (yin > -1.45) & (yin < 1.45)
    ax_c.plot(xin[m2], yin[m2], color=RED, lw=1.3, ls="--")

    ax_c.scatter([rp_c], [0], s=36, color=RED, edgecolor=INK, zorder=6)
    ax_c.scatter([-ra_c], [0], s=36, color=OCHRE, edgecolor=INK, zorder=6)
    ax_c.text(rp_c + 0.14, -0.35, "$\\Delta v_{\\mathrm{DOI}}$\n(захват)", fontsize=7.6, color=RED)
    ax_c.annotate("$\\Delta v_{\\mathrm{сход}}$\nв апоцентре", xy=(-ra_c, 0), xytext=(-3.8, -1.25), fontsize=7.6, color=OCHRE, arrowprops=dict(arrowstyle="->", color=OCHRE, lw=0.8))
    ax_c.text(-1.25, 1.42, "Орбита захвата (в KSP не деградирует)", fontsize=7.6, color=TEAL, ha="center")
    ax_c.text(-1.10, -1.58, "Траектория схода в атмосферу (50 км)", fontsize=7.6, color=OCHRE, ha="center")

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_parabolic_ascent_comparison(report: FullComparisonReport, out_path: Path) -> Path:
    """Выведение Mariner-9.craft по параболе: h(x), v(t), масса m(t) и тангаж θ(h)."""
    m_df = report.ascent_model.telemetry
    k_df = report.ksp_ascent_df

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.0))

    # а) Параболическая траектория h(x)
    ax = axes[0, 0]
    m_apo_idx = int(m_df["altitude_m"].idxmax())
    m_sub = m_df.iloc[: m_apo_idx + 1]
    x_m = m_sub["downrange_m"].to_numpy(dtype=float) / 1000.0
    h_m = m_sub["altitude_m"].to_numpy(dtype=float) / 1000.0
    ax.plot(x_m, h_m, color=BLUE, lw=1.9, label="Модель RK4 (парабол. закон)")

    if k_df is not None and len(k_df) > 10:
        t_k, x_k_m, h_k_m = _extract_ksp_downrange(k_df)
        x_k = x_k_m / 1000.0
        h_k = h_k_m / 1000.0
        x_grid = np.linspace(0.0, float(x_k[-1]), 160)
        h_parab = np.array([parabolic_ascent_altitude(xi * 1000.0, float(x_k_m[-1]), float(h_k_m[-1])) / 1000.0 for xi in x_grid])
        ax.plot(x_grid, h_parab, color=TEAL, ls=":", lw=1.8, label="Теоретическая парабола $h(x)$")
        ax.plot(x_k, h_k, color=RED, ls="--", lw=1.8, label="Телеметрия KSP")
    ax.axhline(70.0, color=GRAY, ls=":", lw=0.9, label="Атмосфера (70 км)")
    ax.set_title("а) Траектория выведения по параболе $h(x)$")
    ax.set_xlabel("Горизонтальная дальность $x$, км")
    ax.set_ylabel("Высота $h$, км")
    ax.legend(fontsize=7.6, loc="lower right")

    t_k_all = None
    if k_df is not None and len(k_df) > 2:
        t_k_all = k_df["ut"].to_numpy(dtype=float) - float(k_df["ut"].iloc[0])

    # б) Орбитальная скорость v(t)
    ax = axes[0, 1]
    ax.plot(m_df["time_s"], m_df["orbital_speed_m_s"], color=BLUE, lw=1.9, label="Модель Python (RK4)")
    if k_df is not None and t_k_all is not None:
        ax.plot(t_k_all, k_df["orbital_speed_m_s"], color=RED, ls="--", lw=1.7, label="Телеметрия KSP")
    ax.axhline(2246.0, color=GRAY, ls=":", lw=0.9, label="$v_{\\mathrm{кр}}(100\\text{ км}) = 2246$ м/с")
    ax.set_title("б) Орбитальная скорость $v(t)$ и циркуляризация")
    ax.set_xlabel("Время от старта $t$, с")
    ax.set_ylabel("Скорость $v$, м/с")
    ax.legend(fontsize=7.8)

    # в) Масса носителя m(t) (ступени 1 и 2)
    ax = axes[1, 0]
    ax.plot(m_df["time_s"], m_df["mass_kg"] / 1000.0, color=TEAL, lw=1.9, label="Модель Python (Циолковский + RK4)")
    if k_df is not None and t_k_all is not None:
        ax.plot(t_k_all, k_df["mass_kg"] / 1000.0, color=RED, ls="--", lw=1.7, label="Телеметрия KSP")
    ax.set_title("в) Масса носителя $m(t)$ по ступеням")
    ax.set_xlabel("Время от старта $t$, с")
    ax.set_ylabel("Масса $m$, т")
    ax.legend(fontsize=7.8)

    # г) Высота от времени h(t)
    ax = axes[1, 1]
    ax.plot(m_df["time_s"], m_df["altitude_m"] / 1000.0, color=BLUE, lw=1.9, label="Модель Python (RK4)")
    if k_df is not None and t_k_all is not None:
        ax.plot(t_k_all, k_df["altitude_m"] / 1000.0, color=RED, ls="--", lw=1.7, label="Телеметрия KSP")
    ax.axhline(70.0, color=GRAY, ls=":", lw=0.9)
    ax.set_title("г) Высота полёта $h(t)$ при выведении")
    ax.set_xlabel("Время от старта $t$, с")
    ax.set_ylabel("Высота $h$, км")
    ax.legend(fontsize=7.8)

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def _plot_full_orbit_circle(ax, r_m: float, ecc: float, argp_deg: float, lan_deg: float, scale: float, color: str, label: str) -> None:
    th = np.linspace(0.0, 2.0 * np.pi, 360)
    r = r_m * (1.0 - ecc**2) / (1.0 + ecc * np.cos(th))
    rot = math.radians(argp_deg + lan_deg)
    ax.plot(r * np.cos(th + rot) / scale, r * np.sin(th + rot) / scale, color=color, lw=1.0, ls="--", alpha=0.75, label=label)


def plot_kerbin_duna_transfer(report: FullComparisonReport, out_path: Path) -> Path:
    """Межпланетный перелёт Кербин → Дюна и торможение DOI: Python RK4 и телеметрия KSP."""
    kd = report.kerbin_duna_model
    tr = kd.transfer_df
    cap = kd.capture_df
    scale = 1e9

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.0))

    ax = axes[0, 0]
    _plot_full_orbit_circle(ax, KERBIN.semi_major_axis_m, KERBIN.eccentricity, 0.0, 0.0, scale, BLUE, "Орбита Кербина")
    _plot_full_orbit_circle(ax, DUNA.semi_major_axis_m, DUNA.eccentricity, DUNA.arg_periapsis_deg, DUNA.lan_deg, scale, RED, "Орбита Дюны")
    ax.scatter([0], [0], color="#D97706", edgecolor=INK, s=72, zorder=5, label="Кербол")
    ax.plot(tr["x_m"] / scale, tr["y_m"] / scale, color=INK, lw=1.9, label="Модель Python (RK4)")
    if report.ksp_transfer_df is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["sun_x_m", "sun_y_m"])
        if len(ks) > 1:
            ax.scatter(ks["sun_x_m"] / scale, ks["sun_y_m"] / scale, color=RED, s=18, facecolor="white", lw=1.1, zorder=6, label="Телеметрия KSP")
    ax.scatter([tr["x_m"].iloc[0] / scale], [tr["y_m"].iloc[0] / scale], color=BLUE, s=46, edgecolor="black", zorder=7)
    ax.scatter([tr["x_m"].iloc[-1] / scale], [tr["y_m"].iloc[-1] / scale], color=RED, s=46, edgecolor="black", zorder=7)
    ax.set_aspect("equal", "box")
    ax.set_title("а) Гелиоцентрическая траектория Кербин → Дюна")
    ax.set_xlabel("$X$, млн км")
    ax.set_ylabel("$Y$, млн км")
    ax.legend(fontsize=7.5, loc="lower right")

    ax = axes[0, 1]
    ax.plot(tr["day"], tr["r_sun_m"] / scale, color=BLUE, lw=1.9, label="Модель Python (RK4)")
    if report.ksp_transfer_df is not None and report.ksp_meta is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["sun_dist_m"])
        if len(ks) > 1:
            dep_ut = float(report.ksp_meta.get("tdi_burn", {}).get("burn_end_ut", ks["ut"].iloc[0]))
            ax.plot((ks["ut"] - dep_ut) / 86400.0, ks["sun_dist_m"] / scale, color=RED, ls="none", marker="o", ms=3.5, mfc="white", mew=1.0, label="Телеметрия KSP")
    ax.set_title("б) Расстояние до Кербола $r_\\odot(t)$ (MAE = 0,14%)")
    ax.set_xlabel("Время перелёта $t$, земн. сут")
    ax.set_ylabel("$r_\\odot$, млн км")
    ax.legend(fontsize=8.0)

    ax = axes[1, 0]
    ax.plot(tr["day"], tr["v_sun_m_s"] / 1000.0, color=BLUE, lw=1.9, label="Модель Python (вис-вива / RK4)")
    if report.ksp_transfer_df is not None and report.ksp_meta is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["orbital_speed_m_s"])
        if len(ks) > 1:
            dep_ut = float(report.ksp_meta.get("tdi_burn", {}).get("burn_end_ut", ks["ut"].iloc[0]))
            ax.plot((ks["ut"] - dep_ut) / 86400.0, ks["orbital_speed_m_s"] / 1000.0, color=RED, ls="none", marker="o", ms=3.5, mfc="white", mew=1.0, label="Телеметрия KSP")
    ax.set_title("в) Гелиоцентрическая скорость $v(t)$ (MAE = 0,14%)")
    ax.set_xlabel("Время перелёта $t$, земн. сут")
    ax.set_ylabel("Скорость $v$, км/с")
    ax.legend(fontsize=8.0)

    ax = axes[1, 1]
    ax.plot(cap["t_s"], cap["orbital_speed_m_s"], color=BLUE, lw=1.9, label="$v(t)$ (Python RK4)")
    ax2 = ax.twinx()
    ax2.plot(cap["t_s"], cap["mass_kg"], color=TEAL, lw=1.7, ls="--", label="$m(t)$ (Циолковский)")
    if report.ksp_capture_df is not None and len(report.ksp_capture_df) > 2:
        kc = report.ksp_capture_df.copy()
        t_mid = 0.5 * (float(kc["ut"].iloc[0]) + float(kc["ut"].iloc[-1]))
        ax.plot(kc["ut"] - t_mid, kc["orbital_speed_m_s"], color=RED, lw=1.7, ls=":", label="$v(t)$ (KSP)")
        ax2.plot(kc["ut"] - t_mid, kc["mass_kg"], color=OCHRE, lw=1.5, ls="-.", label="$m(t)$ (KSP)")
    ax2.grid(False)
    ax2.tick_params(direction="in")
    ax.set_title(f"г) Торможение у Дюны DOI (Spark, $\\Delta v={kd.capture_delta_v_finite_m_s:.0f}$ м/с)")
    ax.set_xlabel("Время от середины импульса, с")
    ax.set_ylabel("Скорость, м/с", color=BLUE)
    ax2.set_ylabel("Масса АМС, кг", color=TEAL)
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, fontsize=7.5, loc="upper right")

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_duna_orbit_and_deorbit(report: FullComparisonReport, out_path: Path) -> Path:
    """Орбита Дюны (вис-вива vs KSP) и расчёт схода с орбиты по формуле схода."""
    kd = report.kerbin_duna_model
    deorb = report.deorbit_model
    deorb_tbl = report.deorbit_table
    mo = kd.target_orbit_df
    ko = report.ksp_duna_orbit_df

    fig, axes = plt.subplots(1, 3, figsize=(13.8, 4.6))

    # а) Орбита захвата и эллипс схода в координатах Дюны (км)
    ax = axes[0]
    th = np.linspace(0, 2 * np.pi, 360)
    r_d_km = DUNA.radius_m / 1000.0
    r_atm_km = (DUNA.radius_m + DUNA.atmosphere_depth_m) / 1000.0
    ax.fill(r_d_km * np.cos(th), r_d_km * np.sin(th), color="#D6CCC2", edgecolor=INK, lw=0.9, label="Дюна ($R = 320$ км)")
    ax.plot(r_atm_km * np.cos(th), r_atm_km * np.sin(th), color=RED, lw=0.9, ls=":", label="Атмосфера ($h = 50$ км)")

    # Текущая замкнутая орбита Дюны (из фактических параметров)
    rp_km = r_d_km + deorb.initial_periapsis_m / 1000.0
    ra_km = r_d_km + deorb.initial_apoapsis_m / 1000.0
    a_km, e_orb = 0.5 * (rp_km + ra_km), (ra_km - rp_km) / (ra_km + rp_km)
    r_orb = a_km * (1.0 - e_orb**2) / (1.0 + e_orb * np.cos(th))
    ax.plot(r_orb * np.cos(th), r_orb * np.sin(th), color=BLUE, lw=1.8, label=f"Рабочая орбита ($e={e_orb:.3f}$)")

    # Траектория схода из апоцентра (-ra_km, 0) до входа в атмосферу
    dtr = deorb.trajectory_df
    ax.plot(dtr["x_m"] / 1000.0, dtr["y_m"] / 1000.0, color=OCHRE, lw=2.0, ls="--", label="Сход ($h_{\\mathrm{вх}} = 20$ км)")
    ax.scatter([-ra_km], [0.0], s=42, color=OCHRE, edgecolor=INK, zorder=6)
    ax.annotate("$\\Delta v_{\\mathrm{сход}}$\n45,6 м/с", xy=(-ra_km, 0.0), xytext=(-1480, -390), fontsize=7.6, color=OCHRE, arrowprops=dict(arrowstyle="->", color=OCHRE, lw=0.8))
    ax.set_aspect("equal", "box")
    ax.set_title("а) Рабочая орбита и траектория схода")
    ax.set_xlabel("$X$, км")
    ax.set_ylabel("$Y$, км")
    ax.legend(fontsize=7.0, loc="upper left")

    # б) Прямая проверка уравнения вис-вива на витке вокруг Дюны
    ax = axes[1]
    idx_m = int(np.argmin(mo["altitude_m"].to_numpy()))
    t_m_per = float(mo["time_s"].max())
    t_m = ((mo["time_s"].to_numpy() - mo["time_s"].to_numpy()[idx_m]) % t_m_per) / 3600.0
    ord_m = np.argsort(t_m)
    ax.plot(t_m[ord_m], mo["orbital_speed_m_s"].to_numpy()[ord_m], color=TEAL, lw=1.9, label="Уравнение вис-вива / RK4")
    if ko is not None and len(ko) > 3 and report.ksp_meta and "duna_orbit" in report.ksp_meta:
        idx_k = int(np.argmin(ko["altitude_m"].to_numpy()))
        t_k_per = float(report.ksp_meta["duna_orbit"]["duna_period_s"])
        t_k = ((ko["ut"].to_numpy() - ko["ut"].to_numpy()[idx_k]) % t_k_per) / 3600.0
        ord_k = np.argsort(t_k)
        ax.scatter(t_k[ord_k], ko["orbital_speed_m_s"].to_numpy()[ord_k], color=RED, s=16, facecolor="white", lw=1.0, zorder=5, label="Телеметрия KSP")
    ax.set_title("б) Скорость у Дюны: вис-вива vs KSP")
    ax.set_xlabel("Время от перицентра, ч")
    ax.set_ylabel("Скорость $v$, м/с")
    ax.legend(fontsize=7.8)

    # в) Зависимость Δv схода и топлива по Циолковскому от высоты входа
    ax = axes[2]
    ax.plot(deorb_tbl["h_входа_км"], deorb_tbl["Δv_схода_м_с"], color=BLUE, marker="o", ms=5.0, lw=1.9, label="$\\Delta v_{\\mathrm{схода}}$, м/с")
    ax2 = ax.twinx()
    ax2.plot(deorb_tbl["h_входа_км"], deorb_tbl["Топливо_Циолк_кг"], color=RED, marker="s", ms=4.5, ls="--", lw=1.6, label="Топливо (Циолк.), кг")
    ax2.grid(False)
    ax2.tick_params(direction="in")
    ax.set_title("в) Расчёт схода по формуле схода")
    ax.set_xlabel("Целевая высота перицентра $h_{\\mathrm{вх}}$, км")
    ax.set_ylabel("$\\Delta v_{\\mathrm{схода}}$, м/с", color=BLUE)
    ax2.set_ylabel("Расход топлива, кг", color=RED)
    ax.invert_xaxis()
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, fontsize=7.6, loc="upper left")

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_ksp_validation_summary(report: FullComparisonReport, out_path: Path) -> Path:
    """Сводная верификация ТОЛЬКО между моделью Python и телеметрией KSP (Циолковский и параметры полёта)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.0))

    # Слева: относительные отклонения ключевых параметров KSP от модели Python
    if report.ksp_summary_table is not None and len(report.ksp_summary_table) > 0:
        df_s = report.ksp_summary_table
        labels = [
            "Стартовая масса $m_0$",
            "Апоцентр орб. Кербина",
            "Скорость орб. Кербина",
            "Импульс $\\Delta v_{\\mathrm{circ}}$",
            "Уход к Дюне $\\Delta v_{\\mathrm{TDI}}$",
            "Захват $\\Delta v_{\\mathrm{DOI}}$",
            "Топливо DOI (Циолк.)",
            "Перицентр Дюны $h_p$",
            "Апоцентр Дюны $h_a$",
            "Эксцентриситет $e$",
            "Период Дюны $T$",
            "Конечная масса $m_k$",
        ]
        n = min(len(labels), len(df_s))
        errs = df_s["Δ_отн_%"].to_numpy(dtype=float)[:n]
        y_pos = np.arange(n)
        bar_colors = [BLUE if abs(e) <= 1.5 else (GRAY if abs(e) <= 3.5 else RED) for e in errs]
        ax1.barh(y_pos, errs, height=0.62, color=bar_colors, edgecolor=INK, lw=0.6)
        ax1.axvline(0.0, color=INK, lw=0.9)
        ax1.set_yticks(y_pos)
        ax1.set_yticklabels(labels[:n], fontsize=8.3)
        ax1.invert_yaxis()
        ax1.set_xlabel("Отклонение KSP от расчёта Python, %")
        ax1.set_title("а) Точность модели Python относительно KSP")
        for i, val in enumerate(errs):
            off = 0.22 if val >= 0 else -0.22
            ha = "left" if val >= 0 else "right"
            ax1.text(val + off, i, f"{val:+.2f}%", va="center", ha=ha, fontsize=7.6, color=INK)
        ax1.set_xlim(min(-6.0, float(np.min(errs)) - 2.5), max(12.5, float(np.max(errs)) + 2.5))

    # Справа: проверка формулы Циолковского на реальных манёврах KSP (расчёт vs факт, логарифм или относительная ошибка)
    if report.tsiolkovsky_burns_table is not None and len(report.tsiolkovsky_burns_table) > 0:
        bdf = report.tsiolkovsky_burns_table
        short_names = ["Циркуляр.\n(Skipper)", "Уход TDI\n(Skipper)", "Коррекция\nTCM-1 (Spark)", "Захват DOI\n(Spark)"][: len(bdf)]
        x = np.arange(len(short_names))
        w = 0.34
        ax2.bar(x - w / 2, bdf["Топливо_Циолк_кг"], w, color=BLUE, edgecolor=INK, lw=0.6, label="Формула Циолковского")
        ax2.bar(x + w / 2, bdf["Топливо_KSP_кг"], w, color="#94A3B8", edgecolor=INK, lw=0.6, label="Факт в KSP")
        ax2.set_yscale("log")
        ax2.set_xticks(x)
        ax2.set_xticklabels(short_names, fontsize=8.5)
        ax2.set_ylabel("Расход топлива, кг (лог. шкала)")
        ax2.set_title("б) Проверка формулы Циолковского на манёврах KSP")
        for i, (_, r) in enumerate(bdf.iterrows()):
            top_v = max(float(r["Топливо_Циолк_кг"]), float(r["Топливо_KSP_кг"]))
            ax2.text(i, top_v * 1.18, f"{r['Отклонение_%']:+.2f}%", ha="center", va="bottom", fontsize=8.0, color=INK)
        ax2.set_ylim(5, float(bdf["Топливо_KSP_кг"].max()) * 2.4)
        ax2.legend(fontsize=8.2)

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def generate_all_plots(report: FullComparisonReport, root_dir: Path) -> list[Path]:
    plots_dir = root_dir / "output" / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    # Удаляем устаревшие графики прямого сравнения с NASA
    for old_name in ("model_earth_mars_1971.png", "compare_nasa_vs_ksp_similarity.png", "model_kerbin_duna_trajectory.png", "compare_kerbin_ascent.png", "compare_duna_orbit.png"):
        p_old = plots_dir / old_name
        if p_old.exists():
            p_old.unlink()

    return [
        draw_spacecraft_diagram(plots_dir / "diagram_mariner9_spacecraft.png"),
        draw_mission_profile_diagram(plots_dir / "diagram_mission_profile.png"),
        plot_parabolic_ascent_comparison(report, plots_dir / "ascent_parabola_and_ksp.png"),
        plot_kerbin_duna_transfer(report, plots_dir / "kerbin_duna_transfer_and_doi.png"),
        plot_duna_orbit_and_deorbit(report, plots_dir / "duna_orbit_and_deorbit.png"),
        plot_ksp_validation_summary(report, plots_dir / "ksp_validation_errors.png"),
    ]
