#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TP_DIR="${ROOT_DIR}/third_party"
mkdir -p "${TP_DIR}"

clone_if_missing() {
  local name="$1"
  local url="$2"
  local target="${TP_DIR}/${name}"
  if [ -d "${target}/.git" ]; then
    echo "[${name}] Already cloned at ${target}"
  else
    echo "[${name}] Cloning ${url} (shallow --depth 1)..."
    git clone --depth 1 "${url}" "${target}"
  fi
}

clone_if_missing "ALP" "https://github.com/cwida/ALP.git"
clone_if_missing "elf" "https://github.com/Spatio-Temporal-Lab/elf.git"
clone_if_missing "chimp" "https://github.com/panagiotisl/chimp.git"

clone_if_missing "fpzip" "https://github.com/LLNL/fpzip.git"

echo "Done fetching upstream reference repositories into ${TP_DIR}."
