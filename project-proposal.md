Degree level: Master’s

# Project proposal

## 1. The problem and goal

(Explain the problem you want to solve and why it matters. Describe what you
want to improve, how you will measure improvement, and which limits or
requirements must be respected. A short example can help someone outside your
field understand the problem.)

**The problem and goal in my project:**

Analyzing Raman spectroscopy data requires precise curve fitting to
identify molecular vibrational modes, such as those in Carbon
Tetrachloride ($CCl_4$). Usually, this is a tedious manual process:
a researcher must visually inspect the data, guess initial parameters
(peak center, width, and amplitude), and select the right mathematical
line shape (Lorentzian, Gaussian, or Pseudo-Voigt). If the initial
guess is poor, standard optimization algorithms fail to converge on
the true shape and output completely wrong fits.

The goal of this project is to build an automated, agentic
data-correction loop that reconstructs and classifies Raman peaks
from perturbed experimental spectra without human intervention.
Starting from clean experimental data (after background subtraction),
controlled and documented perturbations (such as noise and cosmic-ray
spikes) are injected, and the agent must recover the underlying spectrum.
Improvement will be measured by evaluating the goodness-of-fit using
metrics like the residual error (RMSE) and the coefficient of
determination ($R^2$), as well as scoring the reconstructed parameters
directly against the unperturbed original spectrum (ground truth).
A strict requirement is that the agent must respect the physical
meaning of the parameters. For instance, it cannot suggest a negative
width or amplitude for a peak, and the Pseudo-Voigt mixing parameter
must strictly remain between 0 and 1.

**Example:** Imagine you ate a delicious dish at a restaurant and want
to recreate the exact recipe at home based only on taste. If you just
throw random ingredients together (a blind algorithm), you'll fail.
Instead, you need to systematically taste your version, compare it to
your memory of the original dish, and logically adjust the spices
step-by-step until the flavors match perfectly. My agent acts as that
logical chef for molecular data.

## 2. The simulator

(Describe a program or model that could simulate your system and calculate what
happens under different conditions. Explain what inputs it takes and what
results it produces. State whether it can run on your computer and accept inputs
in a text file, such as JSON or YAML. If you have not chosen a simulator yet,
name an option you want to explore and explain what you need to check.)

**The simulator in my project:**

The "simulator" for this project is a custom Python environment built
around `lmfit` (`lmfit.models`) to perform curve-fitting, paired with a
deterministic perturbation module. Unlike a simple single-peak fitter,
it supports fitting both isolated peaks and full spectral regions with
multiple overlapping peaks (such as the $CCl_4$ Fermi resonance doublet).

- **Inputs:** It loads experimental Raman spectra from `.txt` files
(subtracting the measured background file) and injects logged, seeded
perturbations (like noise and cosmic-ray spikes) to create controlled
test cases. For each iteration, it receives the agent's preprocessing
settings (such as cosmic-ray despiking parameters), chosen line-shape
models (Gaussian, Lorentzian, or Pseudo-Voigt), and initial parameter
guesses.

- **Outputs:** The simulator runs the optimization based on the
agent's inputs and returns the finalized fitted parameters, goodness-of-fit
metrics (like RMSE, $R^2$), the largest residual outliers (to help
diagnose uncleaned spikes or missing peaks), and an accuracy score
comparing the reconstruction against the clean ground-truth spectrum.

This Python environment runs locally on my PC and accepts inputs and
parameter configurations in structured text formats (such as JSON or YAML),
enabling the agent to iteratively inspect residuals and refine its model
across the entire spectrum.

## 3. The agent's role

(Explain what the language-model-based agent will decide or change, and how it
will use the simulator's results to choose its next action. If known, list the
variables it may change and their allowed ranges. Explain what you expect the
language model to contribute: could a simple program that tries different
options and picks the best result achieve the same goal? Include one question
you still need to answer.)

**The agent in my project:**

While the simulator performs the raw mathematical calculation, the
language-model-based agent acts as the automated "spectroscopist."
Its primary goal is to achieve the maximum possible fit between the
experimental data and the mathematical model.

The agent will receive a numerical summary of the simulator's results
(e.g., the residual error) and decide how to adjust the inputs for the
next iteration. It can change three main things:
1. Preprocessing parameters: Deciding whether and how aggressively to
apply cosmic-ray despiking (e.g., adjusting detection thresholds or
window sizes) when sharp residual outliers appear.
2. The structural model: Deciding whether to use a Gaussian,
Lorentzian, or Pseudo-Voigt function (and how many overlapping peak
components are needed) to capture the physical shape of the spectrum.
3. The initial numerical guesses: Center ($x_0$), Amplitude ($A > 0$),
Width ($\sigma$ or $\gamma > 0$), and the mixing fraction.

Could a simple script achieve this? A complex classical script could
theoretically automate this, but hardcoding rules for every combination
of noise, baselines, overlapping peaks etc. is tedious and fragile. A
basic search over the three line shapes and many starting guesses also
falls short because it tries parameters blindly. To verify that the LLM
agent adds real value, I plan to directly compare its accuracy and number
of iterations against a non-LLM baseline script that runs this multi-start
search over all three line shapes.

**One question I still need to answer:** Can the agent reconstruct
a full, distorted Raman spectrum more reliably by fitting the entire
spectrum as a whole simultaneously, or by decomposing it into local
peak regions and stitching the individual fits together?

## Explain your project to someone outside your field

(Now describe your whole project again, as if you were explaining it to someone
from another field who has no background in your topic. For example, if you
study chemical engineering, imagine explaining it to a physicist; if you study
aeronautical engineering, imagine explaining it to someone in medicine; if you
study data science, imagine explaining it to a materials engineer. In one or two
short paragraphs, connect all three parts: the problem you want to solve, how
the simulator helps you test ideas, and what the agent will decide or change.
Use everyday language, explain any technical terms you need, and avoid
unexplained abbreviations. Do not simply copy your answers above.)

**My project in simple words:**

Every molecule leaves a unique "fingerprint" of light when hit by
a laser, showing up as a raw graph full of peaks and valleys. To
actually understand the molecule, scientists need to match these rough
hills with perfect mathematical curves. Doing this by hand is like
trying to recreate a complex restaurant dish at home by blindly
guessing the recipe — it is frustrating, slow, and often fails.

My project uses Artificial Intelligence to automate this process. I am
building a virtual "kitchen" (a Python simulator) that takes a recipe
guess, mathematically mixes it, and reports exactly how far off it is
from the real data. The AI agent acts as a logical master chef: it
looks at the feedback, figures out if it just needs a "pinch more
salt" (minor number tweaks) or a completely different cooking method
(switching the curve type entirely), and feeds the new recipe back to
the kitchen until the match is perfect.
