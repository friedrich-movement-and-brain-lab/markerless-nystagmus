"""Slow-phase velocity (SPV) estimation for smartphone nystagmography.

This package reproduces the SPV values reported in the manuscript from the
per-frame eye-position traces distributed with the dataset. It starts from
those traces: extracting them from video is out of scope here.

Modules
-------
traces         loading of per-frame traces and of the detected-direction labels
preprocessing  band-pass filtering, transient-artifact removal, spline smoothing
calibration    iris-based conversion from image coordinates to visual angles
slow_phase     slow-phase identification, segmentation and velocity estimation
estimation     the per-modality pipelines that tie the above together
"""
from .estimation import estimate_spv, SamplingSettings, ARKIT, MEDIAPIPE

__all__ = ["estimate_spv", "SamplingSettings", "ARKIT", "MEDIAPIPE"]
