"""Identification of slow phases and estimation of their velocity.

In jerk nystagmus the eye drifts slowly in one direction and is reset by a
fast saccade in the other. Slow and fast phases are separated by the sign and
the magnitude of the angular velocity; the slow-phase velocity is then the
median slope of the retained segments.
"""
import numpy as np


def slow_phase_is_positive(gradient):
    """Decide which sign of the gradient corresponds to the slow phase.

    The fast phase is much faster than the slow drift, so the side with the
    *smaller* 75th percentile of absolute velocity is the slow one.
    """
    positive = gradient[gradient > 0]
    negative = gradient[gradient < 0]
    if positive.size == 0 or negative.size == 0:
        return None
    return bool(np.percentile(positive, 75) < np.percentile(np.abs(negative), 75))


def slow_phase_mask(gradient, slow_is_positive):
    """Boolean mask of the samples belonging to the slow phase.

    Every sample whose gradient has the slow-phase sign is retained; no
    magnitude threshold is applied, so the mask depends on the sign alone and
    is therefore invariant to the scale of the calibrated signal.
    """
    return gradient > 0 if slow_is_positive else gradient < 0


def contiguous_segments(mask, max_gap, min_length):
    """Group the masked samples into contiguous slow-phase runs.

    Parameters
    ----------
    mask : array of bool
    max_gap : int
        Number of consecutive non-slow-phase samples tolerated inside a run.
        It absorbs isolated noise spikes without bridging a genuine fast phase.
    min_length : int
        Runs shorter than this are discarded as too short to represent a
        reliable drift.

    Returns
    -------
    list of (start_index, end_index)
    """
    indices = np.where(mask)[0]
    if indices.size == 0:
        return []

    segments, current = [], [indices[0]]
    for previous, index in zip(indices[:-1], indices[1:]):
        if index - previous - 1 <= max_gap:
            current.append(index)
        else:
            if len(current) >= min_length:
                segments.append((current[0], current[-1]))
            current = [index]
    if len(current) >= min_length:
        segments.append((current[0], current[-1]))
    return segments


def slow_phase_velocity(angles_deg, sample_axis, segments, sampling_rate_hz):
    """Median slow-phase velocity over the accepted segments, in degrees/second.

    The slope of each segment is the two-point difference between its endpoint
    values divided by the number of samples spanned, hence degrees per sample;
    multiplying the median absolute slope by the sampling rate gives degrees
    per second. The median, rather than the mean, keeps a single poorly
    segmented run from dominating the estimate.
    """
    slopes = []
    for start, end in segments:
        span = sample_axis[end] - sample_axis[start]
        if span > 0:
            slopes.append((angles_deg[end] - angles_deg[start]) / span)
    if not slopes:
        return 0.0
    return float(np.median(np.abs(slopes)) * sampling_rate_hz)


def estimate_from_angles(angles_deg, n_samples, sampling_rate_hz, max_gap, min_length):
    """Full slow-phase analysis of one calibrated angular trace.

    Returns 0.0 when no slow phase long enough to be measured is found.
    """
    gradient = np.gradient(angles_deg)
    slow_is_positive = slow_phase_is_positive(gradient)
    if slow_is_positive is None:
        return 0.0
    mask = slow_phase_mask(gradient, slow_is_positive)
    sample_axis = np.linspace(0, n_samples, n_samples)
    segments = contiguous_segments(mask, max_gap, min_length)
    return slow_phase_velocity(angles_deg, sample_axis, segments, sampling_rate_hz)
