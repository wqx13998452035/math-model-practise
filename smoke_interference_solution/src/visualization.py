"""
Plotting helpers for trajectories, smoke balls and occlusion curves.
"""

from __future__ import annotations

import os
from typing import Optional

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np


def plot_3d_scene(
    missiles: dict,
    drones: dict,
    smoke_bombs: list,
    times: np.ndarray,
    t_current: float,
    target_points: Optional[np.ndarray] = None,
    save_path: Optional[str] = None,
) -> None:
    fig = plt.figure(figsize=(12, 8))
    ax = fig.add_subplot(111, projection="3d")

    missile_colors = ["#c1121f", "#f77f00", "#6a4c93"]
    for idx, (name, missile) in enumerate(missiles.items()):
        traj = np.array([missile.position(float(t)) for t in times])
        ax.plot(traj[:, 0], traj[:, 1], traj[:, 2], "--", color=missile_colors[idx % 3], lw=1.5, label=name)
        pos = missile.position(t_current)
        ax.scatter(*pos, color=missile_colors[idx % 3], s=45, marker="^")

    drone_colors = ["#1d4ed8", "#047857", "#0891b2", "#be185d", "#92400e"]
    for idx, (name, drone) in enumerate(drones.items()):
        traj = np.array([drone.position(float(t)) for t in times])
        ax.plot(traj[:, 0], traj[:, 1], traj[:, 2], ":", color=drone_colors[idx % 5], lw=1.5, label=name)
        pos = drone.position(t_current)
        ax.scatter(*pos, color=drone_colors[idx % 5], s=35, marker="o")

    for bomb in smoke_bombs:
        ax.scatter(*bomb.drop_pos, color="#111827", s=15, marker="x")
        ax.scatter(*bomb.burst_pos, color="#4b5563", s=25, marker="*")
        if bomb.is_active(t_current):
            center = bomb.sphere_center(t_current)
            if center is not None:
                u = np.linspace(0, 2 * np.pi, 18)
                v = np.linspace(0, np.pi, 12)
                x = center[0] + bomb.radius * np.outer(np.cos(u), np.sin(v))
                y = center[1] + bomb.radius * np.outer(np.sin(u), np.sin(v))
                z = center[2] + bomb.radius * np.outer(np.ones_like(u), np.cos(v))
                ax.plot_surface(x, y, z, color="#9ca3af", alpha=0.25, linewidth=0)

    theta = np.linspace(0, 2 * np.pi, 50)
    z = np.linspace(0, 10, 5)
    tt, zz = np.meshgrid(theta, z)
    ax.plot_surface(7 * np.cos(tt), 200 + 7 * np.sin(tt), zz, color="#16a34a", alpha=0.25)
    ax.scatter(0, 0, 0, color="black", s=60, marker="x", label="Decoy")

    if target_points is not None:
        ax.scatter(target_points[:, 0], target_points[:, 1], target_points[:, 2], color="#15803d", s=1, alpha=0.2)

    ax.set_xlabel("x / m")
    ax.set_ylabel("y / m")
    ax.set_zlabel("z / m")
    ax.set_title(f"Smoke Interference Scene, t={t_current:.1f}s")
    ax.set_xlim(-500, 20500)
    ax.set_ylim(-3500, 3000)
    ax.set_zlim(0, 2300)
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=160)
    plt.close(fig)


def plot_occlusion_ratio_over_time(
    times: np.ndarray,
    ratios: np.ndarray,
    threshold: float = 0.8,
    save_path: Optional[str] = None,
    title: str = "Occlusion Ratio Over Time",
) -> None:
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(times, ratios, color="#2563eb", lw=1.7, label="Occlusion ratio")
    ax.axhline(threshold, color="#dc2626", ls="--", lw=1.2, label=f"threshold={threshold:g}")
    ax.fill_between(times, 0, ratios, where=ratios >= threshold, color="#16a34a", alpha=0.25)
    ax.set_xlabel("time / s")
    ax.set_ylabel("ratio")
    ax.set_title(title)
    ax.set_ylim(0, 1.05)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=160)
    plt.close(fig)


def plot_pso_convergence(pso, save_path: Optional[str] = None, title: str = "PSO Convergence") -> None:
    fig, ax = plt.subplots(figsize=(8, 4))
    it = np.arange(1, len(pso.best_fitness_history) + 1)
    ax.plot(it, pso.best_fitness_history, color="#dc2626", lw=1.7, label="best")
    ax.plot(it, pso.mean_fitness_history, color="#2563eb", lw=1.1, ls="--", label="mean personal best")
    ax.set_xlabel("iteration")
    ax.set_ylabel("fitness / s")
    ax.set_title(title)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=160)
    plt.close(fig)
