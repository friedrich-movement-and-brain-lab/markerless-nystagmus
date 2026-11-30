"""Statistical primitives used by the analysis stages.

Everything is implemented on numpy and scipy alone. Bootstrap procedures use a fixed seed.
"""
import numpy as np
from scipy import stats

#: Seed and resample count for every bootstrap in this package.
RNG_SEED = 42
N_BOOT = 5000

#: ROUT false-discovery threshold used to screen the SPV values.
ROUT_Q = 0.01


# --- proportions and agreement ----------------------------------------------

def wilson_ci(successes, total, alpha=0.05):
    """Wilson score interval for a binomial proportion.

    Preferable to the normal approximation at the small denominators involved
    here (16 positive and 14 negative traces per modality).
    """
    if total == 0:
        return (np.nan, np.nan)
    z = stats.norm.ppf(1 - alpha / 2)
    p = successes / total
    denominator = 1 + z ** 2 / total
    centre = (p + z ** 2 / (2 * total)) / denominator
    half = z * np.sqrt(p * (1 - p) / total + z ** 2 / (4 * total ** 2)) / denominator
    return (max(0.0, centre - half), min(1.0, centre + half))


def cohen_kappa(a, b):
    """Cohen's kappa between two label sequences."""
    a, b = np.asarray(a), np.asarray(b)
    labels = np.unique(np.concatenate([a, b]))
    n = len(a)
    observed = np.mean(a == b)
    expected = sum((np.sum(a == l) / n) * (np.sum(b == l) / n) for l in labels)
    return np.nan if expected == 1 else (observed - expected) / (1 - expected)


def confusion_counts(truth, predicted):
    """Return (true positives, true negatives, false positives, false negatives)."""
    truth = np.asarray(truth).astype(int)
    predicted = np.asarray(predicted).astype(int)
    return (int(np.sum((truth == 1) & (predicted == 1))),
            int(np.sum((truth == 0) & (predicted == 0))),
            int(np.sum((truth == 0) & (predicted == 1))),
            int(np.sum((truth == 1) & (predicted == 0))))


def sensitivity(predicted, truth):
    positive = truth == 1
    return np.mean(predicted[positive] == 1) if positive.sum() else np.nan


def specificity(predicted, truth):
    negative = truth == 0
    return np.mean(predicted[negative] == 0) if negative.sum() else np.nan


def mcnemar_exact(discordant_b, discordant_c):
    """Exact two-sided McNemar test on the two discordant counts."""
    total = discordant_b + discordant_c
    if total == 0:
        return 1.0
    return float(stats.binomtest(discordant_b, total, 0.5).pvalue)


def icc_a1(x, y):
    """ICC(A,1): two-way random effects, absolute agreement, single measurement.

    Unlike a correlation it penalises a constant offset or a gain error, which
    is why it separates the two smartphone pipelines so much more clearly than
    Spearman's rho does.
    """
    matrix = np.column_stack([np.asarray(x, float), np.asarray(y, float)])
    matrix = matrix[~np.isnan(matrix).any(axis=1)]
    n_subjects, n_raters = matrix.shape
    if n_subjects < 3:
        return np.nan
    grand = matrix.mean()
    ss_rows = n_raters * np.sum((matrix.mean(axis=1) - grand) ** 2)
    ss_cols = n_subjects * np.sum((matrix.mean(axis=0) - grand) ** 2)
    ss_error = np.sum((matrix - grand) ** 2) - ss_rows - ss_cols
    ms_rows = ss_rows / (n_subjects - 1)
    ms_cols = ss_cols / (n_raters - 1)
    ms_error = ss_error / ((n_subjects - 1) * (n_raters - 1))
    denominator = ms_rows + (n_raters - 1) * ms_error + n_raters * (ms_cols - ms_error) / n_subjects
    return np.nan if denominator == 0 else (ms_rows - ms_error) / denominator


# --- resampling and effect sizes --------------------------------------------

def bootstrap_ci(statistic, *arrays, n_boot=N_BOOT, seed=RNG_SEED, alpha=0.05):
    """Paired percentile bootstrap CI, resampling observations jointly."""
    arrays = [np.asarray(a) for a in arrays]
    n = len(arrays[0])
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(n_boot):
        index = rng.integers(0, n, n)
        try:
            value = statistic(*[a[index] for a in arrays])
            if np.isfinite(value):
                values.append(value)
        except Exception:
            pass
    if len(values) < 50:
        return (np.nan, np.nan)
    low, high = np.percentile(values, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return (float(low), float(high))


def rank_biserial(differences):
    """Matched-pairs rank-biserial correlation, the effect size of Wilcoxon."""
    d = np.asarray(differences, float)
    d = d[d != 0]
    if len(d) == 0:
        return np.nan
    ranks = stats.rankdata(np.abs(d))
    positive = ranks[d > 0].sum()
    negative = ranks[d < 0].sum()
    return float((positive - negative) / (positive + negative))


def hodges_lehmann(differences):
    """Hodges-Lehmann median difference with a distribution-free 95 % CI.

    Returns (estimate, lower, upper). The estimate is the median of the Walsh
    averages, the natural location estimator to accompany Wilcoxon.
    """
    d = np.asarray(differences, float)
    d = d[~np.isnan(d)]
    n = len(d)
    i, j = np.triu_indices(n, k=0)
    walsh = np.sort((d[i] + d[j]) / 2.0)
    estimate = float(np.median(walsh))
    standard_error = np.sqrt(n * (n + 1) * (2 * n + 1) / 24.0)
    k = int(np.floor(n * (n + 1) / 4.0 - stats.norm.ppf(0.975) * standard_error))
    k = max(0, min(k, len(walsh) - 1))
    return estimate, float(walsh[k]), float(walsh[len(walsh) - 1 - k])


def holm_adjust(p_values):
    """Holm-Bonferroni step-down adjustment of a family of p-values."""
    p = np.asarray(p_values, float)
    order = np.argsort(p)
    adjusted = np.empty(len(p))
    running = 0.0
    for rank, original in enumerate(order):
        running = max(running, p[original] * (len(p) - rank))
        adjusted[original] = min(running, 1.0)
    return adjusted


def tost_paired(x, y, bound):
    """Paired two one-sided tests of equivalence of x - y within +/- bound.

    Returns (p, mean difference, Cohen's dz). The reported p is the larger of
    the two one-sided p-values, so equivalence is concluded only when both
    bounds are excluded.
    """
    d = np.asarray(x, float) - np.asarray(y, float)
    d = d[~np.isnan(d)]
    n = len(d)
    mean_difference = d.mean()
    sd = d.std(ddof=1)
    standard_error = sd / np.sqrt(n)
    dz = mean_difference / sd if sd > 0 else np.nan
    degrees_of_freedom = n - 1
    p_lower = stats.t.sf((mean_difference + bound) / standard_error, degrees_of_freedom)
    p_upper = stats.t.cdf((mean_difference - bound) / standard_error, degrees_of_freedom)
    return float(max(p_lower, p_upper)), float(mean_difference), float(dz)


# --- outlier screening -------------------------------------------------------

def rout_outliers(x, y, q=ROUT_Q):
    """ROUT screening of y against x: robust fit, then an FDR rule on residuals.

    A Theil-Sen line is fitted, residuals are standardised by their MAD, and a
    point is flagged when its two-sided tail probability times the sample size
    falls below ``q``. Returns a boolean mask.
    """
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    if n < 5:
        return np.zeros(n, dtype=bool)
    slope, intercept, _, _ = stats.theilslopes(y, x)
    residual = y - (slope * x + intercept)
    mad = np.median(np.abs(residual - np.median(residual)))
    if mad == 0:
        return np.zeros(n, dtype=bool)
    z = np.abs(residual) / (1.4826 * mad)
    return 2 * (1 - stats.norm.cdf(z)) * n < q


# --- accuracy against the ground truth ---------------------------------------

def agreement_metrics(measured, ground_truth, n_boot=2000):
    """Accuracy of one method against the stimulus-derived ground truth.

    Returns bias with its t-based CI, MAE, RMSE, median relative error,
    Spearman's rho and ICC(A,1), the last three with bootstrap CIs.
    """
    valid = ~(np.isnan(measured) | np.isnan(ground_truth))
    x, g = np.asarray(measured, float)[valid], np.asarray(ground_truth, float)[valid]
    error = x - g
    n = len(x)
    bias = error.mean()
    standard_error = error.std(ddof=1) / np.sqrt(n)
    t_critical = stats.t.ppf(0.975, n - 1)

    icc = icc_a1(x, g)
    icc_low, icc_high = bootstrap_ci(icc_a1, x, g, n_boot=n_boot)
    rho = stats.spearmanr(x, g).statistic
    rho_low, rho_high = bootstrap_ci(
        lambda a, b: stats.spearmanr(a, b).statistic, x, g, n_boot=n_boot)
    relative = np.abs(error) / g * 100
    rel_low, rel_high = bootstrap_ci(lambda a: float(np.median(a)), relative, n_boot=n_boot)

    return {
        "n": n,
        "Bias": round(bias, 3),
        "Bias 95% CI": f"[{bias - t_critical * standard_error:.3f}, "
                       f"{bias + t_critical * standard_error:.3f}]",
        "MAE": round(np.abs(error).mean(), 3),
        "RMSE": round(np.sqrt((error ** 2).mean()), 3),
        "Median RelErr %": round(float(np.median(relative)), 2),
        "RelErr 95% CI": f"[{rel_low:.2f}, {rel_high:.2f}]",
        "Spearman rho": round(float(rho), 3),
        "rho 95% CI": f"[{rho_low:.3f}, {rho_high:.3f}]",
        "ICC(A,1)": round(float(icc), 4),
        "ICC 95% CI": f"[{icc_low:.3f}, {icc_high:.3f}]",
    }
