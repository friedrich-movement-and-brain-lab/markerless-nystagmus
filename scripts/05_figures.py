"""Stage 5 -- the figures of the paper.

Usage
-----
    python scripts/05_figures.py
    IMG_DIR=/path/to/manuscript/images python scripts/05_figures.py
"""
import os
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spv import statistics as st  # noqa: E402

OUTPUT = Path(os.environ.get("IMG_DIR", ROOT / "results" / "figures"))
METHODS = {"arkit_spv": "ARKit", "mediapipe_spv": "MP", "vng_spv": "VNG"}
COLOR = {"ARKit": "#2a6fd6", "MP": "#c46a00", "VNG": "#7a3fa8"}
SPEEDS = [278, 555, 1110]
SITES = ["CONTR", "LCONTR"]

plt.rcParams.update({
    "figure.dpi": 200, "savefig.dpi": 200, "savefig.bbox": "tight",
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
    "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 1.6,
})


def load_clean_dataset():
    """The dataset after the same ROUT screening the statistics apply."""
    dataset = pd.read_csv(ROOT / "results_SPV/spv_dataset.csv")
    flagged = pd.Series(False, index=dataset.index)
    for column in METHODS:
        for speed in SPEEDS:
            selected = dataset.index[(dataset.speed == speed) & dataset[column].notna()]
            if len(selected) < 5:
                continue
            outliers = st.rout_outliers(dataset.loc[selected, "ground_truth_spv"].values,
                                        dataset.loc[selected, column].values)
            flagged.loc[selected[outliers]] = True
    return dataset[~flagged].reset_index(drop=True)


def figure_bland_altman(data):
    """Agreement of each method with the ground truth, Bland-Altman style."""
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), sharey=True)
    for ax, (column, label) in zip(axes, METHODS.items()):
        table = data[[column, "ground_truth_spv"]].dropna()
        mean = (table[column] + table.ground_truth_spv) / 2
        difference = table[column] - table.ground_truth_spv
        bias, sd = difference.mean(), difference.std(ddof=1)
        ax.scatter(mean, difference, s=13, color=COLOR[label], alpha=0.55,
                   edgecolor="white", linewidth=0.4)
        ax.axhline(0, color="#9a9a9a", lw=0.9)
        ax.axhline(bias, color=COLOR[label], lw=1.6)
        for k in (1.96, -1.96):
            ax.axhline(bias + k * sd, color=COLOR[label], lw=1.1,
                       ls=(0, (4, 3)), alpha=0.8)
        ax.set_title(f"{label}   bias {bias:+.2f}°/s", color="#222222")
        ax.set_xlabel("Mean of method and ground truth (°/s)")
        ax.annotate(f"LoA {bias - 1.96 * sd:+.1f} to {bias + 1.96 * sd:+.1f}",
                    xy=(0.03, 0.04), xycoords="axes fraction",
                    fontsize=7.5, color="#666666")
    axes[0].set_ylabel("Method − ground truth (°/s)")
    fig.savefig(OUTPUT / "fig_blandaltman.png")
    plt.close(fig)


def figure_scatter(data):
    """Measured against expected SPV, with the fitted line and the identity."""
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.5), sharex=True, sharey=True)
    limit = [0, max(data[list(METHODS)].max().max(), data.ground_truth_spv.max()) * 1.05]
    for ax, (column, label) in zip(axes, METHODS.items()):
        table = data[[column, "ground_truth_spv"]].dropna()
        ax.plot(limit, limit, color="#9a9a9a", lw=0.9, ls=(0, (4, 3)), zorder=1)
        ax.scatter(table.ground_truth_spv, table[column], s=13, color=COLOR[label],
                   alpha=0.55, edgecolor="white", linewidth=0.4, zorder=2)
        slope, intercept = np.polyfit(table.ground_truth_spv, table[column], 1)
        ax.plot(np.array(limit), slope * np.array(limit) + intercept,
                color=COLOR[label], lw=1.6, zorder=3)
        rho = stats.spearmanr(table.ground_truth_spv, table[column]).statistic
        ax.set_title(f"{label}   slope {slope:.2f}, Spearman ρ {rho:.2f}", color="#222222")
        ax.set_xlabel("Ground-truth SPV (°/s)")
        ax.set_xlim(limit)
        ax.set_ylim(limit)
    axes[0].set_ylabel("Measured SPV (°/s)")
    axes[0].annotate("identity", xy=(0.62, 0.68), xycoords="axes fraction",
                     fontsize=7.5, color="#888888", rotation=38)
    fig.savefig(OUTPUT / "fig_scatter_vs_gt.png")
    plt.close(fig)


def figure_relative_error(data):
    """Distribution of the absolute relative error of each method."""
    fig, ax = plt.subplots(figsize=(5.2, 4))
    series, labels = [], []
    for column, label in METHODS.items():
        table = data[[column, "ground_truth_spv"]].dropna()
        series.append((table[column] - table.ground_truth_spv).abs()
                      / table.ground_truth_spv * 100)
        labels.append(label)
    boxes = ax.boxplot(series, patch_artist=True, widths=0.55, showfliers=False,
                       medianprops=dict(color="#222222", lw=1.6),
                       whiskerprops=dict(color="#8a8a8a", lw=1.0),
                       capprops=dict(color="#8a8a8a", lw=1.0))
    for patch, label in zip(boxes["boxes"], labels):
        patch.set_facecolor(COLOR[label])
        patch.set_alpha(0.45)
        patch.set_edgecolor(COLOR[label])
        patch.set_linewidth(1.2)
    rng = np.random.default_rng(0)
    for position, (values, label) in enumerate(zip(series, labels), start=1):
        ax.scatter(rng.normal(position, 0.055, len(values)), values, s=8,
                   color=COLOR[label], alpha=0.35, edgecolor="none", zorder=3)
        ax.annotate(f"median {np.median(values):.1f}%",
                    xy=(position, np.median(values)), xytext=(0, 9),
                    textcoords="offset points", ha="center",
                    fontsize=7.5, color="#444444")
    ax.set_xticks(range(1, len(labels) + 1))
    ax.set_xticklabels(labels)
    ax.set_ylabel("Absolute relative SPV error (%)")
    ax.set_ylim(0, min(160, max(v.quantile(0.98) for v in series) * 1.15))
    fig.savefig(OUTPUT / "fig_relError_boxplots.png")
    plt.close(fig)


def figure_speed_trends(data):
    """Mean SPV against stimulus speed, with the ground-truth reference."""
    fig, ax = plt.subplots(figsize=(5.6, 4))
    ground_truth = data.groupby("speed")["ground_truth_spv"].mean()
    ax.plot(ground_truth.index, ground_truth.values, color="#555555", lw=1.6,
            ls=(0, (4, 3)), marker="o", ms=5, label="Ground truth")
    for column, label in METHODS.items():
        table = data[[column, "speed"]].dropna()
        mean = table.groupby("speed")[column].mean()
        error = table.groupby("speed")[column].sem()
        ax.errorbar(mean.index, mean.values, yerr=error.values, color=COLOR[label],
                    lw=1.6, marker="o", ms=5, capsize=3, elinewidth=1.0, label=label)
        ax.annotate(label, xy=(mean.index[-1], mean.values[-1]), xytext=(6, 0),
                    textcoords="offset points", fontsize=8.5,
                    color=COLOR[label], va="center")
    ax.set_xticks(SPEEDS)
    ax.set_xlabel("Stimulus speed (pt/s)")
    ax.set_ylabel("Mean SPV (°/s)")
    ax.set_xlim(200, 1300)
    ax.legend(loc="upper left")
    fig.savefig(OUTPUT / "fig_speed_trends.png")
    plt.close(fig)


def figure_site_and_direction(data):
    """Secondary analyses: acquisition setting (A) and stimulus direction (B).

    Panel A plots one dot per participant, so the reader sees the sample the
    setting comparison rests on rather than only a p-value.
    """
    relative = {}
    for column, label in METHODS.items():
        table = data[[column, "ground_truth_spv", "subject", "site", "direction"]].dropna().copy()
        table["rel"] = (table[column] - table.ground_truth_spv).abs() / table.ground_truth_spv * 100
        relative[label] = table

    fig, (axis_a, axis_b) = plt.subplots(1, 2, figsize=(10.5, 4.1),
                                         gridspec_kw={"width_ratios": [1.05, 1]})
    offsets = {"ARKit": -0.24, "MP": 0.0, "VNG": 0.24}
    rng = np.random.default_rng(1)
    for label, table in relative.items():
        per_subject = table.groupby(["subject", "site"])["rel"].median().reset_index()
        for position, site in enumerate(SITES):
            values = per_subject[per_subject.site == site]["rel"].values
            x = position + offsets[label]
            axis_a.scatter(rng.normal(x, 0.035, len(values)), values, s=26,
                           color=COLOR[label], alpha=0.75, edgecolor="white",
                           linewidth=0.5, zorder=3)
            axis_a.plot([x - 0.1, x + 0.1], [np.median(values)] * 2,
                        color=COLOR[label], lw=2.2, zorder=4,
                        label=label if position == 0 else None)
    counts = {s: relative["VNG"][relative["VNG"].site == s].subject.nunique() for s in SITES}
    axis_a.set_xticks(range(len(SITES)))
    axis_a.set_xticklabels([f"{s}\n(n={counts[s]})" for s in SITES])
    axis_a.set_ylabel("Per-participant median relative error (%)")
    axis_a.set_title("A   Acquisition setting", loc="left", color="#222222")
    axis_a.set_ylim(0, max(t["rel"].groupby(t.subject).median().max()
                           for t in relative.values()) * 1.2)

    directions = ["L", "R", "U", "D"]
    names = {"L": "Left", "R": "Right", "U": "Up", "D": "Down"}
    for label, table in relative.items():
        median = [table[table.direction == d]["rel"].median() for d in directions]
        lower = [table[table.direction == d]["rel"].quantile(0.25) for d in directions]
        upper = [table[table.direction == d]["rel"].quantile(0.75) for d in directions]
        x = np.arange(len(directions)) + offsets[label]
        axis_b.errorbar(x, median,
                        yerr=[np.array(median) - np.array(lower),
                              np.array(upper) - np.array(median)],
                        fmt="o", ms=6, color=COLOR[label], elinewidth=1.2, capsize=3)
    axis_b.axvline(1.5, color="#dddddd", lw=1.0)
    axis_b.set_xticks(range(len(directions)))
    axis_b.set_xticklabels([names[d] for d in directions])
    axis_b.set_xlim(-0.6, 3.6)
    axis_b.set_ylabel("Relative error, median and IQR (%)")
    axis_b.set_title("B   Stimulus direction", loc="left", color="#222222")
    for x, text in ((0.5, "horizontal"), (2.5, "vertical")):
        axis_b.annotate(text, xy=(x, 0.96), xycoords=("data", "axes fraction"),
                        ha="center", fontsize=8, color="#888888")
    handles, labels = axis_a.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.04),
               columnspacing=2.0, handletextpad=0.5)
    fig.savefig(OUTPUT / "fig_site_direction.png")
    plt.close(fig)


def figure_direction_agreement():
    """Slow-phase direction agreement, read from the stage-4 table."""
    table = pd.read_csv(ROOT / "results/table_direction_agreement.csv")
    order = ["Rater 1", "Rater 2", "Detection Module", "R1 vs R2 (inter)"]
    groups = ["Rater 1\nvs expected", "Rater 2\nvs expected",
              "Module\nvs stimulus", "R1 vs R2\n(inter)"]
    kappa, counts = {}, {}
    for modality in ("ARKit", "MP"):
        subset = table[table.Modality == modality].set_index("Annotator")
        kappa[modality] = [float(subset.loc[a, "kappa"]) for a in order]
        counts[modality] = [str(subset.loc[a, "n"]) for a in order]

    x = np.arange(len(groups))
    width = 0.38
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    for index, modality in enumerate(("ARKit", "MP")):
        offset = (index - 0.5) * width
        ax.bar(x + offset, kappa[modality], width, label=f"{modality} traces",
               color=COLOR[modality], edgecolor="white", linewidth=0.8)
        for position, value, n in zip(x + offset, kappa[modality], counts[modality]):
            ax.text(position, value + 0.012, f"{value:.3f}", ha="center",
                    va="bottom", fontsize=7.5, fontweight="bold")
            ax.text(position, 0.615, f"n={n}", ha="center", va="bottom",
                    fontsize=7, color="white")
    ax.axhline(0.80, color="#bbbbbb", ls="--", lw=0.7, zorder=0)
    ax.text(-0.46, 0.806, "almost perfect", fontsize=7, color="#999999",
            ha="left", va="bottom")
    ax.set_xticks(x)
    ax.set_xticklabels(groups)
    ax.set_ylabel("Cohen's $\\kappa$")
    ax.set_ylim(0.6, 1.06)
    ax.set_title("Slow-phase direction agreement", loc="left", pad=22)
    ax.text(0.0, 1.035, "raters: L/R vs expected, on their true positives   ·   "
            "module: 4-class vs stimulus, all 30 traces",
            transform=ax.transAxes, fontsize=8, color="#555555", va="bottom")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.30), ncol=2, fontsize=8)
    fig.savefig(OUTPUT / "fig_direction_agreement.png")
    plt.close(fig)


def figure_detection_confusion():
    """Confusion matrices of the three annotators on the 30 matched traces."""
    traces = pd.read_csv(ROOT / "results_SPV/detection_traces.csv")
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 4.6))
    for row, modality in enumerate(("ARKit", "MP")):
        subset = traces[traces.modality == modality]
        truth = subset.ground_truth.values.astype(int)
        annotators = {"Rater 1": subset.rater_1_present.values.astype(int),
                      "Rater 2": subset.rater_2_present.values.astype(int),
                      "Detection module": subset.module_present.values.astype(int)}
        for column, (name, predicted) in enumerate(annotators.items()):
            matrix = np.array([[int(((truth == g) & (predicted == p)).sum())
                                for p in (0, 1)] for g in (0, 1)])
            ax = axes[row, column]
            ax.imshow(matrix, cmap="Blues" if modality == "ARKit" else "Oranges",
                      vmin=0, vmax=16)
            for i in range(2):
                for j in range(2):
                    ax.text(j, i, matrix[i, j], ha="center", va="center", fontsize=11,
                            color="white" if matrix[i, j] > 9 else "#222222",
                            fontweight="bold")
            ax.set_xticks([0, 1])
            ax.set_xticklabels(["no", "yes"], fontsize=8)
            ax.set_yticks([0, 1])
            ax.set_yticklabels(["no", "yes"], fontsize=8)
            ax.set_title(f"{modality} · {name}", fontsize=9, color=COLOR[modality])
            if column == 0:
                ax.set_ylabel("ground truth", fontsize=8)
            if row == 1:
                ax.set_xlabel("annotator", fontsize=8)
            for spine in ax.spines.values():
                spine.set_visible(False)
            ax.tick_params(length=0)
    fig.suptitle("Nystagmus detection: confusion matrices on the 30 matched traces "
                 "per modality", fontsize=10, x=0.02, ha="left")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(OUTPUT / "fig_detection_cm.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    data = load_clean_dataset()
    figure_bland_altman(data)
    figure_scatter(data)
    figure_relative_error(data)
    figure_speed_trends(data)
    figure_site_and_direction(data)
    figure_direction_agreement()
    figure_detection_confusion()
    print(f"[05] 7 figures -> {OUTPUT}")


if __name__ == "__main__":
    main()
