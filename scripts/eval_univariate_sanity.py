#!/usr/bin/env python3
"""Bit-exact, repeated univariate codec comparison on the official ALP samples."""

import csv
from pathlib import Path
import sys
from statistics import median
from time import perf_counter

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from m2s_compress import M2SCompressor
from m2s_compress.pipeline import _CHUNK, _DIRECTORY, _HEADER, _ROWS
from m2s_compress.codecs.base import verify_lossless
from m2s_compress.codecs.general_codecs import get_codec

DATA = ROOT / "third_party" / "ALP" / "data"
CHUNK = 1024
BASELINES = ("gorilla", "chimp", "chimp128", "patas", "elf", "alp", "fpzip", "zstd", "lz4",
             "shuffle_zstd", "shuffle_lz4", "delta_shuffle_zstd")


def load_samples():
    datasets = []
    for path in sorted((DATA / "1_rg_data_sample").glob("*.bin")):
        values = np.fromfile(path, dtype="<f8")
        if path.stat().st_size != 1_048_576 or values.size != 131_072:
            raise ValueError(f"unexpected 1-MB ALP sample size: {path}")
        datasets.append(("Suite1", path.stem, values.reshape(-1, 1)))
    for path in sorted((DATA / "samples").glob("*.csv")):
        frame = pd.read_csv(path, header=None)
        numeric = pd.to_numeric(frame.iloc[:, 0], errors="raise").to_numpy(dtype=np.float64)
        if numeric.size != 1024:
            raise ValueError(f"expected 1,024 values in {path}, found {numeric.size}")
        datasets.append(("Suite2", path.stem, numeric.reshape(-1, 1)))
    if len([d for d in datasets if d[0] == "Suite1"]) != 5:
        raise ValueError("Suite 1 must contain five binary files")
    if len([d for d in datasets if d[0] == "Suite2"]) != 31:
        raise ValueError("Suite 2 must contain 31 CSV files")
    return datasets


def codec_roundtrip(values, codec, chunked=True):
    parts = [values[i:i + CHUNK] for i in range(0, len(values), CHUNK)] if chunked else [values]
    encoded, decoded = [], []
    for part in parts:
        payload = codec.encode(np.ascontiguousarray(part[:, 0]))
        encoded.append(payload)
        decoded.append(codec.decode(payload, count=len(part)))
    result = np.concatenate(decoded).reshape(-1, 1)
    if not verify_lossless(values, result):
        raise RuntimeError("baseline failed IEEE-754 uint64 verification")
    return sum(map(len, encoded))


def evaluate(name, values, method, factory, chunked=True):
    def once():
        codec = factory()
        if method == "M2S-CR":
            payload = codec.encode(values)
            if codec.stats["mv_edge_activation_ratio"] != 0.0:
                raise RuntimeError("M2S-CR M=1 activated an MV edge")
            decoded = codec.decode(payload)
            if not verify_lossless(values, decoded):
                raise RuntimeError("M2S-CR failed IEEE-754 uint64 verification")
            return len(payload), codec.stats["mv_edge_activation_ratio"]
        return codec_roundtrip(values, codec, chunked), 0.0

    size, edge_ratio = once()
    enc_times, dec_times = [], []
    for _ in range(3):
        codec = factory()
        start = perf_counter()
        if method == "M2S-CR":
            payload = codec.encode(values)
        else:
            payload = None
            # Each chunk's independent encode is timed as one complete operation.
            chunks = [values[i:i + CHUNK] for i in range(0, len(values), CHUNK)] if chunked else [values]
            payloads = [codec.encode(np.ascontiguousarray(part[:, 0])) for part in chunks]
            payload = payloads
        enc_times.append(perf_counter() - start)
        start = perf_counter()
        if method == "M2S-CR":
            decoded = codec.decode(payload)
        else:
            chunks = [values[i:i + CHUNK] for i in range(0, len(values), CHUNK)] if chunked else [values]
            decoded = np.concatenate([codec.decode(blob, count=len(part)) for blob, part in zip(payload, chunks)]).reshape(-1, 1)
        dec_times.append(perf_counter() - start)
        if not verify_lossless(values, decoded):
            raise RuntimeError(f"{name}/{method} timed round failed bit-exact verification")
        if method == "M2S-CR" and codec.stats["mv_edge_activation_ratio"] != 0.0:
            raise RuntimeError("M2S-CR M=1 activated an MV edge")
    enc, dec = median(enc_times), median(dec_times)
    byte_count = size if method == "M2S-CR" else (sum(map(len, payload)) if isinstance(payload, list) else size)
    chunk_count = (len(values) + CHUNK - 1) // CHUNK
    frame_overhead = _HEADER.size + _ROWS.size + chunk_count * (_CHUNK.size + _DIRECTORY.size)
    framed_bytes = None
    if method == "M2S-CR":
        framed_bytes = byte_count
    elif chunked:
        fixed = M2SCompressor(chunk_size=CHUNK, enable_mv=False, enable_router=False, fixed_codec=method)
        framed = fixed.encode(values)
        if not framed.startswith(b"M2S\x04") or not verify_lossless(values, fixed.decode(framed)):
            raise RuntimeError(f"{name}/{method} framed round trip failed")
        framed_bytes = len(framed)
    return {"dataset": name, "method": method, "granularity": "chunked-1024" if chunked else "native-bulk",
            "raw_bytes": values.nbytes, "compressed_bytes": byte_count,
            "framing_bytes": frame_overhead if chunked else "",
            "raw_payload_bpv": 8 * (byte_count - (frame_overhead if method == "M2S-CR" else 0)) / values.size,
            "same_framing_bpv": 8 * framed_bytes / values.size if framed_bytes is not None else "",
            "bpv": 8 * byte_count / values.size, "CR": values.nbytes / byte_count,
            "encode_MB_s": values.nbytes / enc / 1e6, "decode_MB_s": values.nbytes / dec / 1e6,
            "mv_edge_activation_ratio": edge_ratio}


def main():
    records = []
    for suite, name, values in load_samples():
        print(f"{suite} {name} {values.shape}", flush=True)
        baselines = []
        for codec_name in BASELINES:
            row = evaluate(name, values, codec_name, lambda n=codec_name: get_codec(n))
            baselines.append(row)
        best = min(row["bpv"] for row in baselines)
        winner = min(baselines, key=lambda row: row["bpv"])
        framed_best = min(row["same_framing_bpv"] for row in baselines)
        for row in baselines:
            records.append(dict(suite=suite, **row, best_fixed_same_framing_bpv=framed_best,
                                gap_to_best_fixed_bpv=row["same_framing_bpv"] - framed_best))
        records.append({"suite": suite, "dataset": name, "method": "Best-Fixed-Univariate",
                        "granularity": "chunked-1024", "raw_bytes": values.nbytes,
                        "compressed_bytes": winner["compressed_bytes"], "bpv": best,
                        "raw_payload_bpv": winner["raw_payload_bpv"],
                        "same_framing_bpv": framed_best, "best_fixed_same_framing_bpv": framed_best,
                        "framing_bytes": winner["framing_bytes"],
                        "CR": winner["CR"], "encode_MB_s": winner["encode_MB_s"],
                        "decode_MB_s": winner["decode_MB_s"], "mv_edge_activation_ratio": 0.0,
                        "gap_to_best_fixed_bpv": 0.0})
        m2s = evaluate(name, values, "M2S-CR", lambda: M2SCompressor(chunk_size=CHUNK))
        records.append({"suite": suite, **m2s, "gap_to_best_fixed_bpv": m2s["same_framing_bpv"] - framed_best,
                        "best_fixed_same_framing_bpv": framed_best})
        if suite == "Suite1":
            for codec_name in ("alp", "zstd"):
                row = evaluate(name, values, f"{codec_name}-native-bulk", lambda n=codec_name: get_codec(n), chunked=False)
                records.append({"suite": suite, **row, "gap_to_best_fixed_bpv": "", "best_fixed_same_framing_bpv": ""})
    out = ROOT / "results"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "univariate_sanity_summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    lines = ["# Univariate sanity evaluation", "", "All methods passed IEEE-754 uint64 bit-exact round trips. Timings use one warm-up and the median of three measured encode/decode runs. Fixed baselines and M2S use independent 1,024-row chunks. Suite 1 also reports full-stream native ALP and Zstd. Same-framing bpv measures verified M2S v4 streams for each fixed codec. The envelope and directory add 36 B for one chunk. Native root payloads can omit redundant row counts inside the envelope. Raw M2S payload bpv excludes only the envelope and directory. The fixed oracle selects the smallest codec separately for each framing. The gap uses same-framing bpv throughout and is blank for the bulk layouts.", "", "| Suite | Dataset | Method | Raw payload bpv | Same-framing bpv | CR | Encode MB/s | Decode MB/s | Gap to best fixed bpv |", "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in records:
        framed = f"{r['same_framing_bpv']:.5f}" if r["same_framing_bpv"] != "" else "—"
        gap = f"{r['gap_to_best_fixed_bpv']:.5f}" if r["gap_to_best_fixed_bpv"] != "" else "—"
        lines.append(f"| {r['suite']} | {r['dataset']} | {r['method']} | {r['raw_payload_bpv']:.5f} | {framed} | {r['CR']:.5f} | {r['encode_MB_s']:.3f} | {r['decode_MB_s']:.3f} | {gap} |")
    (out / "univariate_sanity_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for suite in ("Suite1", "Suite2"):
        subset = [r for r in records if r["suite"] == suite and r["method"] == "M2S-CR"]
        print(f"{suite}: datasets={len(subset)}, mean CR={np.mean([r['CR'] for r in subset]):.4f}, mean bpv={np.mean([r['bpv'] for r in subset]):.4f}", flush=True)


if __name__ == "__main__":
    main()
