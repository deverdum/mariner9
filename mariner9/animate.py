"""Светлая научная 2D-анимация межпланетного перелёта АМС «Маринер-9» (GIF).

Синхронно показывает перелёт Земля → Марс (1971) и перелёт Кербин → Дюна (RK4 + KSP)
в строгом академическом оформлении без тёмных неоновых эффектов.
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
from .constants import AU_M, DUNA, EARTH, KERBIN, MARS

INK = "#1E293B"
BLUE = "#1B4965"
RED = "#A61C1C"
GRAY = "#64748B"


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
    """Создаёт строгую светлую двухпанельную GIF-анимацию перелёта Маринер-9."""
    em = report.earth_mars_model
    kd = report.kerbin_duna_model
    tr_em = em.transfer_df
    tr_kd = kd.transfer_df

    idx_em = np.linspace(0, len(tr_em) - 1, n_frames).astype(int)
    idx_kd = np.linspace(0, len(tr_kd) - 1, n_frames).astype(int)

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

    # Левая панель: Солнечная система (а.е.)
    ex, ey = _orbit_xy(EARTH.semi_major_axis_m, EARTH.eccentricity, EARTH.arg_periapsis_deg, EARTH.lan_deg, AU_M)
    mx, my = _orbit_xy(MARS.semi_major_axis_m, MARS.eccentricity, MARS.arg_periapsis_deg, MARS.lan_deg, AU_M)
    ax1.plot(ex, ey, color=BLUE, lw=0.95, ls="--", alpha=0.7)
    ax1.plot(mx, my, color=RED, lw=0.95, ls="--", alpha=0.7)
    ax1.scatter([0], [0], color="#D97706", edgecolor=INK, lw=0.7, s=85, zorder=5)
    ax1.set_xlim(-1.82, 1.82)
    ax1.set_ylim(-1.82, 1.82)
    ax1.set_xlabel("$X$, а.е.", color=INK)
    ax1.set_ylabel("$Y$, а.е.", color=INK)
    ax1.set_title("NASA «Маринер-9» (Земля → Марс, 1971)", color=INK, fontsize=10.2, fontweight="semibold")

    # Правая панель: Система Кербол (млн км)
    scale_k = 1e9
    kx, ky = _orbit_xy(KERBIN.semi_major_axis_m, KERBIN.eccentricity, 0.0, 0.0, scale_k)
    dx, dy = _orbit_xy(DUNA.semi_major_axis_m, DUNA.eccentricity, DUNA.arg_periapsis_deg, DUNA.lan_deg, scale_k)
    ax2.plot(kx, ky, color=BLUE, lw=0.95, ls="--", alpha=0.7)
    ax2.plot(dx, dy, color=RED, lw=0.95, ls="--", alpha=0.7)
    ax2.scatter([0], [0], color="#D97706", edgecolor=INK, lw=0.7, s=85, zorder=5)
    if report.ksp_transfer_df is not None:
        ks = report.ksp_transfer_df[report.ksp_transfer_df["body"] == "Sun"].dropna(subset=["sun_x_m", "sun_y_m"])
        if len(ks) > 1:
            ax2.scatter(
                ks["sun_x_m"] / scale_k,
                ks["sun_y_m"] / scale_k,
                color=RED,
                facecolor="white",
                s=14,
                lw=0.8,
                zorder=4,
                label="Точки KSP",
            )
    ax2.set_xlim(-24.5, 24.5)
    ax2.set_ylim(-24.5, 24.5)
    ax2.set_xlabel("$X$, млн км", color=INK)
    ax2.set_ylabel("$Y$, млн км", color=INK)
    ax2.set_title("Симуляция KSP (Кербин → Дюна)", color=INK, fontsize=10.2, fontweight="semibold")

    (trail_em,) = ax1.plot([], [], color=INK, lw=1.9)
    (pt_earth,) = ax1.plot([], [], "o", color=BLUE, ms=7.2, mec=INK, mew=0.6, label="Земля")
    (pt_mars,) = ax1.plot([], [], "o", color=RED, ms=6.2, mec=INK, mew=0.6, label="Марс")
    (pt_sc_em,) = ax1.plot([], [], "s", color="white", mec=INK, ms=5.5, mew=1.4, label="Маринер-9")
    bbox_kw = dict(boxstyle="square,pad=0.35", facecolor="#F8FAFC", edgecolor="#CBD5E1", lw=0.8)
    txt_em = ax1.text(0.03, 0.04, "", transform=ax1.transAxes, color=INK, fontsize=8.0, family="monospace", bbox=bbox_kw)

    (trail_kd,) = ax2.plot([], [], color=INK, lw=1.9)
    (pt_kerbin,) = ax2.plot([], [], "o", color=BLUE, ms=7.2, mec=INK, mew=0.6, label="Кербин")
    (pt_duna,) = ax2.plot([], [], "o", color=RED, ms=6.2, mec=INK, mew=0.6, label="Дюна")
    (pt_sc_kd,) = ax2.plot([], [], "s", color="white", mec=INK, ms=5.5, mew=1.4, label="Маринер-9")
    txt_kd = ax2.text(0.03, 0.04, "", transform=ax2.transAxes, color=INK, fontsize=8.0, family="monospace", bbox=bbox_kw)

    ax1.legend(loc="upper right", facecolor="white", edgecolor="#CBD5E1", fontsize=7.6)
    ax2.legend(loc="lower right", facecolor="white", edgecolor="#CBD5E1", fontsize=7.6)
    plt.tight_layout()

    def update(frame: int):
        ie = int(idx_em[frame])
        ik = int(idx_kd[frame])

        trail_em.set_data(tr_em["x_m"].iloc[: ie + 1] / AU_M, tr_em["y_m"].iloc[: ie + 1] / AU_M)
        pt_earth.set_data([tr_em["origin_x_m"].iloc[ie] / AU_M], [tr_em["origin_y_m"].iloc[ie] / AU_M])
        pt_mars.set_data([tr_em["target_x_m"].iloc[ie] / AU_M], [tr_em["target_y_m"].iloc[ie] / AU_M])
        pt_sc_em.set_data([tr_em["x_m"].iloc[ie] / AU_M], [tr_em["y_m"].iloc[ie] / AU_M])
        txt_em.set_text(
            f"t = {tr_em['day'].iloc[ie]:5.1f} / {em.transfer_time_days:.1f} сут\n"
            f"r = {tr_em['r_sun_m'].iloc[ie]/AU_M:5.3f} а.е.\n"
            f"v = {tr_em['v_sun_m_s'].iloc[ie]/1000.0:5.2f} км/с"
        )

        trail_kd.set_data(tr_kd["x_m"].iloc[: ik + 1] / scale_k, tr_kd["y_m"].iloc[: ik + 1] / scale_k)
        pt_kerbin.set_data([tr_kd["origin_x_m"].iloc[ik] / scale_k], [tr_kd["origin_y_m"].iloc[ik] / scale_k])
        pt_duna.set_data([tr_kd["target_x_m"].iloc[ik] / scale_k], [tr_kd["target_y_m"].iloc[ik] / scale_k])
        pt_sc_kd.set_data([tr_kd["x_m"].iloc[ik] / scale_k], [tr_kd["y_m"].iloc[ik] / scale_k])
        txt_kd.set_text(
            f"t = {tr_kd['day'].iloc[ik]:5.1f} / {kd.transfer_time_days:.1f} сут\n"
            f"r = {tr_kd['r_sun_m'].iloc[ik]/scale_k:5.2f} млн км\n"
            f"v = {tr_kd['v_sun_m_s'].iloc[ik]/1000.0:5.2f} км/с"
        )
        return trail_em, pt_earth, pt_mars, pt_sc_em, txt_em, trail_kd, pt_kerbin, pt_duna, pt_sc_kd, txt_kd

    ani = animation.FuncAnimation(fig, update, frames=n_frames, interval=1000 // fps, blit=False)
    out_gif.parent.mkdir(parents=True, exist_ok=True)
    ani.save(str(out_gif), writer=animation.PillowWriter(fps=fps))
    plt.close(fig)
    return out_gif
