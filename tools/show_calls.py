"""Print a compact summary of MCP tool calls logged in runs/calls.jsonl."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    log_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("runs/calls.jsonl")
    if not log_path.exists():
        print(f"No call log found at {log_path}")
        return

    entries = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    print(f"Total MCP calls logged ({log_path}): {len(entries)}")
    for i, entry in enumerate(entries, 1):
        tool = entry.get("tool")
        inputs = entry.get("inputs", {})
        ans = entry.get("answer", {})
        if tool == "fit_case":
            peaks = inputs.get("peaks", [])
            types = [p.get("type") for p in peaks]
            n_desp = len(ans.get("despiked_indices", []))
            print(
                f"{i:2d}. fit_case({inputs.get('case_id')}) -> "
                f"peaks={len(peaks)} {types}, bg={inputs.get('baseline')}, "
                f"despike={inputs.get('despike_threshold')} (n={n_desp}) | "
                f"fit_rmse={ans.get('fit_rmse')}, r2={ans.get('r2')}, "
                f"aic={ans.get('aic')}, err={ans.get('error')}"
            )
        else:
            print(f"{i:2d}. {tool}({inputs}) -> keys={list(ans.keys())}")


if __name__ == "__main__":
    main()
