"""Stage 2 -- assemble the analysis dataset.

Combines the SPV tables written by stage 1 with the provided VNG values, adds
the stimulus-derived ground truth, and writes the two tables every statistical
analysis reads:

    results_SPV/spv_dataset.csv       one row per analysed recording
    results_SPV/detection_traces.csv  the manually reviewed detection subset

Usage
-----
    python scripts/02_build_dataset.py
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# --- fixed experimental constants -------------------------------------------

#: Angular velocity of the optokinetic stimulus, in degrees per second, for the
#: three stripe speeds in points per second.
STIMULUS_DEG_S = {278: 6.0, 555: 12.0, 1110: 24.0}

#: Normative optokinetic gains for healthy adults below 50, applied to the
#: stimulus velocity to obtain the expected SPV (the same convention as ConVNG).
OKN_GAIN = {"L": 0.85, "R": 0.85, "D": 0.80, "U": 0.80}

#: Acquisition site. Subjects up to 10 were recorded under the standardised
#: protocol (CONTR), the rest under routine clinical conditions (LCONTR).
def acquisition_site(subject):
    return "CONTR" if int(subject) <= 10 else "LCONTR"

#: Image axis excited by each stimulus direction.
AXIS_OF_DIRECTION = {"L": "X", "R": "X", "D": "Y", "U": "Y"}

#: Slow-phase side the raters were expected to mark for each stimulus
#: direction. The raters scored the deflection of the plotted trace as L or R,
#: so a vertical stimulus also maps onto that two-class scale.
EXPECTED_SLOW_PHASE_SIDE = {"D": "R", "L": "R", "U": "L", "R": "L"}

#: The 30 recordings whose traces were reviewed independently by two blinded
#: clinical raters, identified as ``subject_speed_direction_axis``.
DETECTION_SUBSET = [
    "002_0278_L_Y", "002_0278_R_Y", "002_0555_D_X", "002_0555_D_Y", "002_0555_L_X",
    "003_1110_D_X", "004_1110_L_X", "004_1110_R_X", "005_0278_D_Y", "005_0278_L_Y",
    "005_0555_R_X", "005_0555_U_X", "005_1110_D_Y", "005_1110_U_X", "006_0278_R_X",
    "006_0555_D_Y", "006_1110_R_Y", "007_0278_U_Y", "007_0555_U_Y", "007_1110_D_Y",
    "008_0278_D_X", "008_1110_D_X", "010_1110_L_Y", "011_1110_R_Y",
    "013_0278_L_Y", "013_0555_R_X", "015_0555_D_X", "015_1110_D_Y",
    "017_0278_D_Y", "017_1110_D_Y",
]


# --- helpers ----------------------------------------------------------------

def expected_spv(speed, direction):
    """Stimulus-derived ground-truth SPV, in degrees per second."""
    return STIMULUS_DEG_S[int(speed)] * OKN_GAIN[direction]


def yes_no(value):
    """Map a rater's Y/N judgement to 1/0, anything else to NaN."""
    return 1 if value == "Y" else (0 if value == "N" else np.nan)


def left_right(value):
    """Keep a rater's direction judgement only when it is L or R."""
    return value if value in ("L", "R") else np.nan


def parse_trace_key(name):
    """Turn a rater-sheet trace name into ``subject_speed_direction_axis``."""
    name = re.sub(r"^(\d+_\d+_)\1", r"\1", str(name))
    head = re.match(r"(\d+)_(\d+)_([DLRUdlru])", name)
    if not head:
        return None
    axis = re.search(r"Eye([XY])", name, re.I)
    return (f"{head.group(1)}_{head.group(2)}_{head.group(3).upper()}_"
            f"{axis.group(1).upper() if axis else '?'}")


# --- the recording-level dataset --------------------------------------------

def build_spv_dataset():
    """One row per recording, with the three methods' SPV and the ground truth."""
    arkit = pd.read_csv(ROOT / "results_SPV/spv_arkit.csv")
    mediapipe = pd.read_csv(ROOT / "results_SPV/spv_mediapipe.csv")
    reference = pd.read_csv(ROOT / "data/reference_spv.csv")

    # The reference table drives the row order of the whole analysis. That
    # order is the one of the original study records and must be preserved:
    # the bootstrap confidence intervals resample rows, so reordering the
    # dataset would change every published interval even though no estimate
    # moves.
    keys = ["subject", "speed", "direction"]
    dataset = (reference
               .merge(arkit[keys + ["spv", "detected_direction"]]
                      .rename(columns={"spv": "arkit_spv",
                                       "detected_direction": "arkit_detected_direction"}),
                      on=keys, how="left")
               .merge(mediapipe[keys + ["spv", "detected_direction"]]
                      .rename(columns={"spv": "mediapipe_spv",
                                       "detected_direction": "mediapipe_detected_direction"}),
                      on=keys, how="left"))

    # The ground truth travels with the data, but it is also recomputed from
    # the stimulus here and the two are required to agree: a reference file is
    # convenient, a derivation is checkable, and keeping both means a silent
    # edit to the file cannot pass unnoticed.
    recomputed = np.array([expected_spv(s, d)
                           for s, d in zip(dataset.speed, dataset.direction)])
    if not np.allclose(recomputed, dataset.ground_truth_spv.values, atol=1e-4):
        raise SystemExit("[02] data/reference_spv.csv disagrees with the "
                         "ground truth derived from the stimulus")
    dataset["site"] = dataset.subject.map(acquisition_site)

    return dataset[keys + ["site", "ground_truth_spv", "arkit_spv",
                           "arkit_detected_direction", "mediapipe_spv",
                           "mediapipe_detected_direction", "vng_spv"]]


# --- the detection subset ----------------------------------------------------

def build_detection_traces(dataset):
    """The 60 reviewed traces (30 conditions x 2 modalities) with every label."""
    # One file per rater, joined on the trace they both judged. Subject 14 did
    # not follow the stimulation protocol and is excluded from the study.
    judgements = []
    for number in (1, 2):
        rater = pd.read_csv(ROOT / f"data/labels/rater_{number}.csv")
        rater = rater[~rater["real_name"].astype(str).str.startswith("014_")]
        rater = rater[rater["method"].isin(["APP", "MP"])].copy()
        rater["key"] = rater["real_name"].apply(parse_trace_key)
        rater[f"rater_{number}_present"] = rater["nystagmus_present"].apply(yes_no)
        rater[f"rater_{number}_direction"] = rater["slow_phase_side"].apply(left_right)
        # The key identifies a trace but not the modality it was drawn from:
        # the same condition appears once for ARKit and once for MediaPipe, so
        # both are needed to pair the two raters' judgements.
        columns = [f"rater_{number}_present", f"rater_{number}_direction"]
        if number == 1:
            # The identity of the trace travels with the first rater's file;
            # the second only contributes its judgements. GroundTruth is
            # cross-checked against the axis rule further down.
            columns.insert(0, "GroundTruth")
        judgements.append(rater.set_index(["key", "method"])[columns])

    first, second = judgements
    sheets = first.join(second, how="inner").reset_index()
    sheets = sheets.dropna(subset=["rater_1_present", "rater_2_present"])
    sheets = sheets[sheets["key"].isin(DETECTION_SUBSET)]

def main():
    output = ROOT / "results_SPV"
    dataset = build_spv_dataset()
    dataset.to_csv(output / "spv_dataset.csv", index=False)
    print(f"[02] spv_dataset.csv: {len(dataset)} recordings, "
          f"{dataset.subject.nunique()} subjects, "
          f"missing ARKit {dataset.arkit_spv.isna().sum()}, "
          f"MediaPipe {dataset.mediapipe_spv.isna().sum()}, VNG {dataset.vng_spv.isna().sum()}")

    traces = build_detection_traces(dataset)
    traces.to_csv(output / "detection_traces.csv", index=False)
    print(f"[02] detection_traces.csv: {len(traces)} traces "
          f"({traces.modality.value_counts().to_dict()}), "
          f"{int(traces[traces.modality == 'ARKit'].ground_truth.sum())} ground-truth positive")


if __name__ == "__main__":
    main()
