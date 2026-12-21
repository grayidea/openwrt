#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
python3 scripts/chinadns-preflight.py 2>&1 | tee logs/chinadns-source.log
python3 scripts/prepare.py 2>&1 | tee logs/prepare.log
make -C build/openwrt download -j8 2>&1 | tee logs/download.log
bash scripts/compile.sh
python3 scripts/collect.py
