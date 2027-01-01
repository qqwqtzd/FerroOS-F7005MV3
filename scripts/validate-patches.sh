#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
#
# Validate that patches/*.patch apply cleanly to an upstream FerroOS tag.
# Usage: scripts/validate-patches.sh [upstream-tag]   (default: v7.0.2)
set -eu

REF="${1:-v7.0.2}"
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/f7005mv3-validate.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT INT TERM

echo "==> cloning Heroicus/FerroOS @ ${REF} (shallow)"
git clone --quiet --depth 1 --branch "$REF" \
  https://github.com/Heroicus/FerroOS "$TMP/upstream"

cd "$TMP/upstream"
COUNT=0
for p in "$ROOT"/patches/*.patch; do
  [ -f "$p" ] || { echo "no patches found under $ROOT/patches" >&2; exit 1; }
  echo "==> git apply --3way $(basename "$p")"
  git apply --3way --whitespace=nowarn "$p"
  COUNT=$((COUNT + 1))
done
echo "==> applied ${COUNT} patch(es)"

grep -qx 'CONFIG_TARGET_zte_zx279133_DEVICE_zte_f7005mv3=y' configs/ferroos-f7005mv3.defconfig
grep -q '"id": "zte-f7005mv3"' .github/workflows/build-matrix.yml
grep -q 'define Device/zte_f7005mv3' target/linux/zte/image/pon-onus.mk

echo "OK: patch stack applies cleanly to FerroOS ${REF}"
