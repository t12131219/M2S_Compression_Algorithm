#!/usr/bin/env python3
"""Refresh both Sprint diagnostic batches with the current native engine."""

import argparse
from pathlib import Path
from statistics import mean

import numpy as np
import yaml

from run_benchmark import FIELDS, ROOT, _evaluate, _write_csv
from m2s_compress import M2SCompressor
from m2s_compress.codecs.general_codecs import CODEC_REGISTRY
from m2s_compress.codecs.native_bridge import try_const_rle_encode
from m2s_compress.datasets import PROCESSED_DIR, benchmark_row_limit, load_dataset
from m2s_compress.pipeline import _CHUNK, _DIRECTORY, _HEADER, _ROWS
from m2s_compress.router.baseline_routers import (
    IoTDBStaticTreeRouter, build_iotdb_training_table, fit_iotdb_tree_lodo,
)

EDGE_FIELDS = ("mv_edges", "negative_mv_edges", "negative_mv_wasted_bytes")


class EdgeDiagnostic:
    """Compare each emitted MV payload to the smallest univariate candidate."""

    def __init__(self, values, chunk_size):
        self.channels = values.shape[1]
        chunks = (len(values) + chunk_size - 1) // chunk_size
        self.oracle = np.full((chunks, self.channels), np.iinfo(np.int64).max)
        for name in CODEC_REGISTRY:
            codec = M2SCompressor(chunk_size=chunk_size, enable_mv=False,
                                  enable_router=False, fixed_codec=name, enable_const_rle=False)
            frames = codec.iter_encode((values,), self.channels)
            next(frames)  # stream header
            for index, frame in enumerate(frames):
                if len(frame) == _ROWS.size:
                    break
                for col in range(self.channels):
                    *_, parent, _, size = _DIRECTORY.unpack_from(frame, _CHUNK.size + col * _DIRECTORY.size)
                    if parent != -1:
                        raise ValueError("expected native v4 root payload")
                    self.oracle[index, col] = min(self.oracle[index, col], size)
        for index in range(chunks):
            part = values[index * chunk_size:(index + 1) * chunk_size]
            for col in range(self.channels):
                fast = try_const_rle_encode(part[:, col])
                if fast is not None:
                    self.oracle[index, col] = min(self.oracle[index, col], len(fast))

    def __call__(self, payload):
        offset, index, edges, negative, wasted = _HEADER.size, 0, 0, 0, 0
        if payload[:4] != b"M2S\x04":
            raise ValueError("edge diagnostic requires native v4 framing")
        while True:
            rows, = _ROWS.unpack_from(payload, offset)
            offset += _ROWS.size
            if not rows:
                break
            payload_bytes, = _ROWS.unpack_from(payload, offset)
            offset += _ROWS.size
            for col in range(self.channels):
                _, _, _, parent, _, size = _DIRECTORY.unpack_from(payload, offset)
                offset += _DIRECTORY.size
                if parent < 0:
                    continue
                edges += 1
                extra = size - int(self.oracle[index, col])
                negative += extra > 0
                wasted += max(0, extra)
            offset += payload_bytes
            index += 1
        return dict(zip(EDGE_FIELDS, (edges, negative, wasted)))


def write_report(path, runs, batch):
    lines = [
        f"# Sprint Batch {batch} diagnostic", "",
        "Batch 1 and Batch 2 publish the same refreshed measurements. Each method has one timed round trip. "
        "Macro CR and mean bpv are arithmetic means across the configured datasets. Pooled CR uses "
        "total raw and compressed bytes. Encode MB/s is the arithmetic mean of per-dataset "
        "wall-clock throughput. Negative-gain edges emitted a strictly larger payload "
        "than the smallest of twelve canonical native v4 root payloads and the eligible constant/RLE fast path. "
        "Oracle encoding runs outside the timed measurements.", "",
        "OfflineTree-Standard-LODO was retrained on the current features with one dataset held out per run. "
        "It uses the gain-driven forest and routes all root columns through the tree. "
        "ALP and Zstd are fixed univariate baselines.", "",
        "| Method | Macro CR | Pooled CR | Mean bpv | Traffic CR | JenaClimate CR | ElectricityLD CR | Negative MV edges | Wasted bytes | Encode MB/s | Decode MB/s |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for group in runs:
        raw = sum(int(r["raw_bytes"]) for r in group)
        compressed = sum(int(r["compressed_bytes"]) for r in group)
        ratios = {r["dataset"]: float(r["compression_ratio"]) for r in group}
        edges = sum(int(r.get("mv_edges", 0)) for r in group)
        negative = sum(int(r.get("negative_mv_edges", 0)) for r in group)
        rate = f"{negative / edges:.6%} ({negative}/{edges})" if edges else "—"
        lines.append(
            f"| {group[0]['method']} | {mean(ratios.values()):.9f} | {raw / compressed:.9f} | "
            f"{mean(float(r['Bits/val']) for r in group):.9f} | {ratios['Traffic']:.9f} | "
            f"{ratios['JenaClimate']:.9f} | {ratios['ElectricityLD']:.9f} | {rate} | {sum(int(r['negative_mv_wasted_bytes']) for r in group):,} | "
            f"{mean(float(r['Encode MB/s']) for r in group):.6f} | "
            f"{mean(float(r['Decode MB/s']) for r in group):.6f} |"
        )
    native = next(group for group in runs if group[0]["method"] == "M2S-ColumnCache (M2S-CR)")
    lines.extend([
        "", "## Native M2S-CR stage timings", "",
        "Fit includes full-chunk decimal scaling and model fitting. Pack includes residual mode "
        "selection, payload compression and patch writing. Times are totals per dataset.", "",
        "| Dataset | Sketch (ms) | Graph (ms) | Fit (ms) | Pack (ms) | Router (ms) | Codec and framing (ms) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    stages = ("sketch_s", "graph_s", "fit_s", "pack_s", "route_s", "encode_s")
    for row in native:
        lines.append(f"| {row['dataset']} | " + " | ".join(f"{1000 * row[key]:.3f}" for key in stages) + " |")
    verified = sum(r["verified_chunks"] for group in runs for r in group)
    lines.extend(["", f"Verified {verified:,} chunk round trips by comparing IEEE-754 uint64 words."])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--cache-dir", type=Path, default=PROCESSED_DIR)
    args = parser.parse_args()
    with (ROOT / "configs/benchmark_config.yaml").open() as file:
        config = yaml.safe_load(file)
    chunk_size = config["chunk_size"]
    datasets = {
        name: load_dataset(name, cache_dir=args.cache_dir, seed=config["seed"],
                           max_rows=benchmark_row_limit(name, config))
        for name in config["datasets"]
    }
    training = build_iotdb_training_table(datasets, chunk_size)
    results = {}
    for name, values in datasets.items():
        print(f"{name} {values.shape}", flush=True)
        tree = fit_iotdb_tree_lodo(training, name)
        methods = [
            ("M2S-Greedy", {"router_mode": "greedy"}, 10.),
            ("M2S-SlowDecay", {"router_mode": "slow_decay"}, 10.),
            ("M2S-ColumnCache (M2S-CR)", {"router_mode": "column_cache"}, 10.),
            ("M2S-DualCost (10 Mbps)", {"router_mode": "dual_cost"}, 10.),
            ("M2S-DualCost (100 Mbps)", {"router_mode": "dual_cost"}, 100.),
            ("OfflineTree-Standard-LODO", {"router": IoTDBStaticTreeRouter(tree), "enable_const_rle": False}, 10.),
            ("ALP", {"enable_mv": False, "enable_router": False, "fixed_codec": "alp"}, 10.),
            ("Zstd", {"enable_mv": False, "enable_router": False, "fixed_codec": "zstd"}, 10.),
        ]
        diagnostic = EdgeDiagnostic(values, chunk_size)
        for method, options, bandwidth in methods:
            codec = M2SCompressor(chunk_size=chunk_size, bandwidth_mbps=bandwidth, **options)
            row = _evaluate(name, method, values, codec, bandwidth, diagnostic)
            results.setdefault(method, []).append(row)
            print(f"  {method} {row['compressed_bytes']} bytes", flush=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    # Both releases use the same method matrix. Publish the shared current-engine
    # measurements under both filenames so timing differences cannot imply an engine change.
    records = [r for group in results.values() for r in group]
    for batch in (1, 2):
        _write_csv(args.output_dir / f"sprint_batch_{batch}.csv", records, (*FIELDS, *EDGE_FIELDS))
        write_report(args.output_dir / f"sprint_batch_{batch}.md", list(results.values()), batch)


if __name__ == "__main__":
    main()
