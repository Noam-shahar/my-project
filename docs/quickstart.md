# Quickstart & Usage

## Setup & Tests

```bash
# 1. Install dependencies (Python 3.12+, uv)
uv sync

# 2. Run lint and the full test suite (unit, scenarios, security, MCP boundary)
uv run flake8 --select=E9,F63,F7,F82 src tests
uv run pytest -v

# 3. Regenerate anonymized benchmark inputs + local hidden ground truth
#    (benchmark/ground_truth/ is gitignored, sandbox-denied, and hook-blocked)
uv run python -m raman_ground.scenarios
```

## Running the MCP Server & Sandboxed Agent (`Remy`)

The local stdio MCP server is configured in `.mcp.json` (`raman-ground`) and exposes three tools: `list_cases`, `inspect_spectrum`, and `fit_case` (logging every call to `runs/calls.jsonl`).

```bash
# Verify MCP connection inside Copilot CLI
copilot --sandbox
# Inside Copilot: /mcp  -> should list "raman-ground" (Repository)

# Run Remy in strict MCP-only autopilot mode (press 3 for Manual Approval at prompt)
copilot --agent Remy --sandbox \
  --autopilot --max-autopilot-continues 8 \
  --allow-tool='raman-ground' \
  --deny-tool='shell' \
  --deny-tool='write' \
  --disable-builtin-mcps \
  -i "Reconstruct case_01 using the raman-ground MCP tools via a PRRA loop."
```

## Key Project Documents

- `docs/spec.md` — Goal, Anti-Goals, Boundary, Constraints, and Success Criteria
- `GLOSSARY.md` — Canonical domain terminology (`fit_rmse` vs. `clean_rmse`, `whole fit` vs. `stitch fit`)
- `AGENTS.md` — Agent operating rules and ground-truth isolation guardrails
- `docs/project-map.md` — Architecture map, failure log, and milestone tracker
- `docs/wall.md` — Verified WSL sandbox & `preToolUse` hook probes
- `docs/disclosure.md` — AI assistance and verification log
