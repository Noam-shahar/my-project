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
    baseline_quad: float = 0.0,
    n_spikes: int = 2,
    spike_height: float = 800.0,
    spike_width: int = 1,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Inject controlled noise, linear/quadratic baseline drift, and cosmic-ray spikes."""
    if spike_width < 1:
        raise ValueError("spike_width must be >= 1")

    rng = np.random.default_rng(seed)
    y_out = y.astype(float).copy()
    n_pts = len(y_out)

    # 1. Gaussian noise
    if noise_std > 0:
        y_out += rng.normal(0.0, noise_std, size=n_pts)

    # 2. Polynomial baseline drift (centered around the middle of x)
    x_centered = x - np.mean(x)
    y_out += baseline_offset + baseline_slope * x_centered + baseline_quad * (x_centered ** 2)

    # 3. Cosmic-ray spikes (1-pixel or multi-pixel clusters, positive or negative)
    spike_indices: list[int] = []
    spike_signs: list[int] = []
    if n_spikes > 0:
        max_start = max(1, n_pts - spike_width + 1)
        chosen_starts = rng.choice(max_start, size=min(n_spikes, max_start), replace=False)
        signs = rng.choice([-1, 1], size=len(chosen_starts))
        for start_idx, sign in zip(chosen_starts, signs):
            for offset in range(spike_width):
                idx = int(start_idx + offset)
                if idx < n_pts:
                    y_out[idx] += sign * spike_height
                    spike_indices.append(idx)
                    spike_signs.append(int(sign))

    info = {
        "seed": seed,
        "noise_std": noise_std,
        "baseline_offset": baseline_offset,
        "baseline_slope": baseline_slope,
        "baseline_quad": baseline_quad,
        "spike_indices": spike_indices,
        "spike_signs": spike_signs,
        "spike_height": spike_height,
        "spike_width": spike_width,
    }
    return y_out, info