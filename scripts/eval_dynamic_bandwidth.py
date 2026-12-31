#!/usr/bin/env python3
"""Evaluate continuous M2S streams under five synchronized network phases."""

import argparse
import csv
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from m2s_compress import M2SCompressor, make_c3_static_mcc
from m2s_compress.codecs.base import verify_lossless
from m2s_compress.codecs.general_codecs import CODEC_REGISTRY, get_codec
from m2s_compress.datasets import benchmark_row_limit, load_dataset, synthetic_drift
from m2s_compress.router.baseline_routers import (
    AdaEdgeMABRouter, BtrBlocksSamplerRouter, IoTDBStaticTreeRouter,
    build_iotdb_training_table, fit_iotdb_tree_lodo,
)

CHUNK_SIZE = 1024
PHASE_CHUNKS = 16
PHASES = (
    ("NB-IoT", 0.5),
    ("4G LTE", 10.0),
    ("Wi-Fi / Edge LAN", 200.0),
    ("Congested cellular", 1.0),
    ("5G burst", 150.0),
)
TRACE = tuple((phase, name, bandwidth) for phase, (name, bandwidth) in enumerate(PHASES)
              for _ in range(PHASE_CHUNKS))
DYNAMIC = "M2S-Dynamic-LinUCB"
ADAEDGE = "AdaEdge-inspired UCB"
ORACLE = "Hindsight-Oracle"
FIXED = ("alp", "patas", "elf", "chimp128", "fpzip", "delta_shuffle_zstd", "zstd", "lz4")
METHODS = {
    DYNAMIC: dict(objective="e2e", bandwidth_mbps=TRACE[0][2], enable_mv_bypass=True),
    "M2S-Static-CR": dict(objective="cr"),
    "M2S-Static-100Mbps": dict(objective="e2e", bandwidth_mbps=100.0),
    **{name: dict(enable_mv=False, enable_router=False, fixed_codec=name) for name in FIXED},
}
CODECS = ("mv_a", "mv_b", "const_rle", *CODEC_REGISTRY)
DOMAINS = ("ETTh1", "Weather", "ExchangeRate", "JenaClimate", "AirQualityUCI")
REGIMES = ("Industrial", "Decoupled faults", "Noise", "Coupled wave", "Industrial return")


def dataset_chunks(name, count, cache_dir, channels=None):
    values = load_dataset(name, cache_dir=cache_dir, max_rows=count * CHUNK_SIZE)
    whole_chunks = len(values) // CHUNK_SIZE
    if not whole_chunks:
        raise ValueError(f"{name} has no full {CHUNK_SIZE}-row chunk")
    for t in range(count):
        source_chunk = t % whole_chunks
        start = source_chunk * CHUNK_SIZE
        yield name, source_chunk, None, values[start:start + CHUNK_SIZE, :channels]


def synthetic_chunks():
    # Each realization has four regimes of four chunks. Use independent seeds
    # within a phase to fill 16 chunks while aligning regime and network shifts.
    for phase, label in enumerate(REGIMES):
        for replicate in range(PHASE_CHUNKS // 4):
            seed = 42 + phase * (PHASE_CHUNKS // 4) + replicate
            values = synthetic_drift(seed, cache_dir=None)
            for source_chunk in range((phase % 4) * 4, (phase % 4 + 1) * 4):
                start = source_chunk * CHUNK_SIZE
                yield label, source_chunk, seed, values[start:start + CHUNK_SIZE]


def streams(cache_dir):
    for name in ("JenaClimate", "AppliancesEnergy"):
        yield name, list(dataset_chunks(name, len(TRACE), cache_dir))
    yield "SyntheticDrift", list(synthetic_chunks())
    yield "MixedDomain", [chunk for name in DOMAINS
                          for chunk in dataset_chunks(name, PHASE_CHUNKS, cache_dir, channels=7)]


def timed_frame(encoder):
    start = perf_counter()
    frame = next(encoder)
    return frame, perf_counter() - start


def make_compressors(dataset, source, training):
    excluded = {dataset, *(domain for domain, _, _, _ in source)}
    tree = fit_iotdb_tree_lodo(training, excluded)
    return {
        **{method: M2SCompressor(chunk_size=CHUNK_SIZE, **options)
           for method, options in METHODS.items()},
        ADAEDGE: M2SCompressor(chunk_size=CHUNK_SIZE, router=AdaEdgeMABRouter()),
        "Sample-and-Select": M2SCompressor(chunk_size=CHUNK_SIZE, router=BtrBlocksSamplerRouter()),
        "OfflineTree-Standard-LODO": M2SCompressor(chunk_size=CHUNK_SIZE, router=IoTDBStaticTreeRouter(tree)),
        "Static-CrossColumn-ALP": make_c3_static_mcc(CHUNK_SIZE),
    }


def evaluate_stream(dataset, source, training, *, trace=TRACE, compressors=None,
                    live_methods=(DYNAMIC, ADAEDGE)):
    if len(source) != len(trace):
        raise ValueError(f"{dataset}: expected {len(trace)} chunks, got {len(source)}")
    chunks = [chunk for _, _, _, chunk in source]
    if compressors is None:
        compressors = make_compressors(dataset, source, training)
    encoders = {}
    for method, compressor in compressors.items():
        encoder = compressor.iter_encode(chunks, chunks[0].shape[1])
        header, header_s = timed_frame(encoder)
        encoders[method] = compressor, encoder, [header], header_s

    records = []
    methods = tuple(encoders)
    cumulative = dict.fromkeys((*methods, ORACLE), 0.0)
    for t, (phase, network, bandwidth) in enumerate(trace):
        domain, source_chunk, seed, values = source[t]
        metadata = dict(dataset=dataset, chunk=t, phase=phase, network=network,
                        bandwidth_mbps=bandwidth, data_regime=domain, source_chunk=source_chunk,
                        source_seed=seed, rows=len(values), channels=values.shape[1],
                        raw_bytes=values.nbytes)
        measured = {}
        # Rotate processing order so each method samples different positions.
        rotation = t % len(methods)
        for method in methods[rotation:] + methods[:rotation]:
            compressor, encoder, frames, header_s = encoders[method]
            if method in live_methods:
                compressor.set_bandwidth_mbps(bandwidth)
            frame, enc_s = timed_frame(encoder)
            frames.append(frame)
            compressed_bytes = len(frame)
            if t == 0:
                compressed_bytes += len(frames[0])
                enc_s += header_s
            if t == len(trace) - 1:
                trailer, trailer_s = timed_frame(encoder)
                frames.append(trailer)
                compressed_bytes += len(trailer)
                enc_s += trailer_s
            stats = compressor.last_chunk_stats
            counts = stats["codec_selection_counts"]
            if sum(counts.values()) != values.shape[1]:
                raise RuntimeError(f"incomplete codec counts for {dataset}/{method}/{t}")
            wire_s = compressed_bytes / (bandwidth * 125_000)
            measured[method] = dict(
                compressed_bytes=compressed_bytes, enc_s=enc_s, wire_s=wire_s,
                e2e_s=enc_s + wire_s, mv_edge_activation_ratio=stats["mv_edge_activation_ratio"],
                mv_bypassed=stats["mv_bypassed"],
                codec_selection_counts=json.dumps(counts, sort_keys=True),
                **{f"count_{name}": counts[name] for name in CODECS},
            )

        winner = min(methods, key=lambda method: measured[method]["e2e_s"])
        oracle_s = measured[winner]["e2e_s"]
        measured[ORACLE] = measured[winner]
        for method in (*methods, ORACLE):
            row = measured[method]
            regret = row["e2e_s"] - oracle_s
            cumulative[method] += regret
            records.append(dict(**metadata, method=method, **row, oracle_method=winner,
                                oracle_e2e_s=oracle_s, regret_s=regret,
                                cumulative_avg_regret_s=cumulative[method] / (t + 1),
                                lossless=True))

    for method, (_, _, frames, _) in encoders.items():
        decoded = M2SCompressor().iter_decode(b"".join(frames))
        for t, (original, restored) in enumerate(zip(chunks, decoded, strict=True)):
            if not verify_lossless(original, restored):
                raise RuntimeError(f"bit-exact round trip failed for {dataset}/{method}/{t}")
    return records


def summarize(records):
    groups = {}
    for row in records:
        groups.setdefault((row["dataset"], row["method"]), []).append(row)
    for (dataset, method), rows in groups.items():
        raw = sum(row["raw_bytes"] for row in rows)
        compressed = sum(row["compressed_bytes"] for row in rows)
        yield dict(dataset=dataset, method=method, chunks=len(rows), raw_bytes=raw,
                   compressed_bytes=compressed, compression_ratio=raw / compressed,
                   mean_enc_ms=1000 * np.mean([row["enc_s"] for row in rows]),
                   mean_e2e_ms=1000 * np.mean([row["e2e_s"] for row in rows]),
                   final_avg_regret_ms=1000 * rows[-1]["cumulative_avg_regret_s"],
                   mean_mv_edge_activation_ratio=np.mean(
                       [row["mv_edge_activation_ratio"] for row in rows]),
                   **{f"count_{name}": sum(row[f"count_{name}"] for row in rows) for name in CODECS},
                   lossless=all(row["lossless"] for row in rows))


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_report(path, records, summary):
    verified = sum(row["lossless"] and row["method"] != ORACLE for row in records)
    lines = [
        "# Dynamic bandwidth trace", "",
        f"100% IEEE-754 uint64 bit-exact verification across {verified:,} encoded method–chunk pairs.",
        "", "Each stream contains 80 chunks of 1,024 rows. Short datasets cycle through full "
        "chunks and discard any partial tail. The four synthetic regimes use independent "
        "realizations and return to the industrial regime in phase five. MixedDomain uses "
        "the first seven channels of each source.", "",
        "| Chunks | Network | Mbps | SyntheticDrift regime | MixedDomain source |",
        "| --- | --- | ---: | --- | --- |",
    ]
    for i, (network, bandwidth) in enumerate(PHASES):
        start = i * PHASE_CHUNKS
        lines.append(f"| {start}–{start + PHASE_CHUNKS - 1} | {network} | {bandwidth:g} | "
                     f"{REGIMES[i]} | {DOMAINS[i]} |")
    lines.extend([
        "", "One encoder per method retains router and forest state across chunks. Fixed codecs "
        "encode each channel independently in the same M2S frame format. Wall-clock encode time "
        "includes routing and shadow probes. M2S-Dynamic-LinUCB enables the chunk-level "
        "dual-cost MV bypass. The first and last chunks account for the stream "
        "header and end marker. E2E adds compressed bytes divided by the actual uplink in "
        "bytes/s. The oracle takes the fastest measured method per chunk. Cumulative average "
        "regret is the mean excess E2E latency over this oracle through the current chunk.", "",
        "AdaEdge-inspired UCB receives the live uplink rate. OfflineTree-Standard-LODO excludes the target "
        "dataset and every source in MixedDomain from its training fold. Sample-and-Select "
        "timings include trial encodes on each independently routed column's sketch.", "",
        "| Stream | Method | CR | Mean encode (ms) | Mean E2E (ms) | Final mean regret (ms/chunk) |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ])
    lines.extend(
        "| {dataset} | {method} | {compression_ratio:.3f} | {mean_enc_ms:.3f} | "
        "{mean_e2e_ms:.3f} | {final_avg_regret_ms:.3f} |".format(**row)
        for row in summary
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--cache-dir", type=Path, default=None)
    args = parser.parse_args()
    # Initialize native libraries and codec paths ahead of measured frames.
    warmup = np.arange(CHUNK_SIZE, dtype=np.float64)
    for name in CODEC_REGISTRY:
        codec = get_codec(name)
        if not verify_lossless(warmup, codec.decode(codec.encode(warmup), len(warmup))):
            raise RuntimeError(f"{name} warmup failed bit-exact verification")
    config = yaml.safe_load((ROOT / "configs" / "benchmark_config.yaml").read_text(encoding="utf-8"))
    datasets = {
        name: load_dataset(name, cache_dir=args.cache_dir, seed=config.get("seed", 42),
                           max_rows=benchmark_row_limit(name, config))
        for name in config["datasets"]
    }
    training = build_iotdb_training_table(datasets, CHUNK_SIZE)
    records = []
    for dataset, source in streams(args.cache_dir):
        rows = evaluate_stream(dataset, source, training)
        records.extend(rows)
        method_count = len(rows) // len(source) - 1
        print(f"{dataset}: {len(source)} chunks × {method_count} methods verified bit-exact", flush=True)
    summary = list(summarize(records))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "dynamic_trace_chunks.csv", records)
    write_csv(args.output_dir / "dynamic_trace_summary.csv", summary)
    write_report(args.output_dir / "dynamic_trace_report.md", records, summary)


if __name__ == "__main__":
    main()
