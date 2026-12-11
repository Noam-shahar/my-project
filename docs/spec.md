# Specification: Agentic Raman Spectrum Reconstruction (`raman_ground`)

## 1. Goal
Reconstruct distorted experimental $\text{CCl}_4$ Raman spectra (affected by stochastic detector noise, linear or curved fluorescence baselines, overlapping bands such as the Fermi resonance doublet near $762$ and $790\,\text{cm}^{-1}$, and single- or multi-pixel cosmic-ray spikes) through an iterative **Propose → Run → Read → Adjust (PRRA)** agentic loop that outperforms a non-LLM multi-start search baseline in clean-spectrum reconstruction accuracy and evaluation efficiency.

## 2. Non-Goals
- **Direct Numerical Computation by the LLM:** The model will not compute curve fits, Jacobian updates, residuals, or statistical metrics in text; all numerical optimization is delegated exclusively to the deterministic `lmfit` ground.
- **General-Purpose Spectroscopy Software:** The system is scoped to calibrated $\text{CCl}_4$ Raman bands (`data/`) and does not aim to replace commercial multi-compound spectral libraries or instrument control suites.
- **Automated Hardware / Spectrometer Acquisition:** The loop operates strictly offline on calibrated `.txt` spectra and perturbed benchmark scenarios, with no live CCD hardware integration.

## 3. Anti-Goals
Even if the code executes cleanly and produces high $R^2$ values, the project is considered a failure if any of the following occur:
- **Ground-Truth Data Leakage:** The agent or any exposed MCP tool reads `benchmark/ground_truth/`, uncorrupted clean spectra, raw filenames that reveal band identity, or `meshubash.py` perturbation metadata (`seed`, exact `spike_indices`, injected baseline coefficients).
- **Single-Shot "No-Loop" Triviality (Scope Drift into Static Scripting):** Benchmark scenarios are easy enough to be solved by a single unguided `fit_spectrum` call, or the agent is replaced by hardcoded if/else rules tailored to specific $\text{CCl}_4$ peak positions.
- **Unphysical Curve Hacking:** Achieving high $R^2$ by fitting cosmic-ray spikes as narrow peaks (`sigma -> 0`), allowing negative amplitudes, or overfitting noise with redundant peaks instead of using despiking and physical line shapes.
- **LLM Numerical Hallucination:** Reporting fitted parameters, $R^2$, or RMSE values that were not returned verbatim by `fitter.py`.

## 4. Boundary (Model Reasoning vs. Ground Computation)

| Responsibility | Owner | Concrete Scope |
| :--- | :--- | :--- |
| **Spectral Diagnosis & Hypothesis** | **LLM Agent** | Inspects calibrated $(x, y_{\text{corrupted}})$ arrays and `top_residuals`; identifies overlapping peaks, cosmic-ray artifacts, and baseline curvature. |
| **Model & Tool Selection** | **LLM Agent** | Chooses peak count, line shapes (`gaussian`, `lorentzian`, `pseudo_voigt`), initial guesses (`center`, `amplitude`, `sigma`, `fraction`), baseline degree (`none`, `constant`, `linear`, `quadratic`), and `despike_threshold`. |
| **Iteration & Strategy Control** | **LLM Agent** | Decides when to refine parameters, switch models, decompose windows (`Whole` vs. `Stitch`), or stop iterating. |
| **Signal Preprocessing & Optimization** | **Ground (`fitter.py`)** | Executes deterministic bidirectional median despiking (`half_window=7`), constructs `lmfit` composite models, and runs Levenberg–Marquardt optimization. |
| **Physical Bounds & Conditioning** | **Ground (`fitter.py`)** | Enforces strict bounds (`amplitude > 0`, `sigma > 0`, `0 <= fraction <= 1`) and centered quadratic baseline conditioning (`x_mid` fixed). |
| **Metrics & Residual Diagnostics** | **Ground (`fitter.py`)** | Computes exact `rmse`, `r2`, `aic`, `redchi`, `despiked_indices`, and `top_residuals` (`index`, `x`, `residual`). |
| **Benchmark Isolation & Scoring** | **Evaluator (`evaluator.py`)** | Compares final agent reconstructions against hidden `benchmark/ground_truth/` clean spectra; never exposed to the agent. |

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
