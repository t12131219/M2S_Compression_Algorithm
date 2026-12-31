#!/usr/bin/env python3
"""Measure independent changes in bandwidth and input distribution."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np
import yaml

from eval_dynamic_bandwidth import (
    CHUNK_SIZE, DOMAINS, ORACLE, ROOT, dataset_chunks, evaluate_stream, synthetic_chunks, write_csv,
)
from eval_group_lodo_and_granularity import FAMILIES
from m2s_compress import M2SCompressor
from m2s_compress.datasets import benchmark_row_limit, load_dataset
from m2s_compress.router.baseline_routers import (
    AdaEdgeMABRouter, BtrBlocksSamplerRouter, IoTDBStaticTreeRouter,
    build_iotdb_training_table, fit_iotdb_tree_lodo,
)

DUAL = "M2S-Dynamic-DualCost"
NO_BYPASS = "M2S-Dynamic-NoBypass"
CR = "M2S-Static-CR"
STATIC = "M2S-Static-100Mbps"
ADA = "AdaEdge-inspired UCB"
LADDER = (1, 10, 100, 500, 1000, 5, 500, 1)
INDEPENDENT = (1, 200, 5, 1000, 20, 500, 2, 100)


def network_trace(ladder, span):
    return [(phase, f"{bw} Mbps", bw) for phase, bw in enumerate(ladder) for _ in range(span)]


def synthetic_regimes():
    chunks = list(synthetic_chunks())[:64]
    # A fifth regime with quantized plateaus rather than the industrial return.
    time = np.arange(16 * CHUNK_SIZE)
    channels = np.arange(16)
    carrier = np.rint(7 * np.sin(time / 170.) + 4 * np.cos(time / 421.))
    plateaus = (carrier[:, None] * (1 + channels % 4) + 3 * channels) / 8
    yield from chunks
    for i, start in enumerate(range(0, len(time), CHUNK_SIZE)):
        yield "Quantized plateaus", i, None, plateaus[start:start + CHUNK_SIZE]


def experiments():
    for name in ("JenaClimate", "Electricity", "Traffic"):
        # Replay the exact same ten chunks at every bandwidth.
        yield "A", name, list(dataset_chunks(name, 10, None)) * 8, network_trace(LADDER, 10)
    mixed = [chunk for domain in DOMAINS for chunk in dataset_chunks(domain, 16, None, channels=7)]
    synthetic = list(synthetic_regimes())
    for bandwidth in (2, 50, 500):
        for name, chunks in (("MixedDomain", mixed), ("SyntheticDrift", synthetic)):
            trace = [(i // 16, domain, bandwidth) for i, (domain, *_) in enumerate(chunks)]
            yield f"B-{bandwidth}Mbps", name, chunks, trace
    yield "C", "MixedDomain", mixed, network_trace(INDEPENDENT, 10)


def methods(source, training, initial_bandwidth):
    domains = {entry[0] for entry in source}
    excluded = {name for family in FAMILIES.values() if domains.intersection(family) for name in family}
    if not excluded:
        excluded = set(FAMILIES["SyntheticDrift"])
    tree = fit_iotdb_tree_lodo(training, excluded)
    options = {
        DUAL: dict(objective="e2e", enable_mv_bypass=True, bandwidth_mbps=initial_bandwidth),
        NO_BYPASS: dict(objective="e2e", enable_mv_bypass=False, bandwidth_mbps=initial_bandwidth),
        CR: dict(objective="cr", enable_mv_bypass=False),
        STATIC: dict(objective="e2e", bandwidth_mbps=100, enable_mv_bypass=True),
        ADA: dict(router=AdaEdgeMABRouter()),
        "Sample-and-Select": dict(router=BtrBlocksSamplerRouter()),
        "OfflineTree-GroupLODO": dict(router=IoTDBStaticTreeRouter(tree)),
        **{name: dict(enable_mv=False, enable_router=False, fixed_codec=name.lower())
           for name in ("ALP", "Zstd", "LZ4", "Patas")},
    }
    return {name: M2SCompressor(chunk_size=CHUNK_SIZE, **kwargs) for name, kwargs in options.items()}


def phase_summary(trace, records):
    groups = defaultdict(list)
    for row in records:
        groups[row["phase"], row["method"]].append(row)
    for (phase, method), rows in groups.items():
        first = rows[0]
        e2e = mean(r["e2e_s"] for r in rows) * 1000
        oracle = mean(r["oracle_e2e_s"] for r in rows) * 1000
        yield dict(
            trace=trace, dataset=first["dataset"], phase=phase, method=method,
            bandwidth_mbps=first["bandwidth_mbps"], start_chunk=first["chunk"],
            domains=" / ".join(dict.fromkeys(r["data_regime"] for r in rows)),
            chunks=len(rows), phase_e2e_ms=e2e, oracle_phase_e2e_ms=oracle,
            phase_norm_e2e=e2e / oracle, phase_enc_ms=mean(r["enc_s"] for r in rows) * 1000,
            phase_cr=sum(r["raw_bytes"] for r in rows) / sum(r["compressed_bytes"] for r in rows),
            mv_bypass_pct=100 * mean(r["mv_bypassed"] for r in rows),
            mv_edge_pct=100 * mean(r["mv_edge_activation_ratio"] for r in rows),
        )


def summarize(phases):
    groups = defaultdict(list)
    for row in phases:
        for trace, dataset in ((row["trace"], row["dataset"]), (row["trace"], "All"), ("All", "All")):
            groups[trace, dataset, row["method"]].append(row)
    for (trace, dataset, method), rows in groups.items():
        chunks = sum(row["chunks"] for row in rows)
        yield dict(trace=trace, dataset=dataset, method=method, phases=len(rows), chunks=chunks,
                   crossover_mbps=crossover(phases, dataset) if trace == "A" and method == DUAL else None,
                   macro_phase_norm_e2e=mean(row["phase_norm_e2e"] for row in rows),
                   mean_e2e_ms=sum(row["chunks"] * row["phase_e2e_ms"] for row in rows) / chunks)


def crossover(phases, dataset):
    by_rate = defaultdict(list)
    for row in phases:
        if row["trace"] == "A" and row["method"] in (DUAL, CR) and dataset in ("All", row["dataset"]):
            by_rate[row["bandwidth_mbps"], row["method"]].append(row["phase_e2e_ms"])
    return next((bw for bw in sorted({bw for bw, _ in by_rate})
                 if mean(by_rate[bw, DUAL]) < mean(by_rate[bw, CR])), None)


def report(path, phases, summary):
    verified = sum(row["chunks"] for row in phases if row["method"] != ORACLE)
    lines = [
        "# Controlled dynamic traces", "",
        f"Verified {verified:,} encoded method–chunk pairs bit-exact as IEEE-754 uint64.",
        "", "Trace A replays the same ten chunks per stream in every bandwidth phase. Trace B replays "
        "the same 80 MixedDomain and SyntheticDrift chunks independently at 2, 50, and 500 Mbps. "
        "SyntheticDrift switches to quantized plateaus in phase five. Trace C changes "
        "bandwidth every ten chunks and domain every sixteen chunks. Its phase boundaries follow "
        "the bandwidth schedule. The phase CSV lists all domains represented in each phase.",
        "", "All methods use 1,024-row frames with continuous compressor state within a stream. "
        "Method order rotates per chunk. The offline tree excludes every family represented in its "
        "test stream. E2E equals wall-clock encoding plus wire time at the live bandwidth. "
        "The oracle takes the best measured method per chunk. Each phase contributes equally "
        "to the macro mean of its latency divided by the oracle's latency for that phase.",
        "", "## Trace A crossover and wide-stream speedup", "",
        "B* is the lowest tested rate where DualCost has lower mean E2E latency than Static-CR. "
        "Repeated phases at the same rate are averaged. Reported speedups use NoBypass / DualCost.",
        "", "| Stream | B* (Mbps) |", "| --- | ---: |",
    ]
    for name in ("JenaClimate", "Electricity", "Traffic", "All"):
        result = crossover(phases, name)
        lines.append(f"| {name} | {result if result is not None else 'No observed win'} |")
    lines.extend(["", "| Stream | Mbps | Encode speedup | E2E speedup | MV bypass |",
                  "| --- | ---: | ---: | ---: | ---: |"])
    for name in ("Electricity", "Traffic"):
        for bw in (500, 1000):
            rows = [r for r in phases if r["trace"] == "A" and r["dataset"] == name and r["bandwidth_mbps"] == bw]
            dual = [r for r in rows if r["method"] == DUAL]
            no = [r for r in rows if r["method"] == NO_BYPASS]
            enc, e2e = [mean(r[key] for r in no) / mean(r[key] for r in dual)
                        for key in ("phase_enc_ms", "phase_e2e_ms")]
            lines.append(f"| {name} | {bw} | {enc:.3f}× | {e2e:.3f}× | "
                         f"{mean(r['mv_bypass_pct'] for r in dual):.0f}% |")
    lines.extend(["", "## Aggregate phase-normalized E2E", "",
                  "| Trace | Method | Macro E2E vs oracle | Mean E2E (ms/chunk) |",
                  "| --- | --- | ---: | ---: |"])
    for trace in ("A", "B-2Mbps", "B-50Mbps", "B-500Mbps", "C", "All"):
        for row in summary:
            if row["dataset"] == "All" and row["trace"] == trace:
                lines.append("| {trace} | {method} | {macro_phase_norm_e2e:.3f}× | {mean_e2e_ms:.3f} |".format(**row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config = yaml.safe_load((ROOT / "configs/benchmark_config.yaml").read_text())
    training = build_iotdb_training_table({
        name: load_dataset(name, cache_dir=None, max_rows=min(4 * CHUNK_SIZE, benchmark_row_limit(name, config)),
                           seed=config["seed"])
        for name in config["datasets"]
    }, CHUNK_SIZE)
    phases = []
    for trace, name, chunks, network in experiments():
        records = evaluate_stream(name, chunks, training, trace=network,
                                  compressors=methods(chunks, training, network[0][2]),
                                  live_methods=(DUAL, NO_BYPASS, ADA))
        phases.extend(phase_summary(trace, records))
        print(f"{trace}/{name}: verified {len(chunks)} chunks per method", flush=True)
    summary = list(summarize(phases))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "dynamic_controlled_phases.csv", phases)
    write_csv(args.output_dir / "dynamic_controlled_summary.csv", summary)
    report(args.output_dir / "dynamic_controlled_report.md", phases, summary)


if __name__ == "__main__":
    main()
