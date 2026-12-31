#!/usr/bin/env python3
"""Run the M2S codec benchmarks and verify every decoded dataset."""

import argparse
import csv
import json
import random
import platform
import shutil
import subprocess
from statistics import mean, median
from functools import partial
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from m2s_compress import M2SCompressor, make_c3_static_mcc
from m2s_compress.codecs.general_codecs import CODEC_REGISTRY

from benchmark_verification import verify_chunks
from m2s_compress.datasets import DATASETS, PROCESSED_DIR, RAW_DIR, benchmark_row_limit, load_dataset

from m2s_compress.router.baseline_routers import (
    AdaEdgeMABRouter, BtrBlocksSamplerRouter, IoTDBStaticTreeRouter,
    build_iotdb_training_table, fit_iotdb_tree_lodo,
)


FIELDS = (
    "dataset", "method", "rows", "channels", "raw_bytes", "compressed_bytes",
    "compression_ratio", "compressed_fraction", "encode_wall_s", "decode_wall_s",
    "Encode MB/s", "Decode MB/s", "Bits/val", "bandwidth_mbps", "e2e_s", "sketch_s", "mv_s", "route_s", "encode_s",
    "graph_s", "fit_s", "pack_s", "decode_s", "forest_rebuilt_chunks", "forest_reused_chunks",
    "mv_edge_activation_ratio", "codec_selection_counts", "verified_chunks", "lossless",
    "e2e_1mbps_s", "e2e_10mbps_s", "e2e_100mbps_s", "execution_path", "routed_columns",
    "encode_mbs_iqr", "decode_mbs_iqr", "encode_ms_p95",
)


def _evaluate(dataset, method, values, codec, bandwidth, edge_diagnostic=None):
    start = perf_counter()
    payload = codec.encode(values)
    encode_wall = perf_counter() - start
    start = perf_counter()
    decoded_chunks = list(codec.iter_decode(payload))
    # Include matrix assembly as in the public full-stream decoder.
    decoded = np.concatenate(decoded_chunks, axis=0)
    decode_wall = perf_counter() - start
    del decoded
    verified = verify_chunks(values, decoded_chunks, codec.chunk_size, f"{dataset}/{method}")
    raw, compressed = values.nbytes, len(payload)
    result = {
        "dataset": dataset, "method": method, "rows": values.shape[0], "channels": values.shape[1],
        "raw_bytes": raw, "compressed_bytes": compressed,
        "compression_ratio": raw / compressed, "compressed_fraction": compressed / raw if raw else None,
        "encode_wall_s": encode_wall, "decode_wall_s": decode_wall,
        "Encode MB/s": raw / (encode_wall * 1e6), "Decode MB/s": raw / (decode_wall * 1e6),
        "Bits/val": compressed * 8 / values.size if values.size else float("nan"),
        "bandwidth_mbps": bandwidth, "e2e_s": encode_wall + compressed * 8 / (bandwidth * 1e6),
        **codec.stats,
        "execution_path": "Native-C++" if codec._use_native else "Python-Router",
        "routed_columns": sum(count for name, count in codec.stats["codec_selection_counts"].items()
                             if codec.enable_router and name not in ("mv_a", "mv_b", "const_rle")),
        "verified_chunks": verified, "lossless": True,
    }
    for rate in (1, 10, 100):
        result[f"e2e_{rate}mbps_s"] = encode_wall + compressed / (125_000 * rate)
    result["codec_selection_counts"] = json.dumps(result["codec_selection_counts"], sort_keys=True)
    if edge_diagnostic is not None:
        result.update(edge_diagnostic(payload))
    return result


def summarize_trials(trials, metadata_fields=()):
    result = sorted(trials, key=lambda row: row["compressed_bytes"])[len(trials) // 2].copy()
    for key in ("encode_wall_s", "decode_wall_s", "Encode MB/s", "Decode MB/s", "e2e_s",
                "sketch_s", "mv_s", "route_s", "encode_s", "graph_s", "fit_s", "pack_s", "decode_s"):
        result[key] = median(r[key] for r in trials)
    for direction in ("encode", "decode"):
        low, high = np.percentile([r[f"{direction.title()} MB/s"] for r in trials], [25, 75])
        result[f"{direction}_mbs_iqr"] = high - low
    result["encode_ms_p95"] = np.percentile([r["encode_wall_s"] * 1000 for r in trials], 95)
    for rate in (1, 10, 100):
        result[f"e2e_{rate}mbps_s"] = median(
            row["encode_wall_s"] + row["compressed_bytes"] / (125_000 * rate) for row in trials
        )
    return {k: v for k, v in result.items() if k not in metadata_fields}


def aggregate_methods(rows):
    groups = {}
    reference = {r["dataset"]: r["compressed_bytes"] for r in rows if r["method"] == "M2S-CR"}
    for row in rows:
        groups.setdefault(row["method"], []).append(row)
    for method, group in groups.items():
        raw = sum(r["raw_bytes"] for r in group)
        differences = [r["compressed_bytes"] - reference[r["dataset"]] for r in group]
        yield dict(method=method, execution_path=group[0]["execution_path"],
                   macro_cr=mean(r["compression_ratio"] for r in group),
                   pooled_cr=raw / sum(r["compressed_bytes"] for r in group),
                   mean_bpv=mean(r["Bits/val"] for r in group),
                   equal_weight_encode_mbs=mean(r["Encode MB/s"] for r in group),
                   pooled_encode_mbs=raw / (1e6 * sum(r["encode_wall_s"] for r in group)),
                   equal_weight_decode_mbs=mean(r["Decode MB/s"] for r in group),
                   pooled_decode_mbs=raw / (1e6 * sum(r["decode_wall_s"] for r in group)),
                   wins=sum(d < 0 for d in differences), ties=differences.count(0),
                   losses=sum(d > 0 for d in differences))


def add_encode_intervals(methods, trials):
    """Bootstrap the five encode timings within each fixed benchmark dataset."""
    samples = {}
    for row in trials:
        samples.setdefault((row["method"], row["dataset"]), []).append(row)
    rng = np.random.default_rng(42)
    for row in methods:
        method = "M2S-CR" if row["method"] == "M2S-Full-CR" else row["method"]
        groups = [group for (label, _), group in samples.items() if label == method]
        timings = np.array([[trial["encode_wall_s"] for trial in group] for group in groups])
        raw = np.array([group[0]["raw_bytes"] / 1e6 for group in groups])
        indices = rng.integers(0, timings.shape[1], (len(groups), 2000, timings.shape[1]))
        resampled = np.median(timings[np.arange(len(groups))[:, None, None], indices], axis=-1)
        for label, estimates in (
            ("equal_weight_encode", (raw[:, None] / resampled).mean(axis=0)),
            ("pooled_encode", raw.sum() / resampled.sum(axis=0)),
        ):
            low, high = np.percentile(estimates, [2.5, 97.5])
            row[f"{label}_ci95_low"] = low
            row[f"{label}_ci95_high"] = high


def _write_csv(path, rows, fields=FIELDS):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _write_report(path, benchmark, ablation, methods):
    native_dir = ROOT / "src/m2s_compress/codecs/native"
    compiler = "unavailable"
    if readelf := shutil.which("readelf"):
        result = subprocess.run([readelf, "-p", ".comment", str(native_dir / "libm2s_codecs.so")],
                                text=True, capture_output=True)
        compiler = next((line.split("]", 1)[1].strip() for line in result.stdout.splitlines()
                         if "]" in line), compiler)
    flags = next(line.split(":=", 1)[1].strip() for line in (native_dir / "Makefile").read_text().splitlines()
                 if line.startswith("CXXFLAGS :="))

    lines = [
        "# M2S-Compress benchmark", "",
        "OfflineTree-Standard-LODO uses up to four chunks per available non-target dataset. "
        "AdaEdge-inspired UCB is trained online in an independent run at each bandwidth. "
        "Sample-and-Select trial encoding is included in routing and wall-clock encode times.", "",
        f"Host {platform.platform()}, Python {platform.python_version()}, NumPy {np.__version__}. "
        f"Native binary compiler {compiler}. Codec Makefile CXXFLAGS `{flags}`.", "",
    ]

    lines += [
        "One warm-up and five timed repetitions per method and dataset. Method order is "
        "shuffled each round with a seeded random generator. IQR is P75 − P25. "
        "Static E2E uses the median of paired encode time and transmission time per trial. "
        "Size and codec counters use the median-size trial. P95 uses linear interpolation across the five encode samples. Raw trials are "
        "published in benchmark_trials.csv. Wins, ties and losses compare compressed bytes "
        "against M2S-CR. Encode intervals bootstrap timing trials within each fixed dataset. Pooled throughput uses total bytes / summed dataset median encode times.", "",
        "| Method | Path | Macro CR | Pooled CR | Mean bpv | Equal-weight encode MB/s [95% CI] | Pooled encode MB/s [95% CI] | Equal-weight decode MB/s | W/T/L |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in methods:
        lines.append("| {method} | {execution_path} | {macro_cr:.4f} | {pooled_cr:.4f} | "
                     "{mean_bpv:.4f} | {equal_weight_encode_mbs:.2f} [{equal_weight_encode_ci95_low:.2f}, {equal_weight_encode_ci95_high:.2f}] | "
                     "{pooled_encode_mbs:.2f} [{pooled_encode_ci95_low:.2f}, {pooled_encode_ci95_high:.2f}] | "
                     "{equal_weight_decode_mbs:.2f} | {wins}/{ties}/{losses} |".format(**row))
    for title, rows in (("Benchmark", benchmark), ("Ablations", ablation)):
        lines += ["", f"## {title}", "",
                  "| Dataset | Method | Path | Bytes | CR | bpv | Encode MB/s | Encode IQR | Decode MB/s | Decode IQR | Encode P95 ms |",
                  "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for row in rows:
            lines.append("| {dataset} | {method} | {execution_path} | {compressed_bytes} | "
                         "{compression_ratio:.3f} | {Bits/val:.3f} | {Encode MB/s:.2f} | "
                         "{encode_mbs_iqr:.2f} | {Decode MB/s:.2f} | {decode_mbs_iqr:.2f} | "
                         "{encode_ms_p95:.3f} |".format(**row))
        lines.append("")
    unique_runs = benchmark + [row for row in ablation if row["method"] not in ("Static-CrossColumn-ALP", "M2S-Full-CR")]
    chunks = sum(row["verified_chunks"] for row in unique_runs)
    lines.append(f"IEEE-754 uint64 verification passed for {len(unique_runs)} dataset-method pairs and "
                 f"{chunks:,} chunks per round. The ablation table reuses M2S-CR and "
                 "Static-CrossColumn-ALP measurements.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "benchmark_config.yaml")
    parser.add_argument("--datasets", nargs="+", choices=DATASETS)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--cache-dir", type=Path, default=PROCESSED_DIR)
    args = parser.parse_args(argv)
    with args.config.open(encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if tuple(config["univariate_codecs"]) != tuple(CODEC_REGISTRY):
        raise ValueError("benchmark configuration must list the canonical codec registry in order")
    chunk_size = config["chunk_size"]
    profiles = [float(profile["bandwidth_mbps"]) for profile in config["network_profiles_mbps"]]
    baselines = [
        (name, partial(M2SCompressor, enable_mv=False, enable_router=False, fixed_codec=name), 10.)
        for name in config["univariate_codecs"]
    ]
    variants = [("M2S-CR", M2SCompressor, 10.)]
    for bandwidth in profiles:
        variants.append((f"M2S-E2E-{bandwidth:g}Mbps",
                         partial(M2SCompressor, objective="e2e", bandwidth_mbps=bandwidth), bandwidth))
    ablations = [
        ("M2S-Uni-Router", partial(M2SCompressor, enable_mv=False), 10.),
        ("M2S-MV-Fixed-ALP", partial(M2SCompressor, enable_router=False, fixed_codec="alp"), 10.),
        ("M2S-MV-Fixed-ShuffleZstd",
         partial(M2SCompressor, enable_router=False, fixed_codec="shuffle_zstd"), 10.),
        ("M2S-MV-NoFallback", partial(M2SCompressor, enable_fallback=False), 10.),
        ("M2S-Full-CR", M2SCompressor, 10.),
    ]

    summary, ablation, trials = [], [], []
    rng = random.Random(config.get("seed", 42))
    selected = args.datasets or config["datasets"]
    datasets = {
        dataset: load_dataset(
            dataset, raw_dir=args.raw_dir, cache_dir=args.cache_dir,
            seed=config.get("seed", 42), max_rows=benchmark_row_limit(dataset, config),
        )
        for dataset in dict.fromkeys([*config["datasets"], *selected])
    }
    training = build_iotdb_training_table(datasets, chunk_size)
    def custom_compressor(*, router_factory, **options):
        return M2SCompressor(router=router_factory(), **options)

    for dataset in selected:
        values = datasets[dataset]
        print(f"{dataset}: {values.shape[0]} rows, {values.shape[1]} channels", flush=True)
        tree = fit_iotdb_tree_lodo(training, dataset)
        adaptive = [
            ("Sample-and-Select", partial(custom_compressor, router_factory=BtrBlocksSamplerRouter), 10.),
            ("OfflineTree-Standard-LODO", partial(custom_compressor, router_factory=partial(IoTDBStaticTreeRouter, tree)), 10.),
        ]
        for bandwidth in dict.fromkeys((10., *profiles)):
            method = "AdaEdge-inspired UCB" if bandwidth == 10 else f"AdaEdge-inspired UCB-{bandwidth:g}Mbps"
            router_factory = partial(AdaEdgeMABRouter, objective="e2e", bandwidth_mbps=bandwidth)
            adaptive.append((method, partial(custom_compressor, router_factory=router_factory), bandwidth))
        primary = baselines + [("Static-CrossColumn-ALP", make_c3_static_mcc, 10.)] + adaptive + variants
        runs = primary + [run for run in ablations if run[0] != "M2S-Full-CR"]
        samples = {method: [] for method, _, _ in runs}
        for trial in range(6):
            order = runs.copy()
            rng.shuffle(order)
            for position, (method, factory, bandwidth) in enumerate(order, start=1):
                result = _evaluate(dataset, method, values, factory(chunk_size=chunk_size), bandwidth)
                if trial:
                    result.update(trial=trial, method_order=position)
                    samples[method].append(result)
                    trials.append(result)
            print(f"  {'warm-up' if trial == 0 else f'trial {trial}'} complete", flush=True)
        for runs, records in ((primary, summary), (ablations, ablation)):
            for method, _, _ in runs:
                source = "M2S-CR" if method == "M2S-Full-CR" else method
                result = summarize_trials(samples[source], ("trial", "method_order"))
                records.append(dict(result, method=method))
        ablation.append(next(row for row in summary if row["dataset"] == dataset and row["method"] == "Static-CrossColumn-ALP"))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(args.output_dir / "benchmark_summary.csv", summary)
    _write_csv(args.output_dir / "ablation_summary.csv", ablation)
    trial_fields = tuple(key for key in FIELDS if key not in
                         ("encode_mbs_iqr", "decode_mbs_iqr", "encode_ms_p95"))
    _write_csv(args.output_dir / "benchmark_trials.csv", trials, (*trial_fields, "trial", "method_order"))
    methods = list(aggregate_methods(summary + [r for r in ablation if r["method"] != "Static-CrossColumn-ALP"]))
    add_encode_intervals(methods, trials)
    _write_csv(args.output_dir / "benchmark_method_summary.csv", methods, list(methods[0]))
    _write_report(args.output_dir / "report.md", summary, ablation, methods)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
