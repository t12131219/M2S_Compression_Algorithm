#!/usr/bin/env python3
"""Reproduce the four published SDRBench binary64 NPZ windows from Argonne's mirror.

Source arrays are little-endian and C-order. Each range below is expressed in
64-bit elements and converted to inclusive HTTP byte offsets by read_range().
"""
import argparse
import hashlib
import io
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np

OUTPUT = Path(__file__).resolve().parents[1] / "data/raw/high_precision"
MIRANDA = "miranda/resolve/main/256x384x384"
S3D = "s3d/resolve/main/s3d/stat_planar.1.1000E-03.field.d64"
XGC = "xgc/resolve/main/xgc/xgc.3d.08100.bp_dpot_20694x512_double"
BASE = "https://huggingface.co/datasets/sdrbench/"
MIRANDA_FIELDS = ("density", "diffusivity", "pressure", "velocityx", "velocityy", "velocityz", "viscocity")
S3D_FIELDS = tuple(f"species_thermo_{index}" for index in range(11))
SPECS = {
    "Miranda_7ch": ((16384, 7), "4670597020f8cb4788d959822aec84b9d30c3c9c42f1f393d34a64188df0c9b2"),
    "Miranda_16ch": ((8192, 16), "ddbd244304403a93cbc695097b2d2ddfaf8f2ad1229675dbd3b7f250a9e893d5"),
    "S3D_11ch": ((16384, 11), "a703282511cea3f9a9ed8bbd9dac3ad90a51ffeb12b8fd4ebf164425bc3b6f75"),
    "XGC_dpot_64ch": ((4096, 64), "39c04fd0e41e382ce7ac66a5d1a1546027c03db60b528c00ab44da1d4f835be6"),
}


def read_range(source, start, count):
    url = BASE + source
    first, stop = 8 * start, 8 * (start + count)
    interval = f"{first}-{stop - 1}"
    request = Request(url, headers={"Range": f"bytes={interval}", "Accept-Encoding": "identity"})
    with urlopen(request, timeout=120) as response:
        content_range = response.headers.get("Content-Range", "")
        if response.status != 206 or not content_range.startswith(f"bytes {interval}/"):
            raise OSError(f"{url} did not return requested bytes {interval}: {content_range}")
        data = response.read(stop - first + 1)
    if len(data) != stop - first:
        raise OSError(f"{url} returned {len(data)} bytes for {interval}")
    return np.frombuffer(data, dtype="<f8")


def extract(name):
    if name == "Miranda_7ch":
        data = [read_range(f"{MIRANDA}/{field}.d64", 128 * 384 * 384, 16384)
                for field in MIRANDA_FIELDS]
        return dict(data=np.column_stack(data), columns=np.array(MIRANDA_FIELDS))
    if name == "Miranda_16ch":
        data = [read_range(f"{MIRANDA}/{field}.d64", z * 384 * 384 + 100 * 384, 8192)
                for z in range(120, 128) for field in ("pressure", "density")]
        return dict(data=np.column_stack(data))
    if name == "S3D_11ch":
        # Source shape: (11, 500, 500, 500); preserve upstream field indices.
        data = [read_range(S3D, v * 500**3 + 250 * 500 * 500 + 200 * 500, 16384)
                for v in range(len(S3D_FIELDS))]
        return dict(data=np.column_stack(data))
    # dpot/08100 source shape: (20694, 512). Read rows 0:4096, keep columns 0:64.
    return dict(data=read_range(XGC, 0, 4096 * 512).reshape(4096, 512)[:, :64].copy())


def verify(blob, shape, checksum):
    actual = hashlib.sha256(blob).hexdigest()
    if actual != checksum:
        raise ValueError(f"SHA-256 {actual}, expected {checksum}")
    with np.load(io.BytesIO(blob), allow_pickle=False) as archive:
        if archive["data"].shape != shape or archive["data"].dtype != np.dtype("<f8"):
            raise ValueError("unexpected data shape or dtype")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true", help="Verify existing NPZs offline")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    failed = False
    for name, (shape, checksum) in SPECS.items():
        path = args.output_dir / f"SDRBench_{name}.npz"
        try:
            if args.verify_only or path.exists():
                verify(path.read_bytes(), shape, checksum)
            else:
                buffer = io.BytesIO()
                np.savez_compressed(buffer, **extract(name))
                blob = buffer.getvalue()
                verify(blob, shape, checksum)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(blob)
            print(f"{path.name}: OK {checksum}")
        except (ValueError, OSError) as error:
            print(f"{path.name}: FAIL {error}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
