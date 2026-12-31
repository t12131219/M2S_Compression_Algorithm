#!/usr/bin/env python3
"""Run paired, same-engine causal ablations on real sensor and industrial inputs."""

import argparse
import csv
import hashlib
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
import yaml

from eval_queries_and_multicore import assert_bits
from benchmark_sprint_batch_1 import EdgeDiagnostic
from m2s_compress import M2SCompressor
from m2s_compress.codecs.native_bridge import NativeQueryStream, encode_parallel
from m2s_compress.datasets import load_dataset

DATASETS = ("JenaClimate", "Weather", "Electricity", "Traffic", "UCIHydraulic")
FOREST_DATASETS = (*DATASETS, "ElectricityLD")
FIXED_ROWS = {"Electricity": 24576, "JenaClimate": 65536, "Traffic": 16384}
RESULTS = Path(__file__).resolve().parents[1] / "results"


def write_csv(path, records):
    with path.open("w", newline="", encoding="utf-8") as output:
        fields = list(dict.fromkeys(k for row in records for k in row))
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def evaluate(dataset, values, suite, options, rng, trials, records, oracle=None):
    samples = {label: [] for label in options}
    diagnostics = {label: {} for label in options}
    for trial in range(trials + 1):
        for order, label in enumerate(rng.permutation(list(options)), 1):
            config = options[label].copy()
            threads = config.pop("threads", 1)
            warm = config.pop("warm_start", None)
            codec = M2SCompressor(**config)
            if warm is None:
                start = perf_counter()
                payload = codec.encode(values)
                seconds = perf_counter() - start
                extra = {key: codec.stats[key] for key in ("forest_reused_chunks", "forest_rebuilt_chunks")}
                extra["graph_ms"] = 1000 * codec.stats["graph_s"]
                extra["route_ms"] = 1000 * codec.stats["route_s"]
            else:
                payload, stats = encode_parallel(values, codec, threads, warm_start=warm)
                seconds, extra = stats.wall_s, {}
            assert_bits(NativeQueryStream(payload).decode_parallel(threads)[0], values)
            if oracle is not None:
                digest = hashlib.sha256(payload).digest()
                if digest not in diagnostics[label]:
                    counts = oracle(payload)
                    edges = counts["mv_edges"]
                    negative = counts["negative_mv_edges"]
                    diagnostics[label][digest] = dict(
                        mv_edges=edges, negative_gain_edges=negative,
                        negative_gain_rate=negative / edges if edges else 0.,
                        negative_gain_wasted_bytes=counts["negative_mv_wasted_bytes"],
                    )
                extra.update(diagnostics[label][digest])
            measurement = dict(cr=values.nbytes / len(payload), compressed_bytes=len(payload),
                               encode_wall_s=seconds, encode_MB_s=values.nbytes / seconds / 1e6, **extra)
            recorded_options = {"chunk_size": 1024, "threads": 1, **options[label]}
            records.append(dict(dataset=dataset, suite=suite, variant=label, trial=trial,
                                execution_order=order, rows=len(values), cols=values.shape[1],
                                raw_bytes=values.nbytes, verified=True, **recorded_options, **measurement))
            if trial:
                samples[label].append(measurement)
    for label, measurements in samples.items():
        config = options[label]
        summary = {key: median(r[key] for r in measurements) for key in measurements[0]}
        if "forest_rebuilt_chunks" in summary:
            reused = summary["forest_reused_chunks"]
            summary["reuse_hit_pct"] = 100 * reused / max(1, reused + summary["forest_rebuilt_chunks"])
        yield dict(dataset=dataset, suite=suite, variant=label, rows=len(values),
                   cols=values.shape[1], raw_bytes=values.nbytes, trials=trials,
                   chunk_size=config.get("chunk_size", 1024), threads=config.get("threads", 1),
                   **{k: v for k, v in config.items() if k not in ("chunk_size", "threads")}, **summary)


def report(rows, trials, reuse_summary):
    lines = [
        "# Same-input causal ablations", "",
        f"Each suite uses one warm-up and {trials} measured repetitions in seeded randomized order. "
        "Tables report medians. Every output was decoded and compared bitwise outside the encode timer. "
        "The Oracle takes the smallest eligible root payload from the twelve canonical native v4 codecs and "
        "constant/RLE. Both edge and root carry the same v4 directory overhead. "
        "An edge is negative when its emitted payload exceeds that root minimum.", "",
    ]
    for suite, fields in (
        ("Shortlist", ("cr", "encode_MB_s", "graph_ms", "negative_gain_edges", "mv_edges", "negative_gain_rate", "negative_gain_wasted_bytes")),
        ("Forest", ("cr", "encode_MB_s", "graph_ms", "forest_reused_chunks", "forest_rebuilt_chunks",
                    "reuse_hit_pct", "encode_speedup_vs_rebuild", "graph_speedup_vs_rebuild")),
        ("Router", ("cr", "encode_MB_s", "graph_ms", "route_ms")),
        ("Parallel", ("cr", "encode_MB_s", "cr_change_vs_1T_pct", "warm_vs_cold_cr_pct")),
    ):
        labels = ("dataset", "variant", "rows", "chunk_size", "threads", *fields)
        lines.extend([f"## {suite}", "", "| " + " | ".join(labels) + " |", "|" + " --- |" * len(labels)])
        for row in rows:
            if row["suite"] == suite:
                lines.append("| " + " | ".join(f"{row[k]:.6g}" if isinstance(row[k], float)
                                               else str(row[k]) for k in labels) + " |")
        lines.append("")
    lines.extend(["Adaptive reuse is eligible on inputs with at least 32 columns. Speedups are ratios "
                  "of medians against Force-Rebuild on the same dataset.", "",
                  "The parallel sweep uses identical contiguous worker boundaries for both start modes. "
                  "Warm-start seeds workers from chunk zero. CR changes use the one-worker CR at the same chunk size. "
                  "The warm-versus-cold column holds chunk size and worker count fixed.", "",
                  "At 16 workers, changing chunk size from 512 to 1024 changed the CR penalty versus 1T "
                  "by the following percentage points.", ""])
    for dataset in FIXED_ROWS:
        for warm in (False, True):
            pair = {r["chunk_size"]: r["cr_change_vs_1T_pct"] for r in rows
                    if r["dataset"] == dataset and r["suite"] == "Parallel" and r["threads"] == 16
                    and r["warm_start"] == warm}
            if 512 in pair and 1024 in pair:
                lines.append(f"- {dataset}, {'Warm-Start' if warm else 'Independent-Segments'} "
                             f"{pair[1024] - pair[512]:+.4f} points.")
    lines.extend(["", "## Full-corpus forest reuse", "",
                  "Default M2S-CR at 1,024 rows. The Forest suite above provides timed comparisons.",
                  "", "| Dataset | Reused | Total | Hit rate |", "| --- | ---: | ---: | ---: |"])
    for dataset, reused, total in reuse_summary:
        lines.append(f"| {dataset} | {reused} | {total} | {reused / total:.2%} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", nargs="+", choices=FOREST_DATASETS, default=FOREST_DATASETS)
    parser.add_argument("--trials", type=int, default=5)
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be positive")
    rng = np.random.default_rng(42)
    rows = []
    records = []
    for dataset in args.datasets:
        values = load_dataset(dataset, cache_dir=None)
        print(dataset, values.shape, flush=True)
        suites = {
            "Shortlist": {f"Top-{k}" if k else "Full": dict(top_k=k, reuse_forest=0) for k in (8, 16, 32, 0)},
            "Forest": {label: dict(top_k=16, reuse_forest=mode) for mode, label in
                       enumerate(("Force-Rebuild", "Forest-Reuse", "Prev-Hint-Only"))},
            "Router": {label: dict(router_mode=mode) for label, mode in
                       (("Greedy", "greedy"), ("SlowDecay", "slow_decay"), ("ColumnCache", "column_cache"))},
        }
        if dataset == "ElectricityLD":
            suites = {"Forest": suites["Forest"]}
        for suite, options in suites.items():
            oracle = EdgeDiagnostic(values, 1024) if suite == "Shortlist" else None
            measurements = list(evaluate(dataset, values, suite, options, rng, args.trials, records, oracle))
            if suite == "Forest":
                rebuild = next(row for row in measurements if row["variant"] == "Force-Rebuild")
                for row in measurements:
                    row["encode_speedup_vs_rebuild"] = row["encode_MB_s"] / rebuild["encode_MB_s"]
                    row["graph_speedup_vs_rebuild"] = rebuild["graph_ms"] / row["graph_ms"]
            rows.extend(measurements)
            print(f"  {suite} complete", flush=True)
        if dataset in FIXED_ROWS:
            subset = values[:FIXED_ROWS[dataset]]
            assert len(subset) == FIXED_ROWS[dataset]
            options = {f"{n}/{threads}/{'Warm-Start' if warm else 'Independent-Segments'}":
                       dict(chunk_size=n, threads=threads, warm_start=warm)
                       for n in (256, 512, 1024, 2048) for threads in (1, 4, 16) for warm in (False, True)}
            parallel = list(evaluate(dataset, subset, "Parallel", options, rng, args.trials, records))
            cr = {(r["chunk_size"], r["threads"], r["warm_start"]): r["cr"] for r in parallel}
            for r in parallel:
                n, threads, warm = (r[k] for k in ("chunk_size", "threads", "warm_start"))
                r["cr_change_vs_1T_pct"] = 100 * (r["cr"] / cr[n, 1, warm] - 1)
                r["warm_vs_cold_cr_pct"] = 100 * (cr[n, threads, True] / cr[n, threads, False] - 1)
            rows.extend(parallel)
            print("  Parallel complete", flush=True)
    config = yaml.safe_load((RESULTS.parent / "configs/benchmark_config.yaml").read_text())
    reuse = []
    for dataset in config["datasets"]:
        existing = next((r for r in rows if r["dataset"] == dataset and r["variant"] == "Forest-Reuse"), None)
        if existing:
            reused, rebuilt = (int(existing[f"forest_{key}_chunks"]) for key in ("reused", "rebuilt"))
        else:
            values = load_dataset(dataset, cache_dir=None, seed=config["seed"])
            codec = M2SCompressor()
            codec.encode(values)
            reused, rebuilt = (codec.stats[f"forest_{key}_chunks"] for key in ("reused", "rebuilt"))
        reuse.append((dataset, reused, reused + rebuilt))
    write_csv(RESULTS / "causal_ablations_trials.csv", records)
    write_csv(RESULTS / "causal_ablations_summary.csv", rows)
    (RESULTS / "causal_ablations_report.md").write_text(report(rows, args.trials, reuse), encoding="utf-8")


if __name__ == "__main__":
    main()
