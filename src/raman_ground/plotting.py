"""Standalone Matplotlib visualization helpers for Raman curve fitting."""

from copy import deepcopy
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")  # Safe non-interactive backend for WSL / headless runs
import matplotlib.pyplot as plt
import numpy as np
from lmfit.models import ConstantModel, LinearModel, PolynomialModel

from raman_ground.fitter import PEAK_MODELS, despike_spectrum, fit_spectrum

# Consistent project palette
PALETTE = {
    "data": "#1F1F2E",
    "gaussian": "#00BFFF",       # Deep sky blue
    "lorentzian": "#C71585",     # Medium violet red
    "pseudo_voigt": "#9932CC",   # Dark orchid
    "winning": "#9932CC",        # Dark orchid
    "component": "#9370DB",      # Medium purple
    "residual": "#C71585",       # Medium violet red
    "highlight": "#00BFFF",      # Deep sky blue
}


def evaluate_fitted_curve(
    x: np.ndarray,
    peaks: list[dict[str, Any]],
    fitted_params: dict[str, float],
    baseline: str = "linear",
) -> tuple[np.ndarray, list[np.ndarray]]:
    """Reconstruct total fitted curve and individual peak curves from fit_spectrum output."""
    x_arr = np.asarray(x, dtype=float)
    total = np.zeros_like(x_arr)
    components: list[np.ndarray] = []

    for idx, peak in enumerate(peaks):
        prefix = f"p{idx}_"
        comp_model = PEAK_MODELS[peak["type"]](prefix=prefix)
        comp_params = comp_model.make_params()
        for pname in comp_params:
            if pname in fitted_params:
                comp_params[pname].set(value=fitted_params[pname])
        comp_y = comp_model.eval(params=comp_params, x=x_arr)
        components.append(comp_y)
        total += comp_y

    if baseline == "constant":
        bg = ConstantModel(prefix="bg_")
        bg_params = bg.make_params(c=fitted_params.get("bg_c", 0.0))
        total += bg.eval(params=bg_params, x=x_arr)
    elif baseline == "linear":
        bg = LinearModel(prefix="bg_")
        bg_params = bg.make_params(
            slope=fitted_params.get("bg_slope", 0.0),
            intercept=fitted_params.get("bg_intercept", 0.0),
        )
        total += bg.eval(params=bg_params, x=x_arr)
    elif baseline == "quadratic":
        dx = x_arr - fitted_params.get("bg_x_mid", float(np.mean(x_arr)))
        total += (
            fitted_params.get("bg_c0", 0.0)
            + fitted_params.get("bg_c1", 0.0) * dx
            + fitted_params.get("bg_c2", 0.0) * (dx ** 2)
        )
        total += bg.eval(params=bg_params, x=x_arr)

    return total, components


def plot_model_comparison(
    x: np.ndarray,
    y: np.ndarray,
    base_peaks: list[dict[str, Any]],
    *,
    baseline: str = "linear",
    despike_threshold: float | None = 6.0,
    title: str = "Line-Shape Comparison: Gaussian vs. Lorentzian vs. Pseudo-Voigt",
    save_path: str | Path | None = None,
) -> dict[str, dict[str, Any]]:
    """Fit all 3 line-shape families on the same spectrum and plot them together."""
    y_work = y.astype(float).copy()
    if despike_threshold is not None:
        y_work, _ = despike_spectrum(y_work, threshold=despike_threshold)

    fig, ax = plt.subplots(figsize=(9, 5), dpi=150)
    ax.plot(x, y_work, color=PALETTE["data"], lw=1.2, alpha=0.8, label="Spectrum (despiked)")

    results_by_model: dict[str, dict[str, Any]] = {}
    labels = {
        "gaussian": "Gaussian",
        "lorentzian": "Lorentzian",
        "pseudo_voigt": "Pseudo-Voigt",
    }

    for model_type in ("gaussian", "lorentzian", "pseudo_voigt"):
        trial_peaks = deepcopy(base_peaks)
        for p in trial_peaks:
            p["type"] = model_type
            if model_type == "pseudo_voigt":
                p.setdefault("fraction", 0.5)

        res = fit_spectrum(
            x,
            y,
            trial_peaks,
            baseline=baseline,
            despike_threshold=despike_threshold,
        )
        results_by_model[model_type] = res
        y_fit, _ = evaluate_fitted_curve(x, trial_peaks, res["fitted_params"], baseline=baseline)

        ax.plot(
            x,
            y_fit,
            color=PALETTE[model_type],
            lw=2.0,
            label=f"{labels[model_type]} (R²={res['r2']:.4f}, AIC={res['aic']:.1f})",
        )

    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_xlabel("Raman Shift [cm⁻¹]")
    ax.set_ylabel("Intensity [counts]")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(frameon=True)
    fig.tight_layout()

    if save_path is not None:
        out = Path(save_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out)
    plt.close(fig)

    return results_by_model


def plot_winning_fit(
    x: np.ndarray,
    y: np.ndarray,
    peaks: list[dict[str, Any]],
    fit_result: dict[str, Any],
    *,
    baseline: str = "linear",
    despike_threshold: float | None = 6.0,
    title: str = "Winning Raman Fit & Residuals",
    save_path: str | Path | None = None,
) -> None:
    """Plot top panel (data, total fit, individual peaks) and bottom panel (residuals)."""
    y_work = y.astype(float).copy()
    if despike_threshold is not None:
        y_work, _ = despike_spectrum(y_work, threshold=despike_threshold)

    y_fit, components = evaluate_fitted_curve(
        x, peaks, fit_result["fitted_params"], baseline=baseline
    )
    residuals = y_work - y_fit

    fig, (ax_top, ax_bot) = plt.subplots(
        2,
        1,
        figsize=(9, 6.5),
        dpi=150,
        sharex=True,
        gridspec_kw={"height_ratios": [3, 1]},
    )

    # Top panel: spectrum, total fit, and individual peak components
    ax_top.plot(x, y_work, color=PALETTE["data"], lw=1.2, alpha=0.8, label="Spectrum")
    ax_top.plot(
        x,
        y_fit,
        color=PALETTE["winning"],
        lw=2.2,
        label=f"Total Fit (R²={fit_result['r2']:.4f}, RMSE={fit_result['rmse']:.2f})",
    )
    for idx, comp_y in enumerate(components):
        ax_top.plot(
            x,
            comp_y,
            color=PALETTE["component"],
            lw=1.3,
            linestyle="--",
            alpha=0.85,
            label=f"Peak {idx} ({peaks[idx]['type']})",
        )

    ax_top.set_title(title, fontsize=12, fontweight="bold")
    ax_top.set_ylabel("Intensity [counts]")
    ax_top.grid(True, linestyle="--", alpha=0.35)
    ax_top.legend(frameon=True)

    # Bottom panel: residuals + top_residuals markers
    ax_bot.axhline(0.0, color="#666666", lw=1.0, linestyle=":")
    ax_bot.plot(x, residuals, color=PALETTE["residual"], lw=1.1, label="Residuals")

    for pt in fit_result.get("top_residuals", []):
        ax_bot.scatter(
            [pt["x"]],
            [pt["residual"]],
            color=PALETTE["highlight"],
            edgecolor="black",
            zorder=5,
            s=36,
        )

    ax_bot.set_xlabel("Raman Shift [cm⁻¹]")
    ax_bot.set_ylabel("Residual")
    ax_bot.grid(True, linestyle="--", alpha=0.35)
    fig.tight_layout()

    if save_path is not None:
        out = Path(save_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out)
    plt.close(fig)