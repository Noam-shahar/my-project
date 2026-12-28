"""MCP server exposing the deterministic raman_ground fitter to agents."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from mcp.server import MCPServer

from raman_ground.fitter import PEAK_MODELS, despike_spectrum, fit_spectrum

# PART 1 & 2 — Server identity, paths, physical limits, and call logging
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUTS_DIR = REPO_ROOT / "benchmark" / "inputs"
CASE_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")

LIMITS: dict[str, Any] = {
    "allowed_peak_types": sorted(PEAK_MODELS.keys()),
    "allowed_baselines": ["none", "constant", "linear", "quadratic"],
    "amplitude_min_exclusive": 0.0,
    "sigma_min_exclusive": 0.0,
    "pseudo_voigt_fraction_range": [0.0, 1.0],
    "despike_threshold_min_exclusive": 0.0,
    "despike_half_window_min": 1,
    "center_bounds": "within spectrum x_range [min(x), max(x)]",
}

mcp = MCPServer("raman-ground")


def resolve_case_path(
    case_id: str,
    inputs_dir: str | Path = DEFAULT_INPUTS_DIR,
) -> Path:
    """Resolve an anonymized case_id strictly inside benchmark/inputs/."""
    if not isinstance(case_id, str) or not CASE_ID_RE.fullmatch(case_id):
        raise ValueError(
            f"Invalid case_id {case_id!r}: must match ^[A-Za-z0-9_-]+$ with no path separators or extensions."
        )

    base = Path(inputs_dir).resolve()
    candidate = base / f"{case_id}.json"

    if candidate.is_symlink():
        raise ValueError(f"Symlink escape blocked for case_id {case_id!r}.")

    resolved = candidate.resolve()
    if resolved.parent != base or not resolved.is_relative_to(base):
        raise ValueError(f"Path traversal blocked for case_id {case_id!r}.")
    if not resolved.is_file():
        raise ValueError(f"Unknown case_id {case_id!r}: file not found in inputs directory.")

    return resolved


def _load_case(case_id: str) -> dict[str, Any]:
    path = resolve_case_path(case_id)
    return json.loads(path.read_text(encoding="utf-8"))


def _reply(tool: str, inputs: dict[str, Any], answer: dict[str, Any]) -> str:
    log_path = Path(os.environ.get("CALL_LOG") or (REPO_ROOT / "runs" / "calls.jsonl"))
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tool": tool,
        "inputs": inputs,
        "answer": answer,
    }
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, allow_nan=False) + "\n")
    return json.dumps(answer, allow_nan=False)


def _compute_regional_residuals(
    x: np.ndarray,
    y: np.ndarray,
    peaks: list[dict[str, Any]],
    baseline: str,
    despike_threshold: float | None,
    despike_half_window: int,
    fitted_params: dict[str, float],
    n_regions: int = 8,
) -> list[dict[str, float]]:
    """Summarize residuals across contiguous Raman shift regions."""
    y_work = y.astype(float).copy()
    if despike_threshold is not None:
        y_work, _ = despike_spectrum(
            y_work,
            threshold=despike_threshold,
            half_window=despike_half_window,
        )

    y_hat = np.zeros_like(x, dtype=float)
    for idx, peak in enumerate(peaks):
        ptype = peak["type"]
        prefix = f"p{idx}_"
        comp = PEAK_MODELS[ptype]()
        kwargs: dict[str, float] = {
            "amplitude": fitted_params[f"{prefix}amplitude"],
            "center": fitted_params[f"{prefix}center"],
            "sigma": fitted_params[f"{prefix}sigma"],
        }
        if ptype == "pseudo_voigt":
            kwargs["fraction"] = fitted_params[f"{prefix}fraction"]
        y_hat += comp.eval(x=x, **kwargs)

    if baseline == "constant":
        y_hat += fitted_params["bg_c"]
    elif baseline == "linear":
        y_hat += fitted_params["bg_slope"] * x + fitted_params["bg_intercept"]
    elif baseline == "quadratic":
        dx = x - fitted_params["bg_x_mid"]
        y_hat += (
            fitted_params["bg_c0"]
            + fitted_params["bg_c1"] * dx
            + fitted_params["bg_c2"] * (dx ** 2)
        )

    residuals = y_work - y_hat
    regions: list[dict[str, float]] = []
    for chunk in np.array_split(np.arange(len(x)), n_regions):
        if len(chunk) == 0:
            continue
        r_chunk = residuals[chunk]
        regions.append(
            {
                "x_start": round(float(x[chunk[0]]), 3),
                "x_end": round(float(x[chunk[-1]]), 3),
                "mean_residual": round(float(np.mean(r_chunk)), 3),
                "max_abs_residual": round(float(np.max(np.abs(r_chunk))), 3),
            }
        )
    return regions


# PART 3 & 4 — MCP tools (menu + single deterministic ground call)
@mcp.tool()
def list_cases() -> str:
    """List available anonymized benchmark case_id values in benchmark/inputs/.

    Returns JSON with key `cases` (sorted list of case_id strings).
    """
    cases = sorted(
        p.stem
        for p in DEFAULT_INPUTS_DIR.glob("*.json")
        if p.is_file() and not p.is_symlink() and CASE_ID_RE.fullmatch(p.stem)
    )
    return _reply("list_cases", {}, {"cases": cases})


@mcp.tool()
def inspect_spectrum(case_id: str, n_bins: int = 12) -> str:
    """Return a compact physical summary of a corrupted Raman spectrum.

    Args:
        case_id: Anonymized benchmark case identifier (e.g. 'case_01').
        n_bins: Number of contiguous Raman shift bins across the window (1..64, default 12).

    Returns JSON with x_range (cm^-1), y_summary (counts), and binned profile.
    """
    inputs = {"case_id": case_id, "n_bins": n_bins}
    try:
        if not isinstance(n_bins, int) or n_bins < 1 or n_bins > 64:
            raise ValueError("n_bins must be an integer between 1 and 64.")
        data = _load_case(case_id)
        x = np.asarray(data["x"], dtype=float)
        y = np.asarray(data["y_corrupted"], dtype=float)

        bins = []
        for chunk in np.array_split(np.arange(len(x)), n_bins):
            if len(chunk) == 0:
                continue
            bins.append(
                {
                    "x_start": round(float(x[chunk[0]]), 3),
                    "x_end": round(float(x[chunk[-1]]), 3),
                    "y_min": round(float(np.min(y[chunk])), 3),
                    "y_median": round(float(np.median(y[chunk])), 3),
                    "y_max": round(float(np.max(y[chunk])), 3),
                }
            )

        answer = {
            "case_id": data["case_id"],
            "n_points": int(len(x)),
            "x_unit": data["x_unit"],
            "y_unit": data["y_unit"],
            "x_range": [round(float(x[0]), 3), round(float(x[-1]), 3)],
            "y_summary": {
                "min": round(float(np.min(y)), 3),
                "max": round(float(np.max(y)), 3),
                "median": round(float(np.median(y)), 3),
                "p05": round(float(np.percentile(y, 5)), 3),
                "p95": round(float(np.percentile(y, 95)), 3),
            },
            "bins": bins,
        }
        return _reply("inspect_spectrum", inputs, answer)
    except (ValueError, KeyError, TypeError) as err:
        return _reply("inspect_spectrum", inputs, {"error": str(err)})


@mcp.tool()
def fit_case(
    case_id: str,
    peaks: list[dict[str, Any]],
    baseline: str = "linear",
    despike_threshold: float | None = None,
    despike_half_window: int = 7,
) -> str:
    """Run one deterministic lmfit curve fit on an anonymized benchmark case.

    Args:
        case_id: Anonymized benchmark case identifier (e.g. 'case_01').
        peaks: Non-empty list of peak dicts, each with keys:
            - type: 'gaussian' | 'lorentzian' | 'pseudo_voigt'
            - center: initial Raman shift in cm^-1 (within spectrum x_range)
            - amplitude: initial area (> 0, counts * cm^-1)
            - sigma: initial width (> 0, cm^-1)
            - fraction: optional for 'pseudo_voigt' only (0 <= fraction <= 1, default 0.5)
        baseline: 'none' | 'constant' | 'linear' | 'quadratic' (default 'linear').
        despike_threshold: Optional positive MAD threshold for local-median despiking (counts).
        despike_half_window: Half-window in pixels for despiking (>= 1, default 7).

    Returns JSON with fit_rmse, r2, aic, despiked_indices, fitted_params,
    top_residuals, regional_residuals (8 bins), and physical limits.
    """
    inputs = {
        "case_id": case_id,
        "peaks": peaks,
        "baseline": baseline,
        "despike_threshold": despike_threshold,
        "despike_half_window": despike_half_window,
    }
    try:
        data = _load_case(case_id)
        x = np.asarray(data["x"], dtype=float)
        y = np.asarray(data["y_corrupted"], dtype=float)

        result = fit_spectrum(
            x,
            y,
            peaks,
            baseline=baseline,
            despike_threshold=despike_threshold,
            despike_half_window=despike_half_window,
        )
        regional_residuals = _compute_regional_residuals(
            x,
            y,
            peaks,
            baseline,
            despike_threshold,
            despike_half_window,
            result["fitted_params"],
        )

        answer = {
            "case_id": data["case_id"],
            **result,
            "regional_residuals": regional_residuals,
            "limits": LIMITS,
        }
        return _reply("fit_case", inputs, answer)
    except (ValueError, KeyError, TypeError) as err:
        return _reply("fit_case", inputs, {"error": str(err)})


if __name__ == "__main__":
    mcp.run()
