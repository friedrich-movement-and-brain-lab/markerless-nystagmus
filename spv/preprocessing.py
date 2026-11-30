"""Preprocessing applied to an eye-position trace before SPV estimation.

The three steps, in order, are: a zero-phase band-pass filter, removal of
transient artifacts (mostly blinks), and smoothing with a B-spline. They are
identical for every modality; only the sampling rate differs.
"""
import numpy as np
from scipy.interpolate import splev, splrep
from scipy.ndimage import binary_dilation
from scipy.signal import butter, filtfilt, medfilt

#: Band-pass cut-offs in Hz. The lower one removes baseline drift, the upper
#: one the high-frequency noise floor of the landmark tracker.
BAND_HZ = (0.1, 5.0)
BAND_ORDER = 4

#: Seconds discarded at the start and at the end of every recording, where the
#: subject is still acquiring or has just released fixation.
TRIM_HEAD_S = 3
TRIM_TAIL_S = 4

#: Artifact detection: a sample is flagged when its residual against a median
#: filter exceeds ``RESIDUAL_FACTOR`` times the 90th percentile of residuals,
#: or when its frame-to-frame velocity exceeds the 97th percentile.
RESIDUAL_PERCENTILE = 90
RESIDUAL_FACTOR = 2.0
VELOCITY_PERCENTILE = 97
MASK_DILATION = 2

#: Smoothing factor of the B-spline reconstruction.
SPLINE_SMOOTHING = 15


def trim(signal, sampling_rate_hz):
    """Discard the leading and trailing seconds of a recording."""
    return np.asarray(signal, dtype=float)[
        TRIM_HEAD_S * sampling_rate_hz: -TRIM_TAIL_S * sampling_rate_hz
    ]


def bandpass(signal, sampling_rate_hz):
    """Zero-phase Butterworth band-pass filter over :data:`BAND_HZ`."""
    nyquist = sampling_rate_hz / 2
    low, high = (c / nyquist for c in BAND_HZ)
    numerator, denominator = butter(BAND_ORDER, [low, high], btype="band")
    return filtfilt(numerator, denominator, signal)


def median_kernel(sampling_rate_hz):
    """Median-filter window, chosen to span a comparable time at any rate.

    7 samples at 30 Hz is about 233 ms, 13 samples at 60 Hz about 217 ms.
    """
    return 7 if sampling_rate_hz <= 30 else 13


def remove_transient_artifacts(signal, sampling_rate_hz):
    """Replace blink-like transients by linear interpolation.

    Two criteria are combined: a large residual against a median filter, and a
    large frame-to-frame velocity. The union of the two masks is dilated so
    that the samples adjacent to a transient are replaced as well.
    """
    signal = np.asarray(signal, dtype=float)
    baseline = medfilt(signal, kernel_size=median_kernel(sampling_rate_hz))
    residual = np.abs(signal - baseline)
    flagged = residual > np.nanpercentile(residual, RESIDUAL_PERCENTILE) * RESIDUAL_FACTOR

    velocity = np.diff(signal, prepend=signal[0])
    flagged |= np.abs(velocity) > np.nanpercentile(np.abs(velocity), VELOCITY_PERCENTILE)
    flagged = binary_dilation(flagged, iterations=MASK_DILATION)

    cleaned = signal.copy()
    if flagged.any():
        valid = np.where(~flagged)[0]
        if len(valid) > 1:
            invalid = np.where(flagged)[0]
            cleaned[invalid] = np.interp(invalid, valid, signal[valid])
    return cleaned


def smooth_with_spline(signal):
    """Smooth with a B-spline, after shifting the signal to start at zero.

    The offset is irrelevant downstream: SPV is computed from the gradient.
    """
    shifted = np.asarray(signal, dtype=float) - np.nanmin(signal)
    index = np.arange(len(shifted))
    return splev(index, splrep(index, shifted, s=SPLINE_SMOOTHING))


def preprocess(position, sampling_rate_hz):
    """Run the full preprocessing chain on one eye-position series.

    Returns
    -------
    (smoothed, n_samples)
        The smoothed signal and the length of the trimmed recording, which the
        slope estimator needs to build its sample axis.
    """
    trimmed = trim(position, sampling_rate_hz)
    filtered = bandpass(trimmed, sampling_rate_hz)
    cleaned = remove_transient_artifacts(filtered, sampling_rate_hz)
    return smooth_with_spline(cleaned), len(trimmed)
