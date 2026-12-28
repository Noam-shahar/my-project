# Specification: Agentic Raman Spectrum Reconstruction (`raman_ground`)

## 1. Goal
Reconstruct experimental $\text{CCl}_4$ Raman spectra—containing both isolated bands and overlapping peaks (such as the Fermi resonance doublet near $762$ and $790\,\text{cm}^{-1}$) corrupted by random detector noise, linear or curved fluorescence baselines, and single- or multi-pixel cosmic-ray spikes—through an iterative **Propose → Run → Read → Adjust (PRRA)** agentic loop that outperforms a non-LLM multi-start search baseline in clean-spectrum accuracy and evaluation efficiency.

## 2. Non-Goals
- **Direct Numerical Computation by the LLM:** The model will not compute curve fits, residuals, or statistical metrics in text; all numerical optimization is delegated exclusively to the deterministic `lmfit`-based ground (`fitter.py`).
- **General-Purpose Spectroscopy Software:** The system is scoped to calibrated $\text{CCl}_4$ Raman bands (`data/`) and does not aim to replace commercial multi-compound spectral libraries.
- **Live Instrument Control:** The loop runs strictly offline on recorded `.txt` laboratory measurements and perturbed benchmark files, without controlling spectrometer hardware in real time.

## 3. Anti-Goals
Even if the code executes cleanly and produces high $R^2$ values, the project is considered a failure if any of the following occur:
- **Ground-Truth Data Leakage:** The agent or any exposed MCP tool reads `benchmark/ground_truth/`, uncorrupted clean spectra, raw filenames that reveal band identity, or `meshubash.py` perturbation metadata (`seed`, exact `spike_indices`, injected baseline coefficients).
- **Single-Shot "No-Loop" Triviality (Scope Drift into Static Scripting):** Benchmark scenarios are easy enough to be solved by a single unguided `fit_spectrum` call, or the agent is replaced by hardcoded if/else rules tailored to specific $\text{CCl}_4$ peak positions.
- **Unphysical Curve Hacking:** Achieving high $R^2$ by fitting cosmic-ray spikes as narrow peaks (`sigma -> 0`), allowing negative amplitudes, or overfitting noise with redundant peaks instead of using despiking and physical line shapes.
- **LLM Numerical Hallucination:** Reporting fitted parameters, $R^2$, or RMSE values that were not returned verbatim by `fitter.py`.

## 4. Boundary (Model Reasoning vs. Ground Computation)

| Responsibility | Owner | Concrete Scope |
| --- | --- | --- |
| **Spectral Diagnosis & Hypothesis** | **LLM Agent (`Remy`)** | Calls `list_cases` and `inspect_spectrum` to read binned profiles of $(x, y_{\text{corrupted}})$, and inspects `top_residuals` + `regional_residuals` to spot overlapping peaks, cosmic-ray artifacts, and baseline curvature. |
| **Model & Tool Selection** | **LLM Agent (`Remy`)** | Chooses peak count, line shapes (`gaussian`, `lorentzian`, `pseudo_voigt`), initial guesses (`center`, `amplitude`, `sigma`, `fraction`), baseline degree (`none`, `constant`, `linear`, `quadratic`), `despike_threshold`, and `despike_half_window`. |
| **Iteration & Strategy Control** | **LLM Agent (`Remy`)** | Runs the PRRA loop via `fit_case`, deciding when to refine parameters, switch models, decompose windows (Whole vs. Stitch), or stop iterating. |
| **MCP Tool Boundary & Logging** | **MCP Server (`server.py`)** | Exposes `list_cases`, `inspect_spectrum`, and `fit_case` over stdio (`raman-ground`), locks `case_id` paths strictly inside `benchmark/inputs/` via `Path.resolve()`, returns physical `limits` and `regional_residuals`, and logs every call to `runs/calls.jsonl`. |
| **Signal Preprocessing & Optimization** | **Ground (`fitter.py`)** | Executes deterministic bidirectional local-median despiking (`despike_threshold`, `despike_half_window`), builds `lmfit` composite models, and runs Levenberg–Marquardt optimization. |
| **Physical Bounds & Conditioning** | **Ground (`fitter.py`)** | Enforces strict bounds (`amplitude > 0`, `sigma > 0`, `0 <= fraction <= 1`, `center` within `x_range`) and centered quadratic baseline conditioning (`x_mid` fixed). |
| **Metrics & Residual Diagnostics** | **Ground (`fitter.py`)** | Computes exact `fit_rmse`, `r2`, `aic`, `despiked_indices`, `fitted_params`, and `top_residuals` (`x`, `residual`). |
| **Benchmark Isolation & Scoring** | **Evaluator (`evaluator.py`)** | Compares final agent reconstructions against hidden `benchmark/ground_truth/` clean spectra (`clean_rmse`); never exposed to the agent. |

## 5. Constraints
- **Deterministic Reproducibility:** All stochastic perturbations (`meshubash.py`) and benchmark scenario generations (`scenarios.py`) must accept explicit integer `seed` values so runs are reproducible across `pytest` and agent-vs-baseline evaluations.
- **Strict Physical Parameter Bounds:** Every peak in `fitter.py` must enforce `amplitude > 0`, `sigma > 0`, and `0 <= fraction <= 1` (for Pseudo-Voigt); unphysical inputs must raise explicit errors rather than silently clipping.
- **Calibrated Wavenumber Axis:** All fitting and agent reasoning operate on ascending, background-subtracted, edge-cropped Raman shift coordinates in $\text{cm}^{-1}$ (`loader.py`), never raw CCD pixel indices.
- **Headless Ground Decoupling:** `fitter.py` and the MCP server must remain strictly headless (`matplotlib`-free); visual inspection plots live exclusively in standalone `plotting.py`.
- **Environment & Tooling:** Python 3.12+ managed via `uv` (`pyproject.toml`, `uv.lock`), verified via `pytest`.

## 6. Success Criteria
1. **Verified Deterministic Ground (`pytest`):** All unit tests pass for `loader.py`, `meshubash.py`, `fitter.py`, and `scenarios.py`, confirming identical outputs under repeated seeds and strict rejection of unphysical bounds.
2. **Zero Leakage Verification:** Automated tests confirm `benchmark/inputs/` contains only `(x, y_corrupted)` arrays and that MCP server tools expose zero access paths to `benchmark/ground_truth/`.
3. **Closed-Loop Diagnostic Convergence:** On multi-artifact benchmark scenarios (e.g., $\text{CCl}_4$ Fermi doublet + multi-pixel cosmic-ray spikes + quadratic fluorescence drift), the agent demonstrably reduces clean-spectrum RMSE across PRRA iterations rather than succeeding on a blind first call.
4. **Quantified Non-LLM Baseline Comparison:** Benchmark evaluation reports clean-spectrum RMSE, $R^2$, and total `fit_spectrum` call count comparing the PRRA agent directly against the classical multi-start grid search baseline across `gaussian`, `lorentzian`, and `pseudo_voigt`.
5. **Answered Architectural Research Question:** Empirical benchmark results document whether reconstructing the full spectrum simultaneously (`Whole`) or decomposing into local peak regions (`Stitch`) yields higher accuracy and stability.
