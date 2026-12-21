#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
cd build/openwrt
# Retry once with one job to expose the actual first package error.
if ! make -j"${BUILD_JOBS:-2}" V=s 2>&1 | tee ../../logs/build.log; then
  make -j1 V=s 2>&1 | tee ../../logs/build-retry.log
fi
