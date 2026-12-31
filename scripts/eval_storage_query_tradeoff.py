#!/usr/bin/env python3
"""Compare equally indexed file layouts, Parquet, and full-scan bandwidth costs."""

import argparse
import ctypes as ct
import io
import json
from itertools import combinations
from math import ceil
import mmap
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from eval_causal_ablations import DATASETS, RESULTS, write_csv
from eval_queries_and_multicore import FORMATS, N, assert_bits, filter_pair
from m2s_compress import M2SCompressor
from m2s_compress.codecs.native_bridge import NativeFileQueryStream, NativeQueryStream, NativeRawColumns
from m2s_compress.datasets import load_dataset

RAW = "Uncompressed-Columnar"
PARQUET_OPTIONS = {
    "Parquet-Zstd-Dict": dict(use_dictionary=True),
    "Parquet-Zstd-Plain": dict(use_dictionary=False),
    "Parquet-BSS-Zstd": dict(use_dictionary=False, use_byte_stream_split=True),
}
PARQUET = tuple(PARQUET_OPTIONS)
RANDOM_FORMATS = ("ALP-ZM", "Zstd-ZM", "M2S-Uni-ZM", "M2S-Star-ZM", "M2S-MST-ZM",
                  "ALP", "M2S-Uni", "M2S-Star", "M2S-MST")
BANDWIDTHS = (100, 250, 500, 1000, 2000, 5000, 10000, 20000, 50000)
COUNTERS = ("pread_bytes", "pread_calls", "cols_decoded", "rows_matched", "chunks_pruned_zonemap",
            "chunks_without_target_request", "chunks_target_already_decoded_as_ancestor",
            "chunks_target_payload_actually_avoided")
_LIBC = ct.CDLL(None, use_errno=True)
_LIBC.mincore.argtypes = [ct.c_void_p, ct.c_size_t, ct.c_void_p]
_LIBC.mincore.restype = ct.c_int


class PreadSource(io.RawIOBase):
    """Expose the same POSIX read path to Arrow while counting actual system calls."""

    def __init__(self, path):
        self.fd = os.open(path, os.O_RDONLY)
        self.size = os.fstat(self.fd).st_size
        self.position = self.calls = self.bytes = 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=os.SEEK_SET):
        self.position = (0, self.position, self.size)[whence] + offset
        return self.position

    def read(self, size=-1):
        data = os.pread(self.fd, self.size - self.position if size < 0 else size, self.position)
        self.position += len(data)
        self.calls += 1
        self.bytes += len(data)
        return data

    def close(self):
        if not self.closed:
            os.close(self.fd)
        super().close()

    def evict(self):
        os.posix_fadvise(self.fd, 0, 0, os.POSIX_FADV_DONTNEED)
        pages = ceil(self.size / mmap.PAGESIZE)
        flags = (ct.c_ubyte * pages)()
        with mmap.mmap(self.fd, self.size, access=mmap.ACCESS_COPY) as view:
            address = ct.addressof(ct.c_char.from_buffer(view))
            if _LIBC.mincore(address, self.size, flags):
                raise OSError(ct.get_errno(), "mincore")
        return sum(flag & 1 for flag in flags), pages


def scan_parquet(file, columns, threads=1):
    table = file.read(columns=[f"c{col}" for col in columns], use_threads=threads > 1)
    return np.stack([column.to_numpy() for column in table.columns])


def filter_parquet(file, predicate, target, threshold):
    stats = dict.fromkeys(COUNTERS[2:], 0)
    total = 0.
    for group in range(file.num_row_groups):
        summary = file.metadata.row_group(group).column(predicate).statistics
        if summary is not None and summary.has_min_max and summary.max <= threshold:
            stats["chunks_pruned_zonemap"] += 1
            continue
        values = file.read_row_group(group, columns=[f"c{predicate}"], use_threads=False)[0].to_numpy()
        stats["cols_decoded"] += 1
        mask = values > threshold
        count = int(mask.sum())
        stats["rows_matched"] += count
        if not count:
            stats["chunks_without_target_request"] += 1
            stats["chunks_target_already_decoded_as_ancestor"] += predicate == target
            stats["chunks_target_payload_actually_avoided"] += predicate != target
            continue
        if target != predicate:
            values = file.read_row_group(group, columns=[f"c{target}"], use_threads=False)[0].to_numpy()
            stats["cols_decoded"] += 1
        for value in values[mask]:
            total += float(value)
    return total, stats


def parquet_query(path, query, case, cold):
    with PreadSource(path) as source:
        resident, pages = source.evict() if cold else (None, None)
        start = perf_counter()
        with pa.PythonFile(source) as wrapped:
            file = pq.ParquetFile(wrapped, pre_buffer=False)
            if query == "Q5 Filter-SUM":
                output, stats = filter_parquet(file, *case[:3])
            else:
                output, stats = scan_parquet(file, case), {}
        elapsed = perf_counter() - start
    return output, dict(stats, wall_s=elapsed, pread_bytes=source.bytes, pread_calls=source.calls,
                        cache_resident_pages=resident, cache_total_pages=pages)


def native_query(file, query, case, cold):
    if query == "Q5 Filter-SUM":
        output, stats = file.filter_sum(*case[:3], drop_page_cache=cold)
    else:
        output, stats = file.scan_cols(case, drop_page_cache=cold)
    return output, dict(wall_s=stats.wall_s, **{k: getattr(stats, k) for k in COUNTERS},
                        cache_resident_pages=stats.cache_resident_pages if cold else None,
                        cache_total_pages=stats.cache_total_pages if cold else None)


def predicate_case(values, predicate, target, threshold):
    mask = values[:, predicate] > threshold
    matches = int(mask.sum())
    prunable = int((~np.logical_or.reduceat(mask, np.arange(0, len(values), N))).sum())
    expected = 0.
    for value in values[mask, target]:
        expected += float(value)
    return int(predicate), int(target), float(threshold), expected, matches, prunable


def predicates(values, rng):
    high = filter_pair(values)
    yield "High-pruning", predicate_case(values, *high[:3])
    eligible = {}
    for col, column in enumerate(values.T):
        options = np.unique(np.nanpercentile(column, np.linspace(80, 95, 31)))
        thresholds = [threshold for threshold in options if .05 <= (column > threshold).mean() <= .20]
        if thresholds:
            eligible[col] = thresholds
    if not eligible:
        raise ValueError("no eligible random Q5 columns")
    for i, col in enumerate(rng.choice(list(eligible), 20, replace=len(eligible) < 20), start=1):
        target = int(rng.integers(values.shape[1] - 1))
        yield f"Random-{i:02d}", predicate_case(values, int(col), target + (target >= col),
                                               rng.choice(eligible[col]))


def prepare(directory, values):
    options = {**FORMATS, "M2S-MST": dict(max_depth=0)}
    options.update({f"{name}-ZM": dict(kwargs, enable_zone_map=True) for name, kwargs in options.copy().items()})
    formats = (RAW, *options, *PARQUET)
    sizes = {}
    table = pa.table({f"c{col}": pa.array(column) for col, column in enumerate(values.T)})
    for fmt in formats:
        path = directory / fmt
        if fmt in PARQUET:
            pq.write_table(table, path, row_group_size=N, compression="zstd", compression_level=3,
                           write_statistics=True, **PARQUET_OPTIONS[fmt])
        else:
            with path.open("wb") as out:
                if fmt == RAW:
                    for first in range(0, len(values), N):
                        out.write(values[first:first + N].T.tobytes())
                else:
                    out.write(M2SCompressor(**options[fmt]).encode(values))
        with path.open("rb") as file:
            os.fsync(file.fileno())
        sizes[fmt] = path.stat().st_size
    overhead = ceil(len(values) / N) * values.shape[1] * 8
    for fmt in options:
        if fmt.endswith("-ZM"):
            assert sizes[fmt] - sizes[fmt[:-3]] == overhead
    return sizes


def verify(query, case, values, output, stats):
    if query == "Q5 Filter-SUM":
        expected, matches = case[3:5]
        assert output == expected or (np.isnan(output) and np.isnan(expected))
        assert stats["rows_matched"] == matches
    else:
        for col, decoded in zip(case, output, strict=True):
            assert_bits(decoded, values[:, col])


def warm_file(path):
    with path.open("rb") as file:
        buffer = bytearray(2**20)
        while file.readinto(buffer):
            pass


def cpu_query(payload, fmt, threads, columns):
    start = perf_counter()
    if fmt in PARQUET:
        with pa.BufferReader(payload) as source:
            file = pq.ParquetFile(source, pre_buffer=False)
            output = np.ascontiguousarray(scan_parquet(file, columns, threads).T)
    else:
        output = np.ascontiguousarray(payload.decode_parallel(threads)[0])
    return output, perf_counter() - start


def per_dataset(dataset, values, directory, rng, trials, manifest):
    sizes = prepare(directory, values)
    chunks = ceil(len(values) / N)
    common = {}
    streams = {}
    for fmt, size in sizes.items():
        overhead = size - sizes[fmt[:-3]] if fmt.endswith("-ZM") else 0
        boundary = "PyArrow PythonFile / metadata per query" if fmt in PARQUET else "Native C++"
        common[fmt] = dict(dataset=dataset, format=fmt, execution_path=boundary, rows=len(values), cols=values.shape[1],
                           raw_bytes=values.nbytes, stored_bytes=size, cr=values.nbytes / size,
                           zone_overhead_bytes=overhead, zone_overhead_pct=100 * overhead / (size - overhead))
        if fmt not in PARQUET:
            streams[fmt] = NativeFileQueryStream(directory / fmt, *values.shape, raw=fmt == RAW, chunk_size=N)

    columns = np.arange(values.shape[1])
    projection = np.sort(rng.choice(columns, ceil(len(columns) * .25), replace=False))
    workload = [("Q1 Full", "", columns), ("Q3 Projection 25%", "", projection)]
    seed = 42 + DATASETS.index(dataset) * 1009
    for label, case in predicates(values, np.random.default_rng(seed)):
        workload.append(("Q5 Filter-SUM", label, case))
        if label.startswith("Random-"):
            manifest.append(dict(dataset=dataset, seed=seed, predicate_id=label,
                                 filter_col=case[0], target_col=case[1], threshold=case[2],
                                 rows_matched=case[4], empty_chunks=case[5]))
    for query, label, case in workload:
        formats = RANDOM_FORMATS if label.startswith("Random-") else tuple(sizes)
        metadata = dict(query=query, predicate_id=label)
        if label:
            metadata.update(filter_col=case[0], target_col=case[1], threshold=case[2],
                            row_selectivity=case[4]/len(values), predicate_empty_chunk_rate=case[5]/chunks)
        else:
            metadata["projection_cols"] = len(case)
        for cold in (False, True):
            regime = "Cold pread" if cold else "Hot"
            for trial in range(trials + 1):
                for order, fmt in enumerate(rng.permutation(formats), start=1):
                    path = directory / fmt
                    if not cold:
                        warm_file(path)
                    if fmt in PARQUET:
                        output, stats = parquet_query(path, query, case, cold)
                    else:
                        output, stats = native_query(streams[fmt], query, case, cold)
                    verify(query, case, values, output, stats)
                    if cold and stats["cache_resident_pages"]:
                        raise RuntimeError(f"{dataset}/{fmt}: pages still resident after eviction: {stats}")
                    if label:
                        assert stats["chunks_pruned_zonemap"] <= case[5]
                        stats["zonemap_pruning_rate"] = stats["chunks_pruned_zonemap"] / chunks
                    yield dict(common[fmt], **metadata, regime=regime, threads=1,
                               trial=trial, execution_order=order, verified=True, **stats)
                    del output
    payloads = {fmt: (NativeRawColumns(values, N) if fmt == RAW else
                      (directory / fmt).read_bytes()) for fmt in sizes}
    for fmt in FORMATS.keys() | {"M2S-MST"}:
        for key in (fmt, f"{fmt}-ZM"):
            payloads[key] = NativeQueryStream(payloads[key])
    old_threads = pa.cpu_count()
    try:
        for threads in (1, 16):
            pa.set_cpu_count(threads)
            for trial in range(trials + 1):
                for order, fmt in enumerate(rng.permutation(list(sizes)), start=1):
                    output, elapsed = cpu_query(payloads[fmt], fmt, threads, columns)
                    assert_bits(output, values)
                    record = common[fmt].copy()
                    if fmt in PARQUET:
                        record["execution_path"] = "PyArrow BufferReader / metadata per query"
                    yield dict(record, query="Q1 Full", predicate_id="", regime="Decode CPU",
                               threads=threads, trial=trial, execution_order=order, wall_s=elapsed, verified=True)
                    del output
    finally:
        pa.set_cpu_count(old_threads)


def summarize(records):
    groups = {}
    for row in records:
        if row["trial"]:
            key = tuple(row[k] for k in ("dataset", "format", "query", "predicate_id", "regime", "threads"))
            groups.setdefault(key, []).append(row)
    for samples in groups.values():
        exclude = ("trial", "execution_order", "wall_s", "cache_resident_pages")
        row = {k: v for k, v in samples[0].items() if k not in exclude}
        for key in COUNTERS:
            if key in row:
                assert all(sample[key] == row[key] for sample in samples)
        row.update(zip(("p50_ms", "p95_ms", "p99_ms"),
                       np.percentile([s["wall_s"] * 1000 for s in samples], [50, 95, 99])))
        if row["regime"] == "Cold pread":
            row["cache_resident_pages_max"] = max(s["cache_resident_pages"] for s in samples)
        yield dict(row, trials=len(samples), verified=True)


def models(rows):
    cold = {(r["dataset"], r["format"]): r["pread_bytes"] for r in rows
            if r["regime"] == "Cold pread" and r["query"] == "Q1 Full"}
    groups = {}
    for row in rows:
        if row["regime"] == "Decode CPU":
            groups.setdefault((row["dataset"], row["threads"]), []).append(row)
    for (dataset, threads), group in groups.items():
        common = dict(dataset=dataset, query="Q1 Full", threads=threads)
        full = [(r["format"], r["p50_ms"], cold[dataset, r["format"]]) for r in group]
        for rate in BANDWIDTHS:
            costs = {fmt: ms + size / (rate * 1000) for fmt, ms, size in full}
            best = min(costs, key=costs.get)
            for fmt, cost in costs.items():
                yield dict(common, regime="Bandwidth model", format=fmt, bandwidth_MB_s=rate,
                           modeled_ms=cost, global_best=fmt == best, model_bytes=cold[dataset, fmt])
        for (fmt, ms, size), (other, other_ms, other_size) in combinations(full, 2):
            crossing = -(size - other_size) / ((ms - other_ms) * 1000) if ms != other_ms else 0
            faster = ("below" if size < other_size else "above") if crossing > 0 else (
                "all" if size < other_size or ms < other_ms else "tie" if (size, ms) == (other_size, other_ms)
                else "none")
            yield dict(common, regime="Crossover", format=fmt, competitor=other,
                       crossover_MB_s=crossing if crossing > 0 else None, format_faster=faster)

    groups = {}
    for row in rows:
        if row["regime"] in ("Hot", "Cold pread") and not row["predicate_id"].startswith("Random-"):
            key = tuple(row[k] for k in ("dataset", "query", "regime"))
            groups.setdefault(key, []).append(row)
    for group in groups.values():
        for row in group:
            dominated = any(r["stored_bytes"] <= row["stored_bytes"] and r["p50_ms"] <= row["p50_ms"]
                            and (r["stored_bytes"], r["p50_ms"]) != (row["stored_bytes"], row["p50_ms"])
                            for r in group)
            yield dict(row, regime="Storage-latency Pareto", query_regime=row["regime"], pareto=not dominated)


def make_report(rows, random, trials):
    cpu_max = Path("/sys/fs/cgroup/cpu.max")
    capacity = cpu_max.read_text().strip() if cpu_max.exists() else "unavailable"
    lines = ["# Storage and query tradeoff", "",
             "Inputs are full normalized real datasets in source order with 1,024 rows per chunk or row group. "
             f"Each cell uses one warm-up and {trials} seeded, format-randomized trials. P95 and P99 use linear interpolation. "
             "Projection and full scans were verified bit for bit. Q5 was checked against an ordered sum and match count.", "",
             "Hot file trials prefault the file into the OS page cache using sequential reads. Cold trials fsync "
             "before the benchmark and require zero file pages resident immediately after POSIX_FADV_DONTNEED. "
             "Parquet uses an instrumented Python file adapter over pread, single-threaded operator execution, "
             "and row-group statistics for Q5. All Parquet variants use Zstd level 3 with statistics. "
             "Dict uses dictionaries, Plain uses plain encoding, and BSS uses byte-stream split. "
             "The granularity sweep separately measures preloaded metadata and Arrow C++ compute. "
             "Parquet timings include opening its format metadata and Python-driven predicate evaluation. "
             "Native file timings include reading the M2S stream header but exclude opening the file descriptor.", "",
             "The absent-target counter subtracts decoded ancestors from post-filter zero-match chunks. "
             "Zone-map prunes are counted separately. Parquet row-group and M2S zone-map pruning can differ "
             "because Parquet stores binary64 statistics and M2S stores conservative binary32 bounds.", "",
             "## Cold pread", "",
             "| Dataset | Format | Query | CR | P50 ms | P95 ms | P99 ms | Bytes | Calls | Pruned | Without target request | Already decoded | Target payload avoided |",
             "|" + " --- |" * 13]
    for r in rows:
        if r["regime"] == "Cold pread":
            lines.append(f"| {r['dataset']} | {r['format']} | {r['query']} | {r['cr']:.4f} | "
                         f"{r['p50_ms']:.3f} | {r['p95_ms']:.3f} | {r['p99_ms']:.3f} | "
                         f"{r['pread_bytes']} | {r['pread_calls']} | " +
                         " | ".join(str(r.get(k, "—")) for k in COUNTERS[-4:]) + " |")
    lines.extend(["", "## Random Q5", "",
                  "Each dataset contributes 20 seeded predicates sampled from columns with "
                  "thresholds that select 5–20% of rows. The manifest fixes predicate columns, target "
                  "columns and thresholds across all nine layouts and both file cache regimes.", "",
                  "| Dataset | Format | Cache | Pruning median | IQR [P25, P75] | P90 | Max | Median predicate P50 ms |",
                  "|" + " --- |" * 8])
    groups = {}
    for r in random:
        groups.setdefault((r["dataset"], r["format"], r["regime"]), []).append(r)
    for (dataset, fmt, regime), group in groups.items():
        q25, med, q75, p90, maximum = np.percentile([r["zonemap_pruning_rate"] for r in group], [25, 50, 75, 90, 100])
        p50 = np.median([r["p50_ms"] for r in group])
        lines.append(f"| {dataset} | {fmt} | {regime} | {med:.2%} | [{q25:.2%}, {q75:.2%}] | "
                     f"{p90:.2%} | {maximum:.2%} | {p50:.3f} |")
    lines.extend(["", "## Global fastest bandwidth layout", "",
                  "The model adds observed cold Q1 pread bytes divided by decimal bandwidth to hot in-memory "
                  "full-decode CPU time with row-major materialization. Pairwise B* values for 1T and 16T "
                  "and the storage/latency Pareto membership are in the summary CSV. "
                  f"The cgroup CPU limit is `{capacity}`. Bandwidth costs assume serialized I/O and CPU work.", "",
                  "| Dataset | Workers | MB/s | Format | Modeled ms |", "| --- | --- | ---: | --- | ---: |"])
    for r in rows:
        if r.get("global_best"):
            lines.append(f"| {r['dataset']} | {r['threads']}T | {r['bandwidth_MB_s']} | {r['format']} | {r['modeled_ms']:.3f} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=5)
    parser.add_argument("--datasets", nargs="+", choices=DATASETS, default=DATASETS)
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be positive")
    rng = np.random.default_rng(42)
    records = []
    manifest = []
    for name in args.datasets:
        values = load_dataset(name, cache_dir=None)
        print(name, values.shape, values.nbytes, flush=True)
        with TemporaryDirectory(prefix="m2s-storage-") as directory:
            records.extend(per_dataset(name, values, Path(directory), rng, args.trials, manifest))
        print(f"  {name} complete", flush=True)
    (RESULTS / "storage_query_random_q5_manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    summary = list(summarize(records))
    random = [r for r in summary if r["predicate_id"].startswith("Random-")]
    core = [r for r in summary if not r["predicate_id"].startswith("Random-")]
    core.extend(list(models(core)))
    write_csv(RESULTS / "storage_query_trials.csv", records)
    write_csv(RESULTS / "storage_query_random_q5.csv", random)
    write_csv(RESULTS / "storage_query_tradeoff_summary.csv", core)
    (RESULTS / "storage_query_tradeoff_report.md").write_text(make_report(core, random, args.trials), encoding="utf-8")


if __name__ == "__main__":
    main()
