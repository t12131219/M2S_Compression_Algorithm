#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TP_DIR="${ROOT_DIR}/third_party"
mkdir -p "${TP_DIR}"

fetch_pinned() {
  local name="$1" url="$2" commit="$3"
  local target="${TP_DIR}/${name}"
  if [ ! -e "${target}" ]; then
    if [ -L "${TP_DIR}" ]; then
      echo "[${name}] Missing from linked cache ${TP_DIR}" >&2
      return 1
    fi
    local staging
    staging="$(mktemp -d "${TP_DIR}/.${name}.XXXXXX")"
    if ! (git -C "${staging}" init -q &&
          git -C "${staging}" remote add origin "${url}" &&
          git -C "${staging}" fetch --depth 1 origin "${commit}" &&
          git -C "${staging}" checkout -q --detach FETCH_HEAD &&
          mv -T "${staging}" "${target}"); then
      rm -rf -- "${staging}"
      return 1
    fi
  fi

  local head
  head="$(git -C "${target}" rev-parse --verify HEAD)"
  if [ "${head}" != "${commit}" ]; then
    echo "[${name}] HEAD is ${head}, expected ${commit}" >&2
    return 1
  fi
  echo "[${name}] Verified ${head}"
}

fetch_pinned ALP https://github.com/cwida/ALP.git 31ca0ed11c93c99d3f5b5c30e01a3e1c3832d3ce
fetch_pinned fpzip https://github.com/LLNL/fpzip.git 9e8a61e2e8c404e2a21e3769109f9e349ed51f5f
fetch_pinned elf https://github.com/Spatio-Temporal-Lab/elf.git 64e0d6004be322d9d8eaf9931e371df202f1a0eb
fetch_pinned chimp https://github.com/panagiotisl/chimp.git 320d397157c7e0696b3c64dc1711fc17a3add3da
