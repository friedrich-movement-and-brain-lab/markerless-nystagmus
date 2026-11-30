"""Per-modality SPV pipelines.

Both modalities share the same preprocessing and the same slow-phase analysis;
they differ in sampling rate, in the segmentation thresholds that follow from
it, and in how the trace is converted into degrees.
"""
from dataclasses import dataclass

import numpy as np

from . import calibration, head_motion, preprocessing, slow_phase, traces


@dataclass(frozen=True)
class SamplingSettings:
    """Everything that depends on the acquisition modality.

    Attributes
    ----------
    name : str
    sampling_rate_hz : int
    max_gap : int
        Non-slow-phase samples tolerated inside a segment. Deliberately not
        matched in time across modalities: at 30 Hz a single sample already
        spans an appreciable fraction of a fast phase, so tolerating more than
        one would merge two slow phases across the saccadic reset.
    min_length : int
        Minimum segment length in samples. Matched in time instead: 8 samples
        at 30 Hz and 16 at 60 Hz both correspond to about 267 ms.
    needs_iris_calibration : bool
        True when the trace is in image coordinates and must be scaled by the
        apparent iris size; False when it is already angular.
    needs_head_motion_removal : bool
        True when the trace is in image coordinates, where a moving head  displaces the eye    without it having rotated.
    """

    name: str
    sampling_rate_hz: int
    max_gap: int
    min_length: int
    needs_iris_calibration: bool
    needs_head_motion_removal: bool


ARKIT = SamplingSettings(
    name="arkit",
    sampling_rate_hz=60,
    max_gap=5,
    min_length=16,
    needs_iris_calibration=False,
    needs_head_motion_removal=False,
)

MEDIAPIPE = SamplingSettings(
    name="mediapipe",
    sampling_rate_hz=30,
    max_gap=1,
    min_length=8,
    needs_iris_calibration=True,
    needs_head_motion_removal=True,
)

SETTINGS = {s.name: s for s in (ARKIT, MEDIAPIPE)}

#: Image axis carrying the nystagmus, by stimulus/slow-phase direction.
AXIS_OF_DIRECTION = {"L": "horizontal", "R": "horizontal", "U": "vertical", "D": "vertical"}


def _estimate_one_eye(trace, eye, axis, settings):
    """SPV of a single eye, in degrees per second."""
    position = traces.eye_position(trace, eye, axis)
    if settings.needs_head_motion_removal:
        position = head_motion.remove_head_motion(trace, position, axis)
    smoothed, n_samples = preprocessing.preprocess(position, settings.sampling_rate_hz)

    if settings.needs_iris_calibration:
        scale = calibration.iris_scale_factor(trace, eye, axis)
        angles = calibration.pixels_to_degrees(smoothed, scale)
    else:
        angles = calibration.arkit_angular_rescaling(smoothed)

    return slow_phase.estimate_from_angles(
        angles, n_samples, settings.sampling_rate_hz, settings.max_gap, settings.min_length
    )


def estimate_spv(trace_path, direction, settings):
    """SPV of one recording, in degrees per second.

    The analysis runs on the image axis carrying the nystagmus, independently
    for each eye and with that eye's own calibration; the two per-eye estimates
    are then averaged.

    Parameters
    ----------
    trace_path : str or Path
    direction : {'D', 'L', 'R', 'U'}
        Stimulus direction of the recording, used only to select the image
        axis on which the analysis runs.
    settings : SamplingSettings

    Returns
    -------
    dict
        ``{'spv', 'spv_left', 'spv_right'}``, all in degrees per second.
    """
    axis = AXIS_OF_DIRECTION[direction]
    trace = traces.load_trace(trace_path, settings.name)
    per_eye = [_estimate_one_eye(trace, eye, axis, settings) for eye in ("left", "right")]
    return {"spv": float(np.mean(per_eye)), "spv_left": per_eye[0], "spv_right": per_eye[1]}
