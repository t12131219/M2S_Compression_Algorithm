#!/usr/bin/env python3
"""Evaluate the native float64 Path B residual compressor on staged SDRBench data."""

import argparse
from pathlib import Path
from statistics import mean, median
from time import perf_counter

import numpy as np

from eval_dynamic_bandwidth import ROOT, write_csv
from m2s_compress import M2SCompressor
from m2s_compress.datasets import RAW_DIR
from m2s_compress.pipeline import _CHUNK, _DIRECTORY, _HEADER
from m2s_compress.router.features import extract_chunk_features
from benchmark_verification import verify_chunks

SIZE = 1024
DATASETS = {
    "S3D-11ch": ("S3D_11ch", (16384, 11)),
    "Miranda-7ch": ("Miranda_7ch", (16384, 7)),
    "Miranda-16ch": ("Miranda_16ch", (8192, 16)),
    "XGC-dpot-64ch": ("XGC_dpot_64ch", (4096, 64)),
}
METHODS = {
    "M2S-CR": {},
    "M2S-PathB-NoFallback": dict(enable_fallback=False),
    "M2S-Uni-Router": dict(enable_mv=False),
    **{name: dict(enable_mv=False, enable_router=False, fixed_codec=tag)
       for name, tag in {
           "FPZIP": "fpzip", "Delta-Shuffle-Zstd": "delta_shuffle_zstd",
           "Shuffle-Zstd": "shuffle_zstd", "Zstd": "zstd", "ALP": "alp",
           "Chimp128": "chimp128", "Elf": "elf", "Gorilla": "gorilla", "Patas": "patas",
       }.items()},
}


def residual_modes(payload, columns):
    modes = [0] * 5
    position = _HEADER.size
    while position < len(payload) - 4:
        _, payload_bytes = _CHUNK.unpack_from(payload, position)
        directory = position + _CHUNK.size
        body = directory + columns * _DIRECTORY.size
        for channel in range(columns):
            tag, _, _, parent, offset, _ = _DIRECTORY.unpack_from(
                payload, directory + channel * _DIRECTORY.size)
            if parent >= 0 and tag == 2:
                modes[payload[body + offset + 16]] += 1  # Two binary64 model coefficients.
        position = body + payload_bytes
    return modes


def diagnostics(values):
    chunks = [values[i:i + SIZE] for i in range(0, len(values), SIZE)]
    fits = np.concatenate([extract_chunk_features(chunk)[0] for chunk in chunks])
    # Pearson diagnostic on full columns. Scale before centering, and omit constants.
    scales = np.max(np.abs(values), axis=0)
    normalized = values / np.where(scales > 0, scales, 1.)
    centered = normalized - np.mean(normalized, axis=0)
    norms = np.linalg.norm(centered, axis=0)
    unit = centered / np.where(norms > 0, norms, 1.)
    corr = np.abs(unit.T @ unit)
    np.fill_diagonal(corr, 0)
    return fits.mean(), float(np.max(corr))


def evaluate(name, values, method, options, fit, correlation):
    enc, dec = [], []
    for run in range(4):
        codec = M2SCompressor(chunk_size=SIZE, **options)
        start = perf_counter()
        payload = codec.encode(values)
        enc_s = perf_counter() - start
        start = perf_counter()
        decoded = list(codec.iter_decode(payload))
        assembled = np.concatenate(decoded, axis=0)
        dec_s = perf_counter() - start
        assert assembled.shape == values.shape
        verified = verify_chunks(values, decoded, SIZE, f"{name}/{method}/run {run}")
        if run:
            enc.append(enc_s)
            dec.append(dec_s)
    modes = residual_modes(payload, values.shape[1])
    counts = codec.stats["codec_selection_counts"]
    assert sum(modes) == counts["mv_b"]
    raw, compressed = values.nbytes, len(payload)
    return dict(dataset=name, method=method, rows=len(values), channels=values.shape[1],
                raw_bytes=raw, compressed_bytes=compressed, cr=raw / compressed,
                bpv=8 * compressed / values.size, encode_MB_s=raw / median(enc) / 1e6,
                decode_MB_s=raw / median(dec) / 1e6, decimal_fit_rate=fit, max_abs_r=correlation,
                path_a_count=counts["mv_a"], path_b_pct=100 * sum(modes) / sum(counts.values()),
                **{f"mode_{i}": count for i, count in enumerate(modes)},
                verified_chunks=verified * 4, lossless=True)


def report(path, rows):
    verified = sum(r["verified_chunks"] for r in rows)
    lines = [
        "# SDRBench float64 Path B evaluation", "",
        f"Verified {verified:,} chunks bit-exact as IEEE-754 uint64, including one warm-up and three timed runs.",
        "Throughput uses the median timed run and includes framing and decode assembly. "
        "Path B activation uses all emitted channel frames as the denominator. Decimal fit is "
        "the mean of the per-channel chunk sketch fit rates. Correlation is the largest absolute "
        "off-diagonal Pearson coefficient over the full matrix.", "",
        "M2S-PathB-NoFallback disables the sketch cost veto while retaining correlation filtering, "
        "forest construction, and automatic residual path selection. Path A counts are shown explicitly.",
        "", "| Dataset | Method | CR | bpv | Encode MB/s | Decode MB/s | Fit | Max abs(r) | A count | B % | B modes 0/1/2/3/4 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for r in rows:
        counts = "/".join(str(r[f"mode_{i}"]) for i in range(5))
        lines.append(("| {dataset} | {method} | {cr:.3f} | {bpv:.3f} | {encode_MB_s:.2f} | "
                      "{decode_MB_s:.2f} | {decimal_fit_rate:.3f} | {max_abs_r:.4f} | {path_a_count} | "
                      "{path_b_pct:.1f}% | ").format(**r) + counts + " |")
    lines.extend(["", "| Method | Macro CR | Pooled CR | Mean bpv | Mean encode MB/s | Mean decode MB/s |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"])
    for name in METHODS:
        group = [r for r in rows if r["method"] == name]
        pooled = sum(r["raw_bytes"] for r in group) / sum(r["compressed_bytes"] for r in group)
        macro_cr, bpv, enc, dec = [mean(r[key] for r in group)
                                  for key in ("cr", "bpv", "encode_MB_s", "decode_MB_s")]
        lines.append(f"| {name} | {macro_cr:.3f} | {pooled:.3f} | {bpv:.3f} | {enc:.2f} | {dec:.2f} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    rows = []
    for name, (file, shape) in DATASETS.items():
        with np.load(RAW_DIR / "high_precision" / f"SDRBench_{file}.npz", allow_pickle=False) as archive:
            values = archive["data"]
        if values.dtype != np.float64 or values.shape != shape:
            raise ValueError(f"Unexpected float64 dataset shape or dtype for {name}")
        fit, corr = diagnostics(values)
        for method, options in METHODS.items():
            rows.append(evaluate(name, values, method, options, fit, corr))
        print(f"{name}: verified all {len(METHODS)} methods", flush=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "high_precision_path_b_summary.csv", rows)
    report(args.output_dir / "high_precision_path_b_report.md", rows)


if __name__ == "__main__":
    main()
