"""Deterministic Raman curve-fitting ground built on lmfit."""

from typing import Any
import numpy as np
from lmfit import Model
from lmfit.models import (
    ConstantModel,
    GaussianModel,
    LinearModel,
    LorentzianModel,
    PseudoVoigtModel,
)

PEAK_MODELS = {
    "gaussian": GaussianModel,
    "lorentzian": LorentzianModel,
    "pseudo_voigt": PseudoVoigtModel,
}


def despike_spectrum(
    y: np.ndarray,
    threshold: float = 5.0,
    half_window: int = 7,
) -> tuple[np.ndarray, list[int]]:
    """Remove sharp cosmic-ray spikes (1 to several pixels, positive or negative) via local median."""
    if threshold <= 0:
        raise ValueError("despike threshold must be positive.")
    if half_window < 1:
        raise ValueError("despike half_window must be >= 1.")

    y_clean = y.astype(float).copy()
    n = len(y_clean)
    local_med = np.empty(n, dtype=float)

    for i in range(n):
        neighbors = [
            y_clean[j]
            for j in range(max(0, i - half_window), min(n, i + half_window + 1))
            if j != i
        ]
        local_med[i] = float(np.median(neighbors))

    diff = np.abs(y_clean - local_med)
    mad = float(np.median(diff))
    scale = 1.4826 * mad if mad > 0 else float(np.std(diff)) or 1.0

    spike_indices = [int(i) for i in range(n) if diff[i] > threshold * scale]
    for idx in spike_indices:
        y_clean[idx] = local_med[idx]

    return y_clean, spike_indices


def _centered_quadratic(
    x: np.ndarray,
    c0: float = 0.0,
    c1: float = 0.0,
    c2: float = 0.0,
    x_mid: float = 0.0,
) -> np.ndarray:
    dx = x - x_mid
    return c0 + c1 * dx + c2 * (dx ** 2)


def fit_spectrum(
    x: np.ndarray,
    y: np.ndarray,
    peaks: list[dict[str, Any]],
    *,
    baseline: str = "linear",
    despike_threshold: float | None = None,
    despike_half_window: int = 7,
) -> dict[str, Any]:
    """Fit a composite Raman model with strict physical bounds and residual diagnostics."""
    if not peaks:
        raise ValueError("At least one peak must be specified.")
    if baseline not in ("none", "constant", "linear", "quadratic"):
        raise ValueError(f"Unsupported baseline type: {baseline}")

    # 1. Optional cosmic-ray removal (agent decides whether and how aggressively to run it)
    despiked_indices: list[int] = []
    y_work = y.astype(float).copy()
    if despike_threshold is not None:
        y_work, despiked_indices = despike_spectrum(
            y_work,
            threshold=despike_threshold,
            half_window=despike_half_window,
        )

    # 2. Build composite lmfit model + enforce physical constraints
    model = None
    params = None

    for idx, peak in enumerate(peaks):
        ptype = peak.get("type")
        if ptype not in PEAK_MODELS:
            raise ValueError(f"Unknown peak type: {ptype}")

        amplitude = float(peak["amplitude"])
        center = float(peak["center"])
        sigma = float(peak["sigma"])

        if amplitude <= 0:
            raise ValueError(f"Peak {idx}: amplitude must be > 0 (got {amplitude}).")
        if sigma <= 0:
            raise ValueError(f"Peak {idx}: sigma must be > 0 (got {sigma}).")

        prefix = f"p{idx}_"
        comp = PEAK_MODELS[ptype](prefix=prefix)
        comp_params = comp.make_params(amplitude=amplitude, center=center, sigma=sigma)

        comp_params[f"{prefix}amplitude"].set(min=0.0)
        comp_params[f"{prefix}sigma"].set(min=1e-6)
        comp_params[f"{prefix}center"].set(min=float(np.min(x)), max=float(np.max(x)))

        if ptype == "pseudo_voigt":
            fraction = float(peak.get("fraction", 0.5))
            if not (0.0 <= fraction <= 1.0):
                raise ValueError(f"Peak {idx}: fraction must be in [0, 1] (got {fraction}).")
            comp_params[f"{prefix}fraction"].set(value=fraction, min=0.0, max=1.0)

        if model is None:
            model = comp
            params = comp_params
        else:
            model = model + comp
            params.update(comp_params)

    if baseline == "constant":
        bg = ConstantModel(prefix="bg_")
        params.update(bg.make_params(c=float(np.median(y_work))))
        model = bg if model is None else model + bg
    elif baseline == "linear":
        bg = LinearModel(prefix="bg_")
        params.update(bg.make_params(slope=0.0, intercept=float(np.median(y_work))))
        model = bg if model is None else model + bg
    elif baseline == "quadratic":
        bg = Model(_centered_quadratic, prefix="bg_")
        bg.set_param_hint("x_mid", value=float(np.mean(x)), vary=False)
        params.update(bg.make_params(c0=float(np.median(y_work)), c1=0.0, c2=0.0))
        model = bg if model is None else model + bg

    # 3. Run deterministic fit
    result = model.fit(y_work, params, x=x)
    residuals = y_work - result.best_fit

    fit_rmse = float(np.sqrt(np.mean(residuals**2)))
    ss_res = float(np.sum(residuals**2))
    ss_tot = float(np.sum((y_work - np.mean(y_work)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0

    # Top 3 largest residual points — the agent's "eyes" for deciding what to adjust next
    top_idx = np.argsort(np.abs(residuals))[-3:][::-1]
    top_residuals = [
        {"x": float(x[i]), "residual": round(float(residuals[i]), 3)}
        for i in top_idx
    ]

    return {
        "success": bool(result.success),
        "fit_rmse": round(fit_rmse, 4),
        "r2": round(r2, 6),
        "aic": round(float(result.aic), 3),
        "despiked_indices": despiked_indices,
        "fitted_params": {k: round(float(v), 6) for k, v in result.best_values.items()},
        "top_residuals": top_residuals,
    }
