"""Generate reproducible benchmark scenarios for raman_ground."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable, Mapping, Any

from raman_ground.loader import load_and_subtract
from raman_ground.meshubash import corrupt_spectrum


DEFAULT_SCENARIOS: list[dict[str, Any]] = [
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
        "n_spikes": 3,
        "spike_height": 1500.0,
        "spike_width": 3,
    },
    {
        "case_id": "case_03",
        "signal_file": "15500.txt",
        "background_file": "15500__.txt",
        "edge_crop": 120,
        "seed": 202,
        "noise_std": 8.0,
        "baseline_offset": 20.0,
        "baseline_slope": -0.25,
        "baseline_quad": 0.0,
        "n_spikes": 1,
        "spike_height": 900.0,
        "spike_width": 1,
    },
    {
        "case_id": "case_04",
        "signal_file": "15580.txt",
        "background_file": "15580__.txt",
        "edge_crop": 120,
        "seed": 303,
        "noise_std": 18.0,
        "baseline_offset": -10.0,
        "baseline_slope": 0.75,
        "baseline_quad": 0.008,
        "n_spikes": 2,
        "spike_height": 1100.0,
        "spike_width": 2,
    },
    {
        "case_id": "case_05",
        "signal_file": "16076.txt",
        "background_file": "16076__.txt",
        "edge_crop": 120,
        "seed": 404,
        "noise_std": 10.0,
        "baseline_offset": 5.0,
        "baseline_slope": -0.5,
        "baseline_quad": 0.015,
        "n_spikes": 2,
        "spike_height": 1300.0,
        "spike_width": 4,
    },
]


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


def _validate_case_id(case_id: Any, seen: set[str]) -> str:
    if not isinstance(case_id, str) or not case_id:
        raise ValueError("case_id must be a non-empty string")
    if "/" in case_id or "\\" in case_id:
        raise ValueError("case_id must not contain path separators")
    if case_id in {".", ".."} or Path(case_id).is_absolute():
        raise ValueError("case_id must not be a path traversal")
    if case_id in seen:
        raise ValueError(f"duplicate case_id: {case_id}")
    seen.add(case_id)
    return case_id


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def generate_scenarios(
    data_dir: str | Path = "data",
    inputs_dir: str | Path = "benchmark/inputs",
    ground_truth_dir: str | Path = "benchmark/ground_truth",
    scenarios: Iterable[Mapping[str, Any]] | None = None,
) -> list[dict[str, str]]:
    """Generate anonymized inputs and hidden ground-truth JSON files."""
    selected = DEFAULT_SCENARIOS if scenarios is None else list(scenarios)
    data_path = Path(data_dir)
    input_path = Path(inputs_dir)
    truth_path = Path(ground_truth_dir)
    input_path.mkdir(parents=True, exist_ok=True)
    truth_path.mkdir(parents=True, exist_ok=True)

    seen: set[str] = set()
    manifest: list[dict[str, str]] = []

    for spec in selected:
        if not isinstance(spec, Mapping):
            raise ValueError("each scenario must be a mapping")
        missing = SCENARIO_REQUIRED_KEYS - set(spec.keys())
        if missing:
            raise ValueError(f"scenario is missing required keys: {sorted(missing)}")

        case_id = _validate_case_id(spec["case_id"], seen)

        edge_crop = spec["edge_crop"]
        seed = spec["seed"]
        if type(edge_crop) is not int or edge_crop < 0:
            raise ValueError("edge_crop must be a non-negative integer")
        if type(seed) is not int:
            raise ValueError("seed must be an integer")

        signal_file = spec["signal_file"]
        background_file = spec["background_file"]
        if not isinstance(signal_file, str) or not isinstance(background_file, str):
            raise ValueError("signal_file and background_file must be strings")

        x, y_clean = load_and_subtract(
            data_path / signal_file,
            data_path / background_file,
            calibrate=True,
            edge_crop=edge_crop,
            sort_ascending=True,
        )
        y_corrupted, info = corrupt_spectrum(
            x,
            y_clean,
            seed=seed,
            noise_std=float(spec["noise_std"]),
            baseline_offset=float(spec["baseline_offset"]),
            baseline_slope=float(spec["baseline_slope"]),
            baseline_quad=float(spec["baseline_quad"]),
            n_spikes=int(spec["n_spikes"]),
            spike_height=float(spec["spike_height"]),
            spike_width=int(spec["spike_width"]),
        )

        input_payload = {
            "case_id": case_id,
            "x": x.tolist(),
            "y_corrupted": y_corrupted.tolist(),
            "x_unit": "cm^-1",
            "y_unit": "counts",
        }
        truth_payload = {
            "case_id": case_id,
            "source_signal": signal_file,
            "source_background": background_file,
            "edge_crop": edge_crop,
            "x": x.tolist(),
            "y_clean": y_clean.tolist(),
            "info": info,
        }

        input_file = input_path / f"{case_id}.json"
        truth_file = truth_path / f"{case_id}.json"
        _write_json(input_file, input_payload)
        _write_json(truth_file, truth_payload)
        manifest.append(
            {
                "case_id": case_id,
                "input_file": str(input_file),
                "ground_truth_file": str(truth_file),
            }
        )

    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Raman benchmark scenarios")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--inputs-dir", default="benchmark/inputs")
    parser.add_argument("--ground-truth-dir", default="benchmark/ground_truth")
    args = parser.parse_args()
    generate_scenarios(
        data_dir=args.data_dir,
        inputs_dir=args.inputs_dir,
        ground_truth_dir=args.ground_truth_dir,
    )


if __name__ == "__main__":
    main()
