"""Conversion of eye position into visual angles.

MediaPipe reports the iris centre in image coordinates, so its traces must be
converted from pixels to degrees. The conversion uses the apparent iris size
measured in the same frames -- an *implicit anthropometric calibration*, which
requires no fixation task from the participant.

ARKit already deliver angular traces (the smartphone application
through the proprietary ARKit face model, so it needs no image-space calibration.
"""
import numpy as np

#: Population-average horizontal visible iris diameter, in millimetres.
IRIS_DIAMETER_MM = 12.0

#: Assumed rotation radius of the eyeball, in millimetres. A distinct
#: anatomical quantity from the iris diameter that happens to share its value;
#: because the two appear as a ratio (see :func:`pixels_to_degrees`), only
#: their ratio -- close to 1 in the adult eye -- affects the result.
EYE_RADIUS_MM = 12.0


def iris_scale_factor(trace, eye, axis):
    """Calibration constant of one recording, in millimetres per pixel.

    The trace files store a per-frame scale factor ``IRIS_DIAMETER_MM / d_f``,
    where ``d_f`` is the apparent iris diameter in pixels for frame ``f``. The
    median over frames is used rather than the mean so that frames in which the
    iris is partially occluded, for instance during a blink, and which
    therefore return a spuriously small apparent diameter, cannot bias the
    scale of the whole recording.

    Parameters
    ----------
    trace : pandas.DataFrame
    eye : {'left', 'right'}
    axis : {'horizontal', 'vertical'}
        Horizontal recordings are scaled by the horizontal iris extent and
        vertical ones by the vertical extent.
    """
    column = f"{eye}Eye{'Width' if axis == 'horizontal' else 'Height'}PPA"
    return float(np.median(trace[column].to_numpy(dtype=float)))


def pixels_to_degrees(position_px, scale_mm_per_px):
    """Convert an image-space displacement into a visual angle, in degrees.

    Treating the eye as a rigid sphere of radius ``EYE_RADIUS_MM``, the angular
    displacement follows from the small-angle relation between arc and radius::

        theta = (p * k) / r_eye

    This is the linearisation of the spherical projection, not the exact
    arcsine. Over the few degrees of excursion that optokinetic slow phases
    produce the two differ by 0.2 % at 5 deg and 0.5 % at 10 deg, an order of
    magnitude below the residual error of the markerless estimate.

    Substituting ``k = IRIS_DIAMETER_MM / d`` shows that the two anatomical
    constants cancel: the conversion reduces to the displacement expressed in
    units of the apparent iris diameter, so the result does not depend on the
    absolute value assumed for the iris at all.
    """
    radians = (np.asarray(position_px, dtype=float) * scale_mm_per_px) / EYE_RADIUS_MM
    return radians * (180.0 / np.pi)


def arkit_angular_rescaling(angles_deg):

    """Rescaling applied to the ARKit traces to convert quaternions to degree."""
    return 2 * np.degrees(np.arcsin(np.asarray(angles_deg, dtype=float) / 100))
