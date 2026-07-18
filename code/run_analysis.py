from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import find_peaks, savgol_filter


ROOT = Path(__file__).resolve().parents[1]
RAW = Path("/home/wqx/B题/附件")
OUT = ROOT / "results" / "analysis"
FIG = ROOT / "paper" / "figures"
CLEAN = ROOT / "workspace" / "data_clean"


@dataclass
class SampleSpec:
    file: str
    material: str
    angle_deg: float
    q: str


SAMPLES = [
    SampleSpec("附件1.xlsx", "SiC", 10.0, "Q2"),
    SampleSpec("附件2.xlsx", "SiC", 15.0, "Q2"),
    SampleSpec("附件3.xlsx", "Si", 10.0, "Q3"),
    SampleSpec("附件4.xlsx", "Si", 15.0, "Q3"),
]


def ensure_dirs() -> None:
    for path in [OUT, FIG, CLEAN]:
        path.mkdir(parents=True, exist_ok=True)


def sic_n(sigma_cm: np.ndarray) -> np.ndarray:
    """4H-SiC ordinary-index Sellmeier approximation; lambda in micrometers."""
    lam = 1e4 / sigma_cm
    n2 = (
        1
        + 0.20075 * lam**2 / (lam**2 + 12.07224)
        + 5.54861 * lam**2 / (lam**2 - 0.02641)
        + 35.65066 * lam**2 / (lam**2 - 1268.24708)
    )
    return np.sqrt(np.maximum(n2, 1.0))


def si_n(sigma_cm: np.ndarray) -> np.ndarray:
    """Weak-dispersion approximation in the tested mid-IR band."""
    return np.full_like(sigma_cm, 3.42, dtype=float)


def refractive_index(material: str, sigma_cm: np.ndarray) -> np.ndarray:
    return sic_n(sigma_cm) if material == "SiC" else si_n(sigma_cm)


def load_sample(spec: SampleSpec) -> pd.DataFrame:
    df = pd.read_excel(RAW / spec.file)
    df = df.rename(columns={df.columns[0]: "sigma_cm", df.columns[1]: "reflectance_pct"})
    df = df.replace([np.inf, -np.inf], np.nan).dropna()
    df = df[df["sigma_cm"] > 0].copy()
    # The first row in every attachment is a zero artifact at 399.6747 cm-1.
    df = df[df["reflectance_pct"] > 0].copy()
    df["material"] = spec.material
    df["angle_deg"] = spec.angle_deg
    df.to_csv(CLEAN / f"{Path(spec.file).stem}_clean.csv", index=False)
    return df


def detrended_signal(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    sigma = df["sigma_cm"].to_numpy(float)
    r = df["reflectance_pct"].to_numpy(float)
    step = float(np.median(np.diff(sigma)))
    # Window is about 120 cm-1, large enough to remove background while preserving fringes.
    win = max(51, int(round(120 / step)) | 1)
    if win >= len(r):
        win = (len(r) // 2) * 2 - 1
    baseline = savgol_filter(r, win, 3)
    y = r - baseline
    return sigma, r, y


def analysis_mask(spec: SampleSpec, sigma: np.ndarray) -> np.ndarray:
    if spec.material == "SiC":
        return sigma >= 1100
    return (sigma >= 430) & (sigma <= 1800)


def fft_thickness(df: pd.DataFrame, spec: SampleSpec) -> dict:
    sigma, r, y = detrended_signal(df)
    mask = analysis_mask(spec, sigma)
    sigma = sigma[mask]
    r = r[mask]
    d_sigma = float(np.median(np.diff(sigma)))
    cm_window = 800 if spec.material == "SiC" else 650
    win = max(51, int(round(cm_window / d_sigma)) | 1)
    win = min(win, (len(r) // 2) * 2 - 1)
    y = r - savgol_filter(r, win, 3)
    window = np.hanning(len(y))
    spec_amp = np.abs(np.fft.rfft((y - y.mean()) * window))
    freqs = np.fft.rfftfreq(len(y), d=d_sigma)
    valid = (freqs > 0.001) & (freqs < 0.05)
    k = np.argmax(spec_amp[valid])
    freq = freqs[valid][k]
    n_eff = float(np.mean(refractive_index(spec.material, sigma)))
    alpha = math.sqrt(n_eff**2 - math.sin(math.radians(spec.angle_deg)) ** 2)
    thickness_um = 1e4 * freq / (2 * alpha)
    return {
        "fringe_frequency_cycles_per_cm": float(freq),
        "n_eff": n_eff,
        "thickness_um": float(thickness_um),
    }


def peak_thickness(df: pd.DataFrame, spec: SampleSpec) -> dict:
    sigma, r, y = detrended_signal(df)
    mask = analysis_mask(spec, sigma)
    sigma = sigma[mask]
    r = r[mask]
    step = float(np.median(np.diff(sigma)))
    cm_window = 800 if spec.material == "SiC" else 650
    win = max(51, int(round(cm_window / step)) | 1)
    win = min(win, (len(r) // 2) * 2 - 1)
    y = r - savgol_filter(r, win, 3)
    prominence = max(np.std(y) * 0.35, 0.15)
    min_distance = int((150 if spec.material == "SiC" else 180) / step)
    peaks, props = find_peaks(y, prominence=prominence, distance=min_distance)
    troughs, _ = find_peaks(-y, prominence=prominence, distance=min_distance)
    rows = []
    for idx, kind in [(peaks, "peak"), (troughs, "trough")]:
        s = sigma[idx]
        if len(s) < 3:
            continue
        ds = np.diff(s)
        if spec.material == "SiC" and len(ds) >= 6:
            # Early points are still affected by the SiC reststrahlen edge; keep stable intervals.
            ds = ds[2:]
            s_left = s[:-1][2:]
            s_right = s[1:][2:]
        else:
            s_left = s[:-1]
            s_right = s[1:]
        centers = (s_left + s_right) / 2
        n_mid = refractive_index(spec.material, centers)
        alpha = np.sqrt(n_mid**2 - np.sin(math.radians(spec.angle_deg)) ** 2)
        d_um = 1e4 / (2 * alpha * ds)
        for c, delta, d in zip(centers, ds, d_um):
            if 0 < d < 200:
                rows.append((kind, c, delta, d))
    tbl = pd.DataFrame(rows, columns=["kind", "center_sigma_cm", "delta_sigma_cm", "thickness_um"])
    tbl = tbl[(tbl["delta_sigma_cm"] > 5) & (tbl["delta_sigma_cm"] < 500)]
    if len(tbl):
        q1, q3 = tbl["thickness_um"].quantile([0.25, 0.75])
        iqr = q3 - q1
        robust = tbl[(tbl["thickness_um"] >= q1 - 1.5 * iqr) & (tbl["thickness_um"] <= q3 + 1.5 * iqr)]
    else:
        robust = tbl
    out_csv = OUT / f"{Path(spec.file).stem}_peak_intervals.csv"
    tbl.to_csv(out_csv, index=False)
    return {
        "interval_count": int(len(robust)),
        "thickness_um_mean": float(robust["thickness_um"].mean()),
        "thickness_um_std": float(robust["thickness_um"].std(ddof=1)),
        "thickness_um_median": float(robust["thickness_um"].median()),
        "interval_table": str(out_csv.relative_to(ROOT)),
    }


def fringe_visibility(df: pd.DataFrame) -> dict:
    sigma, r, y = detrended_signal(df)
    peaks, _ = find_peaks(y, prominence=max(np.std(y) * 0.35, 0.2), distance=40)
    troughs, _ = find_peaks(-y, prominence=max(np.std(y) * 0.35, 0.2), distance=40)
    if len(peaks) == 0 or len(troughs) == 0:
        return {"visibility_median": None, "reflectance_range_pct": float(np.ptp(r))}
    upper = np.median(r[peaks])
    lower = np.median(r[troughs])
    visibility = (upper - lower) / (upper + lower)
    return {"visibility_median": float(visibility), "reflectance_range_pct": float(np.ptp(r))}


def plot_sample(df: pd.DataFrame, spec: SampleSpec) -> None:
    sigma, r, y = detrended_signal(df)
    label = Path(spec.file).stem.replace("附件", "attachment_")
    fig, axes = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
    axes[0].plot(sigma, r, lw=0.8, color="#245c73")
    axes[0].set_ylabel("Reflectance (%)")
    axes[0].set_title(f"{spec.material}, {spec.angle_deg:g} deg, {label}")
    axes[1].plot(sigma, y, lw=0.8, color="#8a4f2a")
    axes[1].set_xlabel("Wavenumber (cm$^{-1}$)")
    axes[1].set_ylabel("Detrended")
    fig.tight_layout()
    fig.savefig(FIG / f"{Path(spec.file).stem}_spectrum.png", dpi=180)
    plt.close(fig)


def weighted_group(rows: list[dict], material: str, method_key: str) -> dict:
    vals = [r[method_key]["thickness_um_median" if method_key == "peak" else "thickness_um"] for r in rows if r["material"] == material]
    stds = [max(r[method_key].get("thickness_um_std", 0.05), 0.05) for r in rows if r["material"] == material]
    weights = 1 / np.square(stds)
    mean = float(np.sum(np.array(vals) * weights) / np.sum(weights))
    spread = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
    return {"weighted_mean_um": mean, "angle_spread_um": spread, "angle_values_um": vals}


def main() -> None:
    ensure_dirs()
    rows = []
    for spec in SAMPLES:
        df = load_sample(spec)
        plot_sample(df, spec)
        peak = peak_thickness(df, spec)
        fft = fft_thickness(df, spec)
        visibility = fringe_visibility(df)
        rows.append(
            {
                "file": spec.file,
                "q": spec.q,
                "material": spec.material,
                "angle_deg": spec.angle_deg,
                "rows": int(len(df)),
                "sigma_min_cm": float(df["sigma_cm"].min()),
                "sigma_max_cm": float(df["sigma_cm"].max()),
                "reflectance_min_pct": float(df["reflectance_pct"].min()),
                "reflectance_max_pct": float(df["reflectance_pct"].max()),
                "peak": peak,
                "fft": fft,
                "visibility": visibility,
            }
        )

    summary = {
        "samples": rows,
        "combined": {
            "SiC_peak": weighted_group(rows, "SiC", "peak"),
            "SiC_fft": weighted_group(rows, "SiC", "fft"),
            "Si_peak": weighted_group(rows, "Si", "peak"),
            "Si_fft": weighted_group(rows, "Si", "fft"),
        },
        "multi_beam_diagnostic": {
            "rule": "large sustained fringe visibility and high baseline reflectance indicate stronger Fabry-Perot multi-beam effect",
            "SiC_visibility_median": [r["visibility"]["visibility_median"] for r in rows if r["material"] == "SiC"],
            "Si_visibility_median": [r["visibility"]["visibility_median"] for r in rows if r["material"] == "Si"],
        },
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    pd.json_normalize(rows).to_csv(OUT / "sample_summary.csv", index=False)
    print(json.dumps(summary["combined"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")
    main()
