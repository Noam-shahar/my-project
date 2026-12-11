import numpy as np
import pytest

from raman_ground.fitter import despike_spectrum, fit_spectrum
from raman_ground.loader import load_and_subtract
from raman_ground.meshubash import corrupt_spectrum


def test_meshubash_determinism_and_seed_variation():
    x, y = load_and_subtract("data/15000.txt", "data/15000__.txt")
    y1, info1 = corrupt_spectrum(x, y, seed=42)
    y2, info2 = corrupt_spectrum(x, y, seed=42)
    y3, _ = corrupt_spectrum(x, y, seed=99)

    assert np.array_equal(y1, y2)
    assert info1 == info2
    assert not np.array_equal(y1, y)
    assert not np.array_equal(y1, y3)


def test_bidirectional_despiking_catches_positive_and_negative_spikes():
    y = np.zeros(100, dtype=float)
    y[25] = 500.0
    y[75] = -500.0

    y_clean, indices = despike_spectrum(y, threshold=5.0)
    assert 25 in indices
    assert 75 in indices
    assert y_clean[25] == 0.0
    assert y_clean[75] == 0.0


@pytest.mark.parametrize(
    "bad_peak",
    [
        {"type": "lorentzian", "center": 500.0, "amplitude": -10.0, "sigma": 10.0},
        {"type": "lorentzian", "center": 500.0, "amplitude": 100.0, "sigma": 0.0},
        {"type": "pseudo_voigt", "center": 500.0, "amplitude": 100.0, "sigma": 10.0, "fraction": 1.5},
        {"type": "unknown", "center": 500.0, "amplitude": 100.0, "sigma": 10.0},
    ],
)
def test_physical_bounds_rejected(bad_peak):
    x = np.linspace(0, 1000, 100)
    y = np.ones_like(x)
    with pytest.raises(ValueError):
        fit_spectrum(x, y, [bad_peak])


def test_doublet_fit_converges_on_real_ccl4_data():
    x, y = load_and_subtract("data/15000.txt", "data/15000__.txt")
    guess = [
        {"type": "lorentzian", "center": 787.0, "amplitude": 7600.0, "sigma": 9.0},
        {"type": "lorentzian", "center": 755.0, "amplitude": 7600.0, "sigma": 9.0},
    ]
    res = fit_spectrum(x, y, guess, despike_threshold=6.0)

    assert res["success"] is True
    assert res["r2"] > 0.99
    assert res["rmse"] < 15.0
    assert 578 in res["despiked_indices"]
    assert 198 in res["despiked_indices"]
    assert 168 in res["despiked_indices"]


def test_end_to_end_meshubash_then_fitter():
    x, y = load_and_subtract("data/15000.txt", "data/15000__.txt")
    y_bad, _ = corrupt_spectrum(x, y, seed=42)

    guess = [
            {"type": "lorentzian", "center": 787.0, "amplitude": 7600.0, "sigma": 9.0},
            {"type": "lorentzian", "center": 755.0, "amplitude": 7600.0, "sigma": 9.0},
        ]
    res1 = fit_spectrum(x, y_bad, guess, despike_threshold=6.0)
    res2 = fit_spectrum(x, y_bad, guess, despike_threshold=6.0)

    assert res1 == res2
    assert res1["success"] is True
    assert res1["r2"] > 0.90
    assert 558 in res1["despiked_indices"]
    assert 718 in res1["despiked_indices"]