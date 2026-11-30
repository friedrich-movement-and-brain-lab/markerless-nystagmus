#!/bin/bash
#
#  NYSTAGMUS ANALYSIS
#
#  macOS only. On Windows, double-click start-nystagmus.bat instead.
#
#  To start the program, open the Terminal application and type
#
#      bash
#
#  followed by a space, then drag this file into the Terminal window and
#  press Return. Full instructions are in "READ ME FIRST.txt".
#
#  The first run installs a private Python environment in
#  ~/Library/Application Support/NystagmusAnalysis and needs internet.
#  Later runs start the program straight away and work offline.
#
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
# A release bundle puts the sources in "program" beside this script; a git
# checkout has them in the folder above "launchers". Accept both.
if [ -f "$HERE/program/mp-analysis.py" ]; then
    PROG="$HERE/program"
elif [ -f "$HERE/../mp-analysis.py" ]; then
    PROG="$(cd "$HERE/.." && pwd)"
else
    PROG="$HERE/program"
fi

SUPPORT="$HOME/Library/Application Support/NystagmusAnalysis"
TOOLS="$SUPPORT/tools"
VENV="$SUPPORT/venv"
PY="$VENV/bin/python"
STAMP="$SUPPORT/.setup_done"
LOG="$SUPPORT/nystagmus.log"

mkdir -p "$SUPPORT" "$TOOLS"

rule()  { echo "------------------------------------------------------------"; }
fail()  {
    # always leave a trace, even when this happens before the log is opened
    { echo ""; echo "[$(date)] FAILED: $1"; } >> "$LOG" 2>/dev/null || true
    echo ""; rule; echo "  SOMETHING WENT WRONG"; rule; echo ""
    echo "  $1"; echo ""
    echo "  A full report was saved to:"
    echo "  $LOG"
    echo ""
    echo "  Please send that file to the person who gave you this program."
    echo "  You can close this window now."; echo ""
    exit 1
}

# --------------------------------------------------------------- sanity ---
[ -f "$PROG/mp-analysis.py" ] || fail "This script cannot find its 'program' folder. Keep start-nystagmus.sh and the 'program' folder together, in the same place."

# Where the downloads are pinned. Generated from bootstrap/assets.json; see
# bootstrap/README.md.
ASSETS="$PROG/bootstrap/assets.sh"
[ -f "$ASSETS" ] || fail "The file bootstrap/assets.sh is missing, so this script does not know what to download or how to check it."
# shellcheck disable=SC1090
. "$ASSETS"

# Downloads one file and keeps it only if its sha256 matches. A wrong model is
# worse than a missing one, because the program would go on measuring with it.
fetch_verified() {   # url  destination  expected-sha256  human-readable name
    local url="$1" dest="$2" want="$3" what="$4" got
    if [ -f "$dest" ]; then
        got=$(shasum -a 256 "$dest" | awk '{print $1}')
        [ "$got" = "$want" ] && return 0
        echo "        the copy already here is damaged, fetching it again"
        rm -f "$dest"
    fi
    mkdir -p "$(dirname "$dest")"
    curl -fL --retry 3 --connect-timeout 30 -o "$dest.part" "$url" \
        || { rm -f "$dest.part"; fail "Could not download $what. This is almost always a network problem - a hospital firewall may be blocking it. Try again on another network, for example a phone hotspot."; }
    got=$(shasum -a 256 "$dest.part" | awk '{print $1}')
    if [ "$got" != "$want" ]; then
        rm -f "$dest.part"
        fail "The downloaded $what does not match its expected fingerprint. It was deleted and nothing was installed. Either the download was corrupted, or what is published at that address has changed."
    fi
    mv "$dest.part" "$dest"
}

# The face model. Kept in the support folder, so the program folder can be
# read-only; the program looks there too.
MODEL="$SUPPORT/face_landmarker.task"
if [ -f "$PROG/face_landmarker.task" ]; then
    MODEL="$PROG/face_landmarker.task"
else
    if [ ! -f "$MODEL" ]; then
        echo ""
        echo "  Fetching the face model (about 4 MB), once ..."
    fi
    fetch_verified "$MODEL_URL" "$MODEL" "$MODEL_SHA256" "the face model"
fi
export NYSTAGMUS_MODEL="$MODEL"

# ---------------------------------------------------------------- setup ---
if [ ! -f "$STAMP" ] || [ ! -x "$PY" ]; then

    clear
    rule; echo "  NYSTAGMUS ANALYSIS - FIRST-TIME SETUP"; rule
    echo ""
    echo "  This happens once. It takes 5 to 15 minutes."
    echo ""
    echo "    - keep this Mac connected to the internet and to power"
    echo "    - do not close this window, do not let the Mac go to sleep"
    echo "    - about 3 GB of disk space is needed"
    echo ""
    echo "  Date        : $(date)"
    echo "  macOS       : $(sw_vers -productVersion 2>/dev/null)"
    echo "  Processor   : $(uname -m)"
    echo ""
    printf "  Press Return to begin, or close this window to stop. "
    read -r _

    : > "$LOG"
    exec > >(tee -a "$LOG") 2>&1

    free_kb=$(df -k "$HOME" | awk 'NR==2 {print $4}')
    if [ -n "${free_kb:-}" ] && [ "$free_kb" -lt 3000000 ]; then
        fail "Not enough free disk space: about 3 GB is needed, this Mac has $((free_kb/1024/1024)) GB free."
    fi

    case "$(uname -m)" in
        arm64)  UV_ASSET="uv-aarch64-apple-darwin" ;;
        x86_64) UV_ASSET="uv-x86_64-apple-darwin"  ;;
        *)      fail "Unsupported processor type: $(uname -m)" ;;
    esac
    UV="$TOOLS/$UV_ASSET/uv"
    case "$UV_ASSET" in
        uv-aarch64-apple-darwin) UV_SHA="$UV_SHA256_AARCH64_APPLE_DARWIN" ;;
        uv-x86_64-apple-darwin)  UV_SHA="$UV_SHA256_X86_64_APPLE_DARWIN"  ;;
    esac

    echo ""
    echo "  [1/4] Fetching the installer (uv $UV_VERSION, about 25 MB) ..."
    if [ ! -x "$UV" ]; then
        # An offline bundle may carry it; otherwise download it.
        LOCAL="$PROG/vendor/uv/$UV_ASSET.tar.gz"
        [ -f "$LOCAL" ] || { LOCAL="$TOOLS/$UV_ASSET.tar.gz"
            fetch_verified "$UV_BASE_URL/$UV_ASSET.tar.gz" "$LOCAL" "$UV_SHA" "the installer"; }
        tar -xzf "$LOCAL" -C "$TOOLS" || fail "Could not unpack the installer."
        xattr -dr com.apple.quarantine "$TOOLS/$UV_ASSET" 2>/dev/null || true
        chmod +x "$UV" 2>/dev/null || true
    fi
    [ -x "$UV" ] || fail "The installer could not be started."

    export UV_PYTHON_INSTALL_DIR="$SUPPORT/python"
    export UV_CACHE_DIR="$SUPPORT/cache"
    export UV_TOOL_DIR="$SUPPORT/uvtools"
    export UV_NO_MODIFY_PATH=1
    export UV_PYTHON_PREFERENCE=only-managed

    echo ""
    echo "  [2/4] Downloading Python 3.11 (about 30 MB) ..."
    "$UV" python install 3.11 || fail "Python could not be downloaded. Check the internet connection and run this script again."

    echo ""
    echo "  [3/4] Creating the private environment ..."
    rm -rf "$VENV"
    "$UV" venv --python 3.11 "$VENV" || fail "The private Python environment could not be created."

    echo ""
    echo "  [4/4] Downloading the analysis libraries (about 700 MB)."
    echo "        This is the long step."
    echo ""
    "$UV" pip install --python "$PY" --only-binary :all: -r "$PROG/requirements.txt" \
        || fail "The analysis libraries could not be installed. This is almost always a network problem - a hospital firewall may be blocking it. Try again on another network, for example a phone hotspot."

    echo ""
    echo "  Checking the installation ..."
    # the same check the Windows launcher runs, so a problem reads the same
    # way whichever system it happens on
    "$PY" "$PROG/selfcheck.py" || fail "The installation finished but the self-check did not pass."

    touch "$STAMP"
    echo ""
    rule; echo "  SETUP COMPLETE"; rule
    echo ""
    echo "  Starting the program. From now on this script opens it straight"
    echo "  away, with no internet needed."
    echo ""
    sleep 2
fi

# --------------------------------------------------------------- launch ---
echo ""
echo "Nystagmus Analysis is starting. Leave this window open while you use it."
echo "(To stop the program, close its window, or press Control-C here.)"
echo ""

# Keep the window readable for a non-technical user: MediaPipe and TensorFlow
# print a wall of INFO/WARNING lines at startup that mean nothing here, and
# numpy/protobuf add deprecation warnings on top.
export GLOG_minloglevel=2
export GLOG_stderrthreshold=2
export TF_CPP_MIN_LOG_LEVEL=3
export PYTHONWARNINGS=ignore

cd "$PROG"
{ echo ""; echo "===== $(date) : run ====="; } >> "$LOG"
# The full output goes to the log; the window only shows what a human can act
# on. MediaPipe and TensorFlow ignore GLOG_/TF_ log levels in these builds, so
# their banner lines are filtered out here instead.
NOISE='absl::InitializeLog|gl_context|task_runner\.cc|face_landmarker_graph\.cc'
NOISE="$NOISE"'|inference_feedback_manager|XNNPACK delegate|symbol_database'
NOISE="$NOISE"'|warnings\.warn|RuntimeWarning|_methods\.py|fromnumeric\.py'
NOISE="$NOISE"'|^  ret = |^  return _methods|UserWarning'

"$PY" "$PROG/mp-analysis.py" 2>&1 \
    | tee -a "$LOG" \
    | grep --line-buffered -v -E "$NOISE"
status=${PIPESTATUS[0]}

echo ""
if [ "$status" -eq 0 ]; then
    echo "Nystagmus Analysis has closed. You can close this window."
else
    echo "Nystagmus Analysis stopped unexpectedly (code $status)."
    echo "A report was saved to:"
    echo "$LOG"
fi
exit "$status"
