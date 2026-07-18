"""
Vectorized occlusion geometry for the smoke interference model.
"""

from __future__ import annotations

import numpy as np


TARGET_CENTER = np.array([0.0, 200.0, 5.0])
TARGET_RADIUS = 7.0
TARGET_HEIGHT = 10.0
TARGET_Z_BOTTOM = 0.0
TARGET_Z_TOP = 10.0


def sample_target_points(n_theta: int = 36, n_h: int = 12, n_r: int = 5) -> np.ndarray:
    """Sample the visible surface of the cylindrical true target."""
    points: list[list[float]] = []
    thetas = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    heights = np.linspace(TARGET_Z_BOTTOM, TARGET_Z_TOP, n_h)

    for phi in thetas:
        x = TARGET_RADIUS * np.cos(phi)
        y = TARGET_CENTER[1] + TARGET_RADIUS * np.sin(phi)
        for z in heights:
            points.append([x, y, z])

    radii = np.linspace(0.0, TARGET_RADIUS, n_r)
    for r in radii:
        for phi in thetas:
            points.append([r * np.cos(phi), TARGET_CENTER[1] + r * np.sin(phi), TARGET_Z_TOP])

    return np.asarray(points, dtype=float)


def line_sphere_intersection(
    p1: np.ndarray,
    p2: np.ndarray,
    sphere_center: np.ndarray,
    sphere_radius: float,
) -> bool:
    """Return whether segment p1-p2 intersects a sphere."""
    v = p2 - p1
    vv = float(np.dot(v, v))
    if vv <= 1e-12:
        return bool(np.linalg.norm(p1 - sphere_center) <= sphere_radius)

    lam = float(np.dot(sphere_center - p1, v) / vv)
    lam = min(1.0, max(0.0, lam))
    closest = p1 + lam * v
    return bool(np.linalg.norm(closest - sphere_center) <= sphere_radius)


def compute_occlusion_ratio(
    missile_pos: np.ndarray,
    target_points: np.ndarray,
    smoke_centers: list[np.ndarray],
    smoke_radius: float = 10.0,
) -> float:
    """Compute the fraction of target samples occluded by at least one smoke ball."""
    if not smoke_centers:
        return 0.0

    points = np.asarray(target_points, dtype=float)
    vectors = points - missile_pos[None, :]
    denom = np.einsum("ij,ij->i", vectors, vectors)
    denom = np.where(denom <= 1e-12, 1e-12, denom)

    occluded = np.zeros(points.shape[0], dtype=bool)
    r2 = smoke_radius * smoke_radius
    for center in smoke_centers:
        to_center = center - missile_pos
        lam = vectors @ to_center / denom
        lam = np.clip(lam, 0.0, 1.0)
        closest = missile_pos[None, :] + lam[:, None] * vectors
        dist2 = np.einsum("ij,ij->i", closest - center[None, :], closest - center[None, :])
        occluded |= dist2 <= r2

    return float(np.mean(occluded))


def active_smoke_centers(smoke_bombs: list, t: float) -> list[np.ndarray]:
    """Return centers of all active smoke balls at time t."""
    centers = []
    for bomb in smoke_bombs:
        if bomb.is_active(t):
            center = bomb.sphere_center(t)
            if center is not None and center[2] >= -50.0:
                centers.append(center)
    return centers


def occlusion_series(
    missile,
    smoke_bombs: list,
    target_points: np.ndarray,
    dt: float = 0.1,
    threshold: float = 0.8,
    t_end: float | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, list[tuple[float, float]]]:
    """Evaluate occlusion ratio and effective intervals for one missile."""
    if t_end is None:
        t_end = missile.T_arrival
    times = np.arange(0.0, t_end + 0.5 * dt, dt)
    ratios = np.zeros_like(times)

    for idx, t in enumerate(times):
        centers = active_smoke_centers(smoke_bombs, float(t))
        ratios[idx] = compute_occlusion_ratio(missile.position(float(t)), target_points, centers)

    mask = ratios >= threshold
    total = float(np.sum(mask) * dt)
    intervals = mask_to_intervals(times, mask, dt)
    return times, ratios, mask, total, intervals


def mask_to_intervals(times: np.ndarray, mask: np.ndarray, dt: float) -> list[tuple[float, float]]:
    """Convert a boolean time mask to closed-open intervals."""
    intervals: list[tuple[float, float]] = []
    start = None
    for t, active in zip(times, mask):
        if active and start is None:
            start = float(t)
        elif not active and start is not None:
            intervals.append((start, float(t)))
            start = None
    if start is not None:
        intervals.append((start, float(times[-1] + dt)))
    return intervals


def interval_duration(intervals: list[tuple[float, float]]) -> float:
    return float(sum(max(0.0, b - a) for a, b in intervals))
