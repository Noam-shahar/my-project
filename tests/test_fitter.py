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
    assert res["fit_rmse"] < 15.0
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

def test_pseudo_voigt_outperforms_lorentzian_on_real_ccl4_data():
    x, y = load_and_subtract("data/15000.txt", "data/15000__.txt", edge_crop=120)
    lor_guess = [
        {"type": "lorentzian", "center": 787.0, "amplitude": 7600.0, "sigma": 9.0},
        {"type": "lorentzian", "center": 755.0, "amplitude": 7600.0, "sigma": 9.0},
    ]
    pv_guess = [
        {"type": "pseudo_voigt", "center": 787.0, "amplitude": 7600.0, "sigma": 9.0, "fraction": 0.5},
        {"type": "pseudo_voigt", "center": 755.0, "amplitude": 7600.0, "sigma": 9.0, "fraction": 0.5},
    ]
    res_lor = fit_spectrum(x, y, lor_guess, despike_threshold=6.0)
    res_pv = fit_spectrum(x, y, pv_guess, despike_threshold=6.0)

    assert res_pv["success"] is True
    assert res_pv["r2"] > 0.994
    assert res_pv["aic"] < res_lor["aic"]


def test_end_to_end_plotting_with_winning_pseudo_voigt(tmp_path):
    from raman_ground.plotting import plot_model_comparison, plot_winning_fit

    x, y = load_and_subtract("data/15000.txt", "data/15000__.txt", edge_crop=120)
    base_guess = [
        {"type": "pseudo_voigt", "center": 787.0, "amplitude": 7600.0, "sigma": 9.0, "fraction": 0.5},
        {"type": "pseudo_voigt", "center": 755.0, "amplitude": 7600.0, "sigma": 9.0, "fraction": 0.5},
    ]

    comp_path = tmp_path / "comparison.png"
    win_path = tmp_path / "winning.png"

    results = plot_model_comparison(x, y, base_guess, save_path=comp_path)
    best_model = min(results, key=lambda m: results[m]["aic"])
    assert best_model == "pseudo_voigt"

    winning_peaks = [
        {**p, "type": best_model, **({"fraction": 0.5} if best_model == "pseudo_voigt" else {})}
        for p in base_guess
    ]
    plot_winning_fit(
        x,
        y,
        winning_peaks,
        results[best_model],
        title=f"Winning Fit ({best_model})",
        save_path=win_path,
    )

    assert comp_path.exists() and comp_path.stat().st_size > 0
    assert win_path.exists() and win_path.stat().st_size > 0

def test_meshubash_multipixel_spikes_and_quadratic_baseline():
    from raman_ground.meshubash import corrupt_spectrum

    x, y = load_and_subtract("data/15350.txt", "data/15350__.txt", edge_crop=120)
    y_corr1, info1 = corrupt_spectrum(
        x,
        y,
        seed=101,
        noise_std=12.0,
        baseline_slope=0.4,
        baseline_quad=0.008,
        n_spikes=2,
        spike_height=1500.0,
        spike_width=3,
    )
    y_corr2, info2 = corrupt_spectrum(
        x,
        y,
        seed=101,
        noise_std=12.0,
        baseline_slope=0.4,
        baseline_quad=0.008,
        n_spikes=2,
        spike_height=1500.0,
        spike_width=3,
    )

    assert np.array_equal(y_corr1, y_corr2)
    assert info1 == info2
    assert info1["spike_width"] == 3
    assert len(info1["spike_indices"]) == 6  # 2 spikes * width 3
    assert info1["baseline_quad"] == 0.008

    # Verify fitter + despiker recovers the symmetric stretch peak (~459 cm^-1)
    guess = [{"type": "pseudo_voigt", "center": 459.0, "amplitude": 20000.0, "sigma": 6.0, "fraction": 0.5}]
    res = fit_spectrum(x, y_corr1, guess, baseline="linear", despike_threshold=6.0)
    assert res["success"] is True
    assert res["r2"] > 0.985
    assert 455.0 < res["fitted_params"]["p0_center"] < 463.0
def test_quadratic_baseline_recovers_steep_fluorescence_drift():
    from raman_ground.meshubash import corrupt_spectrum

    x, y = load_and_subtract("data/15350.txt", "data/15350__.txt", edge_crop=120)
    y_corr, _ = corrupt_spectrum(
        x,
        y,
        seed=101,
        noise_std=12.0,
        baseline_slope=0.4,
        baseline_quad=0.05,
        n_spikes=2,
        spike_height=1500.0,
        spike_width=3,
    )

    guess = [{"type": "pseudo_voigt", "center": 459.0, "amplitude": 20000.0, "sigma": 6.0, "fraction": 0.5}]
    res_lin = fit_spectrum(x, y_corr, guess, baseline="linear", despike_threshold=6.0)
    res_quad = fit_spectrum(x, y_corr, guess, baseline="quadratic", despike_threshold=6.0)

    assert res_lin["r2"] < 0.94
    assert res_quad["success"] is True
    assert res_quad["r2"] > 0.985
    assert res_quad["aic"] < res_lin["aic"]

def test_plotting_supports_quadratic_baseline(tmp_path):
    from raman_ground.plotting import evaluate_fitted_curve, plot_winning_fit

    x, y = load_and_subtract("data/15350.txt", "data/15350__.txt", edge_crop=120)
    y_corr, _ = corrupt_spectrum(
        x,
        y,
        seed=101,
        noise_std=12.0,
        baseline_slope=0.4,
        baseline_quad=0.05,
        n_spikes=2,
        spike_height=1500.0,
        spike_width=3,
    )

    guess = [{"type": "pseudo_voigt", "center": 459.0, "amplitude": 20000.0, "sigma": 6.0, "fraction": 0.5}]
    res_quad = fit_spectrum(x, y_corr, guess, baseline="quadratic", despike_threshold=6.0)

    y_fit, components = evaluate_fitted_curve(x, guess, res_quad["fitted_params"], baseline="quadratic")
    assert y_fit.shape == x.shape
    assert len(components) == 1

    out_path = tmp_path / "quadratic_fit.png"
    plot_winning_fit(
        x,
        y_corr,
        guess,
        res_quad,
        baseline="quadratic",
        despike_threshold=6.0,
        save_path=out_path,
    )
    assert out_path.exists() and out_path.stat().st_size > 0

def test_despike_half_window_validation_and_forwarding():
    rng = np.random.default_rng(0)
    x = np.linspace(400.0, 500.0, 120)
    y = 1000.0 * np.exp(-0.5 * ((x - 450.0) / 15.0) ** 2) + rng.normal(0.0, 10.0, size=len(x))
    y[20:24] += 800.0  # 4-pixel cosmic-ray cluster

    with pytest.raises(ValueError):
        despike_spectrum(y, threshold=5.0, half_window=0)

    guess = [{"type": "gaussian", "center": 450.0, "amplitude": 37600.0, "sigma": 15.0}]
    with pytest.raises(ValueError):
        fit_spectrum(x, y, guess, despike_threshold=5.0, despike_half_window=0)

    res_narrow = fit_spectrum(x, y, guess, despike_threshold=5.0, despike_half_window=2)
    res_wide = fit_spectrum(x, y, guess, despike_threshold=5.0, despike_half_window=7)

    assert 21 not in res_narrow["despiked_indices"]
    assert 22 not in res_narrow["despiked_indices"]
    assert all(i in res_wide["despiked_indices"] for i in (20, 21, 22, 23))
    assert "fit_rmse" in res_wide and "rmse" not in res_wide
    assert res_wide["fit_rmse"] < res_narrow["fit_rmse"]
