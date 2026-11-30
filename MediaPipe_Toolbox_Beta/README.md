# Nystagmus SPV

Measures **nystagmus direction** and **slow-phase velocity (SPV)** from an
ordinary video of a patient's eyes. No eye-tracking hardware, no goggles: a
phone or a webcam is enough.

It is built for people who do not write software. On Windows you double-click
one file; on macOS you drag one file into the Terminal. The program installs
everything it needs by itself, the first time, and then works offline.

> **This is a research tool.** It has not been validated as a medical device
> and must not be used on its own to make a clinical decision.

> **Where this sits.** This folder is a beta tool inside the repository that
> reproduces the paper's analysis. The two are separate programs with the same
> measurement: given the same trace and the same stimulus direction, they
> return the same velocity, and `tests/test_matches_published_pipeline.py`
> requires it over every recording the paper analyses (175 recordings, largest
> difference 0.0000 deg/s). See [`docs/ALIGNMENT.md`](docs/ALIGNMENT.md) for
> what the measurement does, where the two deliberately differ, and how to run
> the test. The trace files this tool writes can be fed straight to the
> replication pipeline.

<p align="center">
  <img src="docs/images/main-window.png" width="49%" alt="The main window: four numbered steps and a live preview of the tracking">
  <img src="docs/images/results-window.png" width="49%" alt="The results window: eye position traces, the measured velocity, and the direction override">
</p>

---

## What it does

For each recording it produces:

| | |
|---|---|
| **Direction** | `U` / `D` / `L` / `R` — which way the fast phase beats |
| **SPV** | the slow-phase velocity in degrees per second, averaged over both eyes |
| **Traces** | eye position over time, horizontal and vertical, both eyes, in degrees |
| **Evidence** | the exact samples the velocity was measured on, and a copy of the video with the tracking drawn on it |

Pixels become degrees through the **iris**: MediaPipe measures the iris width
in every frame, and a human iris is 11.7–12 mm across in almost everyone. So
the result does not depend on how far the patient sat from the camera, and
nothing has to be calibrated by hand.

Every number can be checked by eye, and **any direction the program gets wrong
can be corrected by the operator**, who then has the velocity measured again on
the axis they chose. Whether a result rests on a human judgement is recorded in
the output.

---

## Getting it

### If you want to use it

Download the archive for your computer from the
[**Releases**](../../releases) page:

| Your computer | Download |
|---|---|
| Windows 10 or newer, Intel/AMD | `Nystagmus-Windows.zip` |
| macOS 12 (Monterey) or newer | `Nystagmus-macOS.zip` |

Unzip it, then open **READ ME FIRST.txt** inside. The full instructions are in
**[docs/USER_GUIDE.md](docs/USER_GUIDE.md)** (also included as a PDF).

Short version:

- **Windows** — double-click `start-nystagmus.bat`. If SmartScreen appears,
  *More info* → *Run anyway*.
- **macOS** — open Terminal, type `bash` and a space, drag
  `start-nystagmus.sh` into the window, press Return.
  ([Why not a double-click?](#why-there-is-no-app-bundle))

The first run takes 5–15 minutes and needs an internet connection, while it
builds a private Python environment. After that it opens in seconds and works
offline.

Windows on ARM is **not** supported: MediaPipe publishes no `win_arm64`
wheels. The launcher detects it and says so.

### If you want to run it from source

```bash
git clone <this repository>
cd nystagmus-spv/MediaPipe_Toolbox_Beta

# the face model is not in the repository: fetch it, verified, once
python bootstrap/fetch_assets.py

# uv is the easiest route, and is what the launchers use
uv venv --python 3.11
uv pip install --only-binary :all: -r requirements.txt
uv run python mp-analysis.py
```

Plain `pip` works too, on CPython 3.11 with a Tk-capable interpreter:

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install --only-binary :all: -r requirements.txt
python mp-analysis.py
```

`requirements.txt` is a fully pinned, wheels-only lock, and it is **the same
for all three targets** — Intel macOS, Apple Silicon macOS and Windows x86-64.
`mediapipe` is held at `0.10.14`, the last release that still ships Intel macOS
wheels, and `jax`/`jaxlib` at `0.4.38` to match.

---

## Recording the videos

The analysis can only be as good as the recording. Before filming a patient,
read [Part 2 of the user guide](docs/USER_GUIDE.md#part-2--recording-and-preparing-the-videos).
The essentials:

- the **whole face** towards the camera, filling a good part of the frame
- **even light** on the face, no strong backlight, no glare on the eyes
- the **camera held still** — a tripod or propped against something
- **no zooming** during the recording
- **at least 15 seconds**, because the first 3 and the last 4 are discarded
- **30 frames per second**

That last one matters more than it looks. See
[the frame rate](#the-frame-rate-is-not-a-detail).

---

## What it writes

Everything lands next to your recordings:

```
your recordings/
├── SPV.csv                  the velocities - the main result
├── nystagmus_analysis.csv   the directions, and the frequency analysis behind them
├── traces/                  eye position over time, both axes, as PNG and CSV
├── spv_plots/               which samples each velocity was measured on
├── tracked/                 your videos with the tracking drawn on them
└── translated/              the raw tracking, one row per frame
```

`SPV.csv`:

| Column | Meaning |
|---|---|
| `file` | which recording |
| `dir` | `U` / `D` / `L` / `R` |
| `SPV` | degrees per second, averaged over both eyes |
| `fps` | the frame rate it was analysed at |
| `directionChosenBy` | `automatically`, or `the operator` if the direction was corrected by hand |
| `warning` | empty when the recording met the conditions; otherwise what was wrong with it |

The last two columns exist so that a row can be audited later.

---

## How it works

**Tracking.** MediaPipe FaceLandmarker gives 478 facial landmarks per frame,
of which 468–477 are the two irises. The pupil centre is the mean of each
iris's landmarks; the eye corners and the bridge of the nose are kept as fixed
references.

**Calibration.** The iris width in pixels, measured every frame, against a
12 mm iris and a 12 mm eyeball radius, turns pixel displacement into degrees of
rotation.

**Direction.** A Fourier analysis of each eye's horizontal and vertical trace
decides which axis carries the movement; the sign of the extrema of the
derivative decides which way along that axis it beats. Both eyes have to agree,
which is why a recording where they disagree comes back with no direction
rather than a guess.

**Velocity — gradient separation.** The trace is band-passed (0.1–5 Hz),
de-spiked, smoothed with a B-spline, converted to degrees, and differentiated.
A nystagmus has a slow drift and a fast flick, so the gradient distribution has
two halves; the gentler half, compared at the 75th percentile, is the slow
phase. Those samples are grouped into contiguous runs, and the SPV is the
median of the runs' slopes times the frame rate.

The full description is in
[Appendix A of the user guide](docs/USER_GUIDE.md#appendix-a--what-the-program-actually-measures).

---

## The frame rate is not a detail

The tool is built and validated at **30 fps**, and it reads the frame rate of
every recording by itself and warns about anything else.

It is tempting to assume a 60 fps recording simply reports twice the true
velocity. **It does not** — the velocity is a slope per *sample* times the
frame rate, so it scales correctly. Measured on a synthetic 20 °/s signal:

| fps | 15 | 24 | 25 | **30** | 50 | 60 | 120 |
|---|---|---|---|---|---|---|---|
| SPV reported | 17.4 | 22.6 | 22.8 | **23.4** | 23.4 | 23.2 | 22.6 |

What does *not* scale is the minimum length of a slow phase: **8 samples**
below 45 fps, whatever the frame rate. That caps the beat rate that can be
measured at roughly `fps/16` Hz — 1.9 Hz at 30 fps, but only 0.9 Hz at 15 fps.
Above that cap the slow phases are discarded and the recording comes back with
**no velocity at all**, rather than a wrong one. That is the real failure at
low frame rates, and it is silent, which is why the program warns rather than
hoping someone notices.

---

## Repository layout

```
├── mp-analysis.py            the window and the two passes
├── eye_tracking_cleaned.py   tracking, direction and SPV - the algorithmic core
├── selfcheck.py              run once at the end of the first-time setup
├── requirements.txt          pinned, wheels-only, identical on all three targets
├── package_release.sh        builds and verifies the two release archives
├── launchers/                the per-system starters and their READ ME
├── bootstrap/                what gets downloaded on first run, and its digests
├── docs/                     the user guide, ALIGNMENT.md, and the PDF
└── tests/
```

The MediaPipe model and the `uv` installers are **not** in the repository: 74 MB
of binaries that never change, against 1.2 MB of source. They are downloaded on
first run and checked against the sha256 digests pinned in
`bootstrap/assets.json`; a file that does not match is deleted and the install
stops. See [`bootstrap/README.md`](bootstrap/README.md). Release archives still
carry them, so nothing changes for someone who downloads one.

## Tests

```bash
uv run python tests/test_synthetic_nystagmus.py    # does it get the right answer?
uv run python tests/test_batch_contamination.py    # does one recording affect the next?
uv run python tests/core_golden.py check tests/golden_core.json
uv run python tests/test_matches_published_pipeline.py   # same answers as the paper
uv run python bootstrap/check_assets.py                  # digests in step
```

All three run on synthetic signals and need no video. `core_golden.py` can
additionally check against a real tracked recording, which is not in the
repository because it is derived from a video of somebody's face:

```bash
NYSTAGMUS_REAL_CSV=/path/to/translated/something.mp4.csv \
  uv run python tests/core_golden.py check tests/golden_core.json
```

Without it, 112 of the 125 frozen measurements are compared and the check says
so rather than reporting a false difference.

The third one matters most. **The algorithmic core must not move.**
`core_golden.py` drives the direction and velocity functions over four
synthetic nystagmus directions at two frame rates and a real tracked
recording, and records 125 numbers at full precision — including the velocity
for *each* of the four directions. Any change to `eye_tracking_cleaned.py`
should be followed by

```bash
uv run python tests/core_golden.py check tests/golden_core.json
```

which prints `CORE UNCHANGED` or names every value that moved. Re-record the
baseline with `write` only when the algorithm was *meant* to change, and say so
in the commit.

`test_batch_contamination.py` guards a specific bug that was found and fixed:
the tracking state lives in seven module-level lists, and only three of them
were being emptied between recordings, so one patient's iris calibration leaked
into the next one's. It was worth 25 % on the test fixture.

## Building a release

```bash
bash package_release.sh
```

Builds `dist/Nystagmus-macOS.zip` and `dist/Nystagmus-Windows.zip`, then
re-extracts each one and verifies it: every required file present, the launcher
intact (parseable on macOS; CRLF line endings and entry point on Windows),
every Python file still compiling, no stray code signature. It fails rather
than producing a suspect archive.

The user guide PDF is built from `docs/USER_GUIDE.md`.

---

## Why there is no .app bundle

There was one, and it was abandoned. A `.app` whose executable is a shell
script cannot survive being downloaded:

- **Unsigned and quarantined**, macOS refuses it with a bare *"cannot be
  opened"* and an OK button. Because nothing was formally *blocked*, no "Open
  Anyway" entry ever appears in Privacy & Security, so the usual advice leads
  nowhere. This was reproduced on a recipient's Mac.
- **Ad-hoc signing makes it worse.** `codesign` cannot embed a signature in a
  non-Mach-O main executable; it writes a zero-byte
  `_CodeSignature/CodeSignature`, and macOS then refuses to launch the app even
  without quarantine. **Never run `codesign` on this project** — the release
  script fails the build if a code signature appears.
- Doing it properly means a compiled launcher and a paid Apple Developer
  Program membership.

`bash <path>/start-nystagmus.sh` sidesteps all of it: a script passed
explicitly to an interpreter is not subject to Gatekeeper, needs no executable
bit, and ignores the quarantine attribute. Windows has none of these
restrictions, which is why there it is a double-click.

## Known limitations

- **Not yet run on Windows or on an Intel Mac.** The dependency resolution was
  verified for both and the launchers were written against it, but no run has
  happened on either machine.
- **No recording containing a real nystagmus** has been through the packaged
  program end to end. The algorithm is validated against synthetic signals with
  a known answer.
- The SPV estimator reads about **17 % high** on a clean synthetic sawtooth, at
  every frame rate. This is inherent to taking the median slope of contiguous
  slow-phase runs. The absolute numbers should not be compared against another
  tool's without a calibration.
- The first run downloads about 700 MB from PyPI. A hospital firewall will
  block it; a phone hotspot is the usual way round.
- Windows on ARM is not supported.

## Contributing

Pull requests are welcome. Two rules:

1. Run `tests/core_golden.py check` before and after. If the core moved and you
   meant it to, say why in the commit message and re-record the baseline in the
   same commit.
2. **Never call a Tk method from a background thread**, `root.after()`
   included. On macOS the callback is queued but the Cocoa event loop is not
   woken, so it never runs and the window looks frozen — and this does not
   reproduce on Linux. Everything goes through `postToUI()`.

## Licence

This work is licensed under a
[Creative Commons Attribution-NonCommercial 4.0 International Licence](https://creativecommons.org/licenses/by-nc/4.0/)
(`CC-BY-NC-4.0`). You may share and adapt it for non-commercial purposes, with
attribution. See [LICENSE](LICENSE).

MediaPipe and its face landmarker model are Google's, under the Apache 2.0
licence and their own model terms.

## Citing it

If this tool contributes to work you publish, please cite the accompanying
paper — see [CITATION.cff](CITATION.cff).
