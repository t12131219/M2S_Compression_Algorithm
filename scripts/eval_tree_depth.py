#!/usr/bin/env python3
"""Measure the compression and selective-read trade-off across forest depths."""

import argparse
import csv
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from m2s_compress.codecs.base import verify_lossless
from m2s_compress.datasets import PROCESSED_DIR, RAW_DIR, benchmark_row_limit, load_dataset
from m2s_compress.pipeline import M2SCompressor, _CHUNK, _DIRECTORY, _forest_order

from benchmark_verification import verify_chunks

DATASETS = {"JenaClimate": 14, "Weather": 21, "AppliancesEnergy": 28, "Electricity": 321, "Traffic": 862}
DEPTHS = {1: "1 (Star)", 2: "2", 3: "3", 0: "inf (MST)"}


def _frame_depths(frame, channels):
    parents = []
    offset = _CHUNK.size
    for _ in range(channels):
        _, _, _, parent, _, _ = _DIRECTORY.unpack_from(frame, offset)
        offset += _DIRECTORY.size
        parents.append(parent)
    depths = np.zeros(channels, dtype=np.int64)
    for column in _forest_order(parents):
        parent = parents[column]
        if parent != -1:
            depths[column] = depths[parent] + 1
    return depths


def _evaluate(values, depth, chunk_size, sampled):
    channels = values.shape[1]
    encoder = M2SCompressor(chunk_size=chunk_size, max_depth=depth)
    frames = list(encoder.iter_encode((values,), channels))
    depths = np.array([_frame_depths(frame, channels) for frame in frames[1:-1]])
    deepest = int(np.argmax(depths.max(axis=0)))
    max_depth = int(depths[:, deepest].max())
    if depth and max_depth > depth:
        raise RuntimeError(f"observed depth {max_depth} exceeds D={depth}")
    expected_counts = np.sum(depths + 1, axis=0)
    max_raf_column = int(np.argmax(expected_counts))
    query_columns = dict.fromkeys([*sampled, deepest, max_raf_column])
    payload = b"".join(frames)
    del frames
    decoder = M2SCompressor()
    start = perf_counter()
    decoded = decoder.decode(payload)
    full_ms = (perf_counter() - start) * 1e3
    if not verify_lossless(values, decoded):
        raise RuntimeError("full decode failed bit-exact verification")
    del decoded
    verified = verify_chunks(values, decoder.iter_decode(payload), chunk_size, f"D={depth}")

    times, amplifications = [], []
    for column in query_columns:
        start = perf_counter()
        decoded, stats = decoder.decode_column_with_stats(payload, column)
        times.append((perf_counter() - start) * 1e3)
        if not verify_lossless(values[:, column], decoded):
            raise RuntimeError(f"column {column} failed bit-exact verification")
        if stats["chunks"] != len(depths) or stats["columns_decoded"] != expected_counts[column]:
            raise RuntimeError(f"column {column} decoded an unexpected number of ancestors")
        amplifications.append(stats["read_amplification_factor"])

    return {
        "verified_chunks": verified,
        "lossless": True,
        "depth": depth if depth else "inf",
        "cr": values.nbytes / len(payload),
        "bits_per_value": 8 * len(payload) / values.size,
        "mv_edge_pct": 100 * encoder.stats["mv_edge_activation_ratio"],
        "max_empirical_depth": max_depth,
        "queries": len(query_columns),
        "deepest_leaf_column": deepest,
        "max_raf_column": max_raf_column,
        "mean_raf": float(np.mean(amplifications)),
        "max_raf": max(amplifications),
        "mean_query_ms": float(np.mean(times)),
        "worst_query_ms": max(times),
        "full_decode_ms": full_ms,
    }


def _write_report(path, records, chunk_size):
    lines = [
        "# Tree-depth Pareto benchmark", "",
        f"100% IEEE-754 uint64 bit-exact verification across {len(records)} runs and "
        f"{sum(row['verified_chunks'] for row in records):,} chunks, plus all selective queries.", "",
        f"Each run used {chunk_size:,}-row chunks, the configured dataset row and cell limits, "
        "and the default adaptive routing and residual cost gate. Compression ratios include "
        "stream framing. MV edge percentage is the share of available forest edge slots used.", "",
        "D=1 uses the existing shortlist of 16 candidate parents per channel. Deeper searches "
        "consider all correlations above the threshold. The unbounded search honors directional "
        "residual eligibility when merging and rooting trees.", "",
        "Each depth uses the same sample of up to 40 columns per dataset. Queries also include "
        "the deepest leaf in any chunk and the column with the largest number of decoded "
        "ancestors across all chunks, when those columns are outside the sample. RAF is the "
        "number of column payloads decoded per chunk, including the requested column. Query "
        "latencies are single in-memory whole-column queries. All full and selective decodes "
        "passed IEEE-754 word comparisons.", "",
        "| Dataset | Rows | Channels | D | CR | Bits/val | MV edges | Max depth | Queries | Mean RAF | Max RAF | Mean query (ms) | Worst query (ms) | Full decode (ms) |",
        "| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in records:
        label = DEPTHS[0 if row["depth"] == "inf" else row["depth"]]
        lines.append(
            "| {dataset} | {rows} | {channels} | {label} | {cr:.3f} | {bits_per_value:.3f} | "
            "{mv_edge_pct:.2f}% | {max_empirical_depth} | {queries} | {mean_raf:.3f} | {max_raf:.3f} | "
            "{mean_query_ms:.3f} | {worst_query_ms:.3f} | {full_decode_ms:.3f} |".format(label=label, **row)
        )
    lines.extend([
        "", "## Compression ratio versus maximum RAF", "",
        "A depth is on the frontier if no depth has at least as much compression "
        "and at most as much maximum RAF, with a strict improvement in either metric. "
        "Tied depths are listed together.", "",
        "| Dataset | Frontier depths |", "| --- | --- |",
    ])
    for dataset in DATASETS:
        runs = [row for row in records if row["dataset"] == dataset]
        frontier = []
        for row in runs:
            dominated = any(
                other["cr"] >= row["cr"] and other["max_raf"] <= row["max_raf"]
                and (other["cr"] > row["cr"] or other["max_raf"] < row["max_raf"])
                for other in runs
            )
            if not dominated:
                frontier.append(str(row["depth"]))
        lines.append(f"| {dataset} | {', '.join(frontier)} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "benchmark_config.yaml")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--cache-dir", type=Path, default=PROCESSED_DIR)
    args = parser.parse_args()
    with args.config.open(encoding="utf-8") as source:
        config = yaml.safe_load(source)

    rng = np.random.default_rng(config.get("seed", 42))
    chunk_size = config["chunk_size"]
    records = []
    for dataset, channels in DATASETS.items():
        values = load_dataset(dataset, raw_dir=args.raw_dir, cache_dir=args.cache_dir,
                              max_rows=benchmark_row_limit(dataset, config))
        if values.shape[1] != channels:
            raise RuntimeError(f"{dataset} has {values.shape[1]} channels, expected {channels}")
        sampled = rng.choice(channels, min(40, channels), replace=False)
        for depth, label in DEPTHS.items():
            metrics = _evaluate(values, depth, chunk_size, sampled)
            records.append({"dataset": dataset, "rows": len(values), "channels": channels, **metrics})
            print(f"{dataset} D={label} CR {metrics['cr']:.3f} "
                  f"max RAF {metrics['max_raf']:.3f} depth {metrics['max_empirical_depth']}", flush=True)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "tree_depth_summary.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    _write_report(args.output_dir / "tree_depth_report.md", records, chunk_size)


if __name__ == "__main__":
    main()
