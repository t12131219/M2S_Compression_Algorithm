#!/usr/bin/env python3
"""Group-held-out router, hygiene, and chunk-granularity evaluation."""

import argparse
import csv
from pathlib import Path
import sys
from statistics import median
from time import perf_counter

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from m2s_compress import M2SCompressor, make_c3_static_mcc
from m2s_compress.codecs.base import verify_lossless
from m2s_compress.codecs.general_codecs import get_codec
from m2s_compress.codecs.native_bridge import alp_stateful_decode_chunks, alp_stateful_encode_chunks
from m2s_compress.datasets import DATASETS, PROCESSED_DIR, RAW_DIR, benchmark_row_limit, load_dataset
from m2s_compress.router.adaptive_router import CANDIDATES
from m2s_compress.router.baseline_routers import (AdaEdgeMABRouter, BtrBlocksSamplerRouter,
    IoTDBStaticTreeRouter, _training_rows, fit_iotdb_tree_lodo, build_iotdb_training_table)

FAMILIES = {
    "ETT": ("ETTh1", "ETTh2", "ETTm1", "ETTm2"),
    "Meteorology": ("Weather", "JenaClimate"),
    "PowerGrid": ("Electricity", "ElectricityLD"),
    "ChemicalAirSensor": ("AirQualityUCI",), "UrbanAirMonitoring": ("BeijingAirQuality",),
    "AppliancesEnergy": ("AppliancesEnergy",), "ExchangeRate": ("ExchangeRate",),
    "NationalIllness": ("NationalIllness",), "Traffic": ("Traffic",),
    "IndustrialHydraulic": ("UCIHydraulic",), "GasSensorArray": ("UCIGasDrift",),
    "WearableIMU": ("UCIHARInertial",),
    "SyntheticDrift": ("SyntheticDrift",),
}
CHUNKS = (256, 512, 1024, 2048, 4096)


def exact_roundtrip(values, factory, chunk_size=1024, native=False):
    codec = factory()
    if isinstance(codec, M2SCompressor):
        payload = codec.encode(values)
        decoded = codec.decode(payload)
        if not verify_lossless(values, decoded):
            raise RuntimeError("native-bulk round trip failed uint64 verification")
        return payload, codec
    if native:
        payload = [codec.encode(np.ascontiguousarray(values[:, column])) for column in range(values.shape[1])]
        decoded = np.column_stack([codec.decode(blob, count=len(values)) for blob in payload])
        if not verify_lossless(values, decoded):
            raise RuntimeError("native-bulk round trip failed uint64 verification")
        return payload, codec
    parts = [values[i:i + chunk_size] for i in range(0, len(values), chunk_size)]
    payloads = [codec.encode(np.ascontiguousarray(part[:, 0])) for part in parts]
    decoded = np.concatenate([codec.decode(payload, count=len(part)) for payload, part in zip(payloads, parts)]).reshape(-1, 1)
    if not verify_lossless(values, decoded):
        raise RuntimeError("univariate round trip failed uint64 verification")
    return payloads, codec


def measure(dataset, method, values, factory, chunk_size=1024, native=False):
    payload, codec = exact_roundtrip(values, factory, chunk_size, native)
    sizes = len(payload) if isinstance(payload, bytes) else sum(map(len, payload))
    del payload, codec
    enc, dec = [], []
    for _ in range(3):
        codec = factory()
        start = perf_counter()
        if isinstance(codec, M2SCompressor):
            payload = codec.encode(values)
        elif native:
            payload = [codec.encode(np.ascontiguousarray(values[:, column])) for column in range(values.shape[1])]
        else:
            parts = [values[i:i + chunk_size] for i in range(0, len(values), chunk_size)]
            payload = [codec.encode(np.ascontiguousarray(part[:, 0])) for part in parts]
        enc.append(perf_counter() - start)
        start = perf_counter()
        if isinstance(codec, M2SCompressor):
            decoded = codec.decode(payload)
        elif native:
            decoded = np.column_stack([codec.decode(blob, count=len(values)) for blob in payload])
        else:
            parts = [values[i:i + chunk_size] for i in range(0, len(values), chunk_size)]
            decoded = np.concatenate([codec.decode(blob, count=len(part)) for blob, part in zip(payload, parts)]).reshape(-1, 1)
        dec.append(perf_counter() - start)
        if not verify_lossless(values, decoded):
            raise RuntimeError(f"{dataset}/{method} timing round failed uint64 verification")
        del decoded, payload
    encode_s, decode_s = median(enc), median(dec)
    compressed = sizes
    return {"dataset": dataset, "method": method, "rows": len(values), "channels": values.shape[1],
            "raw_bytes": values.nbytes, "compressed_bytes": compressed,
            "CR": values.nbytes / compressed, "bpv": compressed * 8 / values.size,
            "encode_MB_s": values.nbytes / encode_s / 1e6,
            "decode_MB_s": values.nbytes / decode_s / 1e6,
            "mv_edge_pct": 100 * codec.stats["mv_edge_activation_ratio"] if isinstance(codec, M2SCompressor) else 0.0,
            "verified": True}


def load_data(config):
    return {name: load_dataset(name, cache_dir=None, seed=config.get("seed", 42), max_rows=benchmark_row_limit(name, config))
            for name in config["datasets"]}


def balanced_training_table(datasets, chunk=1024, cap=64, seed=42):
    rng = np.random.default_rng(seed)
    table = {}
    for name, matrix in datasets.items():
        cells = [(row, col) for row in range(0, len(matrix), chunk) for col in range(matrix.shape[1])]
        chosen = rng.choice(len(cells), min(cap, len(cells)), replace=False)
        sampled = [matrix[row:min(row + chunk, len(matrix)), col:col + 1] for i in chosen for row, col in [cells[i]]]
        table[name] = _training_rows(sampled)
    return table


def make_router_methods(datasets, standard_table, balanced_table, target, chunk=1024):
    family = next(group for group, names in FAMILIES.items() if target in names)
    methods = []
    for label, table, excluded in (
        ("OfflineTree-Standard-LODO", standard_table, (target,)),
        ("OfflineTree-Family-GroupLODO", standard_table, FAMILIES[family]),
        ("OfflineTree-Balanced-GroupLODO", balanced_table, FAMILIES[family]),
    ):
        tree = fit_iotdb_tree_lodo(table, excluded)
        methods.append((label, lambda t=tree: M2SCompressor(chunk_size=chunk, router=IoTDBStaticTreeRouter(t))))
    methods.extend([
        ("M2S-CR", lambda: M2SCompressor(chunk_size=chunk)),
        ("M2S-DualCost-10Mbps", lambda: M2SCompressor(chunk_size=chunk, objective="e2e", bandwidth_mbps=10)),
        ("M2S-DualCost-100Mbps", lambda: M2SCompressor(chunk_size=chunk, objective="e2e", bandwidth_mbps=100)),
        ("Sample-and-Select", lambda: M2SCompressor(chunk_size=chunk, router=BtrBlocksSamplerRouter())),
        ("AdaEdge-inspired UCB", lambda: M2SCompressor(chunk_size=chunk, router=AdaEdgeMABRouter())),
        ("ALP", lambda: M2SCompressor(chunk_size=chunk, enable_mv=False, enable_router=False, fixed_codec="alp")),
        ("Zstd", lambda: M2SCompressor(chunk_size=chunk, enable_mv=False, enable_router=False, fixed_codec="zstd")),
    ])
    return methods


def run_group_lodo(datasets, config):
    standard = build_iotdb_training_table(datasets, 1024, max_chunks=4)
    balanced = balanced_training_table(datasets)
    rows = []
    for name, values in datasets.items():
        print(f"Group-LODO {name} {values.shape}", flush=True)
        for method, factory in make_router_methods(datasets, standard, balanced, name):
            row = measure(name, method, values, factory)
            row["section"] = "Group-LODO"
            rows.append(row)
            print(f"  {method} CR={row['CR']:.3f}", flush=True)
    return rows


def run_hygiene(config):
    rows = []
    appliance_path = RAW_DIR / "energydata_complete.csv"
    frame = pd.read_csv(appliance_path, nrows=benchmark_row_limit("AppliancesEnergy", config))
    if "rv1" in frame and "rv2" in frame:
        left = frame["rv1"].to_numpy(dtype=np.float64)
        right = frame["rv2"].to_numpy(dtype=np.float64)
        if not np.array_equal(left.view(np.uint64), right.view(np.uint64)):
            raise RuntimeError("rv1/rv2 duplicate-column bit check failed")
        frame = frame.drop(columns=["rv2"])
    frame = frame.drop(columns=["date"], errors="ignore")
    values = frame.select_dtypes(include=[np.number]).to_numpy(dtype=np.float64)
    for method, factory in [
        ("M2S-CR", lambda: M2SCompressor()),
        ("M2S-Uni-Router", lambda: M2SCompressor(enable_mv=False)),
        ("ALP", lambda: M2SCompressor(enable_mv=False, enable_router=False, fixed_codec="alp")),
        ("Zstd", lambda: M2SCompressor(enable_mv=False, enable_router=False, fixed_codec="zstd")),
    ]:
        row = measure("AppliancesEnergy-NoDup", method, values, factory)
        row.update(section="Hygiene", zero_fraction=float(np.mean(values == 0)), constant_columns=int(sum(np.ptp(values[:, i]) == 0 for i in range(values.shape[1]))))
        rows.append(row)
    ld_path = RAW_DIR / "../electricityloaddiagrams20112014/LD2011_2014.txt"
    if not ld_path.is_file():
        ld_path = RAW_DIR.parent / "tmp/electricityloaddiagrams20112014/LD2011_2014.txt"
    with ld_path.open(encoding="utf-8-sig") as source:
        header = source.readline().rstrip("\n").split(";")
        data = []
        for index, line in enumerate(source):
            if index < 70000:
                continue
            cells = line.rstrip("\n").split(";")[1:]
            data.append([float(cell.replace(",", ".")) for cell in cells])
            if len(data) == 10240:
                break
    active = np.asarray(data, dtype=np.float64)
    if active.shape != (10240, len(header) - 1):
        raise RuntimeError(f"unexpected active ElectricityLD window shape {active.shape}")
    methods = [("M2S-CR", lambda: M2SCompressor()), ("M2S-Uni-Router", lambda: M2SCompressor(enable_mv=False)),
               ("Static-CrossColumn-ALP", lambda: make_c3_static_mcc(chunk_size=1024)),
               ("ALP", lambda: M2SCompressor(enable_mv=False, enable_router=False, fixed_codec="alp")),
               ("Zstd", lambda: M2SCompressor(enable_mv=False, enable_router=False, fixed_codec="zstd"))]
    for method, factory in methods:
        row = measure("ElectricityLD-Active", method, active, factory)
        row.update(section="Hygiene", zero_fraction=float(np.mean(active == 0)), constant_columns=int(sum(np.ptp(active[:, i]) == 0 for i in range(active.shape[1]))))
        rows.append(row)
    return rows


def run_chunk_sweep(datasets):
    rows = []
    for chunk in CHUNKS:
        for name, values in datasets.items():
            for method, factory in [
                ("M2S-CR", lambda c=chunk: M2SCompressor(chunk_size=c)),
                ("ALP", lambda c=chunk: M2SCompressor(chunk_size=c, enable_mv=False, enable_router=False, fixed_codec="alp")),
                ("Zstd", lambda c=chunk: M2SCompressor(chunk_size=c, enable_mv=False, enable_router=False, fixed_codec="zstd")),
                ("Chimp128", lambda c=chunk: M2SCompressor(chunk_size=c, enable_mv=False, enable_router=False, fixed_codec="chimp128")),
                ("FPZIP", lambda c=chunk: M2SCompressor(chunk_size=c, enable_mv=False, enable_router=False, fixed_codec="fpzip")),
            ]:
                row = measure(name, method, values, factory, chunk)
                row.update(section="Chunk-Sweep", chunk_size=chunk)
                rows.append(row)
            print(f"Sweep chunk={chunk} {name} complete", flush=True)
    return rows


class ALPChunkStream:
    def __init__(self, reuse):
        self.reuse = reuse

    def encode(self, column):
        return alp_stateful_encode_chunks(column, 1024, reuse=self.reuse)

    def decode(self, payload, *, count):
        return alp_stateful_decode_chunks(payload, count, 1024)


def run_native_bulk(datasets):
    rows = []
    for name, values in datasets.items():
        for method, factory, bulk in [
            ("M2S-CR-N1024", lambda: M2SCompressor(chunk_size=1024), False),
            ("M2S-CR-N2048", lambda: M2SCompressor(chunk_size=2048), False),
            ("ALP-Independent (N=1024)", lambda: ALPChunkStream(reuse=False), True),
            ("ALP-Stateful", lambda: ALPChunkStream(reuse=True), True),
            ("ALP-Native-Bulk", lambda: get_codec("alp"), True),
            ("Zstd-Native-Bulk", lambda: get_codec("zstd"), True),
            ("Chimp128-Native-Bulk", lambda: get_codec("chimp128"), True),
            ("FPZIP-Native-Bulk", lambda: get_codec("fpzip"), True),
        ]:
            row = measure(name, method, values, factory, native=bulk)
            tier = {"ALP-Independent (N=1024)": "Independent-Chunk",
                    "ALP-Stateful": "Stateful-Streaming"}.get(
                        method, "Native-Bulk" if bulk else "Independent-Chunk")
            row.update(section="Native-Bulk", granularity=tier)
            rows.append(row)
        print(f"Native bulk {name} complete", flush=True)
    return rows


def write_outputs(rows, out):
    out.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with (out / "group_lodo_granularity_summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    lines = ["# Group-LODO, hygiene, and granularity evaluation", "", "Every recorded operation passed IEEE-754 uint64 bit-exact verification. Each timed method used one verified warm-up followed by the median of three encode/decode measurements.", ""]
    for section in ("Group-LODO", "Hygiene", "Chunk-Sweep", "Native-Bulk"):
        group = [row for row in rows if row["section"] == section]
        if not group:
            continue
        if section == "Hygiene":
            lines.extend([f"## {section}", "", "| Dataset | Method | Zero fraction | Constant columns | MV edge % | CR | Encode MB/s |", "| --- | --- | ---: | ---: | ---: | ---: | ---: |"])
            lines.extend(f"| {r['dataset']} | {r['method']} | {float(r.get('zero_fraction', 0)):.4%} | {int(float(r.get('constant_columns', 0)))} | {r['mv_edge_pct']:.3f}% | {r['CR']:.4f} | {r['encode_MB_s']:.3f} |" for r in group)
        else:
            lines.extend([f"## {section}", "", "| Dataset | Method | CR | bpv | Encode MB/s | Decode MB/s | MV edge % |", "| --- | --- | ---: | ---: | ---: | ---: | ---: |"])
            lines.extend(f"| {r['dataset']} | {r['method']} | {r['CR']:.4f} | {r['bpv']:.4f} | {r['encode_MB_s']:.3f} | {r['decode_MB_s']:.3f} | {r['mv_edge_pct']:.3f}% |" for r in group)
        if section == "Group-LODO":
            lines.extend(["", "| Method | Macro CR | Pooled CR | Mean bpv | Mean Encode MB/s | Mean Decode MB/s | Wins |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"])
            methods = list(dict.fromkeys(r["method"] for r in group))
            best_by_dataset = {name: max((r["CR"] for r in group if r["dataset"] == name)) for name in DATASETS}
            for method in methods:
                selected = [r for r in group if r["method"] == method]
                wins = sum(r["CR"] == best_by_dataset[r["dataset"]] for r in selected)
                pooled = sum(r["raw_bytes"] for r in selected) / sum(r["compressed_bytes"] for r in selected)
                lines.append(f"| {method} | {np.mean([r['CR'] for r in selected]):.4f} | {pooled:.4f} | {np.mean([r['bpv'] for r in selected]):.4f} | {np.mean([r['encode_MB_s'] for r in selected]):.3f} | {np.mean([r['decode_MB_s'] for r in selected]):.3f} | {wins}/{len(selected)} |")
        if section in ("Chunk-Sweep", "Native-Bulk"):
            lines.extend(["", "| Method / chunk | Macro CR | Pooled CR | Mean bpv | Mean Encode MB/s | Mean Decode MB/s |", "| --- | ---: | ---: | ---: | ---: | ---: |"])
            keys = list(dict.fromkeys((r["method"], r.get("chunk_size") or "native") for r in group))
            for method, chunk in keys:
                selected = [r for r in group if r["method"] == method and (r.get("chunk_size") or "native") == chunk]
                pooled = sum(r["raw_bytes"] for r in selected) / sum(r["compressed_bytes"] for r in selected)
                label = f"{method} / {chunk}" if chunk != "native" else method
                lines.append(f"| {label} | {np.mean([r['CR'] for r in selected]):.4f} | {pooled:.4f} | {np.mean([r['bpv'] for r in selected]):.4f} | {np.mean([r['encode_MB_s'] for r in selected]):.3f} | {np.mean([r['decode_MB_s'] for r in selected]):.3f} |")
        lines.append("")
    (out / "group_lodo_granularity_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--section", choices=("group", "granularity"), help="Run one set of experiments")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    with (ROOT / "configs/benchmark_config.yaml").open(encoding="utf-8") as source:
        config = yaml.safe_load(source)
    datasets = load_data(config)
    rows = []
    if args.section != "group":
        sweep_start = perf_counter()
        rows.extend(run_chunk_sweep(datasets))
        rows.extend(run_native_bulk(datasets))
        print(f"Chunk sweep and native bulk completed in {perf_counter() - sweep_start:.1f} s", flush=True)
        rows.extend(run_hygiene(config))
        write_outputs(rows, args.output_dir)
    if args.section != "granularity":
        rows.extend(run_group_lodo(datasets, config))
    write_outputs(rows, args.output_dir)
    print(f"Family holdout matrix has {len(FAMILIES) - 1} real-world families plus SyntheticDrift.", flush=True)
    print(f"Completed {len(rows)} verified measurements", flush=True)


if __name__ == "__main__":
    main()
