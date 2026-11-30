# Data


## `arkit/<subject>_<speed>/<direction>.csv` — 180 recordings

| column | meaning |
|---|---|
| `rightEyeX`, `rightEyeY` | right-eye position |
| `leftEyeX`, `leftEyeY` | left-eye in degrees |

## `mediapipe/<subject>_<speed>/<direction>.csv` — 178 recordings

| column | meaning |
|---|---|
| `rightEyeX`, `rightEyeY` | right iris centre, in image pixels |
| `leftEyeX`, `leftEyeY` | left iris centre, in image pixels |
| `rightEyeWidthPPA`, `leftEyeWidthPPA` | millimetres per pixel from the horizontal iris extent |
| `rightEyeHeightPPA`, `leftEyeHeightPPA` | millimetres per pixel from the vertical iris extent |
| `noseBridgeX`, `noseBridgeY` | nose bridge, in image pixels — the head-motion reference |

Extracted at 30 Hz from the videos with MediaPipe 0.10.21 Face Landmarker.
The iris centre is the mean of the five iris landmarks of each eye; the scale
columns are 12 mm divided by the apparent iris diameter measured between the
opposite contour landmarks on that axis; the nose bridge is landmark 8.

Two recordings present in the ARKit set have no MediaPipe counterpart, because
the corresponding videos were not available for re-extraction.

## `reference_spv.csv` — 180 rows

| column | meaning |
|---|---|
| `subject`, `speed`, `direction` | the recording |
| `ground_truth_spv` | stimulus velocity times the normative optokinetic gain, in deg/s |
| `vng_spv` | slow-phase velocity reported by the clinical VNG system, in deg/s |

The VNG values come from the manufacturer's own software, which analyses its
own 200 Hz recordings; they are not recomputed here, which is why no VNG traces
are shipped. The ground truth is 6/12/24 deg/s for the three stripe speeds,
multiplied by 0.85 horizontally and 0.80 vertically.

**The row order of this file is the row order of the whole analysis** and must
be preserved. It is the order of the original study records, and the bootstrap
confidence intervals resample rows, so reordering it would move every published
interval without any estimate having changed.

## Who is here

Fifteen participants, numbered 2 to 17 with 14 absent: that participant did not
follow the stimulation protocol, so the recordings are not interpretable
against a stimulus-derived reference and were excluded before any analysis.
Their traces are not distributed.

## `labels/`

| file | content |
|---|---|
| `arkit_detected_direction.csv`, `mediapipe_detected_direction.csv` | direction assigned by the detection module to each recording, or `error` when the two eyes disagreed and none could be assigned |
| `rater_labels_a.csv`, `rater_labels_b.csv` | the two blinded clinical raters' judgements on the reviewed subset |
| `detection_subset.csv` | the 30 recordings reviewed by both raters |

