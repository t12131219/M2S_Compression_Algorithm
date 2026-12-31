#!/usr/bin/env python3
"""Measure compression and routing as decimal-place precision increases."""

import argparse
import csv
from functools import partial
import json
from pathlib import Path

import numpy as np

from run_benchmark import ROOT, _evaluate
from codec_families import UNIVARIATE_FAMILIES
from m2s_compress import M2SCompressor, make_c3_static_mcc

BETAS = (1, 2, 3, 4, 6, 8, 10, 12, 14, 16)
ROWS, CHANNELS, CHUNK_SIZE = 8192, 16, 1024
FIXED = ("gorilla", "chimp128", "patas", "elf", "alp", "fpzip", "zstd")
FAMILIES = {"path_a": ("mv_a",), "path_b": ("mv_b",), **UNIVARIATE_FAMILIES}
METRICS = ("compression_ratio", "Bits/val", "Encode MB/s", "Decode MB/s")


def coupled_series():
    t = np.arange(ROWS, dtype=np.float64)
    temperature = 21 + 2.4 * np.sin(2 * np.pi * t / 1536) + 0.00012 * t
    pressure = 7 + 0.8 * np.cos(2 * np.pi * t / 1170) + 0.2 * np.sin(2 * np.pi * t / 389)
    anchors = np.column_stack((temperature, pressure))
    j = np.arange(CHANNELS - 2)
    noise = np.random.default_rng(42).normal(0, 0.002, size=(ROWS, len(j)))
    sensors = anchors[:, j % 2] * (0.85 + 0.04 * j) + (j - 6) * 0.16 + noise
    return np.column_stack((anchors, sensors))


def evaluate():
    full = coupled_series()
    methods = {
        name: partial(M2SCompressor, enable_mv=False, enable_router=False, fixed_codec=name)
        for name in FIXED
    }
    methods.update({"Static-CrossColumn-ALP": make_c3_static_mcc, "M2S-CR": M2SCompressor})
    records = []
    for beta in BETAS:
        # Python's binary64 round avoids NumPy's intermediate scale/unscale rounding.
        values = full if beta == 16 else np.fromiter(
            (round(float(value), beta) for value in full.flat), dtype=np.float64,
            count=full.size,
        ).reshape(full.shape)
        for method, make_codec in methods.items():
            result = _evaluate("CoupledSensors", method, values, make_codec(chunk_size=CHUNK_SIZE), 10.)
            counts = json.loads(result["codec_selection_counts"])
            total = result["verified_chunks"] * CHANNELS
            family_counts = {
                key: sum(counts.get(codec, 0) for codec in family)
                for key, family in FAMILIES.items()
            }
            if sum(family_counts.values()) != total or sum(counts.values()) != total:
                raise RuntimeError(f"β={beta}/{method}: incomplete routing counts")
            family_counts["univariate"] = sum(family_counts[key] for key in UNIVARIATE_FAMILIES)
            records.append({
                "beta": beta, "input_precision": "unrounded binary64" if beta == 16 else "decimal places",
                "method": method, "rows": ROWS, "channels": CHANNELS,
                **{key: result[key] for key in (*METRICS, "codec_selection_counts",
                                                 "verified_chunks", "lossless")},
                "channel_chunks": total,
                **{f"{key}_pct": 100 * count / total for key, count in family_counts.items()},
            })
    return records


def write_report(path, records):
    first, *_, last = (row for row in records if row["method"] == "M2S-CR")
    def change(label, field):
        start, end = first[field], last[field]
        if start == end:
            return f"{label} stays at {start:.2f}%"
        verb = "rises" if end > start else "drops"
        return f"{label} {verb} from {start:.2f}% to {end:.2f}%"

    lines = [
        "# Decimal precision sensitivity", "",
        f"100% IEEE-754 uint64 bit-exact verification across {len(records)} runs and "
        f"{sum(row['verified_chunks'] for row in records):,} chunks.", "",
        "Inspired by *Elf* (PVLDB 2023, §6.3 and Fig. 8) and "
        "*ALP* (SIGMOD 2024, §2.5). This sweep varies decimal places after the point. "
        "The β=16 endpoint is the original unrounded binary64 input.", "",
        "Each level uses the same 8,192 rows, two smooth anchor signals and 14 affine-coupled "
        "sensors with Gaussian noise (σ=0.002, seed 42). Baselines encode each channel independently "
        "in the same 1,024-row M2S framing. Timings include framing and exclude verification.", "",
        "Routing shares count emitted channel frames. Each run contains 128 channel frames. "
        "The univariate families partition the univariate share and use the same total "
        "denominator as Path A and Path B. XOR includes Elf and Patas.", "",
        "## M2S-CR routing", "",
        f"At β={first['beta']}, Path A accounts for {first['path_a_pct']:.2f}% of channel frames. "
        f"At the unrounded endpoint, Path A accounts for {last['path_a_pct']:.2f}%, Path B "
        f"for {last['path_b_pct']:.2f}%, and univariate codecs for {last['univariate_pct']:.2f}%. "
        f"Across these endpoints, {change('ALP', 'alp_pct')}, {change('XOR', 'xor_pct')}, "
        f"and {change('Zstd-family share', 'zstd_pct')}.", "",
        "| β | Path A % | Path B % | Univariate % | ALP % | XOR % | FPzip % | Zstd % | LZ4 % | Constant/RLE % |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in records:
        if row["method"] == "M2S-CR":
            shares = ("path_a", "path_b", "univariate", *UNIVARIATE_FAMILIES)
            lines.append(f"| {row['beta']} | " + " | ".join(f"{row[f'{key}_pct']:.5f}" for key in shares) + " |")
    lines.extend(["", "## Compression and throughput", "",
                  "| β | Method | CR | Bits/val | Encode MB/s | Decode MB/s |",
                  "| ---: | --- | ---: | ---: | ---: | ---: |"])
    for row in records:
        lines.append("| {beta} | {method} | {compression_ratio:.3f} | {Bits/val:.3f} | "
                     "{Encode MB/s:.2f} | {Decode MB/s:.2f} |".format(**row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    records = evaluate()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "precision_sensitivity_summary.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    write_report(args.output_dir / "precision_sensitivity_report.md", records)


if __name__ == "__main__":
    main()
