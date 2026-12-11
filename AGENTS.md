# AGENTS.md — Agent Environment & Operating Instructions

Instructions for coding agents and diagnostic spectroscopy agents operating inside `my-project` (`raman_ground`).

## 1. Project Overview
`raman_ground` is a deterministic Raman spectroscopy simulation and curve-fitting ground built around `lmfit`, paired with an agentic **Propose → Run → Read → Adjust (PRRA)** reconstruction loop.
- **Core Goal:** Reconstruct distorted experimental $\text{CCl}_4$ Raman spectra (affected by random detector noise, linear or quadratic fluorescence baseline drift, overlapping bands such as the Fermi resonance doublet near $762$ and $790\,\text{cm}^{-1}$, and single- or multi-pixel cosmic-ray spikes) by delegating all numerical optimization to `fitter.py`.
- **Canonical References:** Read `docs/spec.md` (goals, boundaries, anti-goals, constraints, success criteria), `GLOSSARY.md` (spectroscopic and algorithmic terms), and `docs/project-map.md` (repository map and failure log) before modifying architecture or agent workflows.

## 2. Repository Structure & File Boundaries
- `src/raman_ground/loader.py`: Loads paired raw `.txt` spectra (`<id>.txt` and `<id>__.txt`), subtracts dark background, crops CCD edge pixels (`edge_crop=120`), and calibrates pixels to ascending Raman shift ($\text{cm}^{-1}$).
- `src/raman_ground/meshubash.py`: Deterministic perturbation engine (`seed`) injecting Gaussian noise, centered polynomial baseline drift, and 1-pixel or multi-pixel cosmic-ray spikes.
- `src/raman_ground/fitter.py`: Deterministic numerical engine wrapping `lmfit`. Runs bidirectional local-median despiking (`half_window=7`) and bounded composite peak + baseline fitting (`gaussian`, `lorentzian`, `pseudo_voigt`; baselines `none`, `constant`, `linear`, `quadratic`).
- `src/raman_ground/plotting.py`: Standalone Matplotlib visualization helper (decoupled from the headless ground; `plots/` is gitignored).
- `src/raman_ground/scenarios.py` *(planned)*: Benchmark generator separating visible agent inputs (`benchmark/inputs/`) from hidden ground-truth logs (`benchmark/ground_truth/`).
- `tests/`: Automated `pytest` suite verifying determinism, physical bounds, multi-pixel despiking, and fit convergence.
- `data/`: Experimental $\text{CCl}_4$ peak and background measurements. **Read-only — never modify raw data files.**

## 3. Environment & Standard Commands
This repository uses Python 3.12+ managed via `uv` (`pyproject.toml`, `uv.lock`). Always prefix Python/test commands with `uv run`:
- **Run full unit test suite:** `uv run pytest`
- **Run specific test file:** `uv run pytest tests/test_fitter.py`
- **Execute Python scripts/modules:** `uv run python -m <module>`
- **Git workflow:** Work on feature branches (e.g., `feat/ground-simulator`), keep commits atomic and descriptive, and never commit `.venv/`, `__pycache__/`, or generated `plots/`.

## 4. Strict Guardrails (Non-Negotiable Rules)
1. **Zero LLM Math:** Never estimate, calculate, or fabricate curve fits, parameter updates, residuals, $R^2$, RMSE, or AIC values in text. Every numerical value reported must come directly from `fit_spectrum` outputs.
2. **Strict Ground-Truth Isolation:** During benchmark execution or evaluation, agents and MCP tools must **never** read `benchmark/ground_truth/`, uncorrupted clean spectra, or `meshubash.py` perturbation logs (`info`). Agents may only inspect `benchmark/inputs/` and `fit_spectrum` outputs.
3. **Preserve Physical Bounds & Conditioning:** Do not weaken physical bounds in `fitter.py` (`amplitude > 0`, `sigma > 0`, `0 <= fraction <= 1`) or replace the centered quadratic baseline (`x_mid` fixed) with uncentered polynomial coordinates.
4. **Headless Core:** Never import `matplotlib` inside `loader.py`, `meshubash.py`, `fitter.py`, `scenarios.py`, or `server.py`. All plotting belongs exclusively in `plotting.py`.
5. **Whole-Spectrum Integrity & No Spike Fitting:** Treat the spectrum as a coherent physical signal (accounting for overlapping doublets, neighboring bands, and global baseline drift) rather than blindly truncating around a single `argmax`. Never model narrow cosmic-ray spikes (`1–5` pixels) as sharp Gaussian/Lorentzian peaks; clean them via `despike_threshold` before interpreting peak structure.
6. **Canonical Glossary Enforcement:** Use the exact terms defined in `GLOSSARY.md`. If a user prompt uses an `_Avoid_` term that maps to two definitions (such as `rmse` mapping to both `fit_rmse` and `clean_rmse`), ask which term is meant before proceeding.
7. **Git Safety:** Never run `git push`, force-push, or modify `main` directly without explicit user approval.