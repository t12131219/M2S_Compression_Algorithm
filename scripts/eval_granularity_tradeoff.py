#!/usr/bin/env python3
"""Measure matched M2S chunks and Parquet row groups on the uncapped corpus."""

import argparse
from collections import defaultdict
from functools import partial
from math import ceil
import os
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import yaml

from eval_causal_ablations import DATASETS, RESULTS, write_csv
from eval_file_formats import decode_parquet, encode_parquet
from eval_queries_and_multicore import assert_bits, assert_sums, filter_pair
from eval_storage_query_tradeoff import PARQUET_OPTIONS, PreadSource, native_query, warm_file
from m2s_compress import M2SCompressor
from m2s_compress.codecs.native_bridge import NativeFileQueryStream, NativeQueryStream
from m2s_compress.datasets import load_dataset

LENGTHS = (1024, 2048, 4096, 16384, 65536)
NATIVE_OPTIONS = {
    "M2S-CR": {},
    "M2S-Uni": {"enable_mv": False},
    "M2S-Star-ZM": {"enable_zone_map": True},
}
FORMATS = (*NATIVE_OPTIONS, *PARQUET_OPTIONS)
QUERY_FORMATS = ("M2S-Star-ZM", "Parquet-Zstd-Dict", "Parquet-Zstd-Plain")
REGIMES = ("In memory", "Warm file", "Cold file")
QUERIES = ("Q1 Full", "Q3 Projection 1%", "Q5 Filter-SUM")
TRIALS = 3
RAW_BYTES = 760_210_408
REFERENCE_BYTES = 170_619_382


def capacity(values, dataset, n, rng, directory):
    common = dict(dataset=dataset, chunk_size=n, rows=len(values), cols=values.shape[1],
                  raw_bytes=values.nbytes, suite="Capacity")
    for trial in range(TRIALS + 1):
        for order, fmt in enumerate(rng.permutation(FORMATS), 1):
            if fmt in NATIVE_OPTIONS:
                codec = M2SCompressor(chunk_size=n, **NATIVE_OPTIONS[fmt])
                encode, decode = codec.encode, codec.decode
            else:
                encode = partial(encode_parquet, row_group_size=n, compression="zstd",
                                 compression_level=3, **PARQUET_OPTIONS[fmt])
                decode = decode_parquet
            start = perf_counter()
            payload = encode(values)
            encode_s = perf_counter() - start
            start = perf_counter()
            decoded = decode(payload)
            decode_s = perf_counter() - start
            assert_bits(decoded, values)
            del decoded
            if trial == 0 and dataset in DATASETS and fmt in QUERY_FORMATS:
                with (directory / fmt).open("wb") as output:
                    output.write(payload)
                    output.flush()
                    os.fsync(output.fileno())
            extra = {}
            if fmt in NATIVE_OPTIONS:
                counts = codec.stats["codec_selection_counts"]
                extra["mv_a_pct"] = 100 * counts.get("mv_a", 0) / sum(counts.values())
            yield dict(common, format=fmt, trial=trial, execution_order=order, verified=True,
                       compressed_bytes=len(payload), encode_wall_s=encode_s, decode_wall_s=decode_s, **extra)
            del payload


def arrow_filter(file, predicate, target, threshold):
    total, matches = 0., 0
    for group in range(file.num_row_groups):
        stats = file.metadata.row_group(group).column(predicate).statistics
        if stats is not None and stats.has_min_max and stats.max <= threshold:
            continue
        column = file.read_row_group(group, [f"c{predicate}"], use_threads=False)[0]
        mask = pc.greater(column, threshold)
        count = pc.sum(mask).as_py() or 0
        if count:
            matches += count
            if target != predicate:
                column = file.read_row_group(group, [f"c{target}"], use_threads=False)[0]
            total += pc.sum(pc.filter(column, mask)).as_py()
    return total, matches


def query_trials(values, dataset, n, rng, directory):
    columns = np.arange(values.shape[1])
    projection = np.sort(rng.choice(columns, ceil(len(columns) * .01), replace=False))
    predicate, target, threshold, _ = filter_pair(values)
    mask = values[:, predicate] > threshold
    expected_sum, matches = float(values[mask, target].sum()), int(mask.sum())
    paths = {fmt: directory / fmt for fmt in QUERY_FORMATS}
    native_fmt = QUERY_FORMATS[0]
    streams = {fmt: NativeQueryStream(paths[fmt].read_bytes()) if fmt == native_fmt else
               pq.ParquetFile(pa.BufferReader(paths[fmt].read_bytes()), pre_buffer=False)
               for fmt in QUERY_FORMATS}
    files = {fmt: NativeFileQueryStream(paths[fmt], *values.shape, chunk_size=n) if fmt == native_fmt else
             pq.ParquetFile(paths[fmt], pre_buffer=False) for fmt in QUERY_FORMATS}
    try:
        for query, selected in zip(QUERIES, (columns, projection, None), strict=True):
            names = [f"c{col}" for col in selected] if selected is not None else None
            for regime in REGIMES:
                cold = regime == "Cold file"
                for trial in range(TRIALS + 1):
                    for order, fmt in enumerate(rng.permutation(QUERY_FORMATS), 1):
                        path = paths[fmt]
                        stream = streams[fmt] if regime == "In memory" else files[fmt]
                        if regime == "Warm file":
                            warm_file(path)
                        resident = None
                        if fmt == native_fmt:
                            case = selected if selected is not None else (predicate, target, threshold)
                            if regime == "In memory":
                                output, stats = (stream.scan_cols(case) if selected is not None
                                                 else stream.filter_sum(*case))
                                elapsed, actual_matches = stats.wall_s, stats.rows_matched
                            else:
                                output, stats = native_query(stream, query, case, cold)
                                elapsed, actual_matches = stats["wall_s"], stats["rows_matched"]
                                resident = stats["cache_resident_pages"]
                            boundary = "Native C++"
                        else:
                            if cold:
                                with open(path, "rb") as fh:
                                    os.fsync(fh.fileno())
                                with PreadSource(path) as source:
                                    resident, _ = source.evict()
                                    if resident:
                                        resident, _ = source.evict()
                            start = perf_counter()
                            if selected is None:
                                output, actual_matches = arrow_filter(stream, predicate, target, threshold)
                            else:
                                table = stream.read(columns=names, use_threads=False)
                                output = np.stack([column.to_numpy() for column in table.columns])
                            elapsed = perf_counter() - start
                            boundary = "PyArrow / preloaded metadata / Arrow C++ compute"
                        if cold and resident != 0:
                            raise RuntimeError(f"{dataset}/{fmt}/{n}: {resident} file pages resident")
                        if selected is None:
                            assert_sums(output, expected_sum)
                            assert actual_matches == matches
                        else:
                            for col, decoded in zip(selected, output, strict=True):
                                assert_bits(decoded, values[:, col])
                        del output
                        yield dict(suite="Query", dataset=dataset, format=fmt, chunk_size=n,
                                   rows=len(values), cols=values.shape[1], raw_bytes=values.nbytes,
                                   compressed_bytes=path.stat().st_size, trial=trial, execution_order=order,
                                   query=query, regime=regime, execution_path=boundary,
                                   projected_columns=len(selected) if selected is not None else None,
                                   filter_col=predicate if selected is None else None,
                                   target_col=target if selected is None else None,
                                   threshold=threshold if selected is None else None,
                                   wall_s=elapsed, cache_resident_pages=resident, verified=True)
    finally:
        for fmt in QUERY_FORMATS[1:]:
            files[fmt].close()
            streams[fmt].close()


def summarize(records):
    capacity_groups, query_groups = defaultdict(list), defaultdict(list)
    for row in records:
        if not row["trial"]:
            continue
        key = (row["dataset"], row["format"], row["chunk_size"])
        if row["suite"] == "Capacity":
            capacity_groups[key].append(row)
        else:
            query_groups[(*key, row["query"], row["regime"])].append(row)
    rows, pooled = [], defaultdict(list)
    for (dataset, fmt, n), group in capacity_groups.items():
        first = group[0]
        size, enc, dec = (median(row[field] for row in group)
                          for field in ("compressed_bytes", "encode_wall_s", "decode_wall_s"))
        raw = first["raw_bytes"]
        row = dict(suite="Capacity", dataset=dataset, format=fmt, chunk_size=n, total_datasets=1,
                   raw_bytes=raw, compressed_bytes=size, macro_cr=raw / size, pooled_cr=raw / size,
                   encode_wall_s=enc, decode_wall_s=dec, pooled_encode_MB_s=raw / enc / 1e6,
                   pooled_decode_MB_s=raw / dec / 1e6, trials=len(group), verified=True)
        if "mv_a_pct" in first:
            row["mv_a_pct"] = median(trial["mv_a_pct"] for trial in group)
        rows.append(row)
        pooled[fmt, n].append(row)
    for (fmt, n), group in pooled.items():
        raw = sum(row["raw_bytes"] for row in group)
        size = sum(row["compressed_bytes"] for row in group)
        enc = sum(row["encode_wall_s"] for row in group)
        dec = sum(row["decode_wall_s"] for row in group)
        rows.append(dict(suite="Capacity", dataset="All", format=fmt, chunk_size=n,
                         total_datasets=len(group), raw_bytes=raw, compressed_bytes=size,
                         macro_cr=np.mean([row["macro_cr"] for row in group]), pooled_cr=raw / size,
                         encode_wall_s=enc, decode_wall_s=dec, pooled_encode_MB_s=raw / enc / 1e6,
                         pooled_decode_MB_s=raw / dec / 1e6, trials=TRIALS, verified=True))
    pareto_groups = defaultdict(list)
    for (dataset, fmt, n, query, regime), group in query_groups.items():
        p50, p95 = np.percentile([row["wall_s"] * 1000 for row in group], [50, 95])
        row = dict(suite="Query", dataset=dataset, format=fmt, chunk_size=n,
                   query=query, regime=regime, compressed_bytes=group[0]["compressed_bytes"],
                   execution_path=group[0]["execution_path"], trials=len(group), p50_ms=p50,
                   p95_ms=p95, verified=True)
        rows.append(row)
        pareto_groups[dataset, query, regime].append(row)
    for group in pareto_groups.values():
        for row in group:
            point = (row["compressed_bytes"], row["p50_ms"])
            row["pareto"] = not any(
                other["compressed_bytes"] <= point[0] and other["p50_ms"] <= point[1]
                and (other["compressed_bytes"], other["p50_ms"]) != point for other in group
            )
    return rows


def report(rows):
    lines = [
        "# Full-corpus granularity tradeoff", "",
        "One warm-up and three timed trials per configuration, with seeded format order. All capacity "
        "trials verify binary64 bits. Pooled time sums per-dataset medians. Pooled CR divides total "
        "input bytes by total compressed bytes. Macro CR weights datasets equally.", "",
        "Parquet uses Zstd level 3 with row-group statistics. Dict enables dictionaries, Plain disables "
        "dictionaries, and BSS uses byte-stream split. Q3 projects ceil(1% of columns) using a fixed "
        "dataset seed. Q5 uses the same high-pruning predicate at each granularity.", "",
        "M2S uses native C++ over pread or an in-memory stream. Parquet uses a PyArrow ParquetFile "
        "with preloaded metadata, single-threaded reads and Arrow C++ greater/filter/sum kernels. "
        "The M2S file timer includes stream-header reads. The Parquet timer includes Python dispatch "
        "and scan materialization. Both scan paths verify projections bitwise "
        "outside the timer. Q5 verifies sum within tolerance and exact match count. Warm trials "
        "prefault the file. Cold trials require zero guest file pages resident after fadvise, as "
        "reported by mincore. Host and device cache residency are outside this protocol.", "",
        "## Capacity and throughput", "",
        "| Rows | Format | Bytes | Macro CR | Pooled CR | Encode MB/s | Decode MB/s |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in sorted((r for r in rows if r["dataset"] == "All"), key=lambda r: (r["chunk_size"], r["format"])):
        lines.append(f"| {r['chunk_size']:,} | {r['format']} | {r['compressed_bytes']:,} | "
                     f"{r['macro_cr']:.4f} | {r['pooled_cr']:.4f} | {r['pooled_encode_MB_s']:.2f} | "
                     f"{r['pooled_decode_MB_s']:.2f} |")
    pooled = [r for r in rows if r["dataset"] == "All"]
    if pooled:
        smallest = min(pooled, key=lambda r: r["compressed_bytes"])
        macro = max(pooled, key=lambda r: r["macro_cr"])
        lines.extend(["",
                      f"{smallest['format']} at {smallest['chunk_size']:,} rows used the fewest pooled "
                      f"bytes ({smallest['compressed_bytes']:,} B, {smallest['pooled_cr']:.4f}×). "
                      f"{macro['format']} at {macro['chunk_size']:,} rows had the highest "
                      f"equal-weight dataset CR ({macro['macro_cr']:.4f}×)."])
    lines.extend([
        "", "## ElectricityLD sparse mini-block estimator", "",
        "The 64-point sketch leaves at most two samples per 128-row mini-block at 4,096 rows or larger. "
        "A singleton produced identical bounds and a near-constant estimate of about 0.56 bits/value. "
        "This made unrelated step regimes look like cheap residual edges. The Round 4 review measured "
        "205,821,847 B at 16,384 rows and 206,203,089 B at 65,536 rows before the fix. "
        "[Reviewer results](../docs/astra_round4_review_report.md)", "",
        "Larger chunks now combine "
        "whole-chunk residual and adjacent-delta bounds with block estimates supported by at least four "
        "samples. Chunks up to 1,024 rows retain their published estimator for exact byte reproducibility.",
        "", "| Rows | Format | Bytes | CR | MV-A column payloads |", "| ---: | --- | ---: | ---: | ---: |",
    ])
    for r in sorted((r for r in rows if r["dataset"] == "ElectricityLD"), key=lambda r: (r["chunk_size"], r["format"])):
        share = f"{r['mv_a_pct']:.2f}%" if "mv_a_pct" in r else "—"
        lines.append(f"| {r['chunk_size']:,} | {r['format']} | {r['compressed_bytes']:,} | "
                     f"{r['pooled_cr']:.4f} | {share} |")
    lines.extend(["", "## Selective queries", "",
                  "The summary CSV lists all dataset-level medians and Pareto membership over the 15 "
                  "format and size combinations per dataset, query and cache regime. The table pools "
                  "across representative datasets by taking the median of their P50 latencies.", "",
                  "| Rows | Format | Regime | Q1 ms | Q3 ms | Q5 ms |",
                  "| ---: | --- | --- | ---: | ---: | ---: |"])
    groups = defaultdict(list)
    for r in rows:
        if r["suite"] == "Query":
            groups[r["chunk_size"], r["format"], r["regime"], r["query"]].append(r["p50_ms"])
    for n, fmt, regime in sorted({key[:3] for key in groups}):
        latency = " | ".join(f"{median(groups[n, fmt, regime, q]):.3f}" for q in QUERIES)
        lines.append(f"| {n:,} | {fmt} | {regime} | {latency} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=RESULTS)
    parser.add_argument("--datasets", nargs="+")
    parser.add_argument("--lengths", nargs="+", type=int, choices=LENGTHS, default=LENGTHS)
    args = parser.parse_args()
    config = yaml.safe_load((RESULTS.parent / "configs/benchmark_config.yaml").read_text())
    rng = np.random.default_rng(config["seed"])
    records = []
    for dataset in args.datasets or config["datasets"]:
        values = load_dataset(dataset, cache_dir=None, seed=config["seed"])
        for n in args.lengths:
            with TemporaryDirectory(prefix="m2s-granularity-") as tmp:
                directory = Path(tmp)
                records.extend(capacity(values, dataset, n, rng, directory))
                if dataset in DATASETS:
                    projection_rng = np.random.default_rng(42 + DATASETS.index(dataset) * 1009)
                    records.extend(query_trials(values, dataset, n, projection_rng, directory))
            print(f"{dataset} {values.shape} / {n:,} rows complete", flush=True)
    summary = summarize(records)
    if not args.datasets and 1024 in args.lengths:
        reference = next(row for row in summary if row["dataset"] == "All"
                         and row["format"] == "M2S-CR" and row["chunk_size"] == 1024)
        import csv
        bench_path = args.output_dir / "benchmark_summary.csv"
        if bench_path.exists():
            with bench_path.open(encoding="utf-8") as handle:
                expected_bytes = sum(int(r["compressed_bytes"]) for r in csv.DictReader(handle)
                                     if r["method"] == "M2S-CR")
        else:
            expected_bytes = REFERENCE_BYTES
        assert (reference["raw_bytes"], reference["compressed_bytes"]) == (RAW_BYTES, expected_bytes)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "granularity_tradeoff_trials.csv", records)
    write_csv(args.output_dir / "granularity_tradeoff_summary.csv", summary)
    (args.output_dir / "granularity_tradeoff_report.md").write_text(report(summary), encoding="utf-8")


if __name__ == "__main__":
    main()
