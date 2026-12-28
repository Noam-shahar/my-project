import ast
import json
import math
import re
from pathlib import Path

import pytest

from raman_ground.scenarios import DEFAULT_SCENARIOS, generate_scenarios

INPUT_ALLOWED_KEYS = {"case_id", "x", "y_corrupted", "x_unit", "y_unit"}
GT_REQUIRED_KEYS = {
    "case_id",
    "source_signal",
    "source_background",
    "edge_crop",
    "x",
    "y_clean",
    "info",
}
INFO_REQUIRED_KEYS = {
    "seed",
    "noise_std",
    "baseline_offset",
    "baseline_slope",
    "baseline_quad",
    "spike_indices",
    "spike_signs",
    "spike_height",
    "spike_width",
}
SCENARIO_REQUIRED_KEYS = {
    "case_id",
    "signal_file",
    "background_file",
    "edge_crop",
    "seed",
    "noise_std",
    "baseline_offset",
    "baseline_slope",
    "baseline_quad",
    "n_spikes",
    "spike_height",
    "spike_width",
}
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


def _sample_scenarios():
    return [
        {
            "case_id": "case_01",
            "signal_file": "15000.txt",
            "background_file": "15000__.txt",
            "edge_crop": 120,
            "seed": 42,
            "noise_std": 15.0,
            "baseline_offset": 0.0,
            "baseline_slope": 0.5,
            "baseline_quad": 0.01,
            "n_spikes": 2,
            "spike_height": 1200.0,
            "spike_width": 2,
        },
        {
            "case_id": "case_02",
            "signal_file": "15350.txt",
            "background_file": "15350__.txt",
            "edge_crop": 120,
            "seed": 101,
            "noise_std": 12.0,
            "baseline_offset": 0.0,
            "baseline_slope": 0.4,
            "baseline_quad": 0.05,
            "n_spikes": 2,
            "spike_height": 1500.0,
            "spike_width": 3,
        },
    ]


def test_default_scenarios_cover_hard_cases():
    assert len(DEFAULT_SCENARIOS) >= 4
    case_ids = []
    signal_files = []
    data_dir = Path("data")

    for spec in DEFAULT_SCENARIOS:
        assert SCENARIO_REQUIRED_KEYS <= set(spec.keys())
        assert re.fullmatch(r"case_\d{2}", spec["case_id"])
        assert spec["edge_crop"] == 120
        assert type(spec["seed"]) is int
        assert (data_dir / spec["signal_file"]).exists()
        assert (data_dir / spec["background_file"]).exists()
        case_ids.append(spec["case_id"])
        signal_files.append(spec["signal_file"])

    assert len(set(case_ids)) == len(case_ids)
    assert len(set(signal_files)) >= 2
    assert "15000.txt" in signal_files
    assert any(
        s["signal_file"] == "15350.txt"
        and s["baseline_quad"] != 0
        and s["n_spikes"] > 0
        and s["spike_width"] >= 2
        for s in DEFAULT_SCENARIOS
    )


def test_generate_scenarios_separates_input_and_ground_truth(tmp_path):
    inputs_dir = tmp_path / "inputs"
    gt_dir = tmp_path / "ground_truth"
    custom = _sample_scenarios()

    manifest = generate_scenarios(
        data_dir="data",
        inputs_dir=inputs_dir,
        ground_truth_dir=gt_dir,
        scenarios=custom,
    )

    assert len(manifest) == 2
    assert sorted(p.name for p in inputs_dir.glob("*.json")) == [
        "case_01.json",
        "case_02.json",
    ]
    assert sorted(p.name for p in gt_dir.glob("*.json")) == [
        "case_01.json",
        "case_02.json",
    ]

    for spec in custom:
        in_path = inputs_dir / f"{spec['case_id']}.json"
        gt_path = gt_dir / f"{spec['case_id']}.json"
        raw_in = in_path.read_text(encoding="utf-8")
        inp = json.loads(raw_in)
        gt = json.loads(gt_path.read_text(encoding="utf-8"))

        # Strict allowlist and zero leakage in visible corrupted input
        assert set(inp.keys()) == INPUT_ALLOWED_KEYS
        assert inp["case_id"] == spec["case_id"]
        assert inp["x_unit"] == "cm^-1"
        assert inp["y_unit"] == "counts"

        lower_raw = raw_in.lower()
        for token in FORBIDDEN_INPUT_TOKENS:
            assert token not in lower_raw
        assert spec["signal_file"].lower() not in lower_raw
        assert spec["background_file"].lower() not in lower_raw

        # Calibrated ascending axis with edge_crop=120 on 1024-pixel detector
        expected_len = 1024 - 2 * spec["edge_crop"]
        assert len(inp["x"]) == expected_len
        assert len(inp["y_corrupted"]) == expected_len
        assert all(math.isfinite(v) for v in inp["x"])
        assert all(math.isfinite(v) for v in inp["y_corrupted"])
        assert all(b > a for a, b in zip(inp["x"], inp["x"][1:]))

        # Ground truth completeness and separation
        assert GT_REQUIRED_KEYS <= set(gt.keys())
        assert INFO_REQUIRED_KEYS <= set(gt["info"].keys())
        assert gt["case_id"] == spec["case_id"]
        assert gt["source_signal"] == spec["signal_file"]
        assert gt["source_background"] == spec["background_file"]
        assert gt["edge_crop"] == spec["edge_crop"]
        assert gt["x"] == inp["x"]
        assert gt["y_clean"] != inp["y_corrupted"]
        assert gt["info"]["seed"] == spec["seed"]
        assert gt["info"]["spike_width"] == spec["spike_width"]
        expected_spikes = spec["n_spikes"] * spec["spike_width"]
        assert len(gt["info"]["spike_indices"]) == expected_spikes


def test_generate_scenarios_is_deterministic_and_seed_sensitive(tmp_path):
    base = [_sample_scenarios()[0]]
    alt = [dict(base[0], seed=999)]

    generate_scenarios("data", tmp_path / "r1_in", tmp_path / "r1_gt", base)
    generate_scenarios("data", tmp_path / "r2_in", tmp_path / "r2_gt", base)
    generate_scenarios("data", tmp_path / "alt_in", tmp_path / "alt_gt", alt)

    assert (tmp_path / "r1_in" / "case_01.json").read_text(encoding="utf-8") == (
        tmp_path / "r2_in" / "case_01.json"
    ).read_text(encoding="utf-8")
    assert (tmp_path / "r1_gt" / "case_01.json").read_text(encoding="utf-8") == (
        tmp_path / "r2_gt" / "case_01.json"
    ).read_text(encoding="utf-8")

    in_base = json.loads((tmp_path / "r1_in" / "case_01.json").read_text(encoding="utf-8"))
    in_alt = json.loads((tmp_path / "alt_in" / "case_01.json").read_text(encoding="utf-8"))
    gt_base = json.loads((tmp_path / "r1_gt" / "case_01.json").read_text(encoding="utf-8"))
    gt_alt = json.loads((tmp_path / "alt_gt" / "case_01.json").read_text(encoding="utf-8"))

    assert in_base["y_corrupted"] != in_alt["y_corrupted"]
    assert gt_base["y_clean"] == gt_alt["y_clean"]
    assert gt_base["info"]["seed"] == 42
    assert gt_alt["info"]["seed"] == 999


@pytest.mark.parametrize(
    "bad_scenarios",
    [
        [_sample_scenarios()[0], dict(_sample_scenarios()[1], case_id="case_01")],
        [dict(_sample_scenarios()[0], case_id="../escape")],
        [dict(_sample_scenarios()[0], case_id="sub/case_01")],
    ],
)
def test_generate_scenarios_rejects_duplicate_or_unsafe_case_ids(tmp_path, bad_scenarios):
    with pytest.raises(ValueError):
        generate_scenarios("data", tmp_path / "in", tmp_path / "gt", bad_scenarios)


def test_scenarios_module_is_headless():
    src = Path("src/raman_ground/scenarios.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(alias.name.split(".")[0] != "matplotlib" for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] != "matplotlib"
