# Markerless nystagmus assessment — analysis code

This repository reproduces the results of the manuscript "Computer vision algorithms enable smartphone based nystagmography
with implicit anthropometric calibration", currently under peer review.

```bash
bash run_all.sh
```

It needs Python 3.10 or later with `numpy`, `pandas`, `scipy` and `matplotlib`,
and the data package unpacked into `data/`.

Running it twice produces byte-identical tables: stage 6 pins their checksums
on the first run and compares against them afterwards.

## What runs, in order

| stage | what it does | writes |
|---|---|---|
| `01_estimate_spv.py` | slow-phase velocity of every recording, per modality | `results_SPV/spv_arkit.csv`, `spv_mediapipe.csv` |
| `02_build_dataset.py` | joins the three methods with the ground truth; builds the reviewed detection subset | `results_SPV/spv_dataset.csv`, `detection_traces.csv` |
| `03_statistics.py` | accuracy, paired comparisons, equivalence, detection, subgroups | `results/*.csv` |
| `04_direction_agreement.py` | agreement on the direction of the slow phase | `results/table_direction_agreement.csv` |
| `05_figures.py` | every figure of the paper | `results/figures/`, or `$IMG_DIR` |

`IMG_DIR=/path/to/manuscript/images bash run_all.sh` writes the figures
straight into the manuscript tree.

## The analysis 

**Slow-phase velocity.** Each recording is analysed on the image axis the
stimulus excites, independently for each eye, and the two estimates are
averaged. The trace is trimmed, band-pass filtered at 0.1–5 Hz, cleared of
blink transients and smoothed with a B-spline. Slow phases are the runs of
samples whose velocity has the slow-phase sign — the side whose 75th percentile
of absolute velocity is the smaller one — and the estimate is the median of
their slopes.


**Calibration (MediaPipe only).** Image displacement becomes a visual angle
through the apparent iris diameter measured in the same frames — an implicit
anthropometric calibration that needs no fixation task. The two anatomical
constants cancel, so the result does not depend on the value assumed for the
iris. See `spv/calibration.py`.

**Ground truth.** The stimulus velocity multiplied by normative optokinetic
gains, 0.85 horizontally and 0.80 vertically. It travels with the data in
`data/reference_spv.csv` and is also recomputed from the stimulus in stage 2;
the two are required to agree, so an edit to the file cannot pass unnoticed.

**Screening.** ROUT at Q = 1 % against a Theil–Sen fit, per method and per
stimulus speed, applied listwise: a recording flagged for any method is dropped
for all three, which keeps the per-method counts comparable.

## `MediaPipe_Toolbox_Beta/`

A beta interactive tool that measures direction and slow-phase velocity from a
video. Its documentation is in `MediaPipe_Toolbox_Beta/README.md`.

## Layout

```
spv/            the analysis itself, importable and free of scripting
  traces.py         reading the per-frame files
  head_motion.py    removing head and device motion
  calibration.py    pixels to degrees
  preprocessing.py  trimming, filtering, artifact removal, smoothing
  slow_phase.py     segmentation and slope estimation
  estimation.py     the per-modality pipelines
  statistics.py     the statistical primitives
scripts/        the six stages, each writing files and nothing else
data/           the data package (see data/README.md)
results_SPV/    per-recording estimates
results/        the tables and figures of the paper
docs/           known issues and limitations
MediaPipe_Toolbox_Beta/   the interactive tool (see above)
```
