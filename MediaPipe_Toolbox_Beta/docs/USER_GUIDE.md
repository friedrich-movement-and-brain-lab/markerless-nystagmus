# Nystagmus Analysis — User Guide

A program that measures eye movements from ordinary video recordings.

You give it a folder of videos of a patient's eyes. It looks at every frame,
follows both pupils, and tells you two things for each recording:

1. **the direction of the nystagmus** — up, down, left or right
2. **the slow-phase velocity (SPV)** — how fast the eyes drift, in degrees per second

It runs on **Windows and on macOS**. There is nothing to install and no
settings to configure: the program sets itself up the first time it is
started.

It is a **research tool**. It has not been validated as a medical device and
must not be used on its own to make a clinical decision.

---

## Contents

- [Part 1 — Setting the program up](#part-1--setting-the-program-up)
- [Part 2 — Recording and preparing the videos](#part-2--recording-and-preparing-the-videos)
- [Part 3 — The frame rate, and why it matters](#part-3--the-frame-rate-and-why-it-matters)
- [Part 4 — Running the analysis](#part-4--running-the-analysis)
- [Part 5 — Reading the results](#part-5--reading-the-results)
- [Part 6 — Troubleshooting](#part-6--troubleshooting)
- [Appendix A — What the program actually measures](#appendix-a--what-the-program-actually-measures)
- [Appendix B — Notes for technical support](#appendix-b--notes-for-technical-support)

---

# Part 1 — Setting the program up

## 1.1 What you need

| Requirement | Details |
|---|---|
| **Computer** | A **Mac** with macOS 12 (Monterey) or newer, **or** a **Windows** PC with Windows 10 or newer |
| **Processor** | Any Mac. On Windows, a normal Intel or AMD processor — *not* a Windows-on-ARM machine (see below) |
| **Disk space** | About 3 GB free |
| **Internet** | Needed **once only**, the first time you start it |
| **Time** | 5–15 minutes, once only |
| **Password** | Not needed — nothing is installed system-wide |

> **Windows on ARM is not supported.** A few recent laptops (Surface Pro X,
> Snapdragon-based machines) use an ARM processor. The eye-tracking library
> MediaPipe is not published for those, so the program cannot run there. It
> will say so clearly and stop. Any ordinary PC, or any Mac, is fine.

> **How do I check my version?**
> *Mac:* the  menu → **About This Mac**.
> *Windows:* press the Windows key, type `winver`, press Return.

## 1.2 Which file you were sent

There are two archives. You only need the one for your computer:

| Your computer | The file |
|---|---|
| Mac | **Nystagmus-macOS.zip** |
| Windows PC | **Nystagmus-Windows.zip** |

Unzip it first — do not try to start anything from inside the zip.

*Mac:* double-click the zip; a folder appears next to it.
*Windows:* right-click the zip → **Extract All...** → **Extract**.

Inside you will find

- **start-nystagmus.sh** (Mac) or **start-nystagmus.bat** (Windows) — the file
  that starts the program
- **program/** — the program itself; do not open it or take anything out
- **User Guide.pdf** — this document
- **READ ME FIRST.txt** — a one-page summary

Move the whole folder wherever you like — the Desktop and the Documents folder
are both fine. There is nothing to install.

> **Keep the folder together.** The starter file and the `program` folder must
> stay side by side. If you move one without the other, nothing will work.

## 1.3 Starting the program — Windows

**Double-click `start-nystagmus.bat`.**

Windows may show a blue box, *"Windows protected your PC"*. This appears
because the file arrived from the internet, not because there is anything
wrong with it. Click **More info**, then **Run anyway**.

To stop the box appearing at all: right-click `start-nystagmus.bat` →
**Properties** → tick **Unblock** at the bottom → **OK**. Then double-click as
normal.

A black window opens and the program starts inside it. Leave that window open
while you work: it is where the progress is reported. To stop, close the
program's own window.

## 1.4 Starting the program — Mac

The program is started from the **Terminal**: a plain window where you paste a
single word. You do not need to understand it, and you cannot break anything —
the only thing you will ever type is the word `bash`.

**Step 1.** Open the Terminal. Hold **Command** and press the **space bar**,
type `terminal`, and press Return. A window opens with a line of text and a
cursor.

**Step 2.** In that window type the four letters

```
bash
```

and then **one space**. Do not press Return yet.

**Step 3.** Drag **start-nystagmus.sh** from the Finder and drop it into the
Terminal window. The Terminal fills in the location of the file by itself, so
you never have to type a path. The line now reads something like

```
bash /Users/yourname/Desktop/Nystagmus-macOS/start-nystagmus.sh
```

**Step 4.** Press Return.

Leave the Terminal window open while you work: the program runs inside it. To
stop, close the program's own window.

> **Next time is quicker.** Open the Terminal, press the **up arrow** — the
> previous command comes back — and press Return.

> **Why can't I just double-click it on a Mac?** Because macOS refuses to open
> a downloaded program that has not been signed with a paid Apple developer
> certificate, and it refuses with a message that offers no way forward.
> Passing the file to `bash` yourself sidesteps that entirely. Windows has no
> such restriction, which is why there it is a double-click. Appendix B has
> the full story.

## 1.5 The first run (once only)

The first time, the program installs what it needs before starting. It asks
you to press a key to begin, then reports its progress:

```
[1/4] Unpacking the installer ...
[2/4] Downloading Python 3.11 ...
[3/4] Creating the private environment ...
[4/4] Downloading the analysis libraries (about 700 MB).
```

**Leave the window open and do not let the computer go to sleep.** The fourth
of those steps is the long one — several minutes, with many lines scrolling
past. That is normal.

When you see

```
------------------------------------------------------------
  SETUP COMPLETE
------------------------------------------------------------
```

the analysis window opens by itself.

**This happens only once.** From then on the program opens in a couple of
seconds, with no internet connection needed.

Everything the program installed lives in one folder, and nothing else on the
computer is touched. No administrator password is ever required.

| System | Where |
|---|---|
| Mac | `~/Library/Application Support/NystagmusAnalysis` |
| Windows | `%LOCALAPPDATA%\NystagmusAnalysis` |

That same folder holds **nystagmus.log**, a record of every run. If anything
ever goes wrong, that is the file to send on.

---

# Part 2 — Recording and preparing the videos

The quality of the result depends almost entirely on the quality of the
recording. Please read this part before recording a patient.

## 2.1 What the recording must show

- **The whole face, facing the camera.** The program finds the eyes by first
  finding the face, so the face must be visible and roughly frontal. A close-up
  of one eye alone will not work.
- **Exactly one person in the frame.** If two faces are visible, only one is
  used and it may be the wrong one.
- **Both eyes open and unobstructed.** No glasses reflections over the pupil if
  possible, no hair or eyelid covering the iris.
- **Even, bright light**, ideally from the front. Dark recordings and strong
  shadows across the face make the tracking jump.
- **Camera and head as still as possible.** The program measures how the pupils
  move inside the picture, so a moving camera or a turning head is measured as
  eye movement. Rest the device on something, or use a stand.
- **No zooming during the recording.** Zoom changes the size of the eye in the
  picture, which is exactly what the program uses to convert pixels into
  degrees.

## 2.2 How long each recording should be

**At least 15 seconds. 20–30 seconds is better.**

The program throws away the beginning and the end of every recording — the
first and last few seconds, where the patient is usually still settling and the
person holding the camera is still moving. What is left has to be long enough to
contain several beats of the nystagmus.

A recording shorter than about 10 seconds will be rejected or will give a
meaningless number.

## 2.2b Film at 30 frames per second

Set the camera to **30 fps** and leave it there. The program checks every
recording and warns you if it is anything else, but a warning is not a fix:
below 30 fps a fast nystagmus can be dropped entirely rather than measured
wrongly, which is much harder to notice.
[Part 3](#part-3--the-frame-rate-and-why-it-matters) explains why.

## 2.3 Naming the files

The results are listed under the file name of each video, so give each file a
name you will recognise later, for example:

```
P017_gaze_right.mp4
P017_gaze_left.mp4
P017_head_shake.mp4
```

Avoid spaces and accented characters if you can — they work, but they make the
result files harder to read.

## 2.4 Putting the videos in one folder

Create one folder, and put the recordings you want to analyse inside it.
Sub-folders are fine — the program looks inside them too:

```
Nystagmus recordings/
├── P017/
│   ├── gaze_right.mp4
│   └── gaze_left.mp4
└── P018/
    ├── gaze_right.mp4
    └── gaze_left.mp4
```

Two recordings may have the same file name as long as they are in different
sub-folders; the program keeps them apart.

**All the videos in one folder must have the same frame rate** (see Part 3).
If some were recorded at 30 fps and others at 60 fps, analyse them in two
separate runs.

Accepted video formats: `.mp4`, `.mov`, `.m4v`, `.avi`, `.mkv`, `.wmv`, `.flv`,
`.webm`, `.mpeg`, `.mpg`. Anything else in the folder is ignored.

> **Do not put anything else in that folder.** The program writes its results
> there, and re-running it overwrites the previous results.

If you would rather not gather the recordings into a folder at all, you can
simply pick them one by one — see [Part 4](#part-4--running-the-analysis).

---

# Part 3 — The frame rate, and why it matters

**You no longer have to type this in.** The program reads the frame rate of
every recording by itself and shows it in the list in step 1. This part
explains what it is telling you.

The frame rate is how many pictures per second the camera recorded. This tool
was built and validated at **30 frames per second**, and that is what you
should film at.

## What happens at other frame rates

The velocity calculation does take the frame rate into account, so a recording
at 60 fps is **not** simply reported at twice the true speed. The problem is
elsewhere, and it is quieter.

To be counted, a slow phase has to last a minimum number of *frames* — eight,
below 45 fps. At 30 fps that is 0.27 seconds, so beats up to about 1.9 per
second are measured properly. At 15 fps those same eight frames are 0.53
seconds, so anything faster than about 0.9 beats per second is discarded —
and a recording whose slow phases are all discarded comes back with **no
velocity at all**, not with a wrong one.

| Filmed at | What the program does |
|---|---|
| **30 fps** | Normal. This is what everything was validated on. |
| **Below 30** | Warns you. Fast nystagmus may be dropped entirely. |
| **Above 30** | Warns you. The velocity is still computed correctly, but nothing has been checked at that rate. |
| **Unknown** | Warns you, and assumes 30. |

Every recording that is not at 30 fps is marked in the list in step 1, in the
results window, and in the `warning` column of `SPV.csv`, so you can tell them
apart afterwards.

## Setting your camera to 30 fps

Most phones default to 30 fps, but it is worth checking once.

- *iPhone:* Settings → Camera → Record Video → choose a **30 fps** option.
- *Android:* in the camera app, Video settings → Frame rate → **30**.

If all your recordings come from the same device with the same settings, you
only have to do this once.

---

# Part 4 — Running the analysis

Start the program as described in Part 1. Its window has **four numbered
steps** down the left-hand side. Each one shows a circle that fills in with a
tick as it is completed, so you can always see where you are.

```
+--------------------------------------------------------------+
|  Nystagmus analysis                                          |
|  Measures the direction of the beat and the slow-phase       |
|  velocity from a video of the eyes.  Research tool.          |
|--------------------------------------------------------------|
|  (/) 1. choose the recordings        | What the tracker sees |
|      [ single files... ] [ a whole folder... ]               |
|      +--------------------------------+                      |
|      | recording      fps   status    |   (live preview of   |
|      | esame.mp4       30   ready 22s |    the video being   |
|      +--------------------------------+    analysed)         |
|                                                              |
|  (/) 2. track the eyes                                       |
|      [ start the tracking ]                                  |
|                                                              |
|  ( ) 3. measure the velocity                                 |
|      [ measure the velocity ]                                |
|                                                              |
|  ( ) 4. look at the results                                  |
|      [ open the results... ]                                 |
|                                                              |
|  ============================================                |
|  Direction found in 7 of 10 recordings.                      |
+--------------------------------------------------------------+
```

## Step 1 — Choose the recordings

Two buttons, doing the same analysis; they differ only in what you hand over.

**single files...** opens a file chooser. Pick one recording, or several at
once by holding **Command** (Mac) or **Ctrl** (Windows) while you click. Use
this for one patient, or when the folder holds recordings you do not want
analysed now. The results are written next to the recordings you picked.

**a whole folder...** asks for a folder and takes **every** video in it,
including everything in its sub-folders. Use this for a batch.

Nothing is analysed yet. The program opens each recording just long enough to
read its frame rate and length, and lists what it found:

| recording | fps | status |
|---|---|---|
| `paziente_01/esame.mp4` | 30 | ready 22 s |
| `paziente_02/esame.mp4` | 60 | *filmed at 60 fps, not the 30 fps this tool was built for...* |

**Read this list before going on.** A row in orange is a warning, a row in red
cannot be opened at all and will be skipped. If any recording is not at 30
fps, a message box also says so, once. See [Part 3](#part-3--the-frame-rate-and-why-it-matters).

## Step 2 — Track the eyes

Press **start the tracking**. This is the slow step.

**Expect roughly one to three minutes of computing per minute of video.**
Several recordings are processed at the same time, so a folder of ten
30-second videos typically takes a few minutes. The progress bar advances once
per finished recording, not continuously, so it can sit still for a while on a
long one.

**Watch the tracking as it happens.** The right-hand panel shows the recording
being analysed, with the tracked points drawn on the face:

- **green** dots on the iris of each eye
- **red** dots on the fixed reference points (eye corners, bridge of the nose)
- a **yellow circle and cross** on the centre of each pupil — this is the
  position every number is computed from

If the yellow markers wander off the pupils, or the face is often not
detected, the recording is not good enough — see
[Part 2.1](#21-what-the-recording-must-show).

While it runs:

- **do not close the window** and do not let the computer go to sleep;
- you can keep using the computer for other things, it will just be slower;
- the fans may spin up — that is normal.

When it finishes you will read something like

```
Direction found in 7 of 10 recording(s). Every recording has a trace to
look at.
```

**Every** recording now has a picture of its eye movement, including the ones
where no direction was found — those are exactly the ones worth looking at.
Steps 3 and 4 are both available now.

## Step 3 — Measure the velocity

Press **measure the velocity**. This second pass re-reads the eye positions
that step 2 saved and measures the drift. It is quick — a few seconds per
recording.

When it finishes, the results window opens by itself.

Recordings where no direction was found are listed without a velocity. That is
not a failure of this step: without a direction there is no axis to measure
on. Step 4 is where you can supply one.

## Step 4 — Look at the results

Press **open the results...** at any time after step 2. This is described in
[Part 5](#part-5--reading-the-results), because it is where the reading of the
results actually happens.

## Analysing a second folder

Just press one of the step 1 buttons again and choose another folder.

---

# Part 5 — Reading the results

## 5.0 The results window

Press **open the results...**. This is where a result is judged, and where a
direction the program got wrong is corrected.

```
+-------------------------+------------------------------------------------+
| Recordings              | Show: (o) the eye position  ( ) how the        |
|                         |            (both directions)    velocity was   |
| recording   dir   deg/s |                                 measured       |
| ----------------------- | paziente_01  -  left-beating (horizontal)      |
| paziente_01  left  31.9 |              -  31.9 degrees per second        |
| paziente_02  none    -  |                                                |
| paziente_03  up *  12.4 |    +--------------------------------------+    |
|                         |    |  HORIZONTAL   <<  measured on this   |    |
|                         |    |  ~~~~\~~~~\~~~~\~~~~\~~~~\~~~~    |    |
|                         |    +--------------------------------------+    |
|                         |    |  VERTICAL                            |    |
|                         |    |  ------------------------------      |    |
|                         |    +--------------------------------------+    |
|                         |                                                |
|                         | +-- If the direction is wrong ---------------+ |
|                         | | The program chose left-beating             | |
| * chosen by the operator| | measure on: ( )up ( )down (o)left ( )right | |
|                         | | [ measure the velocity again ]             | |
|                         | +--------------------------------------------+ |
+-------------------------+------------------------------------------------+
```

**On the left**, every recording with its direction and its velocity. A star
marks a direction you chose yourself rather than one the program found. Click
a recording to see it.

**At the top**, two views:

- **the eye position (both directions)** — the horizontal and the vertical
  trace, written during step 2. Every recording has one, even those where no
  direction was found. The panel the program decided to measure on is tinted
  and labelled.
- **how the velocity was measured** — the trace with the slow phases marked.
  Only recordings that have a velocity have one.

### Correcting a direction

The box at the bottom always shows what the program decided, and lets you
overrule it. Pick one of the four directions and press **measure the velocity
again**. The velocity is recomputed on that axis, the picture is redrawn,
`SPV.csv` is rewritten, and the row is marked with a star.

Two things are worth knowing before you do this.

**Up and down give the same number, and so do left and right.** The direction
letter does two different jobs: it selects the *axis* the velocity is measured
on — and that is what changes the number — and it records *which way* the eye
beats, which is a label. So the decision you are really making when you look
at the trace is: is the sawtooth on the horizontal panel or the vertical one?
Then choose the letter that describes which way the fast flick goes.

**Correcting a direction is a clinical judgement, and it is recorded as one.**
`SPV.csv` has a `directionChosenBy` column reading either `automatically` or
`the operator`, so a result that depended on a human decision can always be
told apart from one that did not.

### When the program finds no direction

This is common and not a failure: it means the recording did not look enough
like a nystagmus for the program to commit. Look at the trace. If there is a
clear sawtooth on one of the two panels, pick that axis and measure it
yourself. If there is not, there is nothing to measure, and that is the
answer.

## 5.1 Where everything is written

Everything is written **inside the folder that holds your recordings**:

```
Nystagmus recordings/
├── P017/ ...                       your videos, untouched
├── nystagmus_analysis.csv          ← direction of each recording
├── SPV.csv                         ← velocity of each recording
├── traces/                         eye position over time, both axes
├── translated/                     raw eye positions, frame by frame
├── tracked/                        your videos with the tracking drawn on
└── spv_plots/                      one picture per eye, per recording
```

## 5.2 `SPV.csv` — the main result

| Column | Meaning |
|---|---|
| `file` | which recording |
| `dir` | the beat direction (`U`, `D`, `L`, `R`) |
| `SPV` | slow-phase velocity in **degrees per second**, averaged over both eyes |
| `fps` | the frame rate the recording was analysed at |
| `directionChosenBy` | `automatically`, or `the operator` if you corrected it in the results window |
| `warning` | empty when the recording was at 30 fps; otherwise what was wrong with it |

The last three columns exist so that a row can be audited later: whether a
human made the call, and whether the recording met the conditions the tool was
built for.

The direction letters are:

| Letter | Meaning |
|---|---|
| `U` | up-beating |
| `D` | down-beating |
| `L` | left-beating (towards the patient's left) |
| `R` | right-beating (towards the patient's right) |

## 5.3 `nystagmus_analysis.csv` — the detail behind the direction

One row per recording. Besides `file` and `dir`, it holds, for each eye and
each axis, the dominant frequency of the movement and how strong it is:

`fps`, then `rightEyeXFreq`, `rightEyeXPower`, `rightEyeYFreq`,
`rightEyeYPower`, `leftEyeXFreq`, `leftEyeXPower`, `leftEyeYFreq`,
`leftEyeYPower`

The **frequency** columns are in beats per second (so `2.5` means two and a
half beats per second). The **power** columns have no unit; they only say which
axis moved more, and that is how horizontal is told apart from vertical. You
normally do not need to read these — they are there so an unexpected result can
be explained.

## 5.4 What `Error` in the `dir` column means

`Error` does **not** mean the program crashed. It means the recording does not
look like a nystagmus: the program could not decide on a direction. In practice
that happens when

- there is genuinely no nystagmus,
- the movement is a smooth back-and-forth rather than the
  slow-drift-then-fast-flick pattern of a nystagmus,
- the two eyes moved in ways that contradict each other,
- or the head or camera moved enough to swamp the eye movement.

In the results window this is shown as **not found**, and the trace is still
there to look at. [Part 5.0](#50-the-results-window) explains how to supply a
direction yourself.

A row whose `dir` is `ERROR` in capitals is different: that recording could not
be analysed at all. The next column holds the reason in plain words — most
often *"no face could be found"* or *"this recording is too short"*.

## 5.5 `traces/` — the eye position, both axes

Two files per recording: a picture (`..._trace.png`) and the same numbers as a
spreadsheet (`..._trace.csv`). They are written during step 2, for every
recording, whether or not a direction was found.

The picture has two panels, both in **degrees**, both showing the right eye and
the left eye together. The panel the program decided to measure the velocity on
is tinted and marked, so the picture can be read on its own:

- the **upper** panel is the horizontal position — positive is towards the
  right of the image;
- the **lower** panel is the vertical position — positive is upwards for the
  patient.

The degrees come from the iris calibration: the program measures the width of
the iris in pixels on each frame and uses the known size of a human iris
(12 mm) to turn pixel movement into an angle, so the numbers do not depend on
how far the patient sat from the camera. Each trace is centred on its own
middle position, so the zero line is "looking straight ahead on average", not
an anatomical zero.

What to look for:

- **a nystagmus** draws a sawtooth: a slow slide in one direction, a fast jump
  back, over and over. Which panel it appears in tells you horizontal from
  vertical at a glance.
- **the two eyes should lie almost on top of each other.** If they separate,
  either the patient really is dissociated or one eye tracked badly — the
  `tracked/` video says which.
- **a slow drift across the whole recording** with no sawtooth is usually the
  head or the camera moving, not the eyes.
- **spikes or flat stretches** are blinks and lost frames.

The CSV holds one row per frame with the columns `time_s`,
`rightEyeHorizontal_deg`, `leftEyeHorizontal_deg`, `rightEyeVertical_deg`,
`leftEyeVertical_deg`, so you can plot it yourself or hand it to a statistician.

## 5.6 `spv_plots/` — checking a result with your own eyes

For each recording and each eye the program saves a picture. This is the most
useful thing in the output folder when a number looks wrong.

The upper panel is the eye position over time, in degrees. Each dot is one
video frame, coloured by what the program decided it was:

- **green** — part of the slow drift; these are the samples the velocity is
  measured on
- **grey** — part of the fast flick back, ignored
- **red** — slow drift, but discarded as an outlier

The dashed lines are the stretches the slope was actually measured on. The SPV
in the title is the median of their steepness.

A healthy-looking plot has long green stretches with an obvious sawtooth shape.
If the green dots are scattered all over, or there are only one or two dashed
lines, treat the number with caution and look at the recording again.

## 5.7 `tracked/` — the tracking drawn on your videos

One video per recording, at reduced size, with the markers described in Part 4
drawn on every frame. Double-click to play it in QuickTime.

This is the file to look at first whenever a result surprises you. Scrub
through it and watch the yellow pupil markers: if they sit on the pupils and
follow them smoothly, the tracking was good and the numbers mean something. If
they jump, drift onto the eyelid, or disappear for stretches, the recording is
the problem, not the analysis.

## 5.8 `translated/` — the raw tracking

One CSV per recording, one row per video frame, holding the position of both
pupils in the image and the calibration factors. You need this only if you want
to do your own analysis; the program regenerates it every time step 2 runs.

## 5.9 Opening the CSV files

Double-clicking a `.csv` file opens it in Excel, or in Numbers on a Mac.

> **If everything lands in one column, or the numbers look wrong:** the files
> use the **point** as decimal separator and the **comma** to separate columns
> (the international convention). In Excel, use **File → Import** instead of
> double-clicking, choose *Comma* as the separator, and make sure the decimal
> separator is set to *point*.

---

# Part 6 — Troubleshooting

## Starting the program — Windows

**The black window flashes and disappears.**
You double-clicked the file from inside the zip. Unzip the folder first
(right-click → Extract All...), then double-click the `.bat` in the unzipped
folder.

**"Windows protected your PC".**
Expected, the first time. Click **More info** → **Run anyway**. To stop it
happening: right-click the file → Properties → tick **Unblock** → OK.

**"This computer has an ARM processor".**
The program cannot run on Windows-on-ARM. Use an ordinary Intel or AMD PC, or
a Mac. See [Part 1.1](#11-what-you-need).

**"cannot find its 'program' folder".**
The starter file has been separated from the `program` folder. Put them back
together.

## Starting the program — Mac

**"No such file or directory".**
The drag-and-drop did not work, or the folder has been moved since. Start
again from step 2 of [Part 1.4](#14-starting-the-program--mac), and make sure
there is a space after the word `bash`.

**"cannot find its 'program' folder".**
As above: the starter file and the `program` folder must stay together.

**It will not open when I double-click it.**
It is not meant to. On a Mac it is started from the Terminal — see
[Part 1.4](#14-starting-the-program--mac), and Appendix B for why.

## The first-time setup

**It stops with a message about the network.**
The computer lost its connection, or the network is blocking the download — a
hospital firewall will do this. Try again on another network; a phone hotspot
works well. The setup picks up from the beginning and is safe to re-run.

**It stops saying there is not enough disk space.**
About 3 GB is needed. Free some up and run it again.

**It finished but "the self-check did not pass".**
Something was installed incompletely. Delete the folder listed in
[Part 1.5](#15-the-first-run-once-only) and start again: that forces a clean
reinstall.

## Analysing

**A recording is listed in orange with a frame-rate warning.**
It was not filmed at 30 fps. Read [Part 3](#part-3--the-frame-rate-and-why-it-matters)
before you use its numbers.

**"no face could be found in this recording".**
MediaPipe never located a face. Almost always the lighting, the angle, or the
face being too small in the frame — see
[Part 2.1](#21-what-the-recording-must-show).

**"this recording is too short".**
The first 3 and the last 4 seconds are always discarded, so a recording under
about 10 seconds leaves nothing to measure. Record at least 15.

**The direction is wrong, or none was found.**
Open the results window and correct it yourself —
[Part 5.0](#50-the-results-window).

**The velocity looks implausible.**
Look at the two pictures before anything else: the trace
([Part 5.5](#55-traces--the-eye-position-both-axes)) and the measurement
([Part 5.6](#56-spv_plots--checking-a-result-with-your-own-eyes)). Then look at
the tracked copy of the video ([Part 5.7](#57-tracked--the-tracking-drawn-on-your-videos)).
One of the three almost always shows what went wrong.

**The window seems frozen.**
Look at the black Terminal or Command Prompt window: if lines are still being
printed, it is working. The program also prints a warning there if its own
window really does stop responding.

## A general rule

Whatever happens, there is a record of it in **nystagmus.log**, in the folder
listed in [Part 1.5](#15-the-first-run-once-only). Send that file to whoever
gave you the program: it says what the computer is, what was analysed, and
what went wrong.

---

# Appendix A — What the program actually measures

*This section is background; you do not need it to use the program.*

**Finding the eyes.** Each frame is passed to Google's MediaPipe face
landmarker, which returns a set of points on the face, including five points
around each iris. The centre of those five points is taken as the position of
the pupil in the image.

**From pixels to degrees.** The width of the iris is used as a ruler: a human
iris is about 12 mm across, so measuring how many pixels wide it is in the
picture gives a millimetres-per-pixel factor for that recording. This is why
zooming during a recording spoils the measurement. Millimetres of movement are
then converted into degrees of eye rotation assuming an eyeball radius of
12 mm.

**Finding the direction.** The pupil traces are analysed in two ways. A Fourier
analysis says whether the horizontal or the vertical movement is stronger, which
separates left/right from up/down. The derivative of the trace then says which
way the fast flick goes, which separates left from right and up from down. If
the two eyes disagree, or neither axis dominates, the result is `Error`.

**Finding the velocity.** The trace is band-pass filtered between 0.1 and 5 Hz,
obvious spikes are interpolated away, and the result is smoothed with a spline.
The smoothed trace is then differentiated. In a nystagmus the drift is slow and
the flick is fast, so the two halves of the velocity distribution — positive and
negative — look very different: the gentler half is the slow phase. The samples
belonging to the gentler half are grouped into uninterrupted stretches, the
slope of each stretch is measured, and the SPV is the median of those slopes,
averaged over the two eyes.

**Known limits.**

- A stretch of slow phase must last at least about a quarter of a second to be
  measured. A nystagmus faster than roughly 2–3 beats per second falls below
  that and comes back as 0.
- The calibration uses a standard iris size, not the patient's own, so absolute
  velocities carry a few percent of error. Comparisons between recordings of the
  same patient are more reliable than absolute values.
- Head and camera movement is indistinguishable from eye movement.
- This is a research tool. It has not been validated as a medical device and
  must not be used on its own to make a clinical decision.

---

# Appendix B — Notes for technical support

*The clinical users do not need this section.*

## Layout

The delivery folder is assembled from `gui/delivery_src/` by
`package_for_doctors.sh`:

```
Nystagmus-macOS/                  <- what a Mac user receives
├── start-nystagmus.sh            setup on first run, then launches the GUI
├── READ ME FIRST.txt
├── User Guide.pdf
└── program/
    ├── mp-analysis.py
    ├── eye_tracking_cleaned.py
    ├── selfcheck.py
    ├── face_landmarker.task
    ├── requirements.txt
    └── uv/uv-{aarch64,x86_64}-apple-darwin.tar.gz

Nystagmus-Windows/                <- what a Windows user receives
├── start-nystagmus.bat
├── ... the same, with
└── program/uv/uv-x86_64-pc-windows-msvc.zip
```

Two archives rather than one: each is roughly half the size, and the recipient
never has to work out which of two launchers is theirs.

The repository keeps the sources, the launchers, the tests and this guide:

```
nystagmus-spv/
├── README.md
├── LICENSE                       CC BY-NC 4.0
├── CITATION.cff
├── mp-analysis.py                source of truth - the window
├── eye_tracking_cleaned.py       source of truth - the analysis
├── selfcheck.py                  run once at the end of the setup
├── face_landmarker.task          the MediaPipe model
├── requirements.txt              pinned, wheels-only, same on all 3 targets
├── package_release.sh            builds and verifies both archives
├── launchers/
│   ├── start-nystagmus.sh            macOS
│   ├── start-nystagmus.bat           Windows (CRLF line endings)
│   ├── READ ME FIRST (macOS).txt
│   └── READ ME FIRST (Windows).txt
├── vendor/uv/                    uv 0.11.32 for the three targets
├── docs/
│   ├── USER_GUIDE.md             this document
│   ├── User_Guide.pdf
│   └── images/
└── tests/
    ├── core_golden.py            freezes the algorithmic core
    ├── golden_core.json          the frozen values
    ├── test_synthetic_nystagmus.py
    ├── test_batch_contamination.py
    └── run_video_smoketest.py
```

The two release archives are built from this, not stored in it. They are
attached to a GitHub Release.

Everything created on first run lives in one folder — on a Mac
`~/Library/Application Support/NystagmusAnalysis`, on Windows
`%LOCALAPPDATA%\NystagmusAnalysis`:

```
├── venv/              the private Python 3.11 environment
├── python/            the interpreter downloaded by uv
├── tools/             the unpacked uv binary
├── cache/             the download cache (safe to delete)
├── nystagmus.log      setup transcript and the output of every run
└── .setup_done        marker: setup finished successfully
```

* **Full reset** — delete that folder; the next run reruns the setup.
* **Logs** — `nystagmus.log` holds both the installation transcript and the
  Python tracebacks of failed analysis runs.
* **After editing the sources** — run `package_release.sh`, which assembles
  both archives straight from the repository and verifies them (every required
  file present, the launcher intact, every Python file still compiling, no
  stray code signature).

## Cross-platform notes

The Python is the same on both systems. The things that are not:

* **The launcher.** `start-nystagmus.sh` on macOS, `start-nystagmus.bat` on
  Windows, doing the same four setup steps with the same `uv`. The `.bat`
  **must keep CRLF line endings**; the packaging script fails the build if it
  does not.
* **The application-data folder.** `appDataDir()` in `mp-analysis.py` resolves
  `%LOCALAPPDATA%` on Windows, `~/Library/Application Support` on macOS, and
  `$XDG_DATA_HOME` elsewhere. The launchers use the same two paths.
* **Text encoding.** Every CSV is written and read as explicit UTF-8. Without
  that, Windows uses the system code page and a patient folder with an
  accented letter in its name breaks the write.
* **Path separators.** `videoKey()` replaces both `/` and `\`, so a key made
  on one system matches one made on the other.
* **Fonts.** Asking for `("TkDefaultFont", 13, "bold")` does not reliably give
  a larger system font — on some systems it silently falls back to a bitmap
  font. `uiFont()` copies the real default font and changes its size instead.
* **Step marks** are drawn on a Canvas rather than typed as `✓` or `●`, which
  are not in every font on every system.
* **Windows on ARM is not supported** and the launcher says so and stops:
  MediaPipe publishes no `win_arm64` wheels.

The dependency lock is **identical for all three targets** — Intel macOS,
Apple Silicon macOS and Windows x86-64 — on CPython 3.11, wheels only. This was
verified with `uv pip install --python-platform windows --dry-run`; `jaxlib
0.4.38`, pinned for Intel Mac support, does publish `win_amd64` wheels.

## The frame rate: what actually goes wrong

`probeVideo()` reads the frame rate with OpenCV before anything is analysed,
and the detected rate is what gets passed to the analysis — per recording, not
once for the batch. It is stored in the `fps` column of both CSVs.

It would be easy to assume that analysing a 60 fps recording reports twice the
true velocity. **It does not.** The SPV is a median slope in degrees per
*sample* multiplied by the frame rate, so it scales correctly. Measured on the
synthetic 20 deg/s signal:

| fps | SPV reported |
|---|---|
| 15 | 17.4 |
| 24 | 22.6 |
| 25 | 22.8 |
| **30** | **23.4** |
| 50 | 23.4 |
| 60 | 23.2 |
| 120 | 22.6 |

(The constant ~17 % overestimate is the run-slope estimator and is present at
every rate; see Tests.)

What does *not* scale is `spvSequenceParams`: below 45 fps a slow-phase run
must be **8 samples** regardless of the frame rate. That fixes a ceiling on
the beat rate that can be measured — about `fps/16` Hz, so 1.9 Hz at 30 fps
but only 0.9 Hz at 15 fps. Beats above that ceiling are discarded and the
recording comes back with no velocity rather than a wrong one. That is the
real failure mode at low frame rates, and it is silent, which is why the
program warns rather than relying on anyone noticing.

## One recording must not affect the next

The tracking state lives in **seven** module-level lists in
`eye_tracking_cleaned.py`: three for the eye positions and the reference
points, and four for the per-frame iris calibration quotients. A worker process
analyses several recordings one after another, so all seven have to be emptied
between them.

For a while only the first three were. The symptom was not an error. It was
this:

* the four calibration lists kept growing across the batch, so the medians in
  `startSPVAnalysis` were taken over a pool that included previous patients;
* worse, `saveToCSV` zips the position lists with the calibration lists, and
  `zip` stops at the shortest. The positions had been cleared and the
  quotients had not, so the **calibration column written to
  `translated/<key>.csv` was the previous recording's**, row for row, from the
  beginning of the file.

It is visible in the data: in a batch of three, the second and third
translated CSVs both had their largest jump in the calibration column at
exactly row 149 — the length of the first recording.

The fix is structural rather than careful. `resetBuffers()` lives beside the
lists it empties, and `startDirTracking` and `startSPVAnalysis` call it
themselves on entry, so a caller cannot forget. Nothing outside
`eye_tracking_cleaned.py` clears tracking state any more.

`tests/test_batch_contamination.py` keeps it fixed. It analyses two recordings
with deliberately different iris sizes, one after the other in a single
process, and checks that the second gives bit-for-bit the same answer as it
does alone. It also re-creates the old partial reset to report what the bug was
worth: **25 %** on that fixture.

## Keeping the core still

`tests/core_golden.py` exists to make it impossible to change the analysis by
accident while working on the window.

It drives `startDirTracking` and `startSPVAnalysis` over the four synthetic
directions at 30 and 60 fps **and** a real tracked recording, records the four
frequencies, the direction, the SPV **for every one of the four directions**,
and summary statistics of the degree traces — 125 numbers at full `repr()`
precision — and writes them to `tests/golden_core.json`.

```
python tests/core_golden.py write  tests/golden_core.json   # before
python tests/core_golden.py check  tests/golden_core.json   # after
```

`check` prints `CORE UNCHANGED` or names every value that moved. Run it after
any change that touches `eye_tracking_cleaned.py`, and before shipping.

## The direction override

The results window can recompute the SPV on a direction the operator chooses
rather than the one the algorithm found. It calls exactly the same
`startSPVAnalysis`, with a different `dir`.

Worth knowing: `dir` selects **only the axis and the calibration quotient**.
`spv[L] == spv[R]` and `spv[U] == spv[D]`, always — the golden file records all
four precisely so that this stays true. The letter is a label; the axis is the
measurement. The window says so to the operator rather than letting them
believe they are choosing between four different analyses.

`SPV.csv` carries `directionChosenBy` (`automatically` / `the operator`), so a
number that rests on a human judgement can be told apart later.

## Why there is no .app bundle

There was one, and it was abandoned. A `.app` whose `CFBundleExecutable` is a
shell script cannot be distributed by download:

* **Unsigned and quarantined**, macOS refuses it with a bare *"cannot be
  opened"* and an OK button. Because nothing was formally *blocked*, no
  "Open Anyway" entry ever appears in Privacy & Security, so the usual advice
  leads nowhere. This was reproduced on a recipient's Mac.
* **Ad-hoc signing makes it worse.** `codesign` cannot embed a signature in a
  non-Mach-O main executable; it writes a zero-byte
  `_CodeSignature/CodeSignature`, and macOS then refuses to launch the app even
  without quarantine. Also reproduced, on the development Mac. **Never run
  `codesign` on this project.**
* Signing and notarising properly would mean replacing the launcher with a
  compiled binary and paying for an Apple Developer Program membership.

None of this applies to Windows, where a `.bat` is double-clicked and the only
obstacle is the SmartScreen prompt, which has a visible way past it.

Running the launcher as `bash <path>/start-nystagmus.sh` sidesteps all of it:
a script passed explicitly to an interpreter is not subject to Gatekeeper, does
not need the executable bit, and does not care about the quarantine attribute.
The cost is that the program opens from a Terminal window, and its Dock icon is
the generic Python one.

## Delivery

`package_release.sh` builds **two** archives, `Nystagmus-macOS.zip` (~40 MB)
and `Nystagmus-Windows.zip` (~29 MB), into `dist/`, and then re-extracts each
one and checks it: every required file present, the launcher intact (parseable on macOS, CRLF
and entry point present on Windows), every Python file still compiling, and no
stray `_CodeSignature`. The build fails rather than producing a suspect
archive.

It uses `ditto` when run on macOS and `cp`/`zip`/`unzip` otherwise;
`OUT_DIR=` overrides where the folders are built.

Attach both to a GitHub Release. Each recipient downloads the one for their
computer. Nothing in either needs special permissions.

## The SPV algorithm

Ported from `eye_tracking.startSPVAnalysisMP` of the research code (the
MediaPipe variant — the App/Vogify variant uses `2·arcsin(x/100)` and is only
valid for traces normalised to 0–100).

Pipeline per eye: band-pass 0.1–5 Hz (order 4) → `remove_spikes_advanced`
(median filter + velocity threshold + dilation + interpolation) → B-spline
smoothing with `s = SPV_SMOOTHING_FACTOR` (15) → pixels to degrees via the
calibration quotient and `EYE_RADIUS_MM` → `np.gradient` → split into positive
and negative halves, the one with the smaller 75th percentile of |gradient| is
the slow phase → group those samples into runs (`spvSequenceParams` gives
`max_gap`, `min_len`: 1/8 at 30 fps, 5/16 at 60 fps, scaled above that) → SPV =
median |run slope| × fps.

Two deliberate deviations from the research code:

- an eye whose SPV comes back as 0 (no run long enough) is excluded from the
  two-eye average instead of halving it, and a note is printed;
- the direction letter selects only the axis and the calibration factor — the
  sign of the slow phase is recovered from the data, so forcing `R` or `L`
  gives the same number.

Diagnostic plots are written when `SAVE_SPV_PLOTS = True` at the top of
`mp-analysis.py` (on by default).

## Tests

From a checkout, with uv:

```
uv venv --python 3.11
uv pip install --only-binary :all: -r requirements.txt

# has the algorithm moved? run this before and after any change to
# eye_tracking_cleaned.py
uv run python tests/core_golden.py check tests/golden_core.json

# synthetic signals: known direction and known SPV, no video needed
uv run python tests/test_synthetic_nystagmus.py

# does one recording affect the next?
uv run python tests/test_batch_contamination.py

# the real pipeline, both passes, on a folder of videos, no window
uv run python tests/run_video_smoketest.py /path/to/videos
```

Or with the installed program's own interpreter, which needs nothing set up:

```
# macOS
PY="$HOME/Library/Application Support/NystagmusAnalysis/venv/bin/python"
# Windows
PY="%LOCALAPPDATA%\NystagmusAnalysis\venv\Scripts\python.exe"
```

The synthetic test injects a 1.5 Hz sawtooth with a 20 °/s slow phase at 30 and
60 fps and checks all four directions; the recovered SPV is about 23 °/s — the
run-slope estimator runs roughly 15 % high, consistently, because the slope is
measured between the first and last sample of a run and so includes part of the
transition.

`tests/sample_video_no_face/` holds a short clip with no face in it, for
checking that the program reports a file it cannot track instead of hanging.
It is not in the repository: patient recordings and test clips are both kept
out by `.gitignore`.

## The traces

`saveDirectionTraces()` in `eye_tracking_cleaned.py` writes `traces/<key>_trace.png`
and `traces/<key>_trace.csv` at the end of every tracking, including the branch
where the direction analysis raised — a recording whose direction failed is
exactly the one somebody will want to look at. Degrees come from
`tracesInDegrees()`, which applies the per-frame iris calibration quotient and
`EYE_RADIUS_MM = 12.0`, centres each channel on its own median, and flips the
vertical sign so that up on the plot is up for the patient. Switch it off with
`SAVE_DIRECTION_TRACES = False` at the top of `mp-analysis.py`.

The results window (`showResults()`) reads `SPV.csv` when it exists and
`nystagmus_analysis.csv` otherwise, which is what lets it open straight after
step 2. Pictures are displayed with `tk.PhotoImage.subsample`, which only
shrinks by whole factors — hence the `budget = 950` against a panel of about
930 px, which keeps an 1820 px figure at factor 2 rather than 3.

## Threading

**Tkinter is not thread-safe, and on macOS `root.after()` called from a worker
thread does not wake the Cocoa event loop.** A callback queued that way can
simply never run: that is what left the SPV button permanently disabled in an
earlier version. Everything the worker thread wants to do in the window goes
through `postToUI()`, a plain `queue.Queue` drained by `uiPoller()`, which
re-arms itself from the main thread. Never add a `root.after()` call outside
the main thread. This class of bug does not reproduce on Linux, so the
container tests cannot catch it — `uiWatchdog()` prints a warning whenever the
main loop stalls for more than a second, which is the signal to look.

## Known issues

- **Nothing has been run on Windows yet.** The dependency resolution was
  verified for Windows and the launcher was written against it, but no run has
  happened on a real Windows machine. That is the first thing to do.
- The launcher is untested on an **Intel Mac**. The dependency risk is
  resolved by the pin above; the shell script itself is the unknown.
- **No recording containing a real nystagmus** has been through the packaged
  program end to end.
- `showAndSaveResultsDiff` is called with `rightEye` and `leftEye` swapped.
  Harmless for the direction decision (both eyes are used symmetrically), left
  as it was to avoid changing validated behaviour.
- The SPV estimator reads about 17 % high on a clean synthetic sawtooth, at
  every frame rate. This is inherent to taking the median slope of contiguous
  slow-phase runs and has been left alone, but it means the absolute numbers
  should not be compared against another tool's without a calibration.
- `Error` (no clear direction) and `ERROR` (the recording could not be
  analysed) differ only by case in `nystagmus_analysis.csv`. The window shows
  them as "not found" and as a sentence respectively, so this only matters to
  someone reading the CSV directly.
