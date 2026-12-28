from pathlib import Path
import re
import numpy as np

# Lab calibration constants derived from Calibration/*.txt (cali.txt)
P2K_CM_PER_PIXEL = 0.1521          # 1 / |p1| from linear calibration fit
REF_PIXEL_15788 = 520.2            # Pixel position of the 15788 cm^-1 reference line
LASER_WAVENUMBER = 15788.0         # Reference laser wavenumber [cm^-1]
CALIBRATION_OFFSET = 2.0           # Empirical spectrometer offset [cm^-1]


def extract_window_wavenumber(path: str | Path) -> float:
    """Extract the spectrometer center wavenumber (e.g., 15000) from filename."""
    stem = Path(path).stem.replace("_", "")
    match = re.search(r"(\d+(?:\.\d+)?)", stem)
    if not match:
        raise ValueError(f"Could not extract window wavenumber from filename: {path}")
    return float(match.group(1))


def pixels_to_raman_shift(
    pixels: np.ndarray,
    window_wavenumber: float,
    p2k: float = P2K_CM_PER_PIXEL,
    ref_pixel: float = REF_PIXEL_15788,
    laser_wavenumber: float = LASER_WAVENUMBER,
    offset: float = CALIBRATION_OFFSET,
) -> np.ndarray:
    """Convert raw detector pixel indices to Raman shift [cm^-1]."""
    relative_shift = (pixels - ref_pixel) * p2k + (window_wavenumber - laser_wavenumber) + offset
    return -relative_shift


def load_spectrum(
    path: str | Path,
    calibrate: bool = True,
    window_wavenumber: float | None = None,
    edge_crop: int = 0,
    sort_ascending: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Load a two-column Raman .txt file, optionally crop edges, calibrate, and sort ascending."""
    if edge_crop < 0:
        raise ValueError("edge_crop must be non-negative.")

    data = np.loadtxt(path, skiprows=1)
    x = data[:, 0]
    y = data[:, 1]

    if edge_crop > 0:
        if 2 * edge_crop >= len(x):
            raise ValueError(f"edge_crop={edge_crop} is too large for spectrum of length {len(x)}.")
        x = x[edge_crop:-edge_crop]
        y = y[edge_crop:-edge_crop]

    if calibrate:
        k_win = window_wavenumber if window_wavenumber is not None else extract_window_wavenumber(path)
        x = pixels_to_raman_shift(x, window_wavenumber=k_win)

    if sort_ascending and len(x) > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[::-1].copy()

    return x, y


def load_and_subtract(
    signal_path: str | Path,
    background_path: str | Path,
    calibrate: bool = True,
    window_wavenumber: float | None = None,
    edge_crop: int = 0,
    sort_ascending: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Load signal and background files, subtract background, and return (x, y_net)."""
    k_win = window_wavenumber
    if calibrate and k_win is None:
        k_win = extract_window_wavenumber(signal_path)

    x_sig, y_sig = load_spectrum(
        signal_path,
        calibrate=calibrate,
        window_wavenumber=k_win,
        edge_crop=edge_crop,
        sort_ascending=sort_ascending,
    )
    x_bg, y_bg = load_spectrum(
        background_path,
        calibrate=calibrate,
        window_wavenumber=k_win,
        edge_crop=edge_crop,
        sort_ascending=sort_ascending,
    )

    if not np.allclose(x_sig, x_bg):
        raise ValueError("Signal and background x-axes do not match.")

    return x_sig, y_sig - y_bg


def discover_spectrum_pairs(data_dir: str | Path = "data") -> list[tuple[Path, Path]]:
    """Find all matching (signal.txt, signal__.txt) pairs in data_dir sorted by wavenumber."""
    base = Path(data_dir)
    pairs: list[tuple[float, Path, Path]] = []

    for sig_path in base.glob("*.txt"):
        if sig_path.stem.endswith("__"):
            continue
        bg_path = sig_path.with_name(f"{sig_path.stem}__{sig_path.suffix}")
        if bg_path.exists():
            k_win = extract_window_wavenumber(sig_path)
            pairs.append((k_win, sig_path, bg_path))

    pairs.sort(key=lambda item: item[0])
    return [(sig, bg) for _, sig, bg in pairs]