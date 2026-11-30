#!/usr/bin/env bash
# Reproduce every number and figure of the paper, from the per-frame traces.
#
#   bash run_all.sh
#   IMG_DIR="/path/to/manuscript/images" bash run_all.sh
set -euo pipefail
cd "$(dirname "$0")"

echo "== 1. SPV estimation from the per-frame traces =="
python3 scripts/01_estimate_spv.py

echo; echo "== 2. analysis dataset =="
python3 scripts/02_build_dataset.py

echo; echo "== 3. statistics =="
python3 scripts/03_statistics.py

echo; echo "== 4. direction agreement =="
python3 scripts/04_direction_agreement.py | tail -3

echo; echo "== 5. figures =="
python3 scripts/05_figures.py

echo; echo "Done. Tables in results/, figures in ${IMG_DIR:-results/figures/}."
