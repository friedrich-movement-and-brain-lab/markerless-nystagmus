"""
Nystagmus analysis - the window the clinician uses.

Runs on macOS and on Windows. Nothing in this file decides anything clinical:
the beat direction and the slow-phase velocity are computed by
eye_tracking_cleaned.py and are not touched here. This file chooses the
recordings, drives the two passes, and shows the results.

The four steps:

  1. choose the recordings      (and read their frame rate)
  2. track the eyes             -> translated/, traces/, tracked/,
                                   nystagmus_analysis.csv
  3. measure the velocity       -> SPV.csv, spv_plots/
  4. look at the results        -> the results window, where the direction
                                   can be overridden and the velocity
                                   measured again on the chosen axis
"""
import base64
import csv
import datetime
import multiprocessing
import os
import platform
import queue as queue_module
import threading
import time
import tkinter as tk
import concurrent.futures
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, ttk

import cv2 as cv

import eye_tracking_cleaned as eye_tracking

# Pillow comes with matplotlib, so it is always there in practice. It is only
# used to scale the pictures smoothly; without it they are shrunk by whole
# factors instead, which is uglier but works.
try:
    import PIL.Image
    import PIL.ImageTk as _PILTK
    import PIL as _PIL
    _PIL.Image = PIL.Image
except Exception:
    _PIL = None
    _PILTK = None

# ---------------------------------------------------------------------------
# What the tool assumes
# ---------------------------------------------------------------------------
# MediaPipe is driven frame by frame and every velocity is a number of degrees
# per FRAME multiplied by the frame rate. The whole pipeline was built and
# validated at 30 frames per second. A recording at another rate is still
# analysed - refusing it would be worse - but every number it produces is
# suspect, and the program says so in the window, in the log and in the CSV.
ANALYSIS_FPS = 30

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm",
                    ".mpeg", ".mpg", ".m4v"}

DIRECTION_NAMES = {"U": "up-beating", "D": "down-beating",
                   "L": "left-beating", "R": "right-beating"}
DIRECTION_AXIS = {"U": "vertical", "D": "vertical",
                  "L": "horizontal", "R": "horizontal"}
NO_DIRECTION = ("", "error", "Error", "ERROR", "not found")


def directionLabel(code):
    """What the clinician reads. 'Error' is the program's word, not theirs."""
    if code in NO_DIRECTION:
        return "not found"
    return DIRECTION_NAMES.get(code, code)


# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------
# Asking for ("TkDefaultFont", 13, "bold") does not give a bigger version of
# the system font: on some systems it falls back to a bitmap font and the
# window ends up looking like a 1995 X terminal. Copying the real default font
# and changing its size keeps the native face everywhere.
_fontCache = {}


def uiFont(delta=0, bold=False):
    key = (delta, bold)
    if key not in _fontCache:
        f = tkfont.nametofont("TkDefaultFont").copy()
        f.configure(size=max(9, f.cget("size") + delta),
                    weight="bold" if bold else "normal")
        _fontCache[key] = f
    return _fontCache[key]

choosenDirectory = None
pendingFiles = []          # [(Path, probe dict)] chosen but not yet tracked

# write one diagnostic picture per eye into <chosen folder>/spv_plots
SAVE_SPV_PLOTS = True
# write a copy of each recording with the tracked points drawn on it
SAVE_TRACKED_VIDEO = True
# show the tracking live in the window while it runs
SHOW_LIVE_PREVIEW = True
# save the horizontal and vertical eye position (picture + CSV) for every
# recording, into <chosen folder>/traces
SAVE_DIRECTION_TRACES = True
# timestamped stage lines, and a warning when the window stops responding
VERBOSE = True

_t0 = None
_logFile = None


# ---------------------------------------------------------------------------
# Where this program is allowed to keep things, on either system
# ---------------------------------------------------------------------------
def appDataDir():
    """The per-user folder for the log, on whichever system this is."""
    if platform.system() == "Windows":
        base = os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
    elif platform.system() == "Darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")
    d = Path(base) / "NystagmusAnalysis"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except Exception:
        return None
    return d


def openLog():
    """Every run also goes to a file, so a problem can be sent on afterwards."""
    global _logFile
    d = appDataDir()
    if d is None:
        return
    try:
        _logFile = open(d / "nystagmus.log", "a", encoding="utf-8")
        _logFile.write(f"\n{'=' * 70}\n"
                       f"run started {datetime.datetime.now():%Y-%m-%d %H:%M:%S}"
                       f"  -  {platform.system()} {platform.release()}\n"
                       f"{'=' * 70}\n")
        _logFile.flush()
    except Exception:
        _logFile = None


def say(message=""):
    """A line for the person running the program. Plain language only."""
    print(message, flush=True)
    if _logFile is not None:
        try:
            _logFile.write(message + "\n")
            _logFile.flush()
        except Exception:
            pass


def logStep(message):
    """A timestamped stage line: this is what a freeze is diagnosed from."""
    if not VERBOSE:
        return
    global _t0
    now = datetime.datetime.now()
    if _t0 is None:
        _t0 = now
    elapsed = (now - _t0).total_seconds()
    say(f"[{now:%H:%M:%S}] (+{elapsed:6.1f}s) {message}")


def logReset():
    global _t0
    _t0 = datetime.datetime.now()


def banner(title):
    say("")
    say("-" * 70)
    say(f"  {title}")
    say("-" * 70)


# ---------------------------------------------------------------------------
# Naming
# ---------------------------------------------------------------------------
def videoKey(videoPath, baseDir):
    """Unique, file-system safe name for a recording inside the chosen folder.

    "patient_02/left.mov" becomes "patient_02__left.mov", so two recordings
    with the same file name in different sub-folders stay separate. Both
    separators are replaced, so a key made on Windows matches one made on a
    Mac.
    """
    p = Path(videoPath)
    try:
        rel = p.relative_to(Path(baseDir))
    except ValueError:
        rel = Path(p.name)
    return str(rel).replace("\\", "__").replace("/", "__")


def isVideo(path):
    return Path(str(path)).suffix.lower() in VIDEO_EXTENSIONS


# ---------------------------------------------------------------------------
# Frame rate
# ---------------------------------------------------------------------------
def probeVideo(path):
    """Read the frame rate of a recording without analysing it.

    Returns a dict with the frame rate, the number of frames, the length in
    seconds, and - when the rate is not the one the tool was built for - a
    plain-language warning to show the clinician.
    """
    info = {"fps": None, "frames": None, "seconds": None,
            "warning": None, "fatal": None}
    try:
        cap = cv.VideoCapture(str(path))
        if not cap.isOpened():
            info["fatal"] = "this file cannot be opened as a video"
            return info
        fps = cap.get(cv.CAP_PROP_FPS)
        frames = cap.get(cv.CAP_PROP_FRAME_COUNT)
        cap.release()
    except Exception as e:
        info["fatal"] = f"this file cannot be read ({type(e).__name__})"
        return info

    if not fps or fps <= 0 or fps != fps:         # 0, negative or NaN
        info["warning"] = (f"the frame rate is not recorded in this file - "
                           f"it will be analysed as {ANALYSIS_FPS} fps, and "
                           f"the velocity will be wrong if it was not filmed "
                           f"at {ANALYSIS_FPS}")
        info["fps"] = float(ANALYSIS_FPS)
    else:
        info["fps"] = float(fps)
        if abs(fps - ANALYSIS_FPS) > 0.5:
            # The velocity itself does scale with the frame rate, so this is
            # NOT a simple multiplying error - measured on a synthetic 20 deg/s
            # signal the answer is within a couple of per cent from 24 fps to
            # 120 fps. What does not scale is the minimum length of a slow
            # phase: a run must last 8 samples below 45 fps, so the faster the
            # beat and the lower the frame rate, the more of them are thrown
            # away. That is the real failure, and it is silent.
            fastest = fps / 16.0
            if fps < ANALYSIS_FPS:
                info["warning"] = (
                    f"filmed at {fps:.0f} fps, below the {ANALYSIS_FPS} fps "
                    f"this tool was built for. A beat faster than about "
                    f"{fastest:.1f} per second cannot be measured at this "
                    f"frame rate and will be reported as no velocity at all. "
                    f"Re-record at {ANALYSIS_FPS} fps if you can")
            else:
                info["warning"] = (
                    f"filmed at {fps:.0f} fps, not the {ANALYSIS_FPS} fps this "
                    f"tool was built for. It will still be analysed, and the "
                    f"velocity does take the frame rate into account, but "
                    f"nothing has been validated at this rate - treat the "
                    f"number as indicative")

    if frames and frames > 0 and info["fps"]:
        info["frames"] = int(frames)
        info["seconds"] = float(frames) / info["fps"]
        if info["seconds"] < 10:
            extra = (f"only {info['seconds']:.0f} seconds long - at least 15 "
                     f"is needed for a reliable velocity")
            info["warning"] = (info["warning"] + "; " + extra
                               if info["warning"] else extra)
    return info


def fpsForAnalysis(probe):
    """The frame rate handed to the analysis. Never zero, never None."""
    if probe and probe.get("fps"):
        return int(round(probe["fps"]))
    return ANALYSIS_FPS


# ---------------------------------------------------------------------------
# Reading back what the passes wrote
# ---------------------------------------------------------------------------
def readTable(path):
    """A CSV as (header, rows). Empty when it is not there."""
    p = Path(path)
    if not p.exists():
        return [], []
    with open(p, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return [], []
    return rows[0], [r for r in rows[1:] if r]


def column(header, row, name, default=""):
    """One field by column name, so adding columns never breaks a reader."""
    try:
        return row[header.index(name)]
    except (ValueError, IndexError):
        return default


def getDir(file):
    """The direction the first pass stored for this recording."""
    header, rows = readTable(Path(choosenDirectory) / "nystagmus_analysis.csv")
    target = Path(file).with_suffix("").name
    for row in rows:
        if videoKey(row[0], choosenDirectory) == target:
            return column(header, row, "dir", row[-1])
    return "error"


def getFps(file):
    """The frame rate the first pass recorded for this recording."""
    header, rows = readTable(Path(choosenDirectory) / "nystagmus_analysis.csv")
    target = Path(file).with_suffix("").name
    for row in rows:
        if videoKey(row[0], choosenDirectory) == target:
            try:
                return int(round(float(column(header, row, "fps",
                                              ANALYSIS_FPS))))
            except (TypeError, ValueError):
                return ANALYSIS_FPS
    return ANALYSIS_FPS


SPV_HEADER = ["file", "dir", "SPV", "fps", "directionChosenBy", "warning"]


def spvForOneFile(csv_file, direction=None, chosenBy="automatically", fps=None):
    """Velocity of one tracked recording. Returns (row, error or None).

    `direction` overrides the one the first pass found; everything else is
    exactly what the automatic pass does.
    """
    eye_tracking.resetBuffers()

    dirToUse = direction or getDir(csv_file)
    fpsToUse = fps if fps is not None else getFps(csv_file)
    warn = "" if fpsToUse == ANALYSIS_FPS else f"analysed at {fpsToUse} fps"

    if dirToUse in ("error", "Error", "ERROR", "", "not found"):
        return [csv_file.name, dirToUse or "error", "", fpsToUse, "", warn], None

    try:
        spv = eye_tracking.startSPVAnalysis(
            str(csv_file), show=False, dir=dirToUse,
            nameOfFile=csv_file.stem, FPS=fpsToUse,
            savePlot=SAVE_SPV_PLOTS,
            output_dir=Path(choosenDirectory) / "spv_plots",
        )
        return [csv_file.name, dirToUse, spv, fpsToUse, chosenBy, warn], None
    except Exception as e:
        return ([csv_file.name, dirToUse, "ERROR", fpsToUse, chosenBy, warn],
                f"{csv_file.name}: {type(e).__name__}: {e}")


def spvProcessing(csv_files, on_progress, on_done):
    errors = []
    done = 0
    csv_output_path = Path(choosenDirectory) / "SPV.csv"
    try:
        with open(csv_output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(SPV_HEADER)
            for csv_file in csv_files:
                row, err = spvForOneFile(csv_file)
                writer.writerow(row)
                done += 1
                if err:
                    errors.append(err)
                    say(f"  [{done}/{len(csv_files)}] {row[0]}  ->  could not be "
                        f"measured ({err})")
                elif row[2] == "":
                    say(f"  [{done}/{len(csv_files)}] {row[0]}  ->  no direction "
                        f"found, so no velocity")
                else:
                    say(f"  [{done}/{len(csv_files)}] {row[0]}  ->  "
                        f"{directionLabel(row[1])}, "
                        f"{row[2]} degrees per second")
                on_progress(done, len(csv_files))
    except Exception as e:
        errors.append(f"{type(e).__name__}: {e}")

    logStep("velocity pass finished")
    banner("Step 3 finished")
    say(f"Velocities written to:  {csv_output_path}")
    say("")
    say("Now press \"4. look at the results\" to see the traces, and to change")
    say("a direction the program got wrong.")
    say("")
    on_done(len(csv_files) - len(errors), errors)


# ---------------------------------------------------------------------------
# The results window
# ---------------------------------------------------------------------------
def readResultRows():
    """One entry per recording, from whichever pass has run.

    Each entry: dict(name, direction, spv, fps, chosenBy, warning).
    """
    header, rows = readTable(Path(choosenDirectory) / "SPV.csv")
    if rows:
        return [{"name": r[0],
                 "direction": column(header, r, "dir", ""),
                 "spv": column(header, r, "SPV", ""),
                 "fps": column(header, r, "fps", ""),
                 "chosenBy": column(header, r, "directionChosenBy", ""),
                 "warning": column(header, r, "warning", "")}
                for r in rows], True

    header, rows = readTable(Path(choosenDirectory) / "nystagmus_analysis.csv")
    if rows:
        return [{"name": videoKey(r[0], choosenDirectory) + ".csv",
                 "direction": column(header, r, "dir", r[-1]),
                 "spv": "",
                 "fps": column(header, r, "fps", ""),
                 "chosenBy": "",
                 "warning": ""}
                for r in rows], False

    return [], False


def showResults():
    """Every recording, its traces, and the chance to correct the direction."""
    rows, _ = readResultRows()
    if not rows:
        messagebox.showinfo(
            "Nothing to show yet",
            "No recording has been tracked yet.\n\n"
            "Choose the recordings, then press \"2. track the eyes\".")
        return

    tracesDir = Path(choosenDirectory) / "traces"
    spvDir = Path(choosenDirectory) / "spv_plots"

    win = tk.Toplevel(root)
    win.title("Results")
    win.geometry("1320x880")
    win.minsize(1000, 700)
    win._images = []
    view = tk.StringVar(value="trace")
    chosenDir = tk.StringVar(value="")
    busy = {"on": False}

    # ---- the list of recordings -------------------------------------------
    left = ttk.Frame(win, padding=(10, 10, 6, 10))
    left.pack(side="left", fill="y")

    ttk.Label(left, text="Recordings",
              font=uiFont(2, bold=True)).pack(anchor="w")
    ttk.Label(left, foreground="#666666",
              text="click one to see its traces").pack(anchor="w", pady=(0, 6))

    cols = ("rec", "dir", "spv")
    table = ttk.Treeview(left, columns=cols, show="headings", height=30,
                         selectmode="browse")
    table.heading("rec", text="recording")
    table.heading("dir", text="direction")
    table.heading("spv", text="deg/s")
    table.column("rec", width=250, anchor="w")
    table.column("dir", width=95, anchor="center")
    table.column("spv", width=70, anchor="e")
    table.pack(fill="y", expand=True)
    table.tag_configure("warn", foreground="#b25000")
    table.tag_configure("none", foreground="#888888")

    def fillTable(select=None):
        table.delete(*table.get_children())
        for i, r in enumerate(rows):
            name = r["name"]
            shown = ("..." + name[-30:]) if len(name) > 33 else name
            d = r["direction"]
            label = directionLabel(d)
            if r["chosenBy"] == "the operator":
                label += " *"
            tags = ()
            if d in ("", "error", "Error", "ERROR", "not found"):
                tags = ("none",)
            elif r["warning"]:
                tags = ("warn",)
            table.insert("", "end", iid=str(i),
                         values=(shown, label, r["spv"] or "-"), tags=tags)
        if select is not None:
            table.selection_set(str(select))
            table.see(str(select))

    ttk.Label(left, foreground="#666666", font=uiFont(-1),
              text="* direction chosen by the operator").pack(anchor="w",
                                                              pady=(6, 0))

    # ---- the picture ------------------------------------------------------
    right = ttk.Frame(win, padding=(6, 10, 10, 10))
    right.pack(side="left", fill="both", expand=True)

    chooser = ttk.Frame(right)
    chooser.pack(anchor="w", pady=(0, 4))
    ttk.Label(chooser, text="Show:  ").pack(side="left")
    ttk.Radiobutton(chooser, text="the eye position (both directions)",
                    value="trace", variable=view,
                    command=lambda: onSelect()).pack(side="left")
    ttk.Radiobutton(chooser, text="how the velocity was measured",
                    value="spv", variable=view,
                    command=lambda: onSelect()).pack(side="left", padx=(12, 0))

    caption = ttk.Label(right, text="", font=uiFont(1, bold=True))
    caption.pack(anchor="w")
    warning = ttk.Label(right, text="", foreground="#b25000",
                        wraplength=940, justify="left")
    warning.pack(anchor="w")

    picture = ttk.Label(right, text="", anchor="nw", justify="left")
    picture.pack(fill="both", expand=True, pady=(4, 4))

    footer = ttk.Label(right, text="", foreground="#555555",
                       wraplength=940, justify="left")
    footer.pack(anchor="w", fill="x")

    # ---- the override -----------------------------------------------------
    box = ttk.LabelFrame(right, text=" If the direction is wrong ",
                         padding=(10, 6, 10, 8))
    box.pack(fill="x", pady=(8, 0))

    autoLine = ttk.Label(box, text="", justify="left")
    autoLine.pack(anchor="w")

    pick = ttk.Frame(box)
    pick.pack(anchor="w", pady=(6, 2))
    ttk.Label(pick, text="measure on:  ").pack(side="left")
    for code in ("U", "D", "L", "R"):
        ttk.Radiobutton(pick, text=DIRECTION_NAMES[code], value=code,
                        variable=chosenDir).pack(side="left", padx=(0, 10))

    applyRow = ttk.Frame(box)
    applyRow.pack(anchor="w", pady=(4, 0))
    applyButton = ttk.Button(applyRow, text="measure the velocity again",
                             command=lambda: applyOverride())
    applyButton.pack(side="left")
    applyNote = ttk.Label(applyRow, text="", foreground="#555555")
    applyNote.pack(side="left", padx=(10, 0))

    explain = ttk.Label(box, foreground="#666666", wraplength=880,
                        justify="left", font=uiFont(-1),
                        text="Up and down give the same velocity, and so do "
                             "left and right: what changes the number is which "
                             "axis is measured, and the letter records which "
                             "way the eye beats. The picture above is the "
                             "evidence - pick the axis the sawtooth is on.")
    explain.pack(anchor="w", pady=(6, 0))

    # ---- behaviour --------------------------------------------------------
    def currentIndex():
        sel = table.selection()
        return int(sel[0]) if sel else None

    def panelSize():
        """How much room the picture has. Falls back before the first layout."""
        w = picture.winfo_width()
        h = picture.winfo_height()
        if w < 400:
            w = max(400, win.winfo_width() - 420)
        if h < 300:
            h = max(300, win.winfo_height() - 420)
        return w, h

    def showPicture(path):
        w, h = panelSize()
        if _PIL:
            # scale to the room available, in both directions. Tk's own
            # PhotoImage can only shrink by a whole factor, which leaves a
            # 1820 px figure at a third of the panel width.
            im = _PIL.Image.open(str(path))
            im.load()
            factor = min(w / im.width, h / im.height, 1.0)
            if factor < 1.0:
                im = im.resize((max(1, int(im.width * factor)),
                                max(1, int(im.height * factor))),
                               _PIL.Image.LANCZOS)
            img = _PILTK.PhotoImage(im)
        else:
            img = tk.PhotoImage(file=str(path))
            shrink = 1
            while (img.width() // shrink > w) or (img.height() // shrink > h):
                shrink += 1
            if shrink > 1:
                img = img.subsample(shrink, shrink)
        win._images = [img]
        picture.config(image=img, text="")

    def onSelect(_event=None):
        i = currentIndex()
        if i is None:
            return
        r = rows[i]
        stem = Path(r["name"]).with_suffix("").name

        if view.get() == "trace":
            found = sorted(tracesDir.glob(f"{stem}_trace.png")) if tracesDir.exists() else []
            footer.config(text="Eye position in degrees, after the iris "
                               "calibration. Upper panel: horizontal, positive "
                               "to the right of the image. Lower panel: "
                               "vertical, positive is up for the patient. A "
                               "nystagmus is a sawtooth - slow slide, fast "
                               "flick back.")
            missing = ("There is no trace picture for this recording.\n\n"
                       "It is written while the eyes are tracked, so either no "
                       "face was found\nin this recording, or it was analysed "
                       "before this feature existed.\nTrack it again.")
        else:
            found = sorted(spvDir.glob(f"{stem}_*_spv.png")) if spvDir.exists() else []
            footer.config(text="Green: the slow drift, which is what the "
                               "velocity is measured on. Grey: the fast flick "
                               "back, ignored. Red: discarded as an outlier. "
                               "The dashed lines are the stretches actually "
                               "measured.")
            missing = ("There is no velocity picture for this recording.\n\n"
                       "The velocity is only measured once a direction is "
                       "known.\nPick the axis below and press \"measure the "
                       "velocity again\".")

        head = Path(r["name"]).with_suffix("").name
        if r["direction"] in ("", "error", "Error", "ERROR", "not found"):
            head += "    -    no direction found"
        else:
            head += (f"    -    {directionLabel(r['direction'])}"
                     f" ({DIRECTION_AXIS.get(r['direction'], '?')})")
            if r["spv"]:
                head += f"    -    {r['spv']} degrees per second"
        caption.config(text=head)
        warning.config(text=("WARNING: " + r["warning"]) if r["warning"] else "")

        if r["chosenBy"] == "the operator":
            autoLine.config(text="The direction below was chosen by hand, not "
                                 "by the program.")
        elif r["direction"] in ("", "error", "Error", "ERROR", "not found"):
            autoLine.config(text="The program could not decide on a direction. "
                                 "Look at the picture: if there is a sawtooth, "
                                 "pick its axis yourself.")
        else:
            autoLine.config(
                text=f"The program chose "
                     f"{directionLabel(r['direction'])} "
                     f"({DIRECTION_AXIS.get(r['direction'], '?')}).")

        d = r["direction"] if r["direction"] in DIRECTION_NAMES else ""
        chosenDir.set(d)
        applyNote.config(text="")

        if not found:
            win._images = []
            picture.config(image="", text=missing)
            return
        try:
            showPicture(found[0])
        except Exception as e:
            win._images = []
            picture.config(image="", text=f"The picture could not be shown:\n{e}")

    def writeSpvCsv():
        out = Path(choosenDirectory) / "SPV.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(SPV_HEADER)
            for r in rows:
                w.writerow([r["name"], r["direction"], r["spv"], r["fps"],
                            r["chosenBy"], r["warning"]])

    def applyOverride():
        if busy["on"]:
            return
        i = currentIndex()
        if i is None:
            return
        d = chosenDir.get()
        if d not in DIRECTION_NAMES:
            applyNote.config(text="pick one of the four first")
            return

        r = rows[i]
        csv_file = Path(choosenDirectory) / "translated" / r["name"]
        if not csv_file.exists():
            applyNote.config(text="the tracking data for this recording is gone")
            return

        busy["on"] = True
        applyButton.config(state="disabled")
        applyNote.config(text="measuring ...")
        banner(f"Measuring {r['name']} again, as "
               f"{DIRECTION_NAMES[d]} ({DIRECTION_AXIS[d]})")

        def work():
            try:
                fps = int(float(r["fps"])) if r["fps"] else getFps(csv_file)
            except (TypeError, ValueError):
                fps = ANALYSIS_FPS
            row, err = spvForOneFile(csv_file, direction=d,
                                     chosenBy="the operator", fps=fps)

            def finish():
                busy["on"] = False
                applyButton.config(state="normal")
                if err:
                    applyNote.config(text="it could not be measured - see the log")
                    say(f"  could not be measured: {err}")
                else:
                    rows[i].update(direction=row[1], spv=row[2], fps=row[3],
                                   chosenBy=row[4], warning=row[5])
                    writeSpvCsv()
                    applyNote.config(text="done, and saved to SPV.csv")
                    say(f"  {row[0]}  ->  {directionLabel(row[1])}, "
                        f"{row[2]} degrees per second  (chosen by the operator)")
                    say("")
                    fillTable(select=i)
                    view.set("spv")
                    onSelect()
            postToUI(finish)

        threading.Thread(target=work, daemon=True).start()

    def onResize(event):
        """Redraw the picture at the new size, once the dragging has stopped."""
        if event.widget is not win:
            return
        # wrap against the panel the text actually sits in, not the window:
        # the list on the left takes a fixed slice of the width
        wrap = max(400, right.winfo_width() - 24)
        footer.config(wraplength=wrap)
        warning.config(wraplength=wrap)
        explain.config(wraplength=wrap - 40)
        if getattr(win, "_resizeJob", None):
            win.after_cancel(win._resizeJob)
        win._resizeJob = win.after(250, onSelect)

    table.bind("<<TreeviewSelect>>", onSelect)
    win.bind("<Configure>", onResize)

    # lay the window out before the first picture is measured, otherwise the
    # panel reports a width of 1 and everything is shrunk to nothing
    win.update_idletasks()
    wrap = max(400, right.winfo_width() - 24)
    footer.config(wraplength=wrap)
    warning.config(wraplength=wrap)
    explain.config(wraplength=wrap - 40)
    fillTable(select=0)
    onSelect()


def viewResults():
    if not choosenDirectory:
        setStatus("Choose some recordings first.")
        return
    try:
        logStep("opening the results window")
        showResults()
    except Exception as e:
        say(f"(the results window could not be opened: {e})")


# ---------------------------------------------------------------------------
# Pass 2: the velocity
# ---------------------------------------------------------------------------
def startSPV():
    translated = Path(choosenDirectory) / "translated"
    csv_files = sorted(f for f in translated.rglob("*.csv") if f.is_file())
    if not csv_files:
        setStatus("No tracking data found - run step 2 first.")
        return

    progress_bar["maximum"] = len(csv_files)
    progress_bar["value"] = 0
    setBusy(True)
    setStepState(3, "running")
    setStatus(f"Measuring the velocity in {len(csv_files)} recording(s)...")
    logReset()
    banner(f"Step 3 - measuring the velocity in {len(csv_files)} recording(s)")
    say("This is quick: a few seconds each.")
    say("")

    def on_progress(done, total_):
        postToUI(update_progressBar, done, total_)

    def on_done(ok, errs):
        def _finish():
            try:
                setStepState(3, "done")
                txt = f"Velocity measured in {ok} of {len(csv_files)} recordings."
                if errs:
                    txt += f"  {len(errs)} could not be measured."
                    for e in errs:
                        say(f"  {e}")
                setStatus(txt)
            finally:
                setBusy(False)
            try:
                logStep("opening the results window")
                showResults()
                logStep("ready")
            except Exception as e:
                say(f"(the results window could not be opened: {e})")
        postToUI(_finish)

    threading.Thread(target=spvProcessing,
                     args=(csv_files, on_progress, on_done),
                     daemon=True).start()


# ---------------------------------------------------------------------------
# Pass 1: the tracking
# ---------------------------------------------------------------------------
_workerPreviewQueue = None


def initWorker(q):
    global _workerPreviewQueue
    _workerPreviewQueue = q


def explainFailure(exc, frames, fps):
    """Turn what the arithmetic complained about into something actionable.

    A clinician cannot do anything with "invalid number of data points (0)".
    They can do something about "the recording is too short".
    """
    if not frames:
        return ("no face could be found in this recording - check the lighting "
                "and that the whole face is towards the camera")

    seconds = frames / float(fps or ANALYSIS_FPS)
    trimmed = seconds - (eye_tracking.SPV_TRIM_HEAD_S +
                         eye_tracking.SPV_TRIM_TAIL_S)
    if trimmed <= 1.0:
        return (f"this recording is too short: {seconds:.0f} seconds, and the "
                f"first {eye_tracking.SPV_TRIM_HEAD_S} and last "
                f"{eye_tracking.SPV_TRIM_TAIL_S} are always discarded. "
                f"Record at least 15 seconds")

    text = str(exc)
    if "data points" in text or "m > k must hold" in text:
        return (f"there is not enough usable tracking in this recording "
                f"({seconds:.0f} seconds filmed). The face was probably lost "
                f"for long stretches - look at the copy in tracked/")
    return f"{type(exc).__name__}: {exc}"


def process_file(file: Path, choosenDirectory, fps):
    """One recording, in a worker process. The analysis itself is untouched."""
    previewQueue = _workerPreviewQueue
    try:
        # startDirTracking empties every one of the tracking lists itself, the
        # four iris-calibration ones included. Nothing is cleared here: a
        # partial reset in this spot is exactly what let one recording's iris
        # size leak into the next one's calibration.
        freqRX, freqRY, freqLX, freqLY, directionResult = eye_tracking.startDirTracking(
            file, show=False, fromVideo=True, SAMPLE_RATE=fps,
            destinationDir=Path(choosenDirectory) / "translated",
            outputName=videoKey(file, choosenDirectory),
            previewQueue=previewQueue,
            annotatedPath=(Path(choosenDirectory) / "tracked" /
                           (videoKey(file, choosenDirectory) + ".mp4")
                           if SAVE_TRACKED_VIDEO else None),
        )

        if SAVE_DIRECTION_TRACES:
            try:
                eye_tracking.saveDirectionTraces(
                    Path(choosenDirectory) / "traces",
                    videoKey(file, choosenDirectory), fps,
                    direction=directionResult)
            except Exception as e:
                print(f"  (the trace picture failed for {Path(file).name}: {e})",
                      flush=True)

        data = [
            file, fps,
            round(freqRX[1], 2), round(freqRX[0], 0),
            round(freqRY[1], 2), round(freqRY[0], 0),
            round(freqLX[1], 2), round(freqLX[0], 0),
            round(freqLY[1], 2), round(freqLY[0], 0),
            directionResult,
        ]
        return (data, directionResult != "Error", None)

    except Exception as e:
        err_msg = explainFailure(e, len(eye_tracking.rightEye), fps)
        if eye_tracking.rightEye:
            # the tracking worked, so the trace is still worth having: this is
            # exactly the recording someone needs to look at
            if SAVE_DIRECTION_TRACES:
                try:
                    eye_tracking.saveDirectionTraces(
                        Path(choosenDirectory) / "traces",
                        videoKey(file, choosenDirectory), fps,
                        direction="not found")
                except Exception:
                    pass
        data = [str(file), fps, err_msg, "", "", "", "", "", "", "", "ERROR"]
        return (data, False, err_msg)


TRACK_HEADER = ["file", "fps",
                "rightEyeXFreq", "rightEyeXPower", "rightEyeYFreq", "rightEyeYPower",
                "leftEyeXFreq", "leftEyeXPower", "leftEyeYFreq", "leftEyeYPower",
                "dir"]


def processing(all_files, fpsByFile, csv_output_path, max_workers,
               on_progress, on_done, choosenDirectory, wantPreview=False):
    previewQueue = openPreviewChannel() if wantPreview else None
    num_of_files = len(all_files)
    found = 0
    notFound = 0
    errors = []

    try:
        with open(csv_output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(TRACK_HEADER)

            logStep(f"starting {max_workers} worker process(es) "
                    f"(each one loads mediapipe, which takes a few seconds)")
            with concurrent.futures.ProcessPoolExecutor(
                    max_workers=max_workers,
                    initializer=initWorker,
                    initargs=(previewQueue,)) as executor:
                futures = {executor.submit(process_file, p, choosenDirectory,
                                           fpsByFile.get(str(p), ANALYSIS_FPS)): p
                           for p in all_files}
                logStep("workers started, tracking under way")
                done_count = 0
                for fut in concurrent.futures.as_completed(futures):
                    data, correct, err = fut.result()
                    writer.writerow(data)

                    if err:
                        errors.append((futures[fut].name, err))
                        notFound += 1
                    else:
                        found += 1 if correct else 0
                        notFound += 0 if correct else 1

                    done_count += 1
                    name = Path(str(data[0])).name
                    if err:
                        say(f"  [{done_count}/{num_of_files}] {name}  ->  {err}")
                    elif correct:
                        say(f"  [{done_count}/{num_of_files}] {name}  ->  "
                            f"{directionLabel(data[-1])}")
                    else:
                        say(f"  [{done_count}/{num_of_files}] {name}  ->  "
                            f"no clear direction (the trace is still saved)")
                    on_progress(done_count, num_of_files)

    except Exception as e:
        errors.append(("__the analysis itself__", f"{type(e).__name__}: {e}"))

    logStep("all recordings processed, closing the preview channel")
    closePreviewChannel()
    banner("Step 2 finished")
    say(f"A direction was found in {found} of {num_of_files} recording(s).")
    say(f"Everything was written next to the recordings, in:")
    say(f"    {choosenDirectory}")
    say("")
    say("  traces/      the eye position of every recording, both directions")
    say("  tracked/     your recordings with the tracking drawn on them")
    say("  translated/  the raw tracking, one row per frame")
    say("")
    say("Press \"4. look at the results\" to see the traces now, or")
    say("\"3. measure the velocity\" to carry on.")
    say("")
    on_done(found, notFound, errors)


# ---------------------------------------------------------------------------
# Choosing the recordings
# ---------------------------------------------------------------------------
def commonBase(files):
    """Where the results go when the recordings were picked one by one."""
    parents = [str(Path(f).parent) for f in files]
    try:
        base = os.path.commonpath(parents)
    except ValueError:
        base = parents[0]
    if not os.path.isdir(base) or not os.access(base, os.W_OK):
        base = parents[0]
    return base


def chooseFiles():
    picked = filedialog.askopenfilenames(
        title="Choose one or more recordings",
        filetypes=[("Video files",
                    "*.mp4 *.MP4 *.mov *.MOV *.m4v *.avi *.mkv *.wmv *.flv "
                    "*.webm *.mpeg *.mpg"),
                   ("All files", "*.*")])
    if not picked:
        return
    files = [Path(f) for f in picked if isVideo(f)]
    if not files:
        setStatus("None of the files you chose is a video.")
        return
    if len(files) < len(picked):
        say(f"({len(picked) - len(files)} of the chosen files are not videos "
            f"and were ignored)")
    acceptFiles(files, commonBase(files), "chosen one by one")


def chooseDir():
    folder = filedialog.askdirectory(title="Choose a folder of recordings")
    if not folder:
        return
    files = sorted(f for f in Path(folder).rglob("*")
                   if f.is_file() and isVideo(f))
    if not files:
        setStatus(f"There are no videos in:\n{folder}")
        return
    acceptFiles(files, folder, "found in the folder")


def acceptFiles(files, baseDir, how):
    """Show what was chosen and its frame rate, before anything is analysed."""
    global choosenDirectory, pendingFiles
    choosenDirectory = str(baseDir)

    logReset()
    banner(f"Step 1 - {len(files)} recording(s) {how}")
    setStatus(f"Reading the frame rate of {len(files)} recording(s)...")
    root.update_idletasks()

    pendingFiles = []
    bad = 0
    warned = 0
    for f in files:
        info = probeVideo(f)
        if info["fatal"]:
            bad += 1
        elif info["warning"]:
            warned += 1
        pendingFiles.append((f, info))

    file_table.delete(*file_table.get_children())
    for i, (f, info) in enumerate(pendingFiles):
        try:
            shown = str(Path(f).relative_to(choosenDirectory))
        except ValueError:
            shown = Path(f).name
        if info["fatal"]:
            rate, note, tag = "-", info["fatal"], "bad"
        elif info["warning"]:
            rate = f"{info['fps']:.0f}"
            note, tag = info["warning"], "warn"
        else:
            rate = f"{info['fps']:.0f}"
            length = f"{info['seconds']:.0f} s" if info["seconds"] else ""
            note, tag = f"ready  {length}".strip(), "ok"
        file_table.insert("", "end", iid=str(i), values=(shown, rate, note),
                          tags=(tag,))
        say(f"  {shown}   {rate} fps   {note}")

    say("")
    say(f"Results will be written next to the recordings, in:")
    say(f"    {choosenDirectory}")
    say("")

    setStepState(1, "done")
    setStepState(2, "todo")
    setStepState(3, "todo")

    msg = f"{len(pendingFiles)} recording(s) ready."
    if warned:
        msg += f"  {warned} with a warning - read the list."
    if bad:
        msg += f"  {bad} cannot be opened and will be skipped."
    setStatus(msg)
    track_button.config(state="normal")
    view_results_button.config(state="normal")

    if warned:
        messagebox.showwarning(
            "Check the frame rate",
            f"{warned} of the {len(pendingFiles)} recordings were not filmed "
            f"at {ANALYSIS_FPS} frames per second, which is what this tool was "
            f"built and validated for.\n\n"
            f"Below {ANALYSIS_FPS} fps this matters: a slow phase has to last "
            f"a fixed number of frames to be counted, so at a lower rate a "
            f"fast nystagmus is quietly dropped and comes back as no velocity "
            f"at all. Above {ANALYSIS_FPS} fps the velocity is still computed "
            f"correctly, but nothing has been checked at that rate.\n\n"
            f"They will all still be analysed. Each one is marked in the list "
            f"and in SPV.csv, so you can tell them apart later.")


def startTracking():
    """Step 2. Everything was chosen and checked in step 1."""
    files = [f for f, info in pendingFiles if not info["fatal"]]
    if not files:
        setStatus("Nothing to analyse - choose some recordings first.")
        return

    fpsByFile = {str(f): fpsForAnalysis(info) for f, info in pendingFiles}
    total = len(files)

    logReset()
    banner(f"Step 2 - tracking the eyes in {total} recording(s)")
    say("Expect roughly one to three minutes of computing per minute of video.")
    say("You can use the computer for other things meanwhile; do not close")
    say("this window and do not let the machine go to sleep.")
    say("")

    csv_output_path = Path(choosenDirectory) / "nystagmus_analysis.csv"
    max_workers = max(1, multiprocessing.cpu_count() // 2)

    if SHOW_LIVE_PREVIEW:
        startPreviewPump()

    progress_bar["maximum"] = total
    progress_bar["value"] = 0
    setBusy(True)
    setStepState(2, "running")
    setStatus(f"Tracking {total} recording(s).\nResults go to {choosenDirectory}")

    def on_progress(done, total_):
        postToUI(update_progressBar, done, total_)

    def on_done(ok, fail, errs):
        def _finish():
            # whatever happens while tidying up, the buttons must come back:
            # being left with a dead window is the worst possible outcome
            logStep("tidying up in the window")
            try:
                stopPreview("tracking finished"
                            + (" - annotated copies are in tracked/"
                               if SAVE_TRACKED_VIDEO else ""))
                setStepState(2, "done")
                txt = (f"Direction found in {ok} of {ok + fail} recording(s). "
                       f"Every recording has a trace to look at.")
                if errs:
                    txt += f"\n{len(errs)} could not be analysed at all."
                    for item in errs:
                        say(f"  {item[0]}: {item[1]}"
                            if isinstance(item, tuple) else f"  {item}")
                setStatus(txt)
            except Exception as e:
                say(f"(tidying up after the tracking failed: {e})")
            finally:
                setBusy(False)
                logStep("ready - look at the traces, or measure the velocity")
        postToUI(_finish)

    logStep(f"starting the analysis in the background "
            f"({max_workers} worker process(es))")
    threading.Thread(
        target=processing,
        args=(files, fpsByFile, csv_output_path, max_workers, on_progress,
              on_done, choosenDirectory, SHOW_LIVE_PREVIEW),
        daemon=True).start()


def update_progressBar(done, total):
    progress_bar["value"] = done


# ---------------------------------------------------------------------------
# Live preview of the tracking
# ---------------------------------------------------------------------------
# The worker processes push annotated frames, already scaled down and PNG
# encoded, into a shared queue. The window drains it a few times a second and
# shows the most recent frame. Frames are dropped rather than queued up: this
# is a progress indicator, not a video player.

_previewQueue = None
_previewFrames = queue_module.Queue(maxsize=3)
_previewDrain = None
_previewStop = None
_previewImage = None
_previewPumpId = None


# ---------------------------------------------------------------------------
# Talking to the window from a background thread
# ---------------------------------------------------------------------------
# Tkinter is not thread-safe. root.after() called from another thread does get
# queued, but on macOS it does not wake the event loop, so the callback can sit
# there for ever and the window looks frozen. Everything a background thread
# wants the window to do therefore goes into this plain queue, and one callback
# owned by the GUI thread drains it. Never add a root.after() call outside the
# main thread.

_uiEvents = queue_module.Queue()


def postToUI(fn, *args):
    """Ask the GUI thread to run fn(*args). Safe from any thread."""
    _uiEvents.put((fn, args))


def uiPoller():
    while True:
        try:
            fn, args = _uiEvents.get_nowait()
        except queue_module.Empty:
            break
        except Exception:
            break
        try:
            fn(*args)
        except Exception as e:
            say(f"(a window update failed: {type(e).__name__}: {e})")
    root.after(100, uiPoller)


_uiBeat = {"last": 0.0, "worst": 0.0}


def uiWatchdog():
    """Notice when the window stops responding, and say so in the log."""
    now = time.time()
    if _uiBeat["last"]:
        gap = now - _uiBeat["last"]
        if gap > 1.0 and gap > _uiBeat["worst"]:
            _uiBeat["worst"] = gap
            logStep(f"WARNING: the window was blocked for {gap:.1f}s "
                    f"(it should never exceed a fraction of a second)")
    _uiBeat["last"] = now
    root.after(200, uiWatchdog)


def drainPreview(mpQueue, stopEvent):
    """Move frames off the cross-process queue, in a thread of our own."""
    while not stopEvent.is_set():
        try:
            item = mpQueue.get(timeout=0.3)
        except Exception:
            continue
        try:
            if _previewFrames.full():
                _previewFrames.get_nowait()
            _previewFrames.put_nowait(item)
        except Exception:
            pass


def pumpPreview():
    """Runs in the Tk thread. Only ever touches the plain queue."""
    global _previewImage, _previewPumpId

    latest = None
    try:
        while True:
            latest = _previewFrames.get_nowait()
    except queue_module.Empty:
        pass
    except Exception:
        latest = None

    if latest is not None:
        name, png, frameNo, frameTotal = latest
        try:
            _previewImage = tk.PhotoImage(data=base64.b64encode(png))
            preview_label.config(image=_previewImage, text="")
            if frameTotal:
                preview_caption.config(text=f"{name}   frame {frameNo} of {frameTotal}")
            else:
                preview_caption.config(text=f"{name}   frame {frameNo}")
        except Exception:
            pass
    _previewPumpId = root.after(120, pumpPreview)


def startPreviewPump():
    global _previewPumpId
    while not _previewFrames.empty():
        try:
            _previewFrames.get_nowait()
        except Exception:
            break
    if _previewPumpId is None:
        preview_caption.config(text="starting ...")
        _previewPumpId = root.after(120, pumpPreview)


def openPreviewChannel():
    """Worker-thread half: build the cross-process queue.

    Called from the background thread because starting a helper process
    re-imports this module, and mediapipe with it, which takes seconds.
    """
    global _previewQueue, _previewDrain, _previewStop
    try:
        logStep("opening the preview channel ...")
        _previewQueue = multiprocessing.Queue(maxsize=8)
        q = _previewQueue
        _previewStop = threading.Event()
        _previewDrain = threading.Thread(target=drainPreview,
                                         args=(q, _previewStop), daemon=True)
        _previewDrain.start()
        logStep("preview channel ready")
        return q
    except Exception as e:
        logStep(f"the live preview is unavailable ({e}) - carrying on without it")
        _previewQueue = None
        return None


def closePreviewChannel():
    """Worker-thread half: stop the drain thread and the queue."""
    global _previewQueue, _previewDrain, _previewStop
    if _previewStop is not None:
        _previewStop.set()
    if _previewDrain is not None:
        _previewDrain.join(timeout=2)
    _previewDrain = None
    _previewStop = None
    if _previewQueue is not None:
        try:
            _previewQueue.close()
            _previewQueue.cancel_join_thread()
        except Exception:
            pass
    _previewQueue = None


def stopPreview(message="done"):
    """Tk half: stop repainting. Touches nothing outside this process."""
    global _previewPumpId, _previewImage
    if _previewPumpId is not None:
        root.after_cancel(_previewPumpId)
        _previewPumpId = None
    _previewImage = None
    try:
        preview_label.config(image="", text="")
        preview_caption.config(text=message)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# The window
# ---------------------------------------------------------------------------
STEP_COLOUR = {"todo": "#b0b0b0", "running": "#1a6fb5", "done": "#1e7a35"}
_stepMarks = {}
_stepTitles = {}


def drawStepMark(canvas, state):
    """A dot that fills in as the step is done.

    Drawn rather than written: a tick or a filled circle typed as a character
    is not in every font on every system, and a missing glyph is worse than no
    mark at all.
    """
    canvas.delete("all")
    colour = STEP_COLOUR[state]
    if state == "todo":
        canvas.create_oval(4, 4, 20, 20, outline=colour, width=2)
    elif state == "running":
        canvas.create_oval(4, 4, 20, 20, outline=colour, width=2)
        canvas.create_oval(8, 8, 16, 16, fill=colour, outline=colour)
    else:
        canvas.create_oval(4, 4, 20, 20, fill=colour, outline=colour)
        canvas.create_line(8, 12, 11, 15, 17, 8, fill="white", width=2,
                           joinstyle="round", capstyle="round")


def setStepState(n, state):
    canvas = _stepMarks.get(n)
    if canvas is None:
        return
    drawStepMark(canvas, state)
    title = _stepTitles.get(n)
    if title is not None:
        title.config(foreground="#000000" if state != "todo" else "#555555")


def setStatus(text):
    status_label.config(text=text)


def setBusy(on):
    """One switch for every button, so none is ever left dead."""
    state = "disabled" if on else "normal"
    select_files_button.config(state=state)
    select_dir_button.config(state=state)
    view_results_button.config(state=state)
    track_button.config(state=state if pendingFiles else "disabled")
    spv_button.config(state="disabled" if on else
                      ("normal" if trackingDone() else "disabled"))


def trackingDone():
    return bool(choosenDirectory) and (Path(choosenDirectory) /
                                       "nystagmus_analysis.csv").exists()


def buildStep(parent, n, title, subtitle, grow=False):
    row = ttk.Frame(parent)
    row.pack(fill="x", pady=(12, 2))
    mark = tk.Canvas(row, width=24, height=24, highlightthickness=0,
                     bg=style.lookup("TFrame", "background") or "#ececec")
    mark.pack(side="left", anchor="n")
    drawStepMark(mark, "todo")
    text = ttk.Frame(row)
    text.pack(side="left", fill="x", expand=True, padx=(6, 0))
    head = ttk.Label(text, text=f"{n}. {title}", font=uiFont(2, bold=True),
                     foreground="#555555")
    head.pack(anchor="w")
    if subtitle:
        ttk.Label(text, text=subtitle, foreground="#6a6a6a",
                  font=uiFont(-1)).pack(anchor="w")
    _stepMarks[n] = mark
    _stepTitles[n] = head
    body = ttk.Frame(parent)
    body.pack(fill="both" if grow else "x", expand=grow, padx=(30, 0))
    return body


if __name__ == "__main__":
    multiprocessing.freeze_support()
    openLog()

    root = tk.Tk()
    root.title("Nystagmus analysis")
    root.geometry("1120x840")
    root.minsize(940, 720)

    style = ttk.Style()

    header = ttk.Frame(root, padding=(16, 12, 16, 0))
    header.pack(fill="x")
    ttk.Label(header, text="Nystagmus analysis",
              font=uiFont(6, bold=True)).pack(anchor="w")
    ttk.Label(header, foreground="#666666",
              text="Measures the direction of the beat and the slow-phase "
                   "velocity from a video of the eyes.  "
                   "Research tool - not a medical device.").pack(anchor="w")
    ttk.Separator(root).pack(fill="x", padx=16, pady=(10, 0))

    body = ttk.Frame(root)
    body.pack(fill="both", expand=True)

    # ---- left column: the steps -------------------------------------------
    steps = ttk.Frame(body, padding=(16, 4, 10, 10))
    steps.pack(side="left", fill="both", expand=True)

    s1 = buildStep(steps, 1, "choose the recordings",
                   "a folder is searched right through, sub-folders included")
    choose_row = ttk.Frame(s1)
    choose_row.pack(anchor="w", pady=(4, 0))
    select_files_button = ttk.Button(choose_row, text="single files...",
                                     width=18, command=chooseFiles)
    select_files_button.pack(side="left")
    select_dir_button = ttk.Button(choose_row, text="a whole folder...",
                                   width=18, command=chooseDir)
    select_dir_button.pack(side="left", padx=(8, 0))

    file_cols = ("rec", "fps", "note")
    file_table = ttk.Treeview(s1, columns=file_cols, show="headings", height=6)
    file_table.heading("rec", text="recording")
    file_table.heading("fps", text="fps")
    file_table.heading("note", text="frame rate and length")
    file_table.column("rec", width=230, anchor="w")
    file_table.column("fps", width=45, anchor="center")
    file_table.column("note", width=330, anchor="w")
    file_scroll = ttk.Scrollbar(s1, orient="vertical", command=file_table.yview)
    file_table.configure(yscrollcommand=file_scroll.set)
    file_scroll.pack(side="right", fill="y", pady=(8, 0))
    file_table.pack(fill="x", pady=(8, 0))
    file_table.tag_configure("warn", foreground="#b25000")
    file_table.tag_configure("bad", foreground="#b00020")
    file_table.tag_configure("ok", foreground="#1e7a35")

    s2 = buildStep(steps, 2, "track the eyes",
                   "the slow part: one to three minutes per minute of video")
    track_button = ttk.Button(s2, text="start the tracking", width=26,
                              command=startTracking)
    track_button.pack(anchor="w", pady=(4, 0))
    track_button.config(state="disabled")

    s3 = buildStep(steps, 3, "measure the velocity",
                   "a few seconds per recording")
    spv_button = ttk.Button(s3, text="measure the velocity", width=26,
                            command=startSPV)
    spv_button.pack(anchor="w", pady=(4, 0))
    spv_button.config(state="disabled")

    s4 = buildStep(steps, 4, "look at the results",
                   "the traces, and where the direction can be corrected")
    view_results_button = ttk.Button(s4, text="open the results...", width=26,
                                     command=viewResults)
    view_results_button.pack(anchor="w", pady=(4, 0))
    view_results_button.config(state="disabled")

    ttk.Frame(steps).pack(fill="both", expand=True)      # pushes the rest down

    progress_bar = ttk.Progressbar(steps, length=380, mode="determinate")
    progress_bar.pack(fill="x", pady=(18, 6))

    status_label = ttk.Label(steps, text="Start by choosing the recordings.",
                             wraplength=430, justify="left")
    status_label.pack(anchor="w")

    # ---- right column: the live preview ------------------------------------
    previewCol = ttk.Frame(body, padding=(10, 10, 16, 10))
    previewCol.pack(side="left", fill="both")
    ttk.Label(previewCol, text="What the tracker sees",
              font=uiFont(2, bold=True)).pack(anchor="w")
    ttk.Label(previewCol, foreground="#666666", wraplength=380, justify="left",
              text="Green: the iris.  Red: the fixed reference points.  "
                   "Yellow: the centre of the pupil, which every number is "
                   "measured from.").pack(anchor="w", pady=(0, 8))

    preview_label = tk.Label(previewCol, text="", width=380, height=300,
                             bg="#eaeaea", anchor="center")
    preview_label.pack()
    preview_label.pack_propagate(False)

    preview_caption = ttk.Label(previewCol, text="nothing running",
                                foreground="#555555", wraplength=380,
                                justify="left")
    preview_caption.pack(anchor="w", pady=(6, 0))

    d = appDataDir()
    if d is not None:
        ttk.Label(previewCol, foreground="#888888", wraplength=380,
                  justify="left", font=uiFont(-1),
                  text=f"A record of every run is kept in:\n{d / 'nystagmus.log'}"
                  ).pack(anchor="w", pady=(16, 0))

    banner("Nystagmus analysis")
    say(f"Running on {platform.system()} {platform.release()}, "
        f"Python {platform.python_version()}.")
    say(f"This tool is built for recordings at {ANALYSIS_FPS} frames per second.")
    say("")
    say("Leave this window open: it is where the progress is reported.")
    say("")

    uiPoller()
    uiWatchdog()
    root.mainloop()
