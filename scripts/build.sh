#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
python3 scripts/prepare.py 2>&1 | tee logs/prepare.log
cd build/openwrt
make download -j8 2>&1 | tee ../../logs/download.log
# A single diagnostic retry exposes the first real error without hiding exit status.
if ! make -j"${BUILD_JOBS:-2}" V=s 2>&1 | tee ../../logs/build.log; then
  make -j1 V=s 2>&1 | tee ../../logs/build-retry.log
fi
cd ../..
python3 scripts/collect.py
