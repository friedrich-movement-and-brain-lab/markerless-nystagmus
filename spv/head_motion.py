"""Removal of head and device motion from the markerless eye position.

The video traces are measured in image coordinates, so what they record is the
eye seen by a camera that is itself moving: a head that
is not perfectly still displaces the iris in the image without the eye
having rotated. Nothing in the eye position alone can separate the two.

A face landmark that does not move with gaze can. The nose bridge, landmark 8
of the MediaPipe face mesh, sits on the midline between the eyes and follows
the head and the camera but not the eye, so subtracting its displacement from
the iris position leaves the rotation of the eye in its socket:

    corrected = iris_position - nose_bridge_position
"""
import numpy as np

#: Column holding the nose-bridge coordinate on each image axis.
REFERENCE_COLUMN = {"horizontal": "noseBridgeX", "vertical": "noseBridgeY"}


def remove_head_motion(trace, position, axis):
    """Express an eye position relative to the nose bridge.

    Parameters
    ----------
    trace : pandas.DataFrame
        The per-frame trace, which must carry the nose-bridge columns.
    position : array
        The eye position on ``axis``, in pixels, as stored in the trace.
    axis : {'horizontal', 'vertical'}

    Returns
    -------
    numpy.ndarray
        The position with the head and device displacement removed. The result
        keeps the units and the length of the input; only its offset and its
        common-mode motion change, and the offset is irrelevant downstream
        because the slow-phase velocity is computed from the gradient.

    Raises
    ------
    KeyError
        If the trace has no nose-bridge column, which means it was produced by
        an extraction that did not keep the reference landmark.
    """
    column = REFERENCE_COLUMN[axis]
    if column not in trace.columns:
        raise KeyError(
            f"{column} is missing: this trace carries no head-motion reference. "
            "Re-extract it with the toolbox that writes the nose-bridge landmark.")
    reference = trace[column].to_numpy(dtype=float)
    if len(reference) != len(position):
        raise ValueError("the reference and the eye position have different lengths")
    return np.asarray(position, dtype=float) - reference
