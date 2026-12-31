#!/usr/bin/env python3
"""Measure selective file reads and model the full-scan bandwidth crossover."""

import argparse
import csv
from itertools import cycle
import os
from pathlib import Path

import numpy as np
import yaml

from eval_queries_and_multicore import DATASETS, FORMATS, N, assert_bits, filter_pair, forest
from m2s_compress import M2SCompressor
from m2s_compress.codecs.native_bridge import NativeFileQueryStream, NativeQueryStream, NativeRawColumns
from m2s_compress.datasets import benchmark_row_limit, load_dataset

ROOT = Path(__file__).resolve().parents[1]
TMP_ROOT = Path("/tmp/m2s_storage_bench")
RAW = "Uncompressed-Columnar"
STAR = "M2S-Star"
ZONE = "M2S-Star-ZM"
MST = "M2S-MST"
DEEP = "M2S-DeepBounded"
BANDWIDTHS = (100, 250, 500, 1000, 2000, 5000, 50000)


def scaled_values(name, mib, config):
    base = load_dataset(name, cache_dir=None, max_rows=benchmark_row_limit(name, config))
    rows = (mib * 2**20 // (base.shape[1] * 8) // N) * N
    base = base[:min(len(base), rows)]
    chunks = [base[first:first + N] for first in range(0, len(base), N)]
    result = np.empty((rows, base.shape[1]), dtype=np.float64)
    first = 0
    for chunk in cycle(chunks):
        count = min(len(chunk), rows - first)
        if not count:
            break
        result[first:first + count] = chunk[:count]
        first += count
    return result


def cases(values, dependent, predicate, target, threshold):
    cols = values.shape[1]
    rng = np.random.default_rng(42)
    order = rng.permutation(cols)

    def projection(fraction):
        return np.sort(order[:max(1, int(np.ceil(cols * fraction)))])

    with np.errstate(invalid="ignore"):
        matches = values[:, predicate] > threshold
    expected = 0.
    for value in values[matches, target]:
        expected += float(value)
    return {
        "Q1 Full": np.arange(cols),
        "Q2b Dependent": np.asarray([dependent]),
        "Q3 Projection 10%": projection(.10),
        "Q3 Projection 25%": projection(.25),
        "Q3 Projection 50%": projection(.50),
        "Q5 Filter-SUM": (predicate, target, threshold, expected, int(matches.sum())),
    }


def measure(run, verify, metadata, trials):
    samples = []
    for trial in range(trials + 1):
        output, stats = run()
        verify(output, stats)
        if trial:
            samples.append(stats)
        del output
    p50, p95, p99 = np.percentile([s.wall_s * 1000 for s in samples], [50, 95, 99])
    counts = {}
    for key in ("bytes_read", "pread_bytes", "pread_calls", "cols_decoded", "rows_matched",
                "chunks_pruned_zonemap", "chunks_skipped_target"):
        values = {getattr(sample, key) for sample in samples}
        if len(values) != 1:
            raise RuntimeError(f"inconsistent {key} across trials for {metadata}")
        counts[key] = values.pop()
    return dict(metadata, trials=trials, p50_ms=p50, p95_ms=p95, p99_ms=p99,
                cache_resident_pages_max=max(s.cache_resident_pages for s in samples),
                cache_total_pages=samples[0].cache_total_pages,
                tsc_ticks_p50=int(np.median([s.tsc_ticks for s in samples])), verified=True, **counts)


def run_query(stream, query, case, values, cold, meta, trials):
    flags = {"drop_page_cache": True} if cold else {}
    if query == "Q5 Filter-SUM":
        predicate, target, threshold, expected, matches = case

        def verify(result, stats):
            assert result == expected or (np.isnan(result) and np.isnan(expected))
            assert stats.rows_matched == matches

        return measure(lambda: stream.filter_sum(predicate, target, threshold, **flags),
                       verify, dict(meta, filter_col=predicate, target_col=target, threshold=threshold), trials)

    def verify(output, _):
        for col, decoded in zip(case, output, strict=True):
            assert_bits(decoded, values[:, col])

    return measure(lambda: stream.scan_cols(case, **flags), verify,
                   dict(meta, projection_cols=len(case)), trials)


def write_file(path, values, payload):
    with path.open("wb") as out:
        if payload is None:
            for first in range(0, len(values), N):
                out.write(values[first:first + N].T.tobytes())
        else:
            out.write(payload)
        out.flush()
        os.fsync(out.fileno())


def per_dataset(name, values, temporary, trials):
    options = {RAW: None, **FORMATS, ZONE: dict(enable_zone_map=True),
               MST: dict(max_depth=0), DEEP: dict(max_depth=values.shape[1])}
    star_payload = M2SCompressor(**options[STAR]).encode(values)
    parents = forest(NativeQueryStream(star_payload))
    counts = (parents >= 0).sum(axis=0)
    dependent = int(counts.argmax())
    print(f"{name} {values.shape}, Q2b column {dependent} dependent in "
          f"{counts[dependent]}/{len(parents)} chunks", flush=True)
    predicate, target, threshold, _ = filter_pair(values)
    queries = cases(values, dependent, predicate, target, threshold)
    for name_format, kwargs in options.items():
        raw = kwargs is None
        payload = None if raw else star_payload if name_format == STAR else M2SCompressor(**kwargs).encode(values)
        path = temporary / "columns.bin"
        write_file(path, values, payload)
        stored = path.stat().st_size
        overhead = stored - len(star_payload) if name_format == ZONE else 0
        if name_format == ZONE:
            assert overhead == parents.size * 8
        stream = NativeRawColumns(values, N) if raw else NativeQueryStream(payload)
        file = NativeFileQueryStream(path, *values.shape, raw=raw, chunk_size=N)
        common = dict(dataset=name, format=name_format, raw_bytes=values.nbytes, stored_bytes=stored,
                      cr=values.nbytes / stored, zone_overhead_bytes=overhead,
                      zone_overhead_pct=100 * overhead / len(star_payload))
        for cold in (False, True):
            selected = ("Q1 Full", "Q3 Projection 25%", "Q5 Filter-SUM") if cold else (
                "Q1 Full", "Q2b Dependent", "Q3 Projection 10%", "Q3 Projection 50%", "Q5 Filter-SUM")
            for query in selected:
                meta = dict(common, regime="Cold pread" if cold else "Hot", query=query, threads=1)
                if query == "Q2b Dependent":
                    meta.update(dependent_col=dependent, dependent_chunks=int(counts[dependent]))
                yield run_query(file if cold else stream, query, queries[query], values, cold, meta, trials)

        for threads in (1, 16):
            meta = dict(common, regime="Decode CPU", query="Q1 Full", threads=threads)
            yield measure(lambda: stream.decode_parallel(threads), lambda out, _: assert_bits(out, values),
                          meta, trials)
        path.unlink()
        print(f"  {name_format} CR {common['cr']:.4f}", flush=True)


def models(rows):
    cold = {(r["dataset"], r["format"]): r["pread_bytes"] for r in rows
            if r["regime"] == "Cold pread" and r["query"] == "Q1 Full"}
    cpu = {(r["dataset"], r["format"], r["threads"]): r for r in rows if r["regime"] == "Decode CPU"}
    for (dataset, fmt, threads), row in cpu.items():
        size = cold[dataset, fmt]
        for rate in BANDWIDTHS:
            yield dict(row, regime="Bandwidth model", model_bytes=size, bandwidth_MB_s=rate,
                       modeled_ms=row["p50_ms"] + size / (rate * 1000))
        if fmt not in (STAR, ZONE):
            continue
        for other in ("ALP", RAW, MST):
            delta_bytes = size - cold[dataset, other]
            delta_ms = row["p50_ms"] - cpu[dataset, other, threads]["p50_ms"]
            crossing = -delta_bytes / (delta_ms * 1000) if delta_ms else 0.
            if crossing > 0:
                faster = "below" if delta_bytes < 0 else "above"
            else:
                crossing = None
                faster = ("all" if min(delta_ms, delta_bytes) < 0 else "tie"
                          if delta_ms == delta_bytes == 0 else "none")
            yield dict(row, regime="Crossover", model_bytes=size, competitor=other,
                       crossover_MB_s=crossing, star_faster=faster)


def write_report(path, rows, trials, mib, mount, quota):
    lookup = {(r["dataset"], r["format"], r["regime"], r["query"]): r for r in rows
              if r["regime"] in ("Cold pread", "Hot")}
    max_residency = max(r["cache_resident_pages_max"] / r["cache_total_pages"]
                        for r in rows if r["regime"] == "Cold pread")
    lines = [
        "# Storage and query tradeoff", "",
        f"Inputs cycle the standard capped datasets to approximately {mib} MiB of raw values with "
        f"{N:,}-row chunks. Each operator has one warm-up and {trials} timed trials. "
        "Scans and full decodes are verified bit by bit. Filter-SUM is verified against an ordered "
        "brute-force sum and matching row count. P95 and P99 use linear interpolation.", "",
        f"Backing mount for /tmp: `{mount}`. Cgroup CPU limit: `{quota}`. "
        "Cold trials fsync the files before querying and request POSIX_FADV_DONTNEED before each native timer. "
        f"Linux mincore immediately before timing found at most {max_residency:.4%} of file pages resident. "
        "The timings describe the available guest filesystem. Physical SSD and host-cache residency "
        "could not be verified. The 16T results describe the configured worker count under the listed CPU limit.", "",
        "## Zone-map overhead and Filter-SUM", "",
        "| Dataset | Star CR | Star-ZM CR | Added bytes | Added storage | Hot speedup | Cold speedup | Pruned chunks | Post-predicate skips (Star → ZM) | Decoded columns (Star → ZM) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for dataset in dict.fromkeys(r["dataset"] for r in rows):
        h, z, c, cz = (lookup[dataset, f, r, "Q5 Filter-SUM"] for f, r in (
            (STAR, "Hot"), (ZONE, "Hot"), (STAR, "Cold pread"), (ZONE, "Cold pread")))
        lines.append(f"| {dataset} | {h['cr']:.4f} | {z['cr']:.4f} | {z['zone_overhead_bytes']:,} | "
                     f"{z['zone_overhead_pct']:.2f}% | {h['p50_ms']/z['p50_ms']:.2f}× | "
                     f"{c['p50_ms']/cz['p50_ms']:.2f}× | {z['chunks_pruned_zonemap']} | "
                     f"{h['chunks_skipped_target']} → {z['chunks_skipped_target']} | {h['cols_decoded']} → {z['cols_decoded']} |")
    lines.extend(["", "## Cold pread latency", "",
                  "| Dataset | Format | Query | P50 ms | P95 ms | P99 ms | Bytes read | Calls |",
                  "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |"])
    for r in rows:
        if r["regime"] == "Cold pread":
            lines.append("| {dataset} | {format} | {query} | {p50_ms:.3f} | {p95_ms:.3f} | "
                         "{p99_ms:.3f} | {pread_bytes:,} | {pread_calls:,} |".format(**r))
    lines.extend(["", "## Full-scan storage bandwidth crossover", "",
                  "The model adds exact Q1 pread bytes divided by storage bandwidth to median hot "
                  "parallel full-decode wall time. Compressed decode materializes a row-major matrix. The raw "
                  "baseline returns a transposed view of a column-major scan. The model assumes serialized I/O and CPU work. "
                  "Crossover solves the equality algebraically using unrounded medians. "
                  "MB/s uses decimal units. The CSV includes all seven modeled bandwidths.", "",
                  "| Dataset | Threads | Format | Competitor | B* MB/s | Star is faster |",
                  "| --- | ---: | --- | --- | ---: | --- |"])
    for r in rows:
        if r["regime"] == "Crossover":
            crossing = r["crossover_MB_s"]
            bandwidth = "—" if crossing is None else format(crossing, ".10g")
            lines.append(f"| {r['dataset']} | {r['threads']} | {r['format']} | {r['competitor']} | "
                         f"{bandwidth} | {r['star_faster']} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    import subprocess
    from tempfile import TemporaryDirectory

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mib", type=int, default=96, choices=range(64, 129), metavar="64..128")
    parser.add_argument("--trials", type=int, default=5)
    parser.add_argument("--datasets", nargs="+", choices=DATASETS, default=DATASETS)
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be positive")
    config = yaml.safe_load((ROOT / "configs/benchmark_config.yaml").read_text())
    mount = subprocess.check_output(["findmnt", "-T", "/tmp", "-no", "SOURCE,FSTYPE"], text=True).strip()
    cgroup = Path("/proc/self/cgroup").read_text().strip().split("::")[-1]
    quota_path = Path("/sys/fs/cgroup", cgroup.lstrip("/"), "cpu.max")
    if not quota_path.exists():
        quota_path = Path("/sys/fs/cgroup/cpu.max")
    quota = quota_path.read_text().strip() if quota_path.exists() else "unavailable"
    rows = []
    TMP_ROOT.mkdir(exist_ok=True)
    try:
        with TemporaryDirectory(dir=TMP_ROOT) as directory:
            for name in args.datasets:
                rows.extend(per_dataset(name, scaled_values(name, args.mib, config), Path(directory), args.trials))
    finally:
        if not any(TMP_ROOT.iterdir()):
            TMP_ROOT.rmdir()
    rows.extend(list(models(rows)))
    results = ROOT / "results"
    with (results / "storage_query_tradeoff_summary.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    write_report(results / "storage_query_tradeoff_report.md", rows, args.trials, args.mib, mount, quota)


if __name__ == "__main__":
    main()
