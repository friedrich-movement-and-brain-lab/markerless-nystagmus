"""Stage 1 -- estimate SPV for every recording and write ``results_SPV/``.

Reads the per-frame traces in ``data/<modality>/`` and writes one table per
modality with the slow-phase velocity of each recording. Those tables are the
input of every later stage.

Usage
-----
    python scripts/01_estimate_spv.py
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spv import estimation, traces  # noqa: E402

#: Modality -> (trace folder, file of detected-direction labels).
SOURCES = {
    "arkit": ("data/arkit", "data/labels/arkit_detected_direction.csv"),
    "mediapipe": ("data/mediapipe", "data/labels/mediapipe_detected_direction.csv"),
}


def estimate_modality(modality, trace_dir, label_file):
    """Estimate SPV for every trace of one modality."""
    settings = estimation.SETTINGS[modality]
    labels = traces.load_direction_labels(ROOT / label_file)

    rows, skipped = [], []
    for path in sorted((ROOT / trace_dir).glob("*/[DLRU].csv")):
        direction = labels.get(traces.recording_key(path), "error")
        if direction == "error":
            # The detection module could not assign a direction because the two
            # eyes disagreed; without an axis the recording cannot be analysed.
            skipped.append(path)
            continue
        # The analysed axis comes from the stimulus direction encoded in the
        # file name, not from the detected one: the detection module only
        # decides whether the recording is analysable at all. This allows to assess the 		estimation of SPV as a module independently from the accuracy of the detection.
        subject, speed = path.parent.name.split("_")
        result = estimation.estimate_spv(path, path.stem, settings)
        rows.append({
            "subject": int(subject),
            "speed": int(speed),
            "direction": path.stem,
            "detected_direction": direction,
            **result,
        })
    return pd.DataFrame(rows), skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modality", choices=sorted(SOURCES), default=None,
                        help="estimate a single modality instead of all of them")
    args = parser.parse_args()

    output_dir = ROOT / "results_SPV"
    output_dir.mkdir(exist_ok=True)

    for modality in ([args.modality] if args.modality else sorted(SOURCES)):
        table, skipped = estimate_modality(modality, *SOURCES[modality])
        table = table.sort_values(["subject", "speed", "direction"]).reset_index(drop=True)
        destination = output_dir / f"spv_{modality}.csv"
        table.to_csv(destination, index=False)
        print(f"[01] {modality:10s} {len(table):3d} recordings "
              f"({len(skipped)} without a detected direction) -> {destination.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
