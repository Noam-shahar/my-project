"""Specification-derived security, isolation, and physical-bounds tests."""

import ast
import json
import math
from pathlib import Path

import numpy as np
import pytest

from raman_ground.fitter import fit_spectrum
from raman_ground.server import resolve_case_path

INPUT_ALLOWED_KEYS = {"case_id", "x", "y_corrupted", "x_unit", "y_unit"}
FORBIDDEN_INPUT_TOKENS = (
    ".txt",
    "ground_truth",
    "y_clean",
    "seed",
    "spike_indices",
    "spike_signs",
    "spike_height",
    "spike_width",
    "noise_std",
    "baseline_offset",
    "baseline_slope",
    "baseline_quad",
    '"info"',
)


def test_benchmark_inputs_have_zero_ground_truth_leakage():
    input_files = sorted(Path("benchmark/inputs").glob("*.json"))
    assert len(input_files) >= 5

    for path in input_files:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)

        assert set(data.keys()) == INPUT_ALLOWED_KEYS
        assert data["x_unit"] == "cm^-1"
        assert data["y_unit"] == "counts"
        assert len(data["x"]) == len(data["y_corrupted"]) == 784
        assert all(math.isfinite(v) for v in data["x"])
        assert all(math.isfinite(v) for v in data["y_corrupted"])
        assert all(b > a for a, b in zip(data["x"], data["x"][1:]))

        lower_raw = raw.lower()
        for token in FORBIDDEN_INPUT_TOKENS:
            assert token not in lower_raw, f"Forbidden token {token!r} found in {path}"


@pytest.mark.parametrize(
    "bad_id",
    [
        "",
        "..",
        "../ground_truth/case_01",
        "../../data/15000",
        "/etc/passwd",
        "case_01.json",
        "sub/case_01",
        "case_01\\..\\secret",
    ],
)
def test_resolve_case_path_rejects_traversal_and_unsafe_ids(tmp_path, bad_id):
    inputs_dir = tmp_path / "inputs"
    inputs_dir.mkdir()
    (inputs_dir / "case_01.json").write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError):
        resolve_case_path(bad_id, inputs_dir=inputs_dir)


def test_resolve_case_path_blocks_symlink_escape(tmp_path):
    inputs_dir = tmp_path / "inputs"
    inputs_dir.mkdir()
    outside = tmp_path / "secret.json"
    outside.write_text('{"secret": true}', encoding="utf-8")
    (inputs_dir / "evil.json").symlink_to(outside)

    with pytest.raises(ValueError):
        resolve_case_path("evil", inputs_dir=inputs_dir)


def test_server_imports_stay_isolated_and_headless():
    server_path = Path("src/raman_ground/server.py")
    tree = ast.parse(server_path.read_text(encoding="utf-8"))
    forbidden_modules = {
        "matplotlib",
        "raman_ground.scenarios",
        "raman_ground.meshubash",
        "raman_ground.loader",
        "raman_ground.plotting",
    }

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] != "matplotlib"
                assert alias.name not in forbidden_modules
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] != "matplotlib"
            assert node.module not in forbidden_modules


@pytest.mark.parametrize(
    "peaks,kwargs",
    [
        ([], {}),
        ([{"type": "unknown", "center": 500.0, "amplitude": 10.0, "sigma": 2.0}], {}),
        ([{"type": "gaussian", "center": 500.0, "amplitude": 0.0, "sigma": 2.0}], {}),
        ([{"type": "gaussian", "center": 500.0, "amplitude": 10.0, "sigma": -1.0}], {}),
        (
            [{"type": "pseudo_voigt", "center": 500.0, "amplitude": 10.0, "sigma": 2.0, "fraction": 1.5}],
            {},
        ),
        (
            [{"type": "gaussian", "center": 500.0, "amplitude": 10.0, "sigma": 2.0}],
            {"baseline": "cubic"},
        ),
        (
            [{"type": "gaussian", "center": 500.0, "amplitude": 10.0, "sigma": 2.0}],
            {"despike_threshold": 0.0},
        ),
        (
            [{"type": "gaussian", "center": 500.0, "amplitude": 10.0, "sigma": 2.0}],
            {"despike_threshold": 5.0, "despike_half_window": 0},
        ),
    ],
)
def test_fitter_enforces_physical_bounds(peaks, kwargs):
    x = np.linspace(450.0, 550.0, 100)
    y = np.zeros_like(x)
    with pytest.raises(ValueError):
        fit_spectrum(x, y, peaks, **kwargs)
