import cv2 as cv
import os
from pathlib import Path
import mediapipe as mp

import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")   # headless: safe inside worker processes
import matplotlib.pyplot as plt
import pandas as pd

from scipy.fft import rfft, rfftfreq
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import splrep, splev
from scipy.ndimage import binary_dilation
from scipy.signal import (get_window, find_peaks, savgol_filter,
                          butter, filtfilt, medfilt)
import math


"""
This script contains all important methods relating to tracking and SPV calculation.

All 'show' parts are only for matplotlib or video outputs. So for all methods: if show == True these plots will be printed for ALL inputs.
"""

import sys
from pathlib import Path

if getattr(sys, 'frozen', False):
    root = Path(sys._MEIPASS)          # app impacchettata con PyInstaller
else:
    root = Path(__file__).parent       # esecuzione normale


def _resolveModelPath(required=False):
    """Where face_landmarker.task is.

    The model is not kept in the repository: it is downloaded on first run and
    verified against the digest in bootstrap/assets.json. It can therefore be
    in three places, looked for in this order:

      1. beside this file, which is where a release bundle puts it;
      2. wherever NYSTAGMUS_MODEL points, which is what the launchers set
         after downloading it;
      3. the per-user support folder the launchers download into, so the
         program also works when started by hand.

    Returns the first candidate that exists, or the default path when none
    does. It only raises with ``required=True``, which is what reading a video
    does: analysing a trace file that already exists needs no model, and must
    not fail because one is missing.
    """
    import os

    candidates = [root / 'face_landmarker.task']
    override = os.environ.get('NYSTAGMUS_MODEL')
    if override:
        candidates.append(Path(override))
    if sys.platform == 'darwin':
        candidates.append(Path.home() / 'Library' / 'Application Support'
                          / 'NystagmusAnalysis' / 'face_landmarker.task')
    elif os.name == 'nt':
        local = os.environ.get('LOCALAPPDATA')
        if local:
            candidates.append(Path(local) / 'NystagmusAnalysis' / 'face_landmarker.task')
    else:
        candidates.append(Path.home() / '.local' / 'share'
                          / 'NystagmusAnalysis' / 'face_landmarker.task')

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    if required:
        raise FileNotFoundError(
            "face_landmarker.task was not found, and reading a video needs it. "
            "It is downloaded on first run by the launcher; to fetch it by "
            "hand run\n"
            "    python bootstrap/fetch_assets.py\n"
            "from the tool's folder. Looked in: "
            + ", ".join(str(c) for c in candidates))
    return str(candidates[0])


model_path = _resolveModelPath()

BaseOptions = mp.tasks.BaseOptions
FaceLandmarker = mp.tasks.vision.FaceLandmarker
FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions
FaceLandmarkerResult = mp.tasks.vision.FaceLandmarkerResult
VisionRunningMode = mp.tasks.vision.RunningMode

rightEye = []
leftEye = []
referencePoints = []

# Nose bridge (landmark 8), one (x, y) per frame. It moves with the head and
# the camera but not with the eye, so subtracting it from the iris position
# leaves the rotation of the eye in its socket. See removeHeadMotion.
noseBridge = []

rightEyeWidthCalibQuotient = []
rightEyeHeightCalibQuotient = []

leftEyeWidthCalibQuotient = []
leftEyeHeightCalibQuotient = []



_TRACKING_BUFFERS = (rightEye, leftEye, referencePoints, noseBridge,
                     rightEyeWidthCalibQuotient, leftEyeWidthCalibQuotient,
                     rightEyeHeightCalibQuotient, leftEyeHeightCalibQuotient)


def resetBuffers():
    """Forget the recording just analysed. Call before reading a new one."""
    for lst in _TRACKING_BUFFERS:
        lst.clear()


sigma = 3


"""
This method obtains all tracking points from MediaPipe and sorts out those that do not relate to the eyes.
In addition, the groups of points are summarised and the calibration is calculated.
"""
def resolveLandmarks(result, onFrame, show):# out, show):
    """Collect the eye landmarks and return the frame with them drawn on.

    Returns None when no face was found in this frame.
    """
    if len(result.face_landmarks) > 0:
        image = onFrame
        face_landmarks_list = result.face_landmarks
        output = image.copy()
        h, w, _ = image.shape
        # markers must stay visible after the frame is scaled down for the
        # preview and for the saved annotated copy
        dotR = max(2, int(round(w / 220)))
        for face_landmarks in face_landmarks_list:
            allReferencePoints = []
            allRightEyePoints = []
            allLeftEyePoints = []

            rightEyeWidthPoints = []
            rightEyeHightPoints = []
            leftEyeHightPoints = []
            leftEyeWidthPoints = []

            distanceOffEyesArr = []
            for i, landmark in enumerate(face_landmarks):
                
                x = landmark.x * w
                y = landmark.y * h
                if i in {468,469,470,471,472}:
                    allRightEyePoints.append((x,y))                
                    cv.circle(output, (int(x), int(y)), dotR, (0, 255, 0), -1)
                elif i in {473,474,475,476,477}:
                    allLeftEyePoints.append((x,y))                
                    cv.circle(output, (int(x), int(y)), dotR, (0, 255, 0), -1)
                elif i in {33,159,133,145,
                        8,
                        362,386,263,374}:
                    allReferencePoints.append((x,y))
                    cv.circle(output, (int(x), int(y)), max(1, dotR - 1), (0, 0, 255), -1)


                if i in {471,469}:
                    rightEyeWidthPoints.append((x,y))
                elif i in {476,474}:
                    leftEyeWidthPoints.append((x,y))

                if i in {470, 472}:
                    rightEyeHightPoints.append((x,y))
                elif i in {475,477}:
                    leftEyeHightPoints.append((x,y))

                if i in{468, 473}:
                    distanceOffEyesArr.append((x,y))

                if i == 8:
                    noseBridgeThisFrame = (x, y)


            noseBridge.append(noseBridgeThisFrame)

            arrRightEye = np.array(allRightEyePoints)
            medXRightEye = np.average(arrRightEye[:, 0])
            medYRightEye = np.average(arrRightEye[:, 1])
            rightEye.append((medXRightEye, medYRightEye))

            arrLeftEye = np.array(allLeftEyePoints)
            medXLeftEye = np.average(arrLeftEye[:, 0])
            medYLeftEye = np.average(arrLeftEye[:, 1])
            leftEye.append((medXLeftEye,medYLeftEye))

            # the two pupil centres: these are the positions the whole
            # analysis is built on, so make them stand out
            for (cx, cy) in ((medXRightEye, medYRightEye), (medXLeftEye, medYLeftEye)):
                cv.circle(output, (int(cx), int(cy)), dotR * 3, (0, 220, 255), 2)
                cv.drawMarker(output, (int(cx), int(cy)), (0, 220, 255),
                              cv.MARKER_CROSS, dotR * 4, 2)

            arrNose = np.array(allReferencePoints)
            medXNose = np.average(arrNose[:, 0])
            medYNose = np.average(arrNose[:, 1])       
            referencePoints.append((medXNose,medYNose))

            """
            If you want to do a calibration by distance of eye, this is the code:

            #distanceOffEyes = 63 / np.sqrt((distanceOffEyesArr[1][0]-distanceOffEyesArr[0][0])**2 +(distanceOffEyesArr[1][1]-distanceOffEyesArr[0][1])**2 )
            #rightEyeHeightPro.append(distanceOffEyes)
            #rightEyeWidthPro.append(distanceOffEyes)
            #leftEyeHeightPro.append(distanceOffEyes)
            #leftEyeWidthPro.append(distanceOffEyes)

            And then remove the following part:
            """
            

            rightEyeWidth = np.sqrt(np.abs(rightEyeWidthPoints[0][0] - rightEyeWidthPoints[1][0])**2 + np.abs(rightEyeWidthPoints[0][1] - rightEyeWidthPoints[1][1])**2)
            rightEyeHeight = np.sqrt(np.abs(rightEyeHightPoints[0][0] - rightEyeHightPoints[1][0])**2 + np.abs(rightEyeHightPoints[0][1] - rightEyeHightPoints[1][1])**2)
            leftEyeWidth = np.sqrt(np.abs(leftEyeWidthPoints[0][0] - leftEyeWidthPoints[1][0])**2 + np.abs(leftEyeWidthPoints[0][1] - leftEyeWidthPoints[1][1])**2)
            leftEyeHeight = np.sqrt(np.abs(leftEyeHightPoints[0][0] - leftEyeHightPoints[1][0])**2 + np.abs(leftEyeHightPoints[0][1] - leftEyeHightPoints[1][1])**2)

            rightEyeWidthCalibQuotient.append(12 / rightEyeWidth) #mm / Pixel
            rightEyeHeightCalibQuotient.append(10/ rightEyeHeight)
            leftEyeWidthCalibQuotient.append(12 / leftEyeWidth)
            leftEyeHeightCalibQuotient.append(10/ leftEyeHeight)

        return output

    return None


"""
This method does the smoothing and trimming of data, as well as Fourier analysis.
"""
def showAndSaveResultsFourier(leftEye, rightEye, ref, showResults, applyWindow, nameOfFile, SAMPLE_RATE):
    rightEyeX = ("rightEyeX",[x[0] for x in rightEye])
    rightEyeY = ("rightEyeY",[x[1] for x in rightEye])
    leftEyeX = ("leftEyeX",[x[0] for x in leftEye])
    leftEyeY = ("leftEyeY",[x[1] for x in leftEye])

    lengthOfData = len(rightEye) 

    low_cut = 0.1
    high_cut = 15
    lengthOfData = len(rightEye)
    result = []
    # fourier

    for data in [rightEyeX,rightEyeY, leftEyeX, leftEyeY]:
        name = data[0]
        data = data[1]
        data = data[100:-100]
        data = data - np.median(data)

        #window = get_window("tukey", len(data))
        #data =  window * data

        spectrum_glatt = gaussian_filter1d(data, 3)# for 1000 data points -> sigma = 3
        xs = np.linspace(0,len(spectrum_glatt),len(spectrum_glatt))
        _, xf, nyf = fourierAnalyse(spectrum_glatt, SAMPLE_RATE, low_cut, high_cut)
        result.append((np.max(np.abs(nyf)**2),xf[np.argmax(np.abs(nyf)**2)]))
        if False:
            x = np.linspace(0, int(len(spectrum_glatt)/220), len(spectrum_glatt))

            figure = plt.figure(figsize=(16, 9))
            figure.canvas.manager.set_window_title(name)            
            plt.tight_layout()

            # erster Plot
            plt.subplot(1, 2, 1)
            plt.xlim(0, 30)     # x-Achse von 0 bis 30
            plt.ylim(-20, 20)
            plt.title("movement")

            plt.plot(x, spectrum_glatt)

            # zweiter Plot
            plt.subplot(1, 2, 2)
            plt.plot(xf, np.abs(nyf)**2, color="red")
            plt.xscale("log")
            plt.xlim(1e-2, 1e1)
            plt.title("frequency")

            #plt.savefig(nameOfFile + "_" + name + "_VOG");
            #plt.show()
            #plt.close()
    
    freqRX, freqRY, freqLX, freqLY = result
    return freqRX,freqRY,freqLX,freqLY

"""
This method calculates the derivation of the movement, and analyse peak and valleys.
"""
def showAndSaveResultsDiff(leftEye, rightEye, nose, showResults,nameOfFile):
    rightEyeX = ("rightEyeX",[x[0] for x in rightEye])
    rightEyeY = ("rightEyeY",[x[1] for x in rightEye])
    leftEyeX = ("leftEyeX",[x[0] for x in leftEye])
    leftEyeY = ("leftEyeY", [x[1] for x in leftEye])

    lengthOfData = len(rightEye)


    avgPeaks = []
    i = 1
    for data in [rightEyeX, rightEyeY, leftEyeX, leftEyeY]:
        name = data[0]
        data = data[1]
        data = data[100:-100]
        data = data - np.median(data)
        spectrum_glatt = gaussian_filter1d(data, 3)
        xs = np.linspace(0,len(spectrum_glatt),len(spectrum_glatt))       

        spectrum_glatt, xs, peaks, valleys, peaks_xs, valleys_xs = diffAnalysis(data, True)
        nExtrema = len(peaks) + len(valleys)
        if nExtrema == 0:
            # a flat channel has no extrema; nan makes every comparison below
            # False, so the direction falls back to "Error"
            avgPeaks.append((np.nan, name))
        else:
            avgPeaks.append(((np.sum(spectrum_glatt[peaks]) + np.sum(spectrum_glatt[valleys])) / nExtrema, name))

    return avgPeaks

"""
Derivation calculation with scipy.
"""
def diffAnalysis(data, gaussian):
    dx_dt = np.diff(data)
    spectrum_glatt = dx_dt
    if gaussian:
        spectrum_glatt = gaussian_filter1d(dx_dt, sigma)
    xs = np.linspace(0,len(spectrum_glatt),len(spectrum_glatt))
    peaks, _ = find_peaks(spectrum_glatt, prominence=0.3)
    valleys, _ = find_peaks(-spectrum_glatt, prominence=0.3)
    peaks_xs = xs[peaks]
    valleys_xs = xs[valleys]
    return spectrum_glatt,xs,peaks,valleys,peaks_xs,valleys_xs

"""
Simple fourier analysis with scipy.
"""
def fourierAnalyse(input, SAMPLE_RATE, low_cut, high_cut):
    yf = rfft(input)
    xf = rfftfreq(len(input), 1 / SAMPLE_RATE)

    # lowpass filter & highpass filter
    mask = (np.abs(xf) < low_cut) | (np.abs(xf) > high_cut)
    newYf = np.copy(yf)
    newYf[mask] = 0
    
    return yf,xf,newYf

PREVIEW_BOX = (360, 260)     # the live preview is scaled to fit inside this
ANNOTATED_WIDTH = 640        # what the saved annotated video is scaled to
PREVIEW_EVERY = 2            # push every Nth frame to the preview


def scaleToWidth(frame, width):
    h, w = frame.shape[:2]
    if w <= width:
        return frame
    return cv.resize(frame, (width, int(round(h * width / w))),
                     interpolation=cv.INTER_AREA)


def scaleToFit(frame, box):
    """Scale down to fit inside (width, height), keeping the aspect ratio.

    Portrait recordings are common (phones), so fitting by width alone would
    give a preview taller than the window.
    """
    h, w = frame.shape[:2]
    f = min(box[0] / w, box[1] / h, 1.0)
    if f >= 1.0:
        return frame
    return cv.resize(frame, (max(1, int(w * f)), max(1, int(h * f))),
                     interpolation=cv.INTER_AREA)


def pushPreview(previewQueue, label, frame, done, total):
    """Send one annotated frame to the GUI. Never blocks, never raises."""
    if previewQueue is None:
        return
    try:
        ok, buf = cv.imencode(".png", scaleToFit(frame, PREVIEW_BOX))
        if ok:
            previewQueue.put_nowait((label, bytes(buf), done, total))
    except Exception:
        pass        # a preview is never worth failing an analysis for


"""
OpenCV extracts frame by frame for MediaPipe.
"""
def readAndAnalyseVideo(root, model_path, BaseOptions, FaceLandmarker, FaceLandmarkerOptions, VisionRunningMode, pathToFile,show, destinationDir, outputName=None, previewQueue=None, annotatedPath=None):
    # Reading a video is the one thing that needs the model, so this is where
    # a missing one is reported, with what to do about it.
    model_path = _resolveModelPath(required=True)
    options = FaceLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=model_path),
    running_mode=VisionRunningMode.IMAGE,
    num_faces=1)
    result = 0

    with FaceLandmarker.create_from_options(options) as landmarker:
        videoPath = pathToFile
        cap = cv.VideoCapture(videoPath)

        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video file: {videoPath}")

        nFrames = int(cap.get(cv.CAP_PROP_FRAME_COUNT)) or 0
        label = Path(str(pathToFile)).name
        writer = None

        i = 0
        while cap.isOpened():
            ret, frame = cap.read()

            if ret:
                i += 1

                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)
                result = landmarker.detect(mp_image)

                annotated = resolveLandmarks(result, frame, show)
                if annotated is None:
                    annotated = frame

                if annotatedPath is not None:
                    if writer is None:
                        small = scaleToWidth(annotated, ANNOTATED_WIDTH)
                        Path(annotatedPath).parent.mkdir(parents=True, exist_ok=True)
                        writer = cv.VideoWriter(
                            str(annotatedPath),
                            cv.VideoWriter_fourcc(*'mp4v'),
                            cap.get(cv.CAP_PROP_FPS) or 30,
                            (small.shape[1], small.shape[0]))
                    writer.write(scaleToWidth(annotated, ANNOTATED_WIDTH))

                if previewQueue is not None and i % PREVIEW_EVERY == 0:
                    pushPreview(previewQueue, label, annotated, i, nFrames)
            else:
                break

        cap.release()
        if writer is not None:
            writer.release()

        saveToCSV(pathToFile, destinationDir=destinationDir, outputName=outputName)

"""
This method is only called to save the results of video tracking.
"""
def saveToCSV(pathToFile, destinationDir, outputName=None):
    """Write the frame-by-frame tracking to <destinationDir>/<outputName>.csv.

    outputName defaults to the video's file name. The caller passes a name that
    is unique inside the chosen folder (the relative path with the separators
    replaced), so two videos called the same thing in different sub-folders do
    not overwrite each other.
    """
    rightEyeX = [x[0] for x in rightEye]
    rightEyeY = [x[1] for x in rightEye]
    leftEyeX = [x[0] for x in leftEye]
    leftEyeY = [x[1] for x in leftEye]

    noseX = [p[0] for p in noseBridge]
    noseY = [p[1] for p in noseBridge]

    # The ten columns the published analysis reads, in its order. The two
    # nose-bridge columns are what allow head and device motion to be removed
    # downstream; a file without them cannot be analysed the published way.
    header = ["rightEyeX", "rightEyeY", "leftEyeX", "leftEyeY",
              "rightEyeWidthPPA", "leftEyeWidthPPA",
              "rightEyeHeightPPA", "leftEyeHeightPPA",
              "noseBridgeX", "noseBridgeY"]

    lengths = {len(rightEyeX), len(rightEyeY), len(leftEyeX), len(leftEyeY),
               len(rightEyeWidthCalibQuotient), len(leftEyeWidthCalibQuotient),
               len(rightEyeHeightCalibQuotient), len(leftEyeHeightCalibQuotient),
               len(noseX), len(noseY)}
    if len(lengths) != 1:
        # zip() would silently truncate to the shortest list and write a file
        # in which the calibration belongs to different frames than the
        # positions. Fail instead.
        raise RuntimeError(f"tracking buffers disagree on length: {sorted(lengths)}")

    data = zip(rightEyeX, rightEyeY, leftEyeX, leftEyeY,
               rightEyeWidthCalibQuotient, leftEyeWidthCalibQuotient,
               rightEyeHeightCalibQuotient, leftEyeHeightCalibQuotient,
               noseX, noseY)

    #fileNamePath = Path(pathToFile)
    #fileName = fileNamePath.parent
    #patientNumber, directionAnon = fileName.rsplit("_", 1)
    #dir = Path("neueVideoDataTranslated/" + patientNumber)
    #dir.mkdir(parents=True, exist_ok=True)

    #with open("neueVideoDataTranslated/" + patientNumber + "/" + directionAnon + ".csv", mode='w', newline='') as file:
    #    writer = csv.writer(file)
    #   writer.writerow(header)
    #   writer.writerows(data)


    dir = Path(str(destinationDir) )
    dir.mkdir(parents=True, exist_ok=True)

    if outputName is None:
        outputName = Path(pathToFile).name

    with open(str(Path(destinationDir) / (str(outputName) + ".csv")),
              mode='w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(data)
        
def readAndAnalyseFile(pathToFile):
    # utf-8 explicitly: these files are written as utf-8, and on Windows the
    # default would be the system code page
    my_csv = pd.read_csv(pathToFile, encoding='utf-8')
    rightEye.extend((a,b) for a,b in zip(my_csv['rightEyeX'],my_csv['rightEyeY']))
    leftEye.extend((a,b) for a,b in zip(my_csv['leftEyeX'],my_csv['leftEyeY']))

    rightEyeWidthCalibQuotient.extend([a for a in my_csv['rightEyeWidthPPA']])
    rightEyeHeightCalibQuotient.extend([a for a in my_csv["rightEyeHeightPPA"]])

    leftEyeWidthCalibQuotient.extend([a for a in my_csv["leftEyeWidthPPA"]])
    leftEyeHeightCalibQuotient.extend([a for a in my_csv["leftEyeHeightPPA"]])

    if "noseBridgeX" in my_csv.columns and "noseBridgeY" in my_csv.columns:
        noseBridge.extend((a, b) for a, b in
                          zip(my_csv["noseBridgeX"], my_csv["noseBridgeY"]))

"""
Resolves diff and fourier analysis to final direction.
"""
def startDirTracking(pathToFile, show, fromVideo, SAMPLE_RATE, destinationDir, outputName=None, previewQueue=None, annotatedPath=None):
    # start from nothing: a worker process analyses several recordings in a
    # row, and anything left over from the previous one would be mixed into
    # this one's calibration. See resetBuffers above.
    resetBuffers()
    # no printing from the worker processes: their output interleaves and is
    # unreadable. The GUI prints one tidy line per finished recording instead.
    if fromVideo:
        readAndAnalyseVideo(root, model_path, BaseOptions, FaceLandmarker, FaceLandmarkerOptions, VisionRunningMode, pathToFile, show, destinationDir, outputName, previewQueue, annotatedPath)
    else:
        readAndAnalyseFile(pathToFile)
    freqRX, freqRY, freqLX, freqLY = showAndSaveResultsFourier(leftEye, rightEye, referencePoints, show, True, f"{pathToFile.parent.name}_{pathToFile.stem}", SAMPLE_RATE )
    avgPeaks = showAndSaveResultsDiff(rightEye,leftEye, referencePoints, show, pathToFile.stem+ "_diff")

    directionResult = "Error"   # default: no clear nystagmus direction found
    if freqLY[0] > freqLX[0] and freqRY[0] > freqRX[0]:
        if avgPeaks[1][0] < 0 and avgPeaks[3][0] < 0:
            directionResult = "U"
        elif avgPeaks[1][0] > 0 and avgPeaks[3][0] > 0:
            directionResult = "D"
    elif freqLY[0] < freqLX[0] and freqRY[0] < freqRX[0]:
        if avgPeaks[0][0] < 0 and avgPeaks[2][0] < 0:
            directionResult = "R"
        elif avgPeaks[0][0] > 0 and avgPeaks[2][0] > 0:
            directionResult = "L"

    cv.destroyAllWindows()

    return freqRX, freqRY, freqLX, freqLY, directionResult

# ---------------------------------------------------------------------------
# SPV calculation - gradient separation
# ---------------------------------------------------------------------------

EYE_RADIUS_MM = 12.0          # assumed radius of the eyeball
SPV_SMOOTHING_FACTOR = 15     # splrep smoothing (s), as used for the MP data
SPV_TRIM_HEAD_S = 3           # seconds dropped at the start of the recording
SPV_TRIM_TAIL_S = 4           # seconds dropped at the end of the recording
SPV_PERCENTILE_LOW = 0        # gradient percentiles kept as "slow phase"
SPV_PERCENTILE_HIGH = 100


def removeHeadMotion(position, axis):
    """Express an eye position relative to the nose bridge.

    The trace is measured in image coordinates, so it records the eye as seen
    by a camera that is itself moving: a hand-held phone and a head that is not
    perfectly still both displace the iris in the image without the eye having
    rotated. The nose bridge follows the head and the camera but not the eye,
    so the difference is the rotation of the eye in its socket. The subtraction
    is one to one in pixels, with nothing fitted to the data.

    `axis` is 'H' or 'V' and selects the coordinate. Returns the position
    unchanged, and warns once, when the recording carries no nose bridge --
    which means it was tracked by a version of this tool that did not store it,
    and its velocities are therefore not comparable with the published ones.
    """
    position = np.asarray(position, dtype=float)
    if not noseBridge:
        if not getattr(removeHeadMotion, "_warned", False):
            print("  WARNING: no nose-bridge column in this recording, so head "
                  "and device motion cannot be removed. The velocities will "
                  "not match the published pipeline.")
            removeHeadMotion._warned = True
        return position
    index = 0 if axis == "H" else 1
    reference = np.asarray([p[index] for p in noseBridge], dtype=float)
    n = min(len(position), len(reference))
    return position[:n] - reference[:n]


def bandpass_filter(data, low_cut=0.1, high_cut=5.0, fps=30, order=3):
    nyquist = fps / 2.0
    high_cut = min(high_cut, 0.45 * fps)          # stay below Nyquist
    b, a = butter(order, [low_cut / nyquist, high_cut / nyquist], btype='band')
    return filtfilt(b, a, data)


def remove_spikes_advanced(data, fps=30):
    """Median-filter + velocity based spike detection, then linear interpolation."""
    data = np.asarray(data, dtype=float)
    if len(data) < 5:
        return data.copy()

    kernel_size = 7 if fps <= 30 else 13
    max_kernel = len(data) if len(data) % 2 == 1 else len(data) - 1
    kernel_size = min(kernel_size, max_kernel)
    if kernel_size < 3:
        return data.copy()

    data_medfilt = medfilt(data, kernel_size=kernel_size)

    residuals = np.abs(data - data_medfilt)
    threshold = np.nanpercentile(residuals, 90) * 2.0
    spike_mask = residuals > threshold

    velocity = np.diff(data, prepend=data[0])
    vel_threshold = np.nanpercentile(np.abs(velocity), 97)
    spike_mask = spike_mask | (np.abs(velocity) > vel_threshold)

    spike_mask = binary_dilation(spike_mask, iterations=2)

    cleaned = data.copy()
    valid = np.where(~spike_mask)[0]
    spikes = np.where(spike_mask)[0]
    if len(spikes) and len(valid) > 1:
        cleaned[spikes] = np.interp(spikes, valid, data[valid])
    return cleaned


def spvSequenceParams(FPS):
    """(max_gap, min_len) for the contiguous-run search.

    The two combinations below are the ones validated on the research data
    (30 fps video and 60 fps recordings); anything else is scaled from them.
    """
    if FPS <= 45:
        return 1, 8
    if FPS <= 90:
        return 5, 16
    return max(5, int(round(FPS / 12.0))), max(16, int(round(FPS / 3.75)))


def calculateSPVFromContiguousSequences(t, signal_deg, sample_colors, fps,
                                        max_gap, min_len):
    """SPV = median of |slope| over contiguous runs of slow-phase samples.

    Returns (spv_deg_per_s, sequences).
    """
    sample_colors = np.asarray(sample_colors)
    green_indices = np.where(sample_colors == 'green')[0]
    if len(green_indices) == 0:
        return 0.0, []

    raw_sequences = []
    current = [green_indices[0]]
    for i in range(1, len(green_indices)):
        gap = green_indices[i] - green_indices[i - 1] - 1
        if gap <= max_gap:
            current.append(green_indices[i])
        else:
            if len(current) >= min_len:
                raw_sequences.append(current)
            current = [green_indices[i]]
    if len(current) >= min_len:
        raw_sequences.append(current)

    if not raw_sequences:
        return 0.0, []

    sequences, slopes = [], []
    for seq in raw_sequences:
        delta_y = signal_deg[seq[-1]] - signal_deg[seq[0]]
        delta_t = t[seq[-1]] - t[seq[0]]
        if delta_t > 0:
            sequences.append(seq)
            slopes.append(delta_y / delta_t)

    if not slopes:
        return 0.0, []

    return float(np.median(np.abs(slopes)) * fps), sequences


def _spvTrim(data, FPS, min_len):
    """Drop the head/tail of the recording, with a fallback for short clips."""
    head = int(SPV_TRIM_HEAD_S * FPS)
    tail = int(SPV_TRIM_TAIL_S * FPS)
    if len(data) - head - tail >= max(3 * min_len, 30):
        return data[head:len(data) - tail]

    head = tail = int(0.1 * len(data))
    trimmed = data[head:len(data) - tail] if tail else data
    if len(trimmed) < 30:
        raise RuntimeError(
            f"recording too short for SPV: {len(data)} tracked frames at {FPS} fps")
    return trimmed


def _spvForChannel(data, scale_mm_per_px, FPS, name="", savePlot=False,
                   output_dir=None):
    """SPV of one eye / one axis, in deg/s. Returns (spv, sequences, debug)."""
    max_gap, min_len = spvSequenceParams(FPS)

    data = _spvTrim(np.asarray(data, dtype=float), FPS, min_len)

    data_filt = bandpass_filter(data, low_cut=0.1, high_cut=5.0, fps=FPS, order=4)
    data_filt = remove_spikes_advanced(data_filt, fps=FPS)

    # spline smoothing
    sig = np.asarray(data_filt, dtype=float)
    sig_ = sig - np.nanmin(sig)
    tck = splrep(np.arange(len(sig_)), sig_, s=SPV_SMOOTHING_FACTOR)
    nsig = splev(np.arange(len(sig_)), tck)

    # kept as in the research code: spacing is len/(len-1) samples, not 1
    xs = np.linspace(0, len(data), len(data))

    # pixels -> degrees of eye rotation
    nsig = ((nsig * scale_mm_per_px) / EYE_RADIUS_MM) * (180.0 / np.pi)

    gradient = np.gradient(nsig)
    pos_gradient = gradient[gradient > 0]
    neg_gradient = gradient[gradient < 0]

    if len(pos_gradient) == 0 or len(neg_gradient) == 0:
        return 0.0, [], None

    # the slow phase is the gentler of the two halves
    spv_is_pos = np.percentile(pos_gradient, 75) < np.percentile(np.abs(neg_gradient), 75)

    pos_low = np.percentile(pos_gradient, SPV_PERCENTILE_LOW)
    pos_high = np.percentile(pos_gradient, SPV_PERCENTILE_HIGH)
    neg_low = np.percentile(neg_gradient, SPV_PERCENTILE_LOW)
    neg_high = np.percentile(neg_gradient, SPV_PERCENTILE_HIGH)

    sample_colors = []
    for grad_val in gradient:
        if grad_val > 0:
            if not spv_is_pos:
                sample_colors.append('gray')            # fast phase
            elif pos_low <= grad_val <= pos_high:
                sample_colors.append('green')           # slow phase, kept
            else:
                sample_colors.append('red')             # slow phase, outlier
        elif grad_val < 0:
            if spv_is_pos:
                sample_colors.append('gray')
            elif neg_low <= grad_val <= neg_high:
                sample_colors.append('green')
            else:
                sample_colors.append('red')
        else:
            sample_colors.append('gray')

    spv, sequences = calculateSPVFromContiguousSequences(
        xs, nsig, sample_colors, FPS, max_gap, min_len)

    if savePlot and output_dir is not None:
        _savSPVPlot(output_dir, name, xs, nsig, gradient, sample_colors,
                    sequences, spv, min_len)

    return spv, sequences, (xs, nsig, gradient, sample_colors, spv_is_pos)


def _savSPVPlot(output_dir, name, xs, nsig, gradient, sample_colors,
                sequences, spv, min_len):
    """Diagnostic figure: trace and gradient, coloured by slow/fast phase."""
    try:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        colors = np.asarray(sample_colors)
        labels = {'gray': 'fast phase (opposite sign)',
                  'red': 'slow phase, outlier',
                  'green': 'slow phase, kept'}

        fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
        axes[0].plot(xs, nsig, color='black', alpha=0.25, linewidth=1.5)
        for c in ('gray', 'red', 'green'):
            idx = np.where(colors == c)[0]
            if len(idx):
                axes[0].scatter(xs[idx], nsig[idx], c=c, s=14, alpha=0.7,
                                label=labels[c], edgecolors='none')
        for seq in sequences:
            t0, y0 = xs[seq[0]], nsig[seq[0]]
            slope = (nsig[seq[-1]] - y0) / (xs[seq[-1]] - t0)
            axes[0].plot(xs[seq], y0 + slope * (xs[seq] - t0), '--', linewidth=2)
        axes[0].set_ylabel('eye position (deg)')
        axes[0].set_title(f'{name} - SPV = {spv:.2f} deg/s '
                          f'({len(sequences)} runs, min_len={min_len})')
        axes[0].legend(loc='best', fontsize=9)
        axes[0].grid(True, alpha=0.3)

        axes[1].plot(xs, gradient, color='black', alpha=0.25, linewidth=1.5)
        axes[1].axhline(0, color='black', linewidth=0.8, alpha=0.5)
        for c in ('gray', 'red', 'green'):
            idx = np.where(colors == c)[0]
            if len(idx):
                axes[1].scatter(xs[idx], gradient[idx], c=c, s=14, alpha=0.7,
                                edgecolors='none')
        axes[1].set_xlabel('time (samples)')
        axes[1].set_ylabel('gradient (deg/sample)')
        axes[1].grid(True, alpha=0.3)

        fig.tight_layout()
        fig.savefig(output_dir / f"{name}_spv.png", dpi=110)
        plt.close(fig)
    except Exception as e:                                  # never break the run
        print(f"Warning: could not save the SPV plot for {name}: {e}")


# ---------------------------------------------------------------------------
# Horizontal and vertical traces
# ---------------------------------------------------------------------------
# Written for every recording as soon as the tracking and the iris calibration
# are done, whatever the direction analysis concluded. When the direction comes
# back as "Error" this picture is the only way to see what the eyes actually
# did, so it must not depend on that result.

def tracesInDegrees(FPS):
    """Both axes of both eyes, in degrees, centred on their own median.

    Pixels become millimetres through the iris calibration (width for the
    horizontal axis, height for the vertical one), and millimetres become
    degrees of rotation through the eyeball radius. The vertical axis is
    flipped so that up on the plot is up for the patient; the image's y grows
    downwards.
    """
    if not rightEye or not leftEye:
        return None

    k = (180.0 / np.pi) / EYE_RADIUS_MM

    def toDeg(values, quotient, flip=False):
        a = np.asarray(values, dtype=float)
        a = a - np.median(a)
        if flip:
            a = -a
        return a * float(quotient) * k

    qRW = np.median(rightEyeWidthCalibQuotient)
    qLW = np.median(leftEyeWidthCalibQuotient)
    qRH = np.median(rightEyeHeightCalibQuotient)
    qLH = np.median(leftEyeHeightCalibQuotient)

    # The same head-motion removal the velocity is measured on, so the picture
    # shows the signal the number comes from.
    n = min(len(rightEye), len(leftEye))
    rightH = removeHeadMotion([p[0] for p in rightEye], "H")[:n]
    leftH = removeHeadMotion([p[0] for p in leftEye], "H")[:n]
    rightV = removeHeadMotion([p[1] for p in rightEye], "V")[:n]
    leftV = removeHeadMotion([p[1] for p in leftEye], "V")[:n]
    out = {
        "t": np.arange(n) / float(FPS),
        "rightH": toDeg(rightH, qRW),
        "leftH": toDeg(leftH, qLW),
        "rightV": toDeg(rightV, qRH, flip=True),
        "leftV": toDeg(leftV, qLH, flip=True),
    }
    return out


def saveDirectionTraces(destinationDir, outputName, FPS, direction=None):
    """Save the two traces as a picture and as a CSV. Returns the PNG path."""
    data = tracesInDegrees(FPS)
    if data is None:
        return None

    destinationDir = Path(destinationDir)
    destinationDir.mkdir(parents=True, exist_ok=True)

    csvPath = destinationDir / f"{outputName}_trace.csv"
    with open(csvPath, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["time_s", "rightEyeHorizontal_deg", "leftEyeHorizontal_deg",
                    "rightEyeVertical_deg", "leftEyeVertical_deg"])
        w.writerows(zip(data["t"], data["rightH"], data["leftH"],
                        data["rightV"], data["leftV"]))

    # which panel the automatic choice points at: 0 = horizontal, 1 = vertical
    chosenPanel = {"L": 0, "R": 0, "U": 1, "D": 1}.get(direction)
    spelled = {"U": "up-beating", "D": "down-beating",
               "L": "left-beating", "R": "right-beating"}.get(direction)

    pngPath = destinationDir / f"{outputName}_trace.png"
    try:
        fig, axes = plt.subplots(2, 1, figsize=(13, 7), sharex=True)

        axes[0].plot(data["t"], data["rightH"], linewidth=1.4, label="right eye")
        axes[0].plot(data["t"], data["leftH"], linewidth=1.4, label="left eye",
                     alpha=0.8)
        axes[0].set_ylabel("horizontal (deg)")
        axes[0].set_title("HORIZONTAL   -   positive = towards the image right",
                          fontsize=10)

        axes[1].plot(data["t"], data["rightV"], linewidth=1.4, label="right eye")
        axes[1].plot(data["t"], data["leftV"], linewidth=1.4, label="left eye",
                     alpha=0.8)
        axes[1].set_ylabel("vertical (deg)")
        axes[1].set_xlabel("time (s)")
        axes[1].set_title("VERTICAL   -   positive = upwards for the patient",
                          fontsize=10)

        for ax in axes:
            ax.axhline(0, color="black", linewidth=0.8, alpha=0.4)
            ax.grid(True, alpha=0.3)
            ax.legend(loc="upper right", fontsize=9)

        # mark the panel the program decided to measure on, so the picture can
        # be read without reading the CSV beside it
        if chosenPanel is not None:
            ax = axes[chosenPanel]
            ax.set_facecolor("#fdf6e3")
            for side in ("top", "bottom", "left", "right"):
                ax.spines[side].set_color("#c8860d")
                ax.spines[side].set_linewidth(2.0)
            ax.set_title(ax.get_title() + "      <<  the program measured "
                                          "the velocity on this one",
                         fontsize=10, color="#8a5a00")

        head = f"{outputName}   -   eye position after the iris calibration"
        fig.suptitle(head, fontsize=12)

        if spelled:
            sub = f"the program read this as {spelled}"
        else:
            # "Error" is the program's own word for "no clear direction";
            # it must never reach the person looking at the picture
            sub = ("the program could not decide on a direction - judge it "
                   "from the trace")
        fig.text(0.5, 0.925, f"{sub}      |      analysed at {FPS} frames "
                             f"per second", ha="center", fontsize=9,
                 color="#555555")

        fig.tight_layout(rect=(0, 0, 1, 0.915))
        # saved dense on purpose: the results window can only shrink it by a
        # whole factor, and at 110 dpi the shrunken copy is too small to read
        fig.savefig(pngPath, dpi=140)
        plt.close(fig)
    except Exception as e:
        print(f"Warning: could not draw the trace for {outputName}: {e}")
        return None

    return pngPath


def startSPVAnalysis(pathToFile, show, dir, nameOfFile, FPS,
                     savePlot=False, output_dir=None):
    """Slow-phase velocity in deg/s, averaged over the two eyes.

    `dir` (U/D/L/R) only selects the axis and the calibration factor; the
    direction of the slow phase itself is recovered from the data.
    """
    # as in startDirTracking: this reads a whole recording into the module
    # lists, so whatever was in them must go first
    resetBuffers()
    readAndAnalyseFile(pathToFile)

    # Head and device motion is removed before anything else, on the axis the
    # recording is analysed on. This is the published pipeline's first step.
    rightEyeX = ("rightEyeX", removeHeadMotion([x[0] for x in rightEye], "H"))
    rightEyeY = ("rightEyeY", removeHeadMotion([x[1] for x in rightEye], "V"))
    leftEyeX = ("leftEyeX", removeHeadMotion([x[0] for x in leftEye], "H"))
    leftEyeY = ("leftEyeY", removeHeadMotion([x[1] for x in leftEye], "V"))

    if dir in ("U", "D"):
        dataToAnalyse = [leftEyeY, rightEyeY]
        skalierungsfaktoren = [np.median(leftEyeHeightCalibQuotient),
                               np.median(rightEyeHeightCalibQuotient)]
    elif dir in ("R", "L"):
        dataToAnalyse = [leftEyeX, rightEyeX]
        skalierungsfaktoren = [np.median(leftEyeWidthCalibQuotient),
                               np.median(rightEyeWidthCalibQuotient)]
    else:
        raise ValueError(f"SPV needs a direction of U, D, L or R - got {dir!r}")

    spv_per_eye = []
    for (name, data), scale in zip(dataToAnalyse, skalierungsfaktoren):
        spv, _, _ = _spvForChannel(data, scale, FPS, name=f"{nameOfFile}_{name}",
                                   savePlot=savePlot, output_dir=output_dir)
        if spv == 0.0:
            # no slow-phase run long enough (see spvSequenceParams): this eye
            # carries no information, so it must not drag the average down
            print(f"  note: no usable slow-phase run in {name} of {nameOfFile}")
        else:
            spv_per_eye.append(spv)

    if not spv_per_eye:
        return 0.0
    return round(float(np.mean(spv_per_eye)), 2)
