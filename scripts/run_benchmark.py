#!/usr/bin/env python3
"""Run the M2S codec benchmarks and verify every decoded dataset."""

import argparse
import csv
import json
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
    "graph_s", "fit_s", "pack_s", "decode_s", "mv_edge_activation_ratio", "codec_selection_counts", "verified_chunks", "lossless",
)


def _evaluate(dataset, method, values, codec, bandwidth, edge_diagnostic=None):
    start = perf_counter()
    payload = codec.encode(values)
    encode_wall = perf_counter() - start
    start = perf_counter()
    decoded_chunks = list(codec.iter_decode(payload))
    # Include matrix assembly, as the public full-stream decoder does.
    decoded = np.concatenate(decoded_chunks, axis=0)
    decode_wall = perf_counter() - start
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
        **codec.stats, "verified_chunks": verified, "lossless": True,
    }
    result["codec_selection_counts"] = json.dumps(result["codec_selection_counts"], sort_keys=True)
    if edge_diagnostic is not None:
        result.update(edge_diagnostic(payload))
    return result


def _write_csv(path, rows, fields=FIELDS):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _write_report(path, benchmark, ablation):
    lines = [
        "# M2S-Compress benchmark", "",
        "IoTDB-StaticTree uses up to four chunks per available non-target dataset. "
        "AdaEdge-MAB is trained online in an independent run at each bandwidth. "
        "BtrBlocks-Sampler trial encoding is included in routing and wall-clock encode times.", "",
    ]

    for title, rows in (("Benchmark", benchmark), ("Ablations", ablation)):
        lines.extend([
            f"## {title}", "",
            "| Dataset | Method | Bytes | Raw / compressed | Encode (s) | Decode (s) | Encode MB/s | Decode MB/s | Bits/val | E2E (s) | MV edges |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for row in rows:
            lines.append(
                "| {dataset} | {method} | {compressed_bytes} | {compression_ratio:.3f} | "
                "{encode_wall_s:.4f} | {decode_wall_s:.4f} | {Encode MB/s:.2f} | "
                "{Decode MB/s:.2f} | {Bits/val:.3f} | {e2e_s:.4f} | "
                "{mv_edge_activation_ratio:.1%} |".format(**row)
            )
        lines.append("")
    unique_runs = benchmark + [row for row in ablation if row["method"] != "C3-Static-MCC"]
    chunks = sum(row["verified_chunks"] for row in unique_runs)
    lines.append(f"100% IEEE-754 uint64 bit-exact verification across {len(unique_runs)} "
                 f"encoded runs and {chunks:,} chunks. The ablation table reuses the C3 runs.")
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

    summary, ablation = [], []
    selected = args.datasets or config["datasets"]
    datasets = {
        dataset: load_dataset(
            dataset, raw_dir=args.raw_dir, cache_dir=args.cache_dir,
            seed=config.get("seed", 42), max_rows=benchmark_row_limit(dataset, config),
        )
        for dataset in dict.fromkeys([*config["datasets"], *selected])
    }
    training = build_iotdb_training_table(datasets, chunk_size)
    for dataset in selected:
        values = datasets[dataset]
        print(f"{dataset}: {values.shape[0]} rows, {values.shape[1]} channels", flush=True)
        tree = fit_iotdb_tree_lodo(training, dataset)
        adaptive = [
            ("BtrBlocks-Sampler", partial(M2SCompressor, router=BtrBlocksSamplerRouter()), 10.),
            ("IoTDB-StaticTree", partial(M2SCompressor, router=IoTDBStaticTreeRouter(tree)), 10.),
        ]
        for bandwidth in dict.fromkeys((10., *profiles)):
            method = "AdaEdge-MAB" if bandwidth == 10 else f"AdaEdge-MAB-{bandwidth:g}Mbps"
            router = AdaEdgeMABRouter(objective="e2e", bandwidth_mbps=bandwidth)
            adaptive.append((method, partial(M2SCompressor, router=router), bandwidth))
        c3 = ("C3-Static-MCC", make_c3_static_mcc, 10.)
        for runs, records in ((baselines + [c3] + adaptive + variants, summary), (ablations, ablation)):
            for method, factory, bandwidth in runs:
                result = _evaluate(dataset, method, values, factory(chunk_size=chunk_size), bandwidth)
                records.append(result)
                print(f"  {method}: {result['compressed_bytes']} bytes", flush=True)
        ablation.append(next(row for row in summary if row["dataset"] == dataset and row["method"] == c3[0]))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(args.output_dir / "benchmark_summary.csv", summary)
    _write_csv(args.output_dir / "ablation_summary.csv", ablation)
    _write_report(args.output_dir / "report.md", summary, ablation)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
