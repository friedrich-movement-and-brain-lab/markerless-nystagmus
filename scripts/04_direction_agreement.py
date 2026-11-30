"""Stage 4 -- agreement on the slow-phase direction, and module presence.

Two blocks, deliberately kept apart because they are **not** on a common scale:

raters  the slow-phase side (L/R) against the expected side, restricted to the
        ground-truth-positive traces the rater also judged positive. A
        ground-truth-negative trace has no expected side, so the comparison is
        undefined there.
module  the four-class stimulus direction (D/L/R/U) on all 30 traces of the
        modality.

Usage
-----
    python scripts/04_direction_agreement.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spv import statistics as st  # noqa: E402

N_BOOT_KAPPA = 2000
AXIS_OF_DIRECTION = {"L": "X", "R": "X", "D": "Y", "U": "Y"}


def kappa_with_ci(a, b):
    """Cohen's kappa with a bootstrap percentile CI. Returns (k, low, high, n)."""
    a, b = np.array(list(a)), np.array(list(b))
    kappa, n = st.cohen_kappa(a, b), len(a)
    if not np.isfinite(kappa):
        return kappa, np.nan, np.nan, n
    rng = np.random.default_rng(st.RNG_SEED)
    values = []
    for _ in range(N_BOOT_KAPPA):
        index = rng.integers(0, n, n)
        value = st.cohen_kappa(a[index], b[index])
        if np.isfinite(value):
            values.append(value)
    low, high = np.percentile(values, [2.5, 97.5]) if len(values) >= 10 else (np.nan, np.nan)
    return kappa, low, high, n


def percent_agreement(a, b):
    a, b = list(a), list(b)
    return round(100 * sum(x == y for x, y in zip(a, b)) / len(a), 1) if a else np.nan


def format_ci(low, high):
    return "--" if not np.isfinite(low) or low == high else f"[{low:.3f}, {high:.3f}]"


def direction_agreement(traces):
    """Table 2: direction agreement for the two raters and for the module."""
    rows = []
    for modality in ("ARKit", "MP"):
        frame = traces[traces.modality == modality]
        n_positive = int(frame.ground_truth.sum())

        for rater, name in ((1, "Rater 1"), (2, "Rater 2")):
            judged = frame[(frame.ground_truth == 1) & (frame[f"rater_{rater}_present"] == 1)]
            judged = judged.dropna(subset=["expected_slow_phase_side", f"rater_{rater}_direction"])
            kappa, low, high, n = kappa_with_ci(judged.expected_slow_phase_side,
                                                judged[f"rater_{rater}_direction"])
            rows.append({
                "Modality": modality, "Annotator": name,
                "Reference": "expected slow-phase (L/R)",
                "n": f"{n}/{n_positive}",
                "denominator": "GT-positive traces judged positive by this rater",
                "%Agree": percent_agreement(judged.expected_slow_phase_side,
                                            judged[f"rater_{rater}_direction"]),
                "kappa": round(kappa, 3), "CI": format_ci(low, high),
                "traces this rater called positive": int((frame[f"rater_{rater}_present"] == 1).sum()),
            })

        resolved = frame.dropna(subset=["stimulus_direction", "module_direction"])
        kappa, low, high, n = kappa_with_ci(resolved.stimulus_direction, resolved.module_direction)
        rows.append({
            "Modality": modality, "Annotator": "Detection Module",
            "Reference": "stimulus (4-class D/L/R/U)", "n": str(n),
            "denominator": "all matched traces of the modality",
            "%Agree": percent_agreement(resolved.stimulus_direction, resolved.module_direction),
            "kappa": round(kappa, 3), "CI": format_ci(low, high),
            "traces this rater called positive": "",
        })

        both = frame[(frame.ground_truth == 1) & (frame.rater_1_present == 1)
                     & (frame.rater_2_present == 1)]
        both = both.dropna(subset=["rater_1_direction", "rater_2_direction"])
        kappa, low, high, n = kappa_with_ci(both.rater_1_direction, both.rater_2_direction)
        rows.append({
            "Modality": modality, "Annotator": "R1 vs R2 (inter)", "Reference": "---",
            "n": f"{n}/{n_positive}",
            "denominator": "GT-positive traces both raters judged positive",
            "%Agree": percent_agreement(both.rater_1_direction, both.rater_2_direction),
            "kappa": round(kappa, 3), "CI": format_ci(low, high),
            "traces this rater called positive": "",
        })
    return pd.DataFrame(rows)


def module_presence(traces):
    """Presence of nystagmus as decided by the module, against ground truth."""
    rows = []
    for modality in ("ARKit", "MP"):
        frame = traces[traces.modality == modality]
        truth = frame.ground_truth.values.astype(int)
        predicted = frame.module_present.values.astype(int)
        tp, tn, fp, fn = st.confusion_counts(truth, predicted)
        kappa, low, high, n = kappa_with_ci(truth.astype(str), predicted.astype(str))

        entry = {"Modality": modality, "n": n, "kappa_GT": round(kappa, 3),
                 "kappa_95CI": format_ci(low, high)}
        for metric, numerator, denominator in (("Sens", tp, tp + fn), ("Spec", tn, tn + fp),
                                               ("PPV", tp, tp + fp), ("NPV", tn, tn + fn),
                                               ("Acc", tp + tn, n)):
            ci_low, ci_high = st.wilson_ci(numerator, denominator)
            entry[metric] = round(numerator / denominator, 3) if denominator else np.nan
            entry[f"{metric}_95CI"] = f"[{ci_low:.3f}, {ci_high:.3f}]" if denominator else "--"
        entry["%Agree_GT"] = round(100 * (tp + tn) / n, 1)
        for rater in (1, 2):
            judged = frame[f"rater_{rater}_present"].values.astype(int)
            entry[f"kappa_vs_R{rater}"] = round(
                kappa_with_ci(judged.astype(str), predicted.astype(str))[0], 3)
        mistakes = frame[frame.ground_truth != frame.module_present]
        entry["errors"] = "; ".join(f"{r.key} (module said {r.module_direction})"
                                    for r in mistakes.itertuples()) or "none"
        rows.append(entry)
    return pd.DataFrame(rows)


def main():
    output = ROOT / "results"
    output.mkdir(exist_ok=True)
    traces = pd.read_csv(ROOT / "results_SPV/detection_traces.csv")

    agreement = direction_agreement(traces)
    agreement.to_csv(output / "table_direction_agreement.csv", index=False)
    presence = module_presence(traces)
    presence.to_csv(output / "table_module_presence.csv", index=False)

    print(f"[04] direction agreement and module presence -> results/")
    print(agreement[["Modality", "Annotator", "n", "%Agree", "kappa", "CI"]].to_string(index=False))


if __name__ == "__main__":
    main()
