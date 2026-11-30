"""Stage 3 -- the statistical analyses reported in the paper.

Reads ``results_SPV/`` and writes one CSV per table into ``results/``.

Usage
-----
    python scripts/03_statistics.py
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spv import statistics as st  # noqa: E402

#: Methods, in the order used throughout the paper.
METHODS = {"arkit_spv": "ARKit", "mediapipe_spv": "MP", "vng_spv": "VNG"}
SPEEDS = [278, 555, 1110]

#: Equivalence margin, the bound adopted for smartphone nystagmography by
#: ConVNG. It asks whether a method's deviation from ground truth is of the
#: same magnitude as the VNG's own.
EQUIVALENCE_BOUND_DEG_S = 2.5


def relative_error(measured, ground_truth):
    """Absolute error as a percentage of the expected SPV."""
    return (measured - ground_truth).abs() / ground_truth * 100


# --- outlier screening -------------------------------------------------------

def screen_outliers(dataset):
    """Flag SPV outliers with ROUT, separately per method and stimulus speed.

    A recording flagged on any method is removed from all three, because every
    later comparison is paired: an anomalous value in one method would make the
    whole triple incomparable.

    Returns (clean dataset, detail table of the flagged recordings).
    """
    flagged = pd.Series(False, index=dataset.index)
    log = []
    for column, label in METHODS.items():
        for speed in SPEEDS:
            selected = dataset.index[(dataset.speed == speed)
                                     & dataset[column].notna()
                                     & dataset.ground_truth_spv.notna()]
            if len(selected) < 5:
                continue
            outliers = st.rout_outliers(dataset.loc[selected, "ground_truth_spv"].values,
                                        dataset.loc[selected, column].values)
            for index in selected[outliers]:
                flagged.loc[index] = True
                row = dataset.loc[index]
                log.append({
                    "Method": label, "Subject": row.subject, "Speed": speed,
                    "Dir": row.direction,
                    "GT": round(float(row.ground_truth_spv), 3),
                    "Measured": round(float(row[column]), 3),
                    "Error": round(float(row[column] - row.ground_truth_spv), 3),
                    "RelErr%": round(abs(row[column] - row.ground_truth_spv)
                                     / row.ground_truth_spv * 100, 1),
                })
    detail = pd.DataFrame(log).sort_values(["Method", "Subject", "Speed"])
    return dataset[~flagged].reset_index(drop=True), detail


# --- the tables --------------------------------------------------------------

def table_accuracy(clean, raw):
    """Accuracy of each method against ground truth, with and without ROUT."""
    rows = []
    for column, label in METHODS.items():
        for subset, name in ((clean, "post-ROUT"), (raw, f"no ROUT (all {len(raw)})")):
            metrics = st.agreement_metrics(subset[column].values,
                                           subset.ground_truth_spv.values)
            rows.append({"Method": label, "Dataset": name, **metrics})
    return pd.DataFrame(rows)


def complete_triples(clean):
    """Recordings with a value for all three methods, plus their relative errors."""
    triples = clean[["ground_truth_spv"] + list(METHODS)].dropna().copy()
    for column in METHODS:
        triples[f"re_{column}"] = relative_error(triples[column], triples.ground_truth_spv)
    return triples


def table_pairwise(triples):
    """Paired comparison of the methods' relative errors, with effect sizes."""
    columns = [f"re_{c}" for c in METHODS]
    labels = list(METHODS.values())
    rows = []
    for i, j in itertools.combinations(range(len(columns)), 2):
        x = triples[columns[i]].values
        y = triples[columns[j]].values
        difference = x - y
        _, p_value = stats.wilcoxon(x, y)
        estimate, low, high = st.hodges_lehmann(difference)
        rows.append({
            "Comparison": f"{labels[i]} vs {labels[j]}", "n": len(triples),
            "Median RelErr A %": round(float(np.median(x)), 2),
            "Median RelErr B %": round(float(np.median(y)), 2),
            "p (uncorrected)": p_value,
            "rank-biserial r": round(st.rank_biserial(difference), 3),
            "Hodges-Lehmann diff (pp)": round(estimate, 2),
            "HL 95% CI": f"[{low:.2f}, {high:.2f}]",
            "Cohen dz": round(float(difference.mean() / difference.std(ddof=1)), 3),
        })
    table = pd.DataFrame(rows)
    table["p (Holm)"] = np.round(st.holm_adjust(table["p (uncorrected)"].values), 5)
    table["p (uncorrected)"] = table["p (uncorrected)"].map(lambda v: f"{v:.3e}")
    return table[["Comparison", "n", "Median RelErr A %", "Median RelErr B %",
                  "p (uncorrected)", "p (Holm)", "rank-biserial r",
                  "Hodges-Lehmann diff (pp)", "HL 95% CI", "Cohen dz"]]


def table_equivalence(triples):
    """TOST of each smartphone method's absolute error against the VNG's."""
    vng_error = np.abs(triples.vng_spv.values - triples.ground_truth_spv.values)
    rows = []
    for column, label in METHODS.items():
        if column == "vng_spv":
            continue
        method_error = np.abs(triples[column].values - triples.ground_truth_spv.values)
        p_value, mean_difference, dz = st.tost_paired(method_error, vng_error,
                                                      EQUIVALENCE_BOUND_DEG_S)
        rows.append({"Method": label, "vs": "VNG",
                     "SESOI (deg/s)": EQUIVALENCE_BOUND_DEG_S,
                     "Mean diff |err| (deg/s)": round(mean_difference, 3),
                     "Cohen dz": round(dz, 3),
                     "TOST p": f"{p_value:.3e}",
                     "TOST p (exact)": f"{p_value:.10g}",
                     "TOST p one-sided upper": f"{p_value:.4f}",
                     "Equivalent": "Yes" if p_value < 0.05 else "No"})
    return pd.DataFrame(rows)


def table_detection(traces):
    """Detection agreement of the three annotators, with Wilson intervals."""
    annotators = {"Rater 1": "rater_1_present", "Rater 2": "rater_2_present",
                  "Detection Module": "module_present"}
    rows = []
    for modality in ("ARKit", "MP"):
        subset = traces[traces.modality == modality]
        truth = subset.ground_truth.values.astype(int)
        for name, column in annotators.items():
            predicted = subset[column].values.astype(int)
            tp, tn, fp, fn = st.confusion_counts(truth, predicted)
            entry = {"Modality": modality, "Annotator": name, "n": len(predicted),
                     "kappa_GT": round(st.cohen_kappa(truth, predicted), 3)}
            for metric, numerator, denominator in (("Sens", tp, tp + fn), ("Spec", tn, tn + fp),
                                                   ("PPV", tp, tp + fp), ("NPV", tn, tn + fn),
                                                   ("Acc", tp + tn, len(predicted))):
                low, high = st.wilson_ci(numerator, denominator)
                entry[metric] = round(numerator / denominator, 3) if denominator else np.nan
                entry[f"{metric}_95CI"] = f"[{low:.3f}, {high:.3f}]" if denominator else "--"
                entry[f"{metric}_n"] = f"{numerator}/{denominator}"
            rows.append(entry)
    return pd.DataFrame(rows)


def table_site_effect(clean):
    """Accuracy at the two acquisition settings, compared on per-subject medians.

    The participant, not the recording, is the unit of analysis: recordings are
    nested within participants.
    """
    rows = []
    for column, label in METHODS.items():
        subset = clean[["subject", "site", column, "ground_truth_spv"]].dropna().copy()
        subset["rel"] = relative_error(subset[column], subset.ground_truth_spv)
        subset["err"] = subset[column] - subset.ground_truth_spv
        per_subject = subset.groupby(["subject", "site"])["rel"].median().reset_index()
        controlled = per_subject[per_subject.site == "CONTR"]["rel"].values
        less_controlled = per_subject[per_subject.site == "LCONTR"]["rel"].values
        u_statistic, p_value = stats.mannwhitneyu(controlled, less_controlled,
                                                  alternative="two-sided")
        rank_biserial = 1 - 2 * u_statistic / (len(controlled) * len(less_controlled))
        in_contr = subset.site == "CONTR"
        rows.append({
            "Method": label,
            "CONTR: n subj": len(controlled),
            "CONTR median relerr %": round(float(np.median(controlled)), 1),
            "LCONTR: n subj": len(less_controlled),
            "LCONTR median relerr %": round(float(np.median(less_controlled)), 1),
            "Mann-Whitney p": round(float(p_value), 4),
            "rank-biserial": round(float(-rank_biserial), 3),
            "recordings CONTR/LCONTR": f"{int(in_contr.sum())}/{int((~in_contr).sum())}",
            "bias CONTR": round(float(subset[in_contr]["err"].mean()), 3),
            "bias LCONTR": round(float(subset[~in_contr]["err"].mean()), 3),
            "ICC CONTR": round(float(st.icc_a1(subset[in_contr][column],
                                               subset[in_contr].ground_truth_spv)), 3),
            "ICC LCONTR": round(float(st.icc_a1(subset[~in_contr][column],
                                                subset[~in_contr].ground_truth_spv)), 3),
        })
    return pd.DataFrame(rows)


def table_site_within(clean):
    """Does the MediaPipe advantage over ARKit hold inside each setting?"""
    rows = []
    for site in ("CONTR", "LCONTR"):
        subset = clean[clean.site == site][["ground_truth_spv"] + list(METHODS)].dropna()
        arkit = relative_error(subset.arkit_spv, subset.ground_truth_spv)
        mediapipe = relative_error(subset.mediapipe_spv, subset.ground_truth_spv)
        _, p_value = stats.wilcoxon(arkit, mediapipe)
        estimate, low, high = st.hodges_lehmann((arkit - mediapipe).values)
        rows.append({"Site": site, "n recordings": len(subset),
                     "ARKit median relerr %": round(float(np.median(arkit)), 1),
                     "MP median relerr %": round(float(np.median(mediapipe)), 1),
                     "Wilcoxon p": round(float(p_value), 4),
                     "rank-biserial r": round(st.rank_biserial((arkit - mediapipe).values), 3),
                     "HL diff (pp)": round(estimate, 2), "95% CI": f"[{low:.2f}, {high:.2f}]"})
    return pd.DataFrame(rows)


def table_speed_scaling(clean):
    """Linear scaling of measured SPV with stimulus speed.

    Slopes are fitted on the mean SPV per stimulus speed, so the R^2 describes
    the linearity of the speed-SPV relationship at group level; the slope ratio
    to ground truth is 1.0 for a method that preserves the stimulus scaling.
    """
    ground_truth_slope = np.polyfit(
        clean.speed.values.astype(float), clean.ground_truth_spv.values, 1)[0]
    rows = []
    for column, label in METHODS.items():
        subset = clean[[column, "speed"]].dropna()
        group_means = subset.groupby("speed")[column].mean()
        slope, intercept = np.polyfit(group_means.index.values.astype(float),
                                      group_means.values, 1)
        predicted = slope * group_means.index.values + intercept
        r_squared = 1 - (((group_means.values - predicted) ** 2).sum()
                         / ((group_means.values - group_means.values.mean()) ** 2).sum())
        rows.append({"Method": label, "Slope": round(float(slope), 5),
                     "R2": round(float(r_squared), 4),
                     "Ratio to GT": round(float(slope / ground_truth_slope), 4)})
    return pd.DataFrame(rows)


def table_axis_and_direction(clean):
    """Relative error by oscillation axis and by stimulus direction."""
    rows = []
    for column, label in METHODS.items():
        subset = clean[[column, "ground_truth_spv", "direction"]].dropna().copy()
        subset["rel"] = relative_error(subset[column], subset.ground_truth_spv)
        horizontal = subset[subset.direction.isin(["L", "R"])]["rel"]
        vertical = subset[subset.direction.isin(["U", "D"])]["rel"]
        _, p_value = stats.mannwhitneyu(vertical, horizontal, alternative="two-sided")
        entry = {"Method": label,
                 "Vertical median relerr %": round(float(vertical.median()), 1),
                 "Horizontal median relerr %": round(float(horizontal.median()), 1),
                 "Mann-Whitney p": round(float(p_value), 4)}
        for direction in ("L", "R", "U", "D"):
            entry[f"{direction} median relerr %"] = round(
                float(subset[subset.direction == direction]["rel"].median()), 1)
        rows.append(entry)
    return pd.DataFrame(rows)


def main():
    output = ROOT / "results"
    output.mkdir(exist_ok=True)

    raw = pd.read_csv(ROOT / "results_SPV/spv_dataset.csv")
    traces = pd.read_csv(ROOT / "results_SPV/detection_traces.csv")

    clean, rout_detail = screen_outliers(raw)
    triples = complete_triples(clean)

    tables = {
        "table_rout_outliers_detail": rout_detail,
        "table_missing_MP": raw[raw.mediapipe_spv.isna()][
            ["subject", "speed", "direction", "ground_truth_spv", "arkit_spv", "vng_spv"]].round(3),
        "table_accuracy": table_accuracy(clean, raw),
        "table_pairwise_effect_sizes": table_pairwise(triples),
        "table_equivalence_tost": table_equivalence(triples),
        "table_detection_metrics": table_detection(traces),
        "table_site_effect": table_site_effect(clean),
        "table_site_within_comparison": table_site_within(clean),
        "table_speed_scaling": table_speed_scaling(clean),
        "table_axis_and_direction": table_axis_and_direction(clean),
    }
    for name, table in tables.items():
        table.to_csv(output / f"{name}.csv", index=False)

    chi2, p_friedman = stats.friedmanchisquare(
        *[triples[f"re_{c}"].values for c in METHODS])
    kendall_w = chi2 / (len(triples) * (len(METHODS) - 1))
    summary = pd.DataFrame([{
        "recordings analysed": len(raw),
        "ROUT-flagged recordings": rout_detail.drop_duplicates(
            ["Subject", "Speed", "Dir"]).shape[0],
        "missing MediaPipe estimates": int(raw.mediapipe_spv.isna().sum()),
        "complete triples": len(triples),
        "Friedman chi2": round(float(chi2), 3),
        "Friedman p": f"{p_friedman:.3e}",
        "Kendall W": round(float(kendall_w), 3),
    }])
    summary.to_csv(output / "table_summary.csv", index=False)

    print(f"[03] {len(raw)} recordings, {summary.iloc[0]['ROUT-flagged recordings']} "
          f"flagged by ROUT, {len(triples)} complete triples")
    print(f"[03] Friedman chi2(2) = {chi2:.3f}, p = {p_friedman:.3e}, "
          f"Kendall W = {kendall_w:.3f}")
    print(f"[03] {len(tables) + 1} tables -> {output.name}/")


if __name__ == "__main__":
    main()
