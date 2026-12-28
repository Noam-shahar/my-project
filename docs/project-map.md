# Project Map

Quick reference for the repository structure, Git status indicators, and common commands.

## Repository Structure

| Path | Purpose |
| :--- | :--- |
| `.venv/` | Local Python virtual environment managed by `uv`. Holds installed dependencies. **Ignored by Git — do not edit or commit.** |
| `pyproject.toml` | Project metadata and direct dependencies (`lmfit`, `numpy`, `mcp>=2.3,<3`; dev: `pytest`, `pytest-asyncio`, `flake8`, `matplotlib`). |
| `uv.lock` | Exact locked versions of all dependencies for reproducible runs locally and in CI. |
| `.python-version` | Pins the Python version used by the project. |
| `AGENTS.md` | Agent environment rules, `uv` commands, glossary enforcement, and strict ground-truth guardrails (M3). |
| `GLOSSARY.md` | Canonical domain glossary ("one word for one thing") with `_Avoid_` terms and disambiguation rules (M3). |
| `.github/agents/remy.agent.md` | Primary spectroscopy chef agent configuration (`Remy`), scoped to the PRRA skill and isolated from ground truth. |
| `.github/skills/prra-raman-inspection/SKILL.md` | Written 4-step PRRA diagnostic skill for iterative Raman spectrum inspection and fitting (M3). Moved from `skills/` so Copilot CLI discovers it automatically (verified via `copilot skill list`). |
| `docs/wall.md` | Sandbox verification log for WSL + `Copilot CLI 1.0.129` (canary, `data/`, `benchmark/ground_truth/`, built-in file viewer, and `uv` glass door). |
| `docs/disclosure.md` | Per-session AI usage disclosure log (`W0x · tool (model) · Used for · Checked by`). |
| `data/` | Experimental `CCl4` Raman spectroscopy pairs (7 peak files + matching `__` background files across Stokes and Anti-Stokes bands). |
| `docs/spec.md` | Project specification (Goal, Non-goals, Anti-goals, Boundary, Constraints, and Success Criteria — M3). |
| `docs/project-map.md` | This reference guide. |
| `src/raman_ground/__init__.py` | Marks `raman_ground` as an importable Python package. |
| `src/raman_ground/loader.py` | Loads experimental `.txt` Raman spectra, subtracts backgrounds, crops CCD edges, converts pixels to calibrated Raman shift ($\text{cm}^{-1}$), and discovers file pairs. |
| `src/raman_ground/meshubash.py` | Deterministic perturbation module (*meshubash* = Hebrew for "distorted/corrupted"). Injects Gaussian noise, linear + quadratic fluorescence baseline drift, and 1-pixel or multi-pixel cosmic-ray spikes. |
| `src/raman_ground/fitter.py` | Deterministic ground wrapping `lmfit`. Runs bidirectional despiking (configurable `despike_threshold` and `despike_half_window`, default `7`) + physically constrained curve fitting (`none`, `constant`, `linear`, centered `quadratic` baselines) and returns `fit_rmse`, `r2`, `aic`, and `top_residuals`. |
| `src/raman_ground/plotting.py` | Standalone Matplotlib helper (separate from headless ground) for 3-model visual comparison and winning-fit + residuals plots (`plots/` is gitignored). |
| `tests/test_fitter.py` | Automated `pytest` unit tests (14 passing) verifying determinism, physical bounds, multi-pixel despiking, `despike_half_window` forwarding/validation, `fit_rmse` output key, Pseudo-Voigt convergence, and centered quadratic baseline fitting & plotting. |
| `project-proposal.md` | Updated project proposal (aligned with `lmfit`, multi-peak reconstruction, and non-LLM baseline). |
| `README.md` | Repository landing page. |
| `.github/hooks/` | `preToolUse` lock (`protect-project.json` + `.py`) blocking `benchmark/ground_truth/`, edits to `data/` / `.github/hooks/` / committed `tests/*.py`, and `git push` (WSL `1.0.129`, parses `apply_patch` raw headers). |
| `src/raman_ground/scenarios.py` | Deterministic benchmark generator separating anonymized `benchmark/inputs/case_*.json` from hidden `benchmark/ground_truth/case_*.json` (5 `DEFAULT_SCENARIOS`, `edge_crop=120`). |
| `tests/test_scenarios.py` | Locked TDD spec tests for `scenarios.py` (schema allowlist, zero leakage, determinism, path-traversal guard, headless check; total suite `21/21` passing). |
| `benchmark/inputs/` | Anonymized corrupted inputs (`case_01.json`–`case_05.json`) exposed to Remy during evaluation. |
| `benchmark/ground_truth/` | Hidden clean spectra and `info` logs (**gitignored, sandbox `Denied`, hook-blocked**). |
| `plots/` | Local inspection figures (including `scenarios_overview.png` and archived `15000` preview/fit PNGs moved out of `data/`). **Ignored by Git.** |
| `src/raman_ground/server.py` | Local stdio MCP server (`raman-ground`, `mcp>=2.3,<3`) exposing `list_cases`, `inspect_spectrum`, and `fit_case` with `Path.resolve()` guards, `regional_residuals`, `limits`, and `runs/calls.jsonl` logging. |
| `.mcp.json` | Copilot CLI stdio configuration connecting `raman-ground`. |
| `tests/boundary/test_server.py` | Locked TDD boundary tests verifying MCP menu, outputs, error payloads, call logging, and traversal blocking. |
| `tests/test_security.py` | Specification-derived isolation, zero-leakage, symlink/traversal, headless-import, and physical-bounds tests (`51/51` total suite). |
| `.github/workflows/ci.yml` | GitHub Actions CI running `flake8 --select=E9,F63,F7,F82 src tests` and `uv run pytest -v` on push and PR. |
| `docs/quickstart.md` | Setup, test, and sandboxed `Remy` MCP launch commands (keeping `README.md` focused on the project intro). |

## System Logic (End-to-End Flow)

1. **Load Real Data (`loader.py`):** Read a real `CCl4` peak measurement (`15000.txt`) and subtract its background (`15000__.txt`). No automatic despiking happens here, so both positive and negative cosmic-ray spikes remain intact.
2. **Controlled Perturbation (`meshubash.py`):** Take the clean spectrum and inject deterministic distortions (Gaussian noise, linear and quadratic fluorescence baseline drift, and single- or multi-pixel positive/negative cosmic-ray spikes) using a scenario `seed`.
3. **Perturbation Logging & Hiding from the Agent:**
  - `meshubash.py` outputs an `info` dictionary recording every injected change (noise level, baseline drift, exact spike indices and signs).
  - **Strict Isolation Rule:** When building the benchmark scenarios and MCP server, corrupted spectra and their `info` ground-truth logs must be stored/routed separately (e.g., separate evaluator-only JSON/folder that is never exposed through any MCP tool). The agent receives **only** the corrupted spectrum; only the local evaluator reads `info` and the clean reference to score the agent.
4. **Agentic Loop — The PRRA ("Purée" 🥔) Method (`fitter.py` + future `server.py`):**
  - **P**ropose → **R**un → **R**ead → **A**djust: the agent proposes a physical model (peak types, initial parameters, baseline type) and decides whether to run bidirectional cosmic-ray despiking and with what `despike_threshold` / `despike_half_window`.
  - `fitter.py` enforces strict physical bounds (`amplitude > 0`, `sigma > 0`, `0 <= fraction <= 1`), runs `lmfit`, and returns numeric metrics (`fit_rmse`, `r2`, `aic`) plus `top_residuals` (the agent's "eyes").
  - The agent reads `top_residuals`, adjusts its proposal, and iterates until convergence.

## Where Is the Line? (Ground vs. Agent)

- **The Ground (`fitter.py`) computes — never decides:** It is the deterministic numerical engine (`lmfit`). It exposes the "buttons" (`gaussian`, `lorentzian`, `pseudo_voigt`, `baseline`, `despike`), enforces hard physical bounds, and returns exact metrics and residuals. Keeping the math out of the LLM avoids Approach A hallucinations.
- **The Agent reasons — never computes:** It chooses *which* buttons to press (initial guesses, curve shapes, number of peaks, whether to despike), interprets `top_residuals` after each run, and decides how to adjust the next iteration.

## Key Guardrails & Research Questions (Don't Forget!)

- **Determinism via `seed`:** Different `seed` values create different test puzzles, while reusing the same `seed` guarantees reproducible runs for `pytest` and before/after agent comparisons.
- **Criterion 6 (Avoid "No Loop"):** Include challenging cases (cosmic rays + baseline drift + noise + overlapping multi-peak regions such as the `CCl4` doublet around `762` / `790 cm^-1`) so a single blind `lmfit` call cannot solve the spectrum.
- **Non-LLM Baseline Benchmark:** Compare the LLM agent's accuracy and iteration count directly against a classical non-LLM multi-start search baseline across all three line shapes (Gaussian, Lorentzian, Pseudo-Voigt).
- **Core Research Question (Whole vs. Stitch):** Empirically test whether the agent reconstructs distorted spectra more reliably by fitting the entire spectrum as a whole simultaneously or by decomposing it into local peak regions and stitching the individual fits together.
- **Defense in Depth (Policy vs. Enforcement):** `AGENTS.md` is policy (the sign), the `bwrap` sandbox is OS-level enforcement for shell commands and reads (`data/` Read-Only, `benchmark/ground_truth/` Denied, `~/.local/share/uv` Read-Only, `Allow sandbox bypass` OFF; see `docs/wall.md`), and `.github/hooks/` (`preToolUse`, verified on WSL `1.0.129`) locks built-in file edits (`apply_patch`) and `git push`.
- **Evaluator Decoupling (Evolution from `project-proposal.md`):** Unlike the initial proposal where the simulator itself scored against ground truth, ground-truth scoring is decoupled into local-only `evaluator.py` (never exposed through MCP) to enforce zero data leakage.

## Failure Log (Observed Issues & Findings)

### Failure #1 — Blind Single-Peak Fit & Narrow Despike Window on `15000.txt`
- **Initial test & symptom:** Ran `fit_spectrum` on `15000.txt - 15000__.txt` perturbed with `meshubash` (`seed = 42`, injected spikes at `x = 558, 718`), assuming a single Lorentzian peak at `x = 855.0` (the raw `argmax`).
  - **Without despiking:** Fit collapsed (`r2 = 0.1204`, `rmse = 114.27`, `p0_amplitude = 0.0`). `top_residuals` surfaced the two injected spikes (`x = 558, 718`) plus an unexpected real negative spike in the background file at `x = 825` (`residual = -473.7`).
  - **With initial despiking (`half_window = 2`, `threshold = 6.0`):** Removed `558, 718, 825`, **and also removed `854–857`**. Fit still failed (`r2 = 0.1354`, `rmse = 105.07`, `p0_sigma` hit the lower physical bound `1e-06`), while `top_residuals` pointed to large positive residuals near `x = 445, 446, 506` (`+218` to `+294`).
- **Root cause (verified visually via `plots/preview_15000.png`):**
  1. `15000.txt` is actually the `CCl4` **Fermi resonance doublet** (`≈ 762` and `≈ 790 cm^-1`), appearing in uncalibrated CCD pixel coordinates as two broad overlapping peaks near `x ≈ 515` and `x ≈ 725`.
  2. The raw subtracted spectrum contains **three real cosmic rays**: `+575` at `x = 855` (which fooled our blind `argmax` guess), `-286` at `x = 825` (from the background file `15000__.txt`), and a **wider (~3–5 px) `+450` spike at `x = 445`** sitting on the left shoulder of the first peak.
  3. Because the original `despike_spectrum` window was only `±2` pixels (`half_window = 2`), it missed the wider real CCD spike at `x = 445`.
- **Fix:** Widened `despike_spectrum` local-median window from `±2` to `±7` pixels (`half_window = 7`) so multi-pixel real cosmic rays are cleaned without distorting broad Raman peaks.
- **Verification (2-Lorentzian fit on real `15000.txt`, `despike_threshold = 6.0`):**
  - Cleaned all three real cosmic rays (`despiked_indices = [444, 445, 446, 825, 855, 856]`).
  - Fit converged cleanly (`r2 = 0.9947`, `rmse = 8.15`, `aic = 4313.1`; fitted centers at pixels `505.8` and `734.0`, widths `sigma ≈ 101–111`).
  - Minor remaining `top_residuals` (`+30` to `+50` at pixels `443, 447, 448`) correspond to the outer edges of the wide cosmic ray at `445` — visually confirmed in `plots/fit_15000.png`.
- **Post-calibration note:** Once `loader.py` converted the x-axis to Raman shift (`cm^-1`) and sorted ascending, the same doublet centers sit at `≈ 755` and `787 cm^-1` (`sigma ≈ 9 cm^-1`), with the three real cosmic rays at reversed indices `578`, `198`, and `168` (see Failure #2 and #3).
- **Status:** Resolved.
  
### Failure #2 — Unit Mismatch (Pixels vs. $\text{cm}^{-1}$) Breaking Convergence & Index Assertions
- **Symptom:** After adding pixel-to-wavenumber calibration (`pixels_to_raman_shift`) to `loader.py`, `fit_spectrum` failed to converge on `15000.txt` (`r2 = 0.9344` instead of `> 0.99`) because `tests/test_fitter.py` still passed initial guesses in CCD pixels (`515.0`, `725.0`, `sigma = 60.0`) while the calibrated spectrum spanned `710–865 cm^-1`.
- **Root cause & fix:** Updated initial peak guesses in `tests/test_fitter.py` to physical Raman shift units (`755.0` and `787.0 cm^-1`, `sigma = 9.0 cm^-1`), restoring clean convergence (`r2 > 0.994`).
- **Status:** Resolved.

### Failure #3 — Axis Reversal (`sort_ascending=True`) Inverting Spike Array Indices
- **Symptom:** Because the spectrometer dispersion sign maps higher pixel indices to lower wavenumbers, sorting the calibrated x-axis ascending (`x[::-1]`, `y[::-1]`) inverted all 1D array indices (`i -> 1023 - i`), causing index-based assertions on real cosmic-ray spikes in `15000.txt` (`445`, `825`, `855`) to fail.
- **Root cause & fix:** Mapped the expected despiked array indices in `tests/test_fitter.py` to their reversed positions (`578`, `198`, `168`) and verified that `despike_spectrum` still catches all three multi-pixel spikes cleanly.
- **Status:** Resolved.

### Failure #4 — Quadratic Baseline Curvature Breaking Blind Linear Fit (`15350.txt`)
- **Symptom:** When testing `meshubash.py` with strong quadratic fluorescence drift (`baseline_quad = 0.05` across a `±75 cm^-1` window, adding `~280 counts` at the edges), a single `fit_spectrum` call with `baseline="linear"` degraded from `r2 > 0.99` down to `r2 = 0.9236` despite removing all multi-pixel cosmic spikes.
- **Root cause & takeaway:** A straight-line baseline cannot absorb parabolic fluorescence curvature at the window edges, leaving systematic edge residuals. Moderate curvature (`baseline_quad = 0.008`, `~45 counts`) remains tractable under linear baseline (`r2 > 0.985`), whereas steep curvature serves as a realistic hard benchmark scenario requiring iterative agent diagnosis (or quadratic baseline support).
- **Status:** Documented (validated in `test_meshubash_multipixel_spikes_and_quadratic_baseline`).

### Failure #5 — Numerical Collinearity in Uncentered Quadratic Baseline (`PolynomialModel`)
- **Symptom:** After adding `baseline="quadratic"` using `lmfit`'s built-in `PolynomialModel(degree=2)`, `fit_spectrum` failed to converge (`success = False`) on calibrated wavenumbers (`x ≈ 378–497 cm^-1`) despite valid initial guesses.
- **Root cause & fix:** Evaluating $c_0 + c_1 x + c_2 x^2$ on uncentered wavenumbers creates severe numerical collinearity ($x^2 \sim 2 \times 10^5$) in the Levenberg–Marquardt Jacobian. Replaced it with a centered quadratic baseline $c_0 + c_1(x - x_{\text{mid}}) + c_2(x - x_{\text{mid}})^2$ (`x_mid = np.mean(x)`, fixed via `vary=False`), restoring immediate convergence (`r2 = 0.9855 > 0.94` linear baseline).
- **Status:** Resolved.

### Failure #6 — UnboundLocalError When Plotting Quadratic Baseline (`plotting.py`)
- **Symptom:** Calling `evaluate_fitted_curve` or `plot_winning_fit` with `baseline="quadratic"` raised `UnboundLocalError: cannot access local variable 'bg' where it is not associated with a value`.
- **Root cause & fix:** During the Failure #5 refactor (replacing lmfit's `PolynomialModel` with the centered quadratic baseline), a leftover `total += bg.eval(params=bg_params, x=x_arr)` call remained in the `quadratic` branch of `plotting.py`, undetected because existing plotting tests only ran with `baseline="linear"`. Added a regression test (`test_plotting_supports_quadratic_baseline` in `tests/test_fitter.py`), reproduced the failure, removed the dead `bg.eval(...)` line and unused `PolynomialModel` import, and verified all 13/13 tests pass.
- **Status:** Resolved.

### Failure #7 — MCP Tool Namespace Filter Hid `raman-ground` from `Remy`
- **Symptom:** On the first sandboxed in-use run (`--agent Remy --deny-tool='shell' --deny-tool='write' --disable-builtin-mcps`), `Remy` loaded the `prra-raman-inspection` skill but reported that `inspect_spectrum` and `fit_case` were unavailable and refused to fabricate any numbers.
- **Root cause:** In `.github/agents/remy.agent.md`, the YAML `tools:` allowlist specified `"raman-ground"` instead of the wildcard `"raman-ground/*"`, so Copilot CLI filtered out the server's tools. (Earlier in the same setup, `.mcp.json` also did not load until `/home/noam/my-project` was persisted in `~/.copilot/config.json` under `trustedFolders`.)
- **Fix & takeaway:** Updated `tools:` to `["read", "skill", "raman-ground/*"]`. On the immediate rerun, `Remy` executed 17 logged MCP calls on `case_01` (verified verbatim against `runs/calls.jsonl`), converging from `fit_rmse=89.9962` to `15.5382` (`r2=0.970046`, `aic=4319.499`). The initial refusal also served as a live verification of the zero-hallucination guardrail.
- **Status:** Resolved.
  
## Running Checklist

### Completed Foundation (Ground Simulator)
- [x] Clone repo, open `my-project` in VS Code (WSL), create `feat/ground-simulator` branch
- [x] Initialize `uv` environment (`lmfit`, `numpy`, `pytest`, dev `matplotlib`) and folder structure
- [x] Add `.gitignore` for Python caches and `.venv`
- [x] Add first real `CCl4` data pair (`15000.txt`, `15000__.txt`) and `loader.py`
- [x] Implement and verify `meshubash.py` (Gaussian noise, linear & quadratic baseline drift, 1-pixel & multi-pixel cosmic-ray spikes)
- [x] Implement and verify `fitter.py` (`lmfit` + widened bidirectional despiking + physical bounds + `top_residuals`)
- [x] Write unit tests in `tests/test_fitter.py` (determinism, bounds rejection, convergence) and pass `uv run pytest`
- [x] Update `project-proposal.md` to align with `lmfit`, multi-peak reconstruction, and non-LLM baseline
- [x] Add pixel-to-wavenumber (`cm^-1`) calibration from lab formula and pair discovery into `loader.py`
- [x] Add remaining `CCl4` peak pairs from the cloud to `data/`
- [x] Add standalone `plotting.py` helper (separate from the headless ground) supporting both 3-model visual comparison and winning-fit + residuals figures
- [x] Add centered `baseline="quadratic"` support to `fitter.py` and `plotting.py`, plus quadratic plotting regression test (13/13 unit tests passing)
- [x] Align `fitter.py`, `plotting.py`, and `tests/test_fitter.py` with `GLOSSARY.md` / `SKILL.md`: rename `rmse` → `fit_rmse`, expose `despike_half_window` with validation, and remove redundant baseline check (14/14 unit tests passing)

### Milestone M3 Deliverables (Week 6)
- [x] Write `docs/spec.md` (Goal, Non-goals, Anti-goals, Boundary, Constraints, and Success Criteria)
- [x] Write `GLOSSARY.md` (canonical domain glossary with `_Avoid_` terms and disambiguation rules)
- [x] Write `AGENTS.md` (agent environment instructions, `uv` commands, and strict ground-truth isolation guardrails)
- [x] Write diagnostic agent skill (`.github/skills/prra-raman-inspection/SKILL.md`, verified via `copilot skill list`) and primary agent definition (`.github/agents/remy.agent.md`)

### Milestone M2 & M4 — Scenarios, MCP Tool, Sandboxing & CI (Week 8)
- [x] Enable and verify Copilot CLI `1.0.129` sandbox on WSL (`bwrap`, `Allow sandbox bypass` OFF, `Sandbox MCP servers` ON, `~/.local/share/uv` & `data/` Read-Only, `benchmark/ground_truth/` Denied; external canary, masked `gt_canary.txt`, file-viewing tool, and `!uv run pytest -q` 14/14 verified — logged in `docs/wall.md`)
- [x] Add `.github/hooks/` `preToolUse` lock (`protect-project.json` + `.py`) blocking `benchmark/ground_truth/`, edits to `data/` / `.github/hooks/` / committed `tests/*.py`, and `git push`; verify manually and via `/env` on WSL
- [x] Small hygiene/doc fixes: align `.github/skills/prra-raman-inspection/SKILL.md` line 13 (`half_window` -> `despike_half_window`), add `benchmark/ground_truth/` (and later `runs/`) to `.gitignore`, and record `docs/disclosure.md`
- [x] Build scenario generator (`src/raman_ground/scenarios.py`) saving anonymized corrupted inputs (`benchmark/inputs/case_*.json`, containing only `x`, `y_corrupted`, and units) strictly separated from hidden ground-truth logs (`benchmark/ground_truth/case_*.json`), using TDD: commit `tests/test_scenarios.py` (Red) first, then implement `scenarios.py` (Green)
- [x] Complete first agent-authored commit (`Copilot CLI` under sandbox + hooks authoring `scenarios.py`, keeping `Remy` strictly a spectrum solver) to close Milestone M2
- [x] Wrap ground in MCP server (`src/raman_ground/server.py`, using `mcp>=2.3,<3` and `from mcp.server import MCPServer` — NOT `FastMCP`), load inputs by `case_id` with path-traversal guards (`Path.resolve()` locked inside `benchmark/inputs/`), return compact regional residual/spectrum summaries alongside `top_residuals` (so `Remy` is not blinded by 3 adjacent pixels), log every tool call to `runs/calls.jsonl`, add `.mcp.json`, and run `Remy` via strict flags (`--sandbox`, `--autopilot`, `--deny-tool='shell'`, `--deny-tool='write'`, `--disable-builtin-mcps`)
- [x] Align `docs/spec.md` Boundary table (`fit_rmse`, `despike_half_window`, omit `redchi`/`index`) with `fitter.py`, update `.github/agents/remy.agent.md` to reference the MCP server instead of direct `loader.py`/`fitter.py` calls, and clean `pyproject.toml` `uv init` leftovers
- [x] Add specification-derived boundary/security tests (`tests/boundary/test_server.py`, `tests/test_security.py`) verifying zero ground-truth metadata in `benchmark/inputs/`, rejection of out-of-scope paths, and physical bounds enforcement
- [x] Configure GitHub Actions CI workflow (`.github/workflows/ci.yml`) running `uv run pytest` (and lint) automatically on every push/PR
- [x] Add `docs/quickstart.md` (preserving `README.md`), push `feat/ground-simulator`, and open first Pull Request (also closing the remaining M1 PR deliverable)

### Milestone M5 — Structured Logging, Fault Diagnosis & Initial Evaluation (Week 10)
- [ ] Implement structured JSONL run logging (`runs/log.jsonl`) recording every PRRA `run` (inputs, tool arguments, metrics, `top_residuals`, and stopping state) plus declared human/critic intervention points
- [ ] Run an induced-failure diagnostic test (diagnosing a planted failure strictly from `runs/log.jsonl` without inspecting code or ground truth)
- [ ] Build local evaluator (`src/raman_ground/evaluator.py`), critic agent configuration (`.github/agents/emile.agent.md`), and non-LLM multi-start baseline (`src/raman_ground/baseline.py`) comparing accuracy ($R^2$, `clean_rmse`) and `run` count across `gaussian`, `lorentzian`, and `pseudo_voigt`
- [ ] Execute first end-to-end evaluation run (`Remy` vs. non-LLM baseline)
- [ ] Add a dedicated **negative control** scenario (e.g., pure Gaussian noise / no physical Raman peak) to verify `Remy` does not hallucinate or overfit phantom peaks when no signal exists, and check `fit_rmse` vs. `clean_rmse` on edge cases like `case_05` (neighboring Anti-Stokes band tail near `-229 cm^-1`)

### Milestone M6 — Full Benchmark, Red-Team Exchange & Release (Week 12)
- [ ] Run complete benchmark suite and log empirical comparison for the core research question (`whole fit` vs. `stitch fit` spectrum reconstruction), expanding beyond single-band windows to multi-peak / overlapping windows (e.g., `case_01` `Fermi doublet` + overlapping pairs `15500`+`15580` / `15996`+`16076`)
- [ ] Complete peer red-team exchange (test adversarial/edge-case spectra and verify sandbox/isolation resilience)
- [ ] Produce canonical benchmark run, live demo, tagged release (`v1.0.0`), and final defence pack (covering all 6 defence questions: `negative control`, `Failure #1–#6`, and the proposal-to-spec `evaluator.py` decoupling)

## VS Code Git Indicators

- **`U` (Green):** Untracked — new file not yet committed to Git.
- **`M` (Yellow):** Modified — existing file with uncommitted changes.
- **Dimmed / Grey:** Ignored by Git via `.gitignore` (e.g., `.venv/`).

## Useful Commands

- `git status` — Check which files are new or modified.
- `git add .` — Stage all changes for the next commit.
- `git commit -m "message"` — Save a local snapshot on the current branch.
- `uv run pytest` — Run the unit test suite inside the project environment.
