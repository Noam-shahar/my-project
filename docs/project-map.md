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

## VS Code Git Indicators

* **`U` (Green):** Untracked — new file not yet committed to Git.
* **`M` (Yellow):** Modified — existing file with uncommitted changes.
* **Dimmed / Grey:** Ignored by Git via `.gitignore` (e.g., `.venv/`).

## Useful Commands

* `git status` — Check which files are new or modified.
* `git add .` — Stage all changes for the next commit.
* `git commit -m "message"` — Save a local snapshot on the current branch.
* `uv run pytest` — Run the unit test suite inside the project environment.