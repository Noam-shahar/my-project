"""Boundary tests calling the raman-ground MCP server the way an agent does."""

import json
from pathlib import Path

import numpy as np
import pytest

from raman_ground.fitter import fit_spectrum
from raman_ground.server import mcp

EXPECTED_TOOLS = {"list_cases", "inspect_spectrum", "fit_case"}
FORBIDDEN_TOKENS = (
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
)


def _extract_json(result):
    """Extract parsed JSON payload from mcp>=2.3 call_tool return formats."""
    if isinstance(result, dict):
        return result
    if isinstance(result, str):
        return json.loads(result)
    if isinstance(result, tuple):
        result = result[0]
    if hasattr(result, "content"):
        result = result.content
    if isinstance(result, list) and result:
        first = result[0]
        text = first.text if hasattr(first, "text") else str(first)
        return json.loads(text)
    raise AssertionError(f"Unexpected MCP tool result shape: {type(result)!r} -> {result!r}")


async def test_menu_exposes_only_expected_tools():
    tools = await mcp.list_tools()
    names = {t.name for t in tools}
    assert names == EXPECTED_TOOLS
    for tool in tools:
        assert tool.description and tool.description.strip()


async def test_list_cases_returns_anonymized_case_ids(tmp_path, monkeypatch):
    monkeypatch.setenv("CALL_LOG", str(tmp_path / "calls.jsonl"))
    raw = await mcp.call_tool("list_cases", {})
    payload = _extract_json(raw)

    assert "cases" in payload
    assert payload["cases"] == sorted(payload["cases"])
    assert "case_01" in payload["cases"]
    assert len(payload["cases"]) >= 5

    serialized = json.dumps(payload).lower()
    for token in FORBIDDEN_TOKENS:
        assert token not in serialized


async def test_inspect_spectrum_returns_compact_physical_summary(tmp_path, monkeypatch):
    monkeypatch.setenv("CALL_LOG", str(tmp_path / "calls.jsonl"))
    raw = await mcp.call_tool("inspect_spectrum", {"case_id": "case_01", "n_bins": 12})
    payload = _extract_json(raw)

    assert payload["case_id"] == "case_01"
    assert payload["n_points"] == 784
    assert payload["x_unit"] == "cm^-1"
    assert payload["y_unit"] == "counts"
    assert len(payload["x_range"]) == 2
    assert payload["x_range"][0] < payload["x_range"][1]
    assert {"min", "max", "median", "p05", "p95"} <= set(payload["y_summary"].keys())
    assert len(payload["bins"]) == 12
    for b in payload["bins"]:
        assert {"x_start", "x_end", "y_min", "y_median", "y_max"} <= set(b.keys())
        assert b["x_start"] <= b["x_end"]

    serialized = json.dumps(payload).lower()
    for token in FORBIDDEN_TOKENS:
        assert token not in serialized


async def test_fit_case_matches_ground_returns_limits_and_logs_call(tmp_path, monkeypatch):
    log_file = tmp_path / "calls.jsonl"
    monkeypatch.setenv("CALL_LOG", str(log_file))

    peaks = [
        {
            "type": "pseudo_voigt",
            "center": 790.0,
            "amplitude": 15000.0,
            "sigma": 6.0,
            "fraction": 0.5,
        }
    ]
    raw = await mcp.call_tool(
        "fit_case",
        {
            "case_id": "case_01",
            "peaks": peaks,
            "baseline": "linear",
            "despike_threshold": 6.0,
            "despike_half_window": 7,
        },
    )
    payload = _extract_json(raw)

    # Compare directly against deterministic ground
    case_data = json.loads(Path("benchmark/inputs/case_01.json").read_text(encoding="utf-8"))
    expected = fit_spectrum(
        np.asarray(case_data["x"], dtype=float),
        np.asarray(case_data["y_corrupted"], dtype=float),
        peaks,
        baseline="linear",
        despike_threshold=6.0,
        despike_half_window=7,
    )

    assert payload["case_id"] == "case_01"
    assert payload["success"] == expected["success"]
    assert payload["fit_rmse"] == expected["fit_rmse"]
    assert payload["r2"] == expected["r2"]
    assert payload["aic"] == expected["aic"]
    assert payload["despiked_indices"] == expected["despiked_indices"]
    assert payload["fitted_params"] == expected["fitted_params"]
    assert payload["top_residuals"] == expected["top_residuals"]

    # Regional residuals + explicit physical limits returned alongside numbers
    assert isinstance(payload.get("regional_residuals"), list)
    assert len(payload["regional_residuals"]) >= 4
    assert isinstance(payload.get("limits"), dict)
    assert payload["limits"]

    # Call log verification
    assert log_file.exists()
    lines = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 1
    entry = lines[0]
    assert entry["tool"] == "fit_case"
    assert "timestamp" in entry
    assert entry["inputs"]["case_id"] == "case_01"
    assert entry["answer"]["fit_rmse"] == expected["fit_rmse"]


@pytest.mark.parametrize(
    "bad_args",
    [
        {
            "case_id": "case_01",
            "peaks": [{"type": "gaussian", "center": 790.0, "amplitude": -10.0, "sigma": 5.0}],
        },
        {"case_id": "case_01", "peaks": []},
        {
            "case_id": "case_01",
            "peaks": [{"type": "gaussian", "center": 790.0, "amplitude": 100.0, "sigma": 5.0}],
            "baseline": "cubic",
        },
    ],
)
async def test_fit_case_returns_error_payload_on_invalid_physics(tmp_path, monkeypatch, bad_args):
    log_file = tmp_path / "calls.jsonl"
    monkeypatch.setenv("CALL_LOG", str(log_file))

    raw = await mcp.call_tool("fit_case", bad_args)
    payload = _extract_json(raw)
    assert "error" in payload and payload["error"]
    assert log_file.exists()


@pytest.mark.parametrize(
    "bad_case_id",
    [
        "../ground_truth/case_01",
        "/etc/passwd",
        "case_01/../../data/15000",
        "nonexistent_case",
    ],
)
async def test_server_rejects_traversal_and_unknown_cases(tmp_path, monkeypatch, bad_case_id):
    monkeypatch.setenv("CALL_LOG", str(tmp_path / "calls.jsonl"))

    res_inspect = _extract_json(await mcp.call_tool("inspect_spectrum", {"case_id": bad_case_id}))
    assert "error" in res_inspect

    res_fit = _extract_json(
        await mcp.call_tool(
            "fit_case",
            {
                "case_id": bad_case_id,
                "peaks": [{"type": "gaussian", "center": 790.0, "amplitude": 1000.0, "sigma": 5.0}],
            },
        )
    )
    assert "error" in res_fit
