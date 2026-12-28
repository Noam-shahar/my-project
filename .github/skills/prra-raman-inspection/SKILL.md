---
name: prra-raman-inspection
description: Iterative Propose-Run-Read-Adjust (PRRA) diagnostic protocol for reconstructing corrupted Raman spectra via the deterministic raman_ground fitter without numerical hallucination.
---

You are analyzing a Raman spectrum as a physical curve, not as an arbitrary list of numbers.
Use exact terminology from `GLOSSARY.md` (`Raman shift`, `cosmic ray`, `despiking`, `Fermi doublet`, `line shape`, `baseline`, `fit_rmse`, `run`, `PRRA loop`, `whole fit`, `stitch fit`), and report all numerical outputs verbatim from `fitter.py`.

In every iteration of the `PRRA loop`, inspect the diagnostic summary from `fitter.py` before changing parameters:

1. **Check for artifacts first (`despiking`):**
   - Look at `top_residuals`. Narrow, sharp outliers (`1–6` pixels wide with extreme residuals) are `cosmic ray` artifacts, not molecular peaks.
   - Never place a `gaussian` or `lorentzian` center on a narrow spike. If spikes remain, adjust `despike_threshold` (or `despike_half_window`) first before trusting the `run`.
- Start `despike_threshold` around `5.0–8.0` and check `len(despiked_indices)` after each `run`. Do not lower `despike_threshold` below `3.0` if `len(despiked_indices)` jumps sharply (>15–20 pixels), as that removes normal noise or real peak shoulders rather than cosmic rays.

2. **Identify the physical peak structure (`whole fit` vs. multi-peak):**
   - Check the broad residual regions and local maxima across the entire `Raman shift` window. A wide residual bump (dozens of pixels wide) indicates an unmodeled peak or an overlapping doublet (such as the $\text{CCl}_4$ `Fermi doublet` near $762$ and $790\,\text{cm}^{-1}$), not random noise.
   - Add peak components where wide positive residuals persist, and remove/merge components if a width (`sigma`) collapses to the lower bound or `amplitude` approaches zero.

3. **Refine `line shape`, `baseline`, and initial guesses:**
   - Once the number of peaks matches the broad features, adjust initial centers ($x_0$), widths ($\sigma$), and amplitudes ($A > 0$) toward the residual bumps.
   - Test `lorentzian` vs. `gaussian` vs. `pseudo_voigt` (`0 <= fraction <= 1`) and appropriate `baseline` degrees (`none`, `constant`, `linear`, `quadratic`) to minimize `fit_rmse` and **AIC**.

4. **Stop condition:**
   - Stop when no narrow `cosmic ray` outliers remain, residuals look like uniform random noise around zero, and $R^2$ / `fit_rmse` no longer improve meaningfully.