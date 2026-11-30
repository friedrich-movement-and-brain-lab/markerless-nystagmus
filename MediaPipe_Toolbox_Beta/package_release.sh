#!/bin/bash
#
# Build the two archives that go on a GitHub Release, and check them.
#
#     bash package_release.sh
#
# Each archive is self-contained: the program, the model, the launcher for one
# operating system, uv for that system, and the guide. The recipient unzips it
# and starts it; the first run still downloads Python and the analysis
# libraries, as it always did.
#
# The model and the uv builds are NOT kept in the repository - they are 74 MB
# of binaries that would be carried by every clone. This script fetches them,
# verified against bootstrap/assets.json, and puts them in the archives, so the
# archives stay exactly as self-contained as before.
#
# Two archives rather than one: each is roughly half the size, and the
# recipient never has to work out which of two launchers is theirs.
#
# There is deliberately no .app bundle and no code signing - see
# "Why there is no .app bundle" in the user guide.
#
set -e

HERE="$(cd "$(dirname "$0")" && pwd)"
OUTBASE="${OUT_DIR:-$HERE/dist}"
mkdir -p "$OUTBASE"

# ditto is macOS-only; fall back to cp/zip/unzip elsewhere.
copyfile() { if command -v ditto >/dev/null; then ditto "$1" "$2"; else cp "$1" "$2"; fi; }
makezip()  { rm -f "$2"
             if command -v ditto >/dev/null; then ditto -c -k --sequesterRsrc --keepParent "$1" "$2";
             else ( cd "$(dirname "$1")" && zip -q -r -X "$2" "$(basename "$1")" ); fi; }
unzipto()  { if command -v ditto >/dev/null; then ditto -x -k "$1" "$2"; else unzip -q "$1" -d "$2"; fi; }

# --------------------------------------------------------------- checks ---
# The downloads first, so a network problem stops the build before anything
# is assembled. Already-present and verified files are left alone.
python3 "$HERE/bootstrap/fetch_assets.py" --uv --into "$HERE" \
    || { echo "could not fetch the release assets; see the message above"; exit 1; }
python3 "$HERE/bootstrap/check_assets.py" >/dev/null \
    || { echo "bootstrap/assets.json and the generated fragments disagree;"
         echo "run python3 bootstrap/sync_assets.py"; exit 1; }

for f in mp-analysis.py eye_tracking_cleaned.py selfcheck.py \
         face_landmarker.task requirements.txt \
         bootstrap/assets.json bootstrap/assets.sh bootstrap/assets.bat \
         launchers/start-nystagmus.sh launchers/start-nystagmus.bat \
         "launchers/READ ME FIRST (macOS).txt" \
         "launchers/READ ME FIRST (Windows).txt" \
         vendor/uv/uv-aarch64-apple-darwin.tar.gz \
         vendor/uv/uv-x86_64-apple-darwin.tar.gz \
         vendor/uv/uv-x86_64-pc-windows-msvc.zip; do
    [ -f "$HERE/$f" ] || { echo "missing from the repository: $f"; exit 1; }
done
bash -n "$HERE/launchers/start-nystagmus.sh" || { echo "the macOS launcher has a syntax error"; exit 1; }

GUIDE="$HERE/docs/User_Guide.pdf"
[ -f "$GUIDE" ] || { echo "missing: docs/User_Guide.pdf - build it from docs/USER_GUIDE.md"; exit 1; }

# ------------------------------------------------------- one per system ---
build() {
    local system="$1" launcher="$2" uvfiles="$3"
    local out="$OUTBASE/Nystagmus-$system"
    local zip="$out.zip"

    echo "==> assembling $(basename "$out")"
    rm -rf "$out"
    mkdir -p "$out/program/vendor/uv" "$out/program/bootstrap"

    copyfile "$HERE/launchers/$launcher" "$out/$launcher"
    for f in mp-analysis.py eye_tracking_cleaned.py selfcheck.py \
             face_landmarker.task requirements.txt; do
        cp "$HERE/$f" "$out/program/"
    done
    # The launchers read these to know what to download and how to check it.
    for f in assets.json assets.sh assets.bat fetch_assets.py; do
        cp "$HERE/bootstrap/$f" "$out/program/bootstrap/"
    done
    for f in $uvfiles; do cp "$HERE/vendor/uv/$f" "$out/program/vendor/uv/"; done

    cp "$HERE/launchers/READ ME FIRST ($system).txt" "$out/READ ME FIRST.txt"
    cp "$GUIDE" "$out/User Guide.pdf"

    find "$out" -name ".DS_Store" -delete 2>/dev/null || true
    find "$out" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

    echo "==> compressing $(basename "$zip")"
    makezip "$out" "$zip"

    echo "==> verifying $(basename "$zip")"
    local tmp; tmp="$(mktemp -d)"
    unzipto "$zip" "$tmp"
    local n="$tmp/$(basename "$out")"
    local ok=1
    for f in "$launcher" "READ ME FIRST.txt" "User Guide.pdf" \
             "program/mp-analysis.py" "program/eye_tracking_cleaned.py" \
             "program/selfcheck.py" "program/face_landmarker.task" \
             "program/requirements.txt"; do
        if [ -f "$n/$f" ]; then printf '    present : %s\n' "$f"
        else printf '    MISSING : %s\n' "$f"; ok=0; fi
    done
    for f in $uvfiles; do
        if [ -f "$n/program/vendor/uv/$f" ]; then printf '    present : program/vendor/uv/%s\n' "$f"
        else printf '    MISSING : program/vendor/uv/%s\n' "$f"; ok=0; fi
    done
    for f in assets.json assets.sh assets.bat; do
        if [ -f "$n/program/bootstrap/$f" ]; then printf '    present : program/bootstrap/%s\n' "$f"
        else printf '    MISSING : program/bootstrap/%s\n' "$f"; ok=0; fi
    done

    if [ "$launcher" = "start-nystagmus.sh" ]; then
        bash -n "$n/$launcher" 2>/dev/null \
            && printf '    launcher parses OK\n' \
            || { printf '    LAUNCHER IS BROKEN\n'; ok=0; }
    else
        # no cmd.exe here, so check the two things that silently break a .bat
        if grep -q $'\r' "$n/$launcher"; then
            printf '    launcher has CRLF line endings (correct for Windows)\n'
        else
            printf '    WARNING: launcher has Unix line endings - Windows needs CRLF\n'; ok=0
        fi
        grep -q ':launch' "$n/$launcher" && printf '    launcher has its entry point\n' \
            || { printf '    LAUNCHER IS BROKEN\n'; ok=0; }
    fi

    for f in mp-analysis.py eye_tracking_cleaned.py selfcheck.py; do
        python3 -c "import ast,sys;ast.parse(open(sys.argv[1],encoding='utf-8').read())" \
            "$n/program/$f" 2>/dev/null \
            && printf '    %s compiles\n' "$f" \
            || { printf '    %s IS BROKEN\n' "$f"; ok=0; }
    done

    if find "$n" -name "_CodeSignature" | grep -q .; then
        printf '    STRAY CODE SIGNATURE - remove it, it breaks the program\n'; ok=0
    fi
    rm -rf "$tmp"

    [ "$ok" = 1 ] || { echo "    DO NOT PUBLISH $zip"; return 1; }
    du -sh "$zip"
    echo ""
}

build macOS   start-nystagmus.sh  "uv-aarch64-apple-darwin.tar.gz uv-x86_64-apple-darwin.tar.gz"
build Windows start-nystagmus.bat "uv-x86_64-pc-windows-msvc.zip"

echo "============================================================"
echo "Attach these to the GitHub Release:"
echo "  $OUTBASE/Nystagmus-macOS.zip"
echo "  $OUTBASE/Nystagmus-Windows.zip"
echo "============================================================"
