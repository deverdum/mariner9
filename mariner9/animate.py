"""Светлая научная 2D-анимация миссии «Маринер-9» в системе Кербол (GIF).

Отображает только физически сопоставимую систему Кербин → Дюна (без некорректного
наложения на реальный Марс):
  - Слева: гелиоцентрический перелёт Кербин → Дюна (Python RK4 + реальные точки KSP).
  - Справа: движение по эллиптической орбите Дюны и траектория активного схода по формуле схода.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.animation as animation
import matplotlib.pyplot as plt
import numpy as np

from .compare import FullComparisonReport
from .constants import DUNA, KERBIN

INK = "#1E293B"
BLUE = "#1B4965"
RED = "#A61C1C"
OCHRE = "#B45309"
TEAL = "#2D6A4F"


def _orbit_xy(a: float, e: float, argp_deg: float, lan_deg: float, scale: float) -> tuple[np.ndarray, np.ndarray]:
    th = np.linspace(0.0, 2.0 * np.pi, 320)
    r = a * (1.0 - e**2) / (1.0 + e * np.cos(th))
    rot = math.radians(argp_deg + lan_deg)
    return r * np.cos(th + rot) / scale, r * np.sin(th + rot) / scale


def generate_trajectory_animation(
    report: FullComparisonReport,
    out_gif: Path,
    n_frames: int = 84,
    fps: int = 16,
) -> Path:
    """Создаёт строгую светлую 2-панельную GIF-анимацию перелёта Кербин → Дюна и орбиты/схода у Дюны."""
    kd = report.kerbin_duna_model
    tr_kd = kd.transfer_df
    deorb = report.deorbit_model
    d_orb = kd.target_orbit_df
    d_deorb = deorb.trajectory_df

    idx_kd = np.linspace(0, len(tr_kd) - 1, n_frames).astype(int)
    # На правой панели: первые 60% кадров — виток на орбите Дюны, последние 40% — сход по формуле схода
    n_orb_frames = int(n_frames * 0.60)
    n_deorb_frames = n_frames - n_orb_frames
    idx_orb = np.linspace(0, len(d_orb) - 1, n_orb_frames).astype(int)
    idx_deorb = np.linspace(0, len(d_deorb) - 1, n_deorb_frames).astype(int)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 5.4), dpi=130)
    fig.patch.set_facecolor("white")

    for ax in (ax1, ax2):
        ax.set_facecolor("white")
        ax.tick_params(direction="in", top=True, right=True, colors=INK, labelsize=8.4)
        for sp in ax.spines.values():
            sp.set_color("#334155")
            sp.set_linewidth(0.85)
        ax.grid(True, color="#CBD5E1", linestyle=":", linewidth=0.7)
        ax.set_aspect("equal", "box")

    # Левая панель: Гелиоцентрический перелёт Кербин -> Дюна
    scale_k = 1e9
    kx, ky = _orbit_xy(KERBIN.semi_major_axis_m, KERBIN.eccentricity, 0.0, 0.0, scale_k)
    dx, dy = _orbit_xy(DUNA.semi_major_axis_m, DUNA.eccentricity, DUNA.arg_periapsis_deg, DUNA.lan_deg, scale_k)
    ax1.plot(kx, ky, color=BLUE, lw=0.95, ls="--", alpha=0.75)
    ax1.plot(dx, dy, color=RED, lw=0.95, ls="--", alpha=0.75)
    ax1.scatter([0], [0], color="#D97706", edgecolor=INK, lw=0.7, s=85, zorder=5)
    if report.ksp_transfer_df is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["sun_x_m", "sun_y_m"])
        if len(ks) > 1:
            ax1.scatter(ks["sun_x_m"] / scale_k, ks["sun_y_m"] / scale_k, color=RED, facecolor="white", s=14, lw=0.85, zorder=4, label="Точки KSP")
    ax1.set_xlim(-24.5, 24.5)
    ax1.set_ylim(-24.5, 24.5)
    ax1.set_xlabel("$X$, млн км", color=INK)
    ax1.set_ylabel("$Y$, млн км", color=INK)
    ax1.set_title("а) Перелёт Кербин → Дюна (RK4 + KSP)", color=INK, fontsize=10.2, fontweight="semibold")

    # Правая панель: Орбита Дюны и активный сход по формуле схода (в км)
    th = np.linspace(0, 2 * np.pi, 320)
    r_d = DUNA.radius_m / 1000.0
    r_atm = (DUNA.radius_m + DUNA.atmosphere_depth_m) / 1000.0
    ax2.fill(r_d * np.cos(th), r_d * np.sin(th), color="#D6CCC2", edgecolor=INK, lw=0.9)
    ax2.plot(r_atm * np.cos(th), r_atm * np.sin(th), color=RED, lw=0.9, ls=":", label="Атмосфера (50 км)")
    ax2.plot(d_orb["x_m"] / 1000.0, d_orb["y_m"] / 1000.0, color=BLUE, lw=1.1, ls="--", alpha=0.6, label="Орбита захвата")
    ax2.plot(d_deorb["x_m"] / 1000.0, d_deorb["y_m"] / 1000.0, color=OCHRE, lw=1.1, ls="-.", alpha=0.75, label="Эллипс схода")
    ax2.set_xlim(-2250, 950)
    ax2.set_ylim(-1450, 1450)
    ax2.set_xlabel("$X$, км", color=INK)
    ax2.set_ylabel("$Y$, км", color=INK)
    ax2.set_title("б) Орбита Дюны и сход по формуле схода", color=INK, fontsize=10.2, fontweight="semibold")

    bbox_kw = dict(boxstyle="square,pad=0.35", facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=0.8)

    (trail_kd,) = ax1.plot([], [], color=INK, lw=1.9)
    (pt_kerbin,) = ax1.plot([], [], "o", color=BLUE, ms=7.0, mec=INK, mew=0.6, label="Кербин")
    (pt_duna,) = ax1.plot([], [], "o", color=RED, ms=6.2, mec=INK, mew=0.6, label="Дюна")
    (pt_sc_kd,) = ax1.plot([], [], "s", color="white", mec=INK, ms=5.5, mew=1.4, label="Маринер-9")
    txt_kd = ax1.text(0.03, 0.04, "", transform=ax1.transAxes, color=INK, fontsize=8.0, family="monospace", bbox=bbox_kw)

    (trail_d,) = ax2.plot([], [], color=TEAL, lw=2.0)
    (pt_sc_d,) = ax2.plot([], [], "s", color="white", mec=INK, ms=5.8, mew=1.4, label="АМС")
    txt_d = ax2.text(0.03, 0.04, "", transform=ax2.transAxes, color=INK, fontsize=8.0, family="monospace", bbox=bbox_kw)

    ax1.legend(loc="lower right", facecolor="white", edgecolor="#CBD5E1", fontsize=7.5)
    ax2.legend(loc="upper left", facecolor="white", edgecolor="#CBD5E1", fontsize=7.5)
    plt.tight_layout()

    def update(frame: int):
        ik = int(idx_kd[frame])
        trail_kd.set_data(tr_kd["x_m"].iloc[: ik + 1] / scale_k, tr_kd["y_m"].iloc[: ik + 1] / scale_k)
        pt_kerbin.set_data([tr_kd["origin_x_m"].iloc[ik] / scale_k], [tr_kd["origin_y_m"].iloc[ik] / scale_k])
        pt_duna.set_data([tr_kd["target_x_m"].iloc[ik] / scale_k], [tr_kd["target_y_m"].iloc[ik] / scale_k])
        pt_sc_kd.set_data([tr_kd["x_m"].iloc[ik] / scale_k], [tr_kd["y_m"].iloc[ik] / scale_k])
        txt_kd.set_text(
            f"t = {tr_kd['day'].iloc[ik]:5.1f} / {kd.transfer_time_days:.1f} сут\n"
            f"r = {tr_kd['r_sun_m'].iloc[ik]/scale_k:5.2f} млн км\n"
            f"v = {tr_kd['v_sun_m_s'].iloc[ik]/1000.0:5.2f} км/с"
        )

        if frame < n_orb_frames:
            io = int(idx_orb[frame])
            trail_d.set_color(TEAL)
            trail_d.set_data(d_orb["x_m"].iloc[: io + 1] / 1000.0, d_orb["y_m"].iloc[: io + 1] / 1000.0)
            pt_sc_d.set_data([d_orb["x_m"].iloc[io] / 1000.0], [d_orb["y_m"].iloc[io] / 1000.0])
            txt_d.set_text(
                f"Этап: орбита Дюны\n"
                f"h = {d_orb['altitude_m'].iloc[io]/1000.0:6.1f} км\n"
                f"v = {d_orb['orbital_speed_m_s'].iloc[io]:6.1f} м/с"
            )
        else:
            id_ = int(idx_deorb[frame - n_orb_frames])
            trail_d.set_color(OCHRE)
            trail_d.set_data(d_deorb["x_m"].iloc[: id_ + 1] / 1000.0, d_deorb["y_m"].iloc[: id_ + 1] / 1000.0)
            pt_sc_d.set_data([d_deorb["x_m"].iloc[id_] / 1000.0], [d_deorb["y_m"].iloc[id_] / 1000.0])
            txt_d.set_text(
                f"Этап: сход (Δv={deorb.deorbit_delta_v_m_s:.1f} м/с)\n"
                f"h = {d_deorb['altitude_m'].iloc[id_]/1000.0:6.1f} км\n"
                f"v = {d_deorb['orbital_speed_m_s'].iloc[id_]:6.1f} м/с"
            )
        return trail_kd, pt_kerbin, pt_duna, pt_sc_kd, txt_kd, trail_d, pt_sc_d, txt_d

    ani = animation.FuncAnimation(fig, update, frames=n_frames, interval=1000 // fps, blit=False)
    out_gif.parent.mkdir(parents=True, exist_ok=True)
    ani.save(str(out_gif), writer=animation.PillowWriter(fps=fps))
    plt.close(fig)
    return out_gif
