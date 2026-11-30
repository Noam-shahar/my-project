from pathlib import Path
import numpy as np


def load_spectrum(path: str | Path) -> tuple[np.ndarray, np.ndarray]:
    """Load a two-column Raman .txt file (skipping the header row)."""
    data = np.loadtxt(path, skiprows=1)
    x = data[:, 0]
    y = data[:, 1]
    return x, y


def load_and_subtract(
    signal_path: str | Path,
    background_path: str | Path,
) -> tuple[np.ndarray, np.ndarray]:
    """Load signal and background files and return (x, signal - background)."""
    x_sig, y_sig = load_spectrum(signal_path)
    x_bg, y_bg = load_spectrum(background_path)

    if not np.array_equal(x_sig, x_bg):
        raise ValueError("Signal and background x-axes do not match.")

    return x_sig, y_sig - y_bg