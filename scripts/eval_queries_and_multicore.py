#!/usr/bin/env python3
"""Benchmark native selective queries and chunk-parallel pipelines."""

import argparse
from collections import defaultdict
import csv
from math import ceil
import os
from pathlib import Path
from statistics import median
import subprocess

import numpy as np

from m2s_compress import M2SCompressor
from m2s_compress.codecs.native_bridge import (
    NativeQueryStream, NativeRawColumns, encode_parallel, measure_tsc_ghz,
)
from m2s_compress.datasets import load_dataset

RESULTS = Path(__file__).resolve().parents[1] / "results"
DATASETS = ("JenaClimate", "Weather", "Electricity", "Traffic")
WIDE = ("Electricity", "Traffic")
THREADS = (1, 2, 4, 8, 16)
N = 1024
FORMATS = {
    "ALP": dict(fixed_codec="alp", enable_mv=False, enable_router=False, enable_const_rle=False),
    "Zstd": dict(fixed_codec="zstd", enable_mv=False, enable_router=False, enable_const_rle=False),
    "M2S-Uni": dict(enable_mv=False, enable_router=True, enable_const_rle=True),
    "M2S-Star": dict(max_depth=1),
}


def assert_bits(actual, expected):
    actual_bits = np.asarray(actual).view(np.uint64)
    expected_bits = np.asarray(expected).view(np.uint64)
    if not np.array_equal(actual_bits, expected_bits):
        np.testing.assert_array_equal(actual_bits, expected_bits)


def assert_sums(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=1e-9, rtol=1e-11, equal_nan=True)


def timed_trials(run, verify, trials):
    samples = []
    for trial in range(trials + 1):
        output, stats = run()
        verify(output)
        if trial:
            samples.append(stats)
        del output
    return sorted(samples, key=lambda stats: stats.wall_s)[trials // 2]


def forest(stream):
    return np.stack([stream.chunk_info(i, parents=True)[2] for i in range(stream.num_chunks)])


def depths(parents):
    levels = np.zeros_like(parents)
    for i, row in enumerate(parents):
        ancestor = row.copy()
        while (active := ancestor >= 0).any():
            levels[i, active] += 1
            ancestor[active] = row[ancestor[active]]
    return levels


def filter_pair(values):
    """Choose a temporal signal with a near-decile threshold and frequent empty chunks."""
    rows, cols = values.shape
    thresholds = np.nanpercentile(values, 90, axis=0)
    candidates = []
    for col, threshold in enumerate(thresholds):
        mask = values[:, col] > threshold
        fraction = mask.mean()
        if .05 <= fraction <= .15:
            active = np.logical_or.reduceat(mask, np.arange(0, rows, N)).sum()
            candidates.append((active, abs(fraction - .10), col))
    if not candidates:
        raise ValueError("no filter column has a qualifying p90 threshold")
    active, _, predicate = min(candidates)
    target = (predicate + 1) % cols
    return predicate, target, thresholds[predicate], ceil(rows / N) - active


def sibling_projection(parents):
    best = None
    for i, row in enumerate(parents):
        edges = row[row >= 0]
        if edges.size:
            counts = np.bincount(edges, minlength=row.size)
            anchor = int(counts.argmax())
            candidate = (int(counts[anchor]), -i, -anchor)
            if best is None or candidate > best:
                best = candidate
    if best is None or best[0] < 2:
        raise ValueError("no Star chunk contains a shared-anchor cluster")
    count, i, anchor = best[0], -best[1], -best[2]
    return np.flatnonzero(parents[i] == anchor), f"anchor={anchor}; chunk={i}; children={count}"


def query_row(dataset, name, fmt, cr, selectivity, rows, cols, tuples, samples, note):
    mean = lambda field: sum(getattr(stats, field) for stats in samples) / len(samples)
    seconds = mean("wall_s")
    numeric = name.startswith(("Q4", "Q5", "Q7-SUM"))
    return dict(
        dataset=dataset, query=name, selectivity=selectivity, format=fmt, cr=cr,
        rows_queried=rows, cols_queried=cols, tuples_queried=tuples, wall_ms=seconds * 1e3,
        throughput_gbs=tuples * 8 / seconds / 1e9, mpoints_s=tuples / seconds / 1e6,
        tsc_ticks_per_value=mean("cycles") / tuples, bytes_read=mean("bytes_read"),
        cols_decoded=mean("cols_decoded"), chunks_skipped=mean("chunks_skipped"),
        # A target already decoded for the predicate is not a payload avoidance.
        chunks_without_target_request=mean("chunks_without_target_request") if name.startswith("Q5") else "N/A",
        chunks_target_already_decoded_as_ancestor=mean("chunks_target_already_decoded_as_ancestor") if name.startswith("Q5") else "N/A",
        chunks_target_payload_actually_avoided=mean("chunks_target_payload_actually_avoided") if name.startswith("Q5") else "N/A",
        rows_matched=mean("rows_matched"), extra_note=note, verified_bit_exact="N/A" if numeric else True,
        verified_numeric_exact=True if numeric else "N/A",
    )


def evaluate_queries(dataset, values):
    rows, cols = values.shape
    rng = np.random.default_rng(42)
    streams = {"Uncompressed-Columnar": (NativeRawColumns(values, N), 1.)}
    for fmt, options in {**FORMATS, "M2S-MST": dict(max_depth=0), "M2S-DeepBounded": dict(max_depth=cols)}.items():
        stream = M2SCompressor(chunk_size=N, **options).encode(values)
        streams[fmt] = NativeQueryStream(stream), values.nbytes / len(stream)
        print(f"  {fmt} indexed ({len(stream):,} bytes)", flush=True)
    star = forest(streams["M2S-Star"][0])
    mst_depth = depths(forest(streams["M2S-MST"][0]))
    chunk, leaf = np.unravel_index(mst_depth.argmax(), mst_depth.shape)
    star_depth = int((star[chunk, leaf] >= 0))
    worst_note = (f"column={leaf}; chunk={chunk}; MST depth={mst_depth[chunk, leaf]}; "
                  f"Star depth on same chunk={star_depth}; "
                  f"max Star depth for column={int((star[:, leaf] >= 0).any())}")
    dependent_counts = (star >= 0).sum(axis=0)
    anchor_counts = np.zeros(cols, dtype=int)
    for row in star:
        anchor_counts[np.unique(row[row >= 0])] += 1
    roots = np.argsort(-anchor_counts, kind="stable")[:5]
    roots = roots[anchor_counts[roots] > 0]
    dependents = np.argsort(-dependent_counts, kind="stable")[:5]
    dependents = dependents[dependent_counts[dependents] > 0]
    predicate, target, threshold, skipped = filter_pair(values)
    mask = values[:, predicate] > threshold
    filtered = values[mask, target].sum()
    points_r = rng.integers(rows, size=200)
    points_c = rng.integers(cols, size=200)
    length = max(1, rows // 10)
    slice_start = int(rng.integers(rows - length + 1))
    slice_col = int(dependents[0] if dependents.size else leaf)
    all_cols = np.arange(cols)
    permutation = rng.permutation(cols)
    five = np.sort(permutation[:5])
    shared = sibling_projection(star) if dataset in WIDE else None
    records = []

    for fmt, (stream, cr) in streams.items():
        def record(name, row_count, col_count, tuples, samples, selectivity, note=""):
            records.append(query_row(dataset, name, fmt, cr, selectivity, row_count,
                                     col_count, tuples, samples, note))

        def scan(name, selection, selectivity=None, reuse=True, note=""):
            expected = values[:, selection].T
            stats = timed_trials(lambda: stream.scan_cols(selection, reuse_anchors=reuse),
                                 lambda actual: assert_bits(actual, expected), 5)
            record(name, rows, len(selection), expected.size, [stats],
                   len(selection) / cols if selectivity is None else selectivity, note)
            return stats

        def aggregate(name, selection, reuse=True, note=""):
            expected = values[:, selection].sum(axis=0)
            stats = timed_trials(lambda: stream.sum_cols(selection, reuse_anchors=reuse),
                                 lambda actual: assert_sums(actual, expected), 5)
            record(name, rows, len(selection), rows * len(selection), [stats], len(selection) / cols, note)
            return stats

        scan("Q1", all_cols)
        for name, selection, note in (
            ("Q2a-Anchor", roots, ""),
            ("Q2b-Dependent", dependents, ""),
            ("Q2c-WorstLeaf", [leaf], worst_note),
        ):
            samples = []
            for col in selection:
                samples.append(timed_trials(lambda: stream.scan_cols([col]),
                                            lambda actual: assert_bits(actual[0], values[:, col]), 5))
            if samples:
                record(name, rows, 1, rows, samples, 1 / cols,
                       f"{note}; columns={list(map(int, selection))}".lstrip("; "))
        if dataset in WIDE:
            for fraction in (.01, .05, .10, .25, .50, 1.):
                chosen = np.sort(permutation[:max(1, round(cols * fraction))])
                scan("Q3", chosen, fraction, note=f"actual column fraction={chosen.size / cols:.8f}")
        aggregate("Q4a-SingleCol", [slice_col])
        aggregate("Q4b-5Col", five)

        def run_filter():
            result, stats = stream.filter_sum(predicate, target, threshold)
            assert stats.rows_matched == mask.sum() and stats.chunks_skipped == skipped
            assert 0 <= stats.chunks_target_already_decoded_as_ancestor <= stats.chunks_without_target_request
            return result, stats

        stats = timed_trials(run_filter, lambda actual: assert_sums(actual, filtered), 5)
        record("Q5-FilterSUM", rows, 2, rows, [stats], mask.mean(),
               f"filter={predicate}; target={target}; threshold={threshold:.17g}; "
               f"target payload avoidance rate={stats.chunks_target_payload_actually_avoided / stream.num_chunks:.6f}")

        stats = timed_trials(lambda: stream.point_batch(points_r, points_c),
                             lambda actual: assert_bits(actual, values[points_r, points_c]), 5)
        record("Q6a-Point200", len(points_r), 1, len(points_r), [stats], len(points_r) / values.size)
        stats = timed_trials(lambda: stream.slice(slice_start, slice_start + length, slice_col),
                             lambda actual: assert_bits(actual, values[slice_start:slice_start + length, slice_col]), 5)
        record("Q6b-Slice10pct", length, 1, length, [stats], length / rows,
               f"column={slice_col}; start={slice_start}")

        if shared:
            selection, note = shared
            for operation, evaluate in (("SCAN", scan), ("SUM", aggregate)):
                reused = evaluate(f"Q7-{operation}-Reuse", selection, reuse=True, note=note)
                independent = evaluate(f"Q7-{operation}-NoReuse", selection, reuse=False, note=note)
                records[-2]["extra_note"] += f"; reuse speedup={independent.wall_s / reused.wall_s:.4f}x"
        print(f"  {fmt} queries verified", flush=True)
    return records


def evaluate_scaling(dataset, source):
    chunk_size = N
    cols = source.shape[1]
    chunks = {"JenaClimate": 872, "Electricity": 64, "Traffic": 32}[dataset]
    rows = chunks * chunk_size
    values = source[np.arange(rows) % len(source)]
    subset = np.sort(np.random.default_rng(42).choice(cols, max(1, round(cols * .1)), replace=False))
    raw = NativeRawColumns(values, chunk_size)
    expected = raw.sum_cols(np.arange(cols))[0]
    expected_subset = raw.sum_cols(subset)[0]
    assert_sums(expected, values.sum(axis=0))
    assert_sums(expected_subset, values[:, subset].sum(axis=0))
    records = []
    baselines = {}

    def record(fmt, op, threads, cr, stats, points):
        key = fmt, op
        baselines.setdefault(key, stats.wall_s)
        records.append(dict(
            dataset=dataset, raw_mb=values.nbytes / 1e6, num_chunks=chunks, format=fmt,
            operation=op, threads=threads, cr=cr, wall_ms=stats.wall_s * 1e3,
            throughput_gbs=points * 8 / stats.wall_s / 1e9, mpoints_s=points / stats.wall_s / 1e6,
            tsc_ticks_total_per_value=stats.cycles / points,
            tsc_ticks_per_value_per_core=stats.cycles / (points * threads),
            speedup_vs_1t=baselines[key] / stats.wall_s, chunk_size=chunk_size,
            verified_bit_exact="N/A" if op.startswith("sum") else True,
            verified_numeric_exact=True if op.startswith("sum") else "N/A",
        ))

    for fmt, options in (("M2S-CR", FORMATS["M2S-Star"]), ("ALP", FORMATS["ALP"]), ("Zstd", FORMATS["Zstd"])):
        compressor = M2SCompressor(chunk_size=chunk_size, **options)
        reference, _ = encode_parallel(values, compressor, 1)
        stream = NativeQueryStream(reference)
        cr = values.nbytes / len(reference)
        for threads in THREADS:
            sizes = []

            def verify_encoded(payload):
                sizes.append(len(payload))
                decoded, _ = NativeQueryStream(payload).decode_parallel(threads)
                assert_bits(decoded, values)

            stats = timed_trials(lambda: encode_parallel(values, compressor, threads), verify_encoded, 3)
            record(fmt, "encode", threads, values.nbytes / median(sizes[1:]), stats, values.size)
            stats = timed_trials(lambda: stream.decode_parallel(threads),
                                 lambda actual: assert_bits(actual, values), 3)
            record(fmt, "decode", threads, cr, stats, values.size)
            if fmt in ("M2S-CR", "ALP"):
                stats = timed_trials(lambda: stream.sum_parallel(threads=threads),
                                     lambda actual: assert_sums(actual, expected), 3)
                record(fmt, "sum_all", threads, cr, stats, values.size)
            if fmt == "M2S-CR":
                stats = timed_trials(lambda: stream.sum_parallel(subset, threads),
                                     lambda actual: assert_sums(actual, expected_subset), 3)
                record(fmt, "sum_10pct", threads, cr, stats, rows * len(subset))
            print(f"  {fmt} {threads}T verified", flush=True)

    for threads in THREADS:
        stats = timed_trials(lambda: raw.scan_parallel(threads=threads),
                             lambda actual: assert_bits(actual, values.T), 3)
        record("Uncompressed", "scan_all", threads, 1., stats, values.size)
        stats = timed_trials(lambda: raw.sum_parallel(threads=threads),
                             lambda actual: assert_sums(actual, expected), 3)
        record("Uncompressed", "sum_all", threads, 1., stats, values.size)
    return records


def write_csv(path, records):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def table(headers, rows):
    return "\n".join("| " + " | ".join(map(str, row)) + " |"
                     for row in (headers, ["---"] * len(headers), *rows))


def write_report(path, queries, scaling, ghz):
    cpu = dict(line.split(":", 1) for line in subprocess.check_output(
        ["lscpu"], text=True, env={**os.environ, "LC_ALL": "C"},
    ).splitlines() if ":" in line)
    lines = [
        "# Eval Batch B", "",
        f"{cpu['Model name'].strip()}, {cpu['Socket(s)'].strip()} socket, "
        f"{cpu['Core(s) per socket'].strip()} cores/socket, {len(os.sched_getaffinity(0))} visible logical CPUs. "
        f"Measured TSC frequency {ghz:.3f} GHz. "
        f"Hypervisor {cpu.get('Hypervisor vendor', 'none reported').strip()}.", "",
        "Query trials use 1,024-row chunks and the full source datasets. Each cell reports logical GB/s "
        "and TSC ticks per queried binary64 value from the median-wall trial of five after one warm-up. "
        "Q2a and Q2b average the per-column medians. Q3 labels nominal column fractions and the CSV "
        "gives actual fractions. Q5 uses screened rows as its throughput denominator. "
        "Point queries decode independently. Compressed bytes read count touched frame headers, "
        "directory entries and codec payloads, with the stream index built before timing. "
        "Raw reads count requested data extents. Verification runs outside native timers.", "",
        "## Q1–Q7", "",
    ]
    for dataset in dict.fromkeys(row["dataset"] for row in queries):
        group = [row for row in queries if row["dataset"] == dataset and not row["query"].startswith("Q7")]
        pivot = defaultdict(dict)
        for row in group:
            key = row["query"] + (f" ({row['selectivity']:.0%})" if row["query"] == "Q3" else "")
            pivot[key][row["format"]] = f"{row['throughput_gbs']:.4g} / {row['tsc_ticks_per_value']:.2f}"
        formats = list(dict.fromkeys(row["format"] for row in group))
        lines += [f"### {dataset}", "", table(["Query", *formats],
                  [[key, *(values.get(fmt, "—") for fmt in formats)] for key, values in pivot.items()]), ""]
    lines += ["## Worst leaf and range filter", "", table(
        ["Dataset", "MST leaf and same-chunk Star depth", "Selectivity", "Matched", "Chunks without target request", "Target decoded as ancestor", "Target payload actually avoided"],
        [[name, next(row["extra_note"] for row in queries if row["dataset"] == name and row["query"] == "Q2c-WorstLeaf"),
          f"{row['selectivity']:.2%}", int(row["rows_matched"]),
          int(row["chunks_without_target_request"]), int(row["chunks_target_already_decoded_as_ancestor"]),
          f"{int(row['chunks_target_payload_actually_avoided'])}/{ceil(row['rows_queried'] / N)}"]
         for name in dict.fromkeys(row["dataset"] for row in queries)
         for row in queries if row["dataset"] == name and row["query"] == "Q5-FilterSUM"
         and row["format"] == "M2S-Star"]), "",
        "## Q7 shared-anchor reuse", "",
        "The table shows the formats with dependency forests. The CSV also includes "
        "the four control formats on the same projections.", "", table(
            ["Dataset", "Format", "Operation", "GB/s", "TSC ticks/value", "Bytes read", "Columns decoded", "Details"],
            [[r["dataset"], r["format"], r["query"], f"{r['throughput_gbs']:.3f}", f"{r['tsc_ticks_per_value']:.2f}",
              int(r["bytes_read"]), int(r["cols_decoded"]), r["extra_note"]]
             for r in queries if r["query"].startswith("Q7") and r["format"] in ("M2S-Star", "M2S-MST")]), "",
        "## Multi-core scaling", "",
        "Each cell reports logical GB/s, speedup over 1T and summed worker TSC ticks divided by "
        "the product of queried values and workers. Median of three trials after one warm-up. "
        "All datasets use 1,024-row chunks. __rdtsc() reads the calibrated timestamp counter, independent of PMU core cycles. "
        "Decode and SUM reuse the same 1T stream for every worker count. Encode wall time includes "
        "stream assembly, while encode TSC ticks count worker intervals. "
        "At 1T the work runs on the native caller thread. Compressed decode materializes "
        "row-major output, and the raw scan materializes column-major output. "
        "SUM and FilterSUM use allclose(atol=1e-9, rtol=1e-11, equal_nan=True). SCAN, Point, Slice and Decode verify uint64 bit equality.", "",
    ]
    for dataset in dict.fromkeys(row["dataset"] for row in scaling):
        group = [row for row in scaling if row["dataset"] == dataset]
        pivot = defaultdict(dict)
        for row in group:
            pivot[row["format"], row["operation"]][row["threads"]] = (
                f"{row['throughput_gbs']:.3f} / {row['speedup_vs_1t']:.2f}× / "
                f"{row['tsc_ticks_per_value_per_core']:.2f}"
            )
        lines += [f"### {dataset} ({group[0]['raw_mb']:.1f} MB, {group[0]['num_chunks']} chunks)", "",
                  table(["Format", "Operation", *(f"{t}T" for t in THREADS)],
                        [[*key, *(series[t] for t in THREADS)] for key, series in pivot.items()]), ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=RESULTS)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    ghz = measure_tsc_ghz()
    queries, scaling = [], []
    for dataset in DATASETS:
        print(f"{dataset} queries", flush=True)
        queries.extend(evaluate_queries(dataset, load_dataset(dataset, cache_dir=None)))
        write_csv(args.output_dir / "queries_q1_q7_summary.csv", queries)
    for dataset in ("JenaClimate", *WIDE):
        print(f"{dataset} scaling", flush=True)
        scaling.extend(evaluate_scaling(dataset, load_dataset(dataset, cache_dir=None)))
        write_csv(args.output_dir / "multicore_scaling_summary.csv", scaling)
    write_report(args.output_dir / "queries_and_multicore_report.md", queries, scaling, ghz)


if __name__ == "__main__":
    main()
