#!/usr/bin/env bash
set -euo pipefail

CASE_ID="${1:-case_01}"
MAX_TURNS="${2:-8}"

exec copilot --agent Remy --sandbox \
  --autopilot --max-autopilot-continues "${MAX_TURNS}" \
  --allow-tool='raman-ground' \
  --deny-tool='shell' \
  --deny-tool='write' \
  --disable-builtin-mcps \
  -i "Reconstruct ${CASE_ID} using the raman-ground MCP tools via a PRRA loop. Start with inspect_spectrum, then iterate with fit_case until residuals are clean. Report the final model (peaks, line shapes, baseline, despiking) and the exact fit_rmse, r2, and aic from your last fit_case call."
