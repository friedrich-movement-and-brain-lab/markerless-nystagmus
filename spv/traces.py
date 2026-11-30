"""Loading of the per-frame eye traces and of the detected-direction labels."""
from pathlib import Path

import pandas as pd

#: Columns each modality's trace files must provide.
#:
#: ARKit exports an angular eye position produced by the application's own face
#: model, so the four position columns are all it needs. MediaPipe works in
#: image coordinates and additionally needs the per-frame iris extents, which
#: give the millimetres-per-pixel scale (see ``calibration.py``), and the nose
#: bridge, which gives the head-motion reference (see ``head_motion.py``).
POSITION_COLUMNS = ["rightEyeX", "rightEyeY", "leftEyeX", "leftEyeY"]

IRIS_SCALE_COLUMNS = ["rightEyeWidthPPA", "leftEyeWidthPPA",
                      "rightEyeHeightPPA", "leftEyeHeightPPA"]

REFERENCE_COLUMNS = ["noseBridgeX", "noseBridgeY"]

TRACE_COLUMNS = {
    "arkit": POSITION_COLUMNS,
    "mediapipe": POSITION_COLUMNS + IRIS_SCALE_COLUMNS + REFERENCE_COLUMNS,
}


def load_trace(path, modality):
    """Read one per-frame trace file and check it carries what it must.

    Parameters
    ----------
    path : str or Path
        Trace file, e.g. ``data/mediapipe/002_0278/D.csv``.
    modality : {'arkit', 'mediapipe'}
        Decides which columns are required.

    Returns
    -------
    pandas.DataFrame
        One row per video frame.
    """
    table = pd.read_csv(path)
    missing = [c for c in TRACE_COLUMNS[modality] if c not in table.columns]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}")
    return table


def eye_position(trace, eye, axis):
    """Return the position series of one eye along one image axis.

    Parameters
    ----------
    trace : pandas.DataFrame
    eye : {'left', 'right'}
    axis : {'horizontal', 'vertical'}
    """
    column = f"{eye}Eye{'X' if axis == 'horizontal' else 'Y'}"
    return trace[column].to_numpy(dtype=float)


def load_direction_labels(path):
    """Read the direction labels produced by the nystagmus-detection module.

    The file lists one row per recording, the last field being the detected
    direction (``D``/``L``/``R``/``U``) or ``error`` when the two eyes
    disagreed and no direction could be assigned.

    Returns
    -------
    dict
        ``{"<subject>_<speed>_<direction>": "<detected direction>"}``.
    """
    labels = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        fields = line.strip().split(",")
        if len(fields) >= 2:
            labels[fields[0]] = fields[-1]
    return labels


def recording_key(path):
    """Build the label key used by :func:`load_direction_labels` for a trace.

    ``data/mediapipe/002_0278/D.csv`` becomes ``002_0278_D-converted.csv``,
    the identifier used when the traces were produced.
    """
    path = Path(path)
    return f"{path.parent.name}_{path.stem}-converted.csv"
