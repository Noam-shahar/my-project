# Project Map

Quick reference for the repository structure, Git status indicators, and common commands.

## Repository Structure

| Path | Purpose |
| :--- | :--- |
| `.venv/` | Local Python virtual environment managed by `uv`. Holds installed dependencies. **Ignored by Git — do not edit or commit.** |
| `pyproject.toml` | Project metadata and direct dependencies (`lmfit`, `numpy`, `pytest`). |
| `uv.lock` | Exact locked versions of all dependencies for reproducible runs locally and in CI. |
| `.python-version` | Pins the Python version used by the project. |
| `data/` | Experimental Raman spectroscopy measurements (`CCl4` peak data + corresponding background files). |
| `docs/spec.md` | Project specification (goals, non-goals, anti-goals, boundaries, and success criteria — due M3). |
| `docs/project-map.md` | This reference guide. |
| `src/raman_ground/__init__.py` | Marks `raman_ground` as an importable Python package. |
| `src/raman_ground/meshubash.py` | Deterministic perturbation module (*meshubash* = Hebrew for "distorted/corrupted"). Injects controlled noise, baseline drift, or cosmic-ray spikes into clean data for agent testing. |
| `src/raman_ground/fitter.py` | Deterministic ground wrapping `lmfit`. Runs physically constrained curve fitting and returns metrics and residual summaries. |
| `tests/test_fitter.py` | Automated `pytest` unit tests verifying determinism, physical bounds, and fit convergence. |
| `project-proposal.md` | Original project proposal. |
| `README.md` | Repository landing page. |

## System Logic (End-to-End Flow)

1. **Load Real Data (`loader.py`):** Read a real `CCl4` peak measurement (`15000.txt`) and subtract its background (`15000__.txt`). No automatic despiking happens here, so both positive and negative cosmic-ray spikes remain intact.
2. **Controlled Perturbation (`meshubash.py`):** Take the clean spectrum and inject deterministic distortions (Gaussian noise, linear baseline drift, positive/negative cosmic-ray spikes) using a scenario `seed`.
3. **Perturbation Logging & Hiding from the Agent:**
   * `meshubash.py` outputs an `info` dictionary recording every injected change (noise level, baseline drift, exact spike indices and signs).
   * **Strict Isolation Rule:** When building the benchmark scenarios and MCP server, corrupted spectra and their `info` ground-truth logs must be stored/routed separately (e.g., separate evaluator-only JSON/folder that is never exposed through any MCP tool). The agent receives **only** the corrupted spectrum; only the local evaluator reads `info` and the clean reference to score the agent.
4. **Agentic Loop — The PRRA ("Para" 🐄) Method (`fitter.py` + future `server.py`):**
   * **P**ropose → **R**un → **R**ead → **A**djust: the agent proposes a physical model (peak types, initial parameters, baseline type) and decides whether to run bidirectional cosmic-ray despiking and at what threshold.
   * `fitter.py` enforces strict physical bounds (`amplitude > 0`, `sigma > 0`, `0 <= fraction <= 1`), runs `lmfit`, and returns numeric metrics (`rmse`, `r2`, `aic`) plus `top_residuals` (the agent's "eyes").
   * The agent reads `top_residuals`, adjusts its proposal, and iterates until convergence.

## Key Guardrails (Don't Forget!)

* **Determinism via `seed`:** Different `seed` values create different test puzzles, while reusing the same `seed` guarantees reproducible runs for `pytest` and before/after agent comparisons.
* **Criterion 6 (Avoid "No Loop"):** Include challenging cases (cosmic rays + baseline drift + noise + overlapping multi-peak regions such as the `CCl4` doublet around `762` / `790 cm^-1`) so a single blind `lmfit` call cannot solve the spectrum.

## Running Checklist

- [x] Clone repo, open `my-project` in VS Code (WSL), create `feat/ground-simulator` branch
- [x] Initialize `uv` environment (`lmfit`, `numpy`, `pytest`) and folder structure
- [x] Add `.gitignore` for Python caches and `.venv`
- [x] Add first real `CCl4` data pair (`15000.txt`, `15000__.txt`) and `loader.py`
- [x] Implement and verify `meshubash.py`
- [ ] Commit `meshubash.py` and updated `docs/project-map.md`
- [ ] Implement `fitter.py` (`lmfit` + bidirectional despiking + physical bounds + `top_residuals`)
- [ ] Write unit tests in `tests/test_fitter.py` (determinism, bounds rejection, convergence) and pass `uv run pytest`
- [ ] Add remaining `CCl4` peak pairs from the cloud to `data/` (including multi-peak/overlapping regions)
- [ ] Build scenario generator that saves corrupted inputs separately from hidden ground-truth `info` logs
- [ ] Push branch and open Pull Request
- [ ] Wrap ground in MCP server (`src/raman_ground/server.py`) with strict isolation from hidden answers
- [ ] Build local evaluator that scores agent fits against hidden `info` + clean reference spectra
- [ ] M3 deliverables: `docs/spec.md`, `AGENTS.md`, `GLOSSARY.md`, and one written skill

## VS Code Git Indicators

* **`U` (Green):** Untracked — new file not yet committed to Git.
* **`M` (Yellow):** Modified — existing file with uncommitted changes.
* **Dimmed / Grey:** Ignored by Git via `.gitignore` (e.g., `.venv/`).

## Useful Commands

* `git status` — Check which files are new or modified.
* `git add .` — Stage all changes for the next commit.
* `git commit -m "message"` — Save a local snapshot on the current branch.
* `uv run pytest` — Run the unit test suite inside the project environment.