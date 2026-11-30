"""Deterministic perturbation module ("meshubash" = corrupted/distorted in Hebrew)."""

from typing import Any
import numpy as np


def corrupt_spectrum(
    x: np.ndarray,
    y: np.ndarray,
    *,
    seed: int = 42,
    noise_std: float = 15.0,
    baseline_offset: float = 0.0,
    baseline_slope: float = 0.0,
    n_spikes: int = 2,
    spike_height: float = 800.0,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Inject controlled noise, linear baseline drift, and cosmic-ray spikes."""
    rng = np.random.default_rng(seed)
    y_out = y.astype(float).copy()

    # 1. Gaussian noise
    if noise_std > 0:
        y_out += rng.normal(0.0, noise_std, size=len(y_out))

    # 2. Linear baseline drift (centered around the middle of x)
    x_centered = x - np.mean(x)
    y_out += baseline_offset + baseline_slope * x_centered

    # 3. Cosmic-ray spikes (positive or negative, 1-pixel wide)
    spike_indices: list[int] = []
    spike_signs: list[int] = []
    if n_spikes > 0:
        chosen = rng.choice(len(y_out), size=n_spikes, replace=False)
        signs = rng.choice([-1, 1], size=n_spikes)
        for idx, sign in zip(chosen, signs):
            y_out[idx] += sign * spike_height
            spike_indices.append(int(idx))
            spike_signs.append(int(sign))

    info = {
        "seed": seed,
        "noise_std": noise_std,
        "baseline_offset": baseline_offset,
        "baseline_slope": baseline_slope,
        "spike_indices": spike_indices,
        "spike_signs": spike_signs,
        "spike_height": spike_height,
    }
    return y_out, info