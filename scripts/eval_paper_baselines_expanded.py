#!/usr/bin/env python3
"""Measure paper baselines on the uncapped 18+8 dataset suite."""

import argparse
from collections import defaultdict
import csv
from functools import partial
from pathlib import Path
import random
from statistics import mean, median
from time import perf_counter

import numpy as np

from eval_file_formats import decode_fpzip, decode_parquet, encode_fpzip, encode_parquet
from m2s_compress import M2SCompressor
from m2s_compress.codecs import paper_baselines_bridge as upstream
from m2s_compress.datasets import DATASETS, PAPER_SUITE_DATASETS, ROOT, load_dataset

PREFIX = "paper_baselines_expanded"
SEED = 42
COHORTS = {
    "all": ("All 26 Datasets", DATASETS + PAPER_SUITE_DATASETS),
    "new": ("New 8 PublicBI + Large UCI Datasets", PAPER_SUITE_DATASETS),
    "existing": ("Existing 18 Datasets", DATASETS),
}
TRIAL_FIELDS = (
    "dataset", "method", "trial", "execution_order", "rows", "columns", "raw_bytes",
    "compressed_bytes", "encode_s", "decode_s", "verified_bit_exact", "verified_value_exact",
    "mismatched_words", "escape_count", "fastlanes_ieee_columns",
)
INT_FIELDS = set(TRIAL_FIELDS[2:8]) | set(TRIAL_FIELDS[12:])
FLOAT_FIELDS = {"encode_s", "decode_s"}
BOOL_FIELDS = {"verified_bit_exact", "verified_value_exact"}


def methods(shape):
    for name, rows, options in (
        ("M2S-CR", 1024, {}),
        ("M2S-CR-64K", 65536, {}),
        ("M2S-Star-ZM", 1024, {"enable_zone_map": True}),
        ("M2S-Uni", 1024, {"enable_mv": False}),
    ):
        codec = M2SCompressor(chunk_size=rows, **options)
        yield name, codec.encode, codec.decode

    for name, key, vectors in (
        ("FastLanes-1K", "fastlanes", 1),
        ("FastLanes-64K", "fastlanes", 64),
        ("Camel-Lossless", "camel", 1),
        ("ndzip-1D", "ndzip1d", 1),
        ("ndzip-2D", "ndzip2d", 1),
        ("FPC", "fpc", 1),
        ("SPDP", "spdp", 1),
    ):
        yield (name, partial(upstream.encode, key, vectors=vectors),
               partial(upstream.decode, key, shape=shape, vectors=vectors))

    for name, key in (
        ("ALP", "alp"), ("Elf", "elf"), ("Chimp128", "chimp128"),
        ("FPZIP-1D", "fpzip"), ("Zstd", "zstd"),
    ):
        codec = M2SCompressor(chunk_size=1024, enable_mv=False, enable_router=False,
                              fixed_codec=key)
        yield name, codec.encode, codec.decode
    yield "FPZIP-2D", encode_fpzip, partial(decode_fpzip, shape=shape)

    for label, rows in (("1K", 1024), ("64K", 65536)):
        yield (f"Parquet-Zstd-Dict-{label}",
               partial(encode_parquet, row_group_size=rows, compression="zstd",
                       compression_level=3, use_dictionary=True), decode_parquet)


def time_trial(dataset, values, trial, order, name, encode, decode):
    start = perf_counter()
    payload = encode(values)
    encode_s = perf_counter() - start
    start = perf_counter()
    decoded = decode(payload)
    decode_s = perf_counter() - start
    if decoded.shape != values.shape or decoded.dtype != values.dtype:
        raise RuntimeError(f"{dataset}/{name} returned a different shape or dtype")
    mismatch = int(np.count_nonzero(decoded.view(np.uint64) != values.view(np.uint64)))
    value_exact = not mismatch or np.array_equal(decoded, values, equal_nan=True)
    if mismatch:
        print(f"  {dataset}/{name}: {mismatch:,} different words, value exact={value_exact}", flush=True)
    return dict(dataset=dataset, method=name, trial=trial, execution_order=order,
                rows=len(values), columns=values.shape[1], raw_bytes=values.nbytes,
                compressed_bytes=len(payload), encode_s=encode_s, decode_s=decode_s,
                verified_bit_exact=not mismatch, verified_value_exact=value_exact,
                mismatched_words=mismatch, escape_count=getattr(payload, "escape_count", 0),
                fastlanes_ieee_columns=getattr(payload, "ieee_columns", 0))


def read_trials(path):
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            for field in INT_FIELDS:
                row[field] = int(row[field])
            for field in FLOAT_FIELDS:
                row[field] = float(row[field])
            for field in BOOL_FIELDS:
                row[field] = row[field] == "True"
            yield row


def run_trials(path, datasets, resume=False, selected_methods=None):
    records = list(read_trials(path)) if resume and path.exists() else []
    seen = {(row["dataset"], row["method"], row["trial"]) for row in records}
    with path.open("a" if records else "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=TRIAL_FIELDS)
        if not records:
            writer.writeheader()
        for dataset in datasets:
            values = np.ascontiguousarray(load_dataset(dataset))
            print(f"{dataset} {values.shape} {values.nbytes:,} bytes", flush=True)
            available = [entry for entry in methods(values.shape)
                         if selected_methods is None or entry[0] in selected_methods]
            rng = random.Random(f"{SEED}/{dataset}")
            for trial in range(4):
                shuffled = available.copy()
                rng.shuffle(shuffled)
                for order, (name, encode, decode) in enumerate(shuffled, 1):
                    if (dataset, name, trial) in seen:
                        continue
                    row = time_trial(dataset, values, trial, order, name, encode, decode)
                    writer.writerow(row)
                    file.flush()
                    records.append(row)
                    print(f"  {trial} {name:<23} {row['compressed_bytes']:>12,} B "
                          f"{row['encode_s']:.4f} / {row['decode_s']:.4f} s", flush=True)
    return records


def summarize(records, datasets, names):
    pairs = defaultdict(list)
    for row in records:
        pairs[row["dataset"], row["method"]].append(row)
    for dataset in datasets:
        for name in names:
            runs = pairs[dataset, name]
            if sorted(row["trial"] for row in runs) != list(range(4)):
                raise ValueError(f"incomplete or duplicate trials for {dataset}/{name}")
            first = runs[0]
            for field in ("rows", "columns", "raw_bytes", "compressed_bytes",
                          "escape_count", "fastlanes_ieee_columns"):
                if any(row[field] != first[field] for row in runs):
                    raise ValueError(f"non-deterministic {field} for {dataset}/{name}")
            raw = first["raw_bytes"]
            size = first["compressed_bytes"]
            enc, dec = (median(row[field] for row in runs if row["trial"])
                        for field in ("encode_s", "decode_s"))
            yield dict(dataset=dataset, method=name, rows=first["rows"], columns=first["columns"],
                       raw_bytes=raw, compressed_bytes=size, compression_ratio=raw / size,
                       bpv=64 * size / raw, encode_s=enc, decode_s=dec,
                       encode_mbs=raw / enc / 1e6, decode_mbs=raw / dec / 1e6,
                       verified_bit_exact=all(row["verified_bit_exact"] for row in runs),
                       verified_value_exact=all(row["verified_value_exact"] for row in runs),
                       mismatched_words=max(row["mismatched_words"] for row in runs),
                       escape_count=first["escape_count"], escape_rate=8 * first["escape_count"] / raw,
                       fastlanes_ieee_columns=first["fastlanes_ieee_columns"], timed_trials=3)


def aggregate(summary, names):
    reference = {row["dataset"]: row["compressed_bytes"] for row in summary if row["method"] == "M2S-CR"}
    for cohort, (_, datasets) in COHORTS.items():
        for name in names:
            group = [row for row in summary if row["dataset"] in datasets and row["method"] == name]
            if not group:
                continue
            raw = sum(row["raw_bytes"] for row in group)
            size = sum(row["compressed_bytes"] for row in group)
            diffs = [row["compressed_bytes"] - reference[row["dataset"]] for row in group
                     if row["dataset"] in reference]
            yield dict(cohort=cohort, method=name, datasets=len(group), raw_bytes=raw,
                       compressed_bytes=size, macro_cr=mean(row["compression_ratio"] for row in group),
                       pooled_cr=raw / size, mean_bpv=mean(row["bpv"] for row in group),
                       pooled_encode_mbs=raw / sum(row["encode_s"] for row in group) / 1e6,
                       pooled_decode_mbs=raw / sum(row["decode_s"] for row in group) / 1e6,
                       wins=sum(diff < 0 for diff in diffs), ties=sum(diff == 0 for diff in diffs),
                       losses=sum(diff > 0 for diff in diffs),
                       bit_exact_datasets=sum(row["verified_bit_exact"] for row in group),
                       value_exact_datasets=sum(row["verified_value_exact"] for row in group))


def write_csv(path, items):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(items[0]))
        writer.writeheader()
        writer.writerows(items)


def write_report(path, summary, aggregates):
    lines = [
        "# Expanded paper-aligned benchmark", "",
        "All methods read the same uncapped, normalized binary64 matrices. Each dataset has one warm-up "
        "and three timed repetitions with independently shuffled method order per repetition. "
        "Encode and decode wall times are medians of the three timed trials. Verification compares "
        "uint64 words outside timing. Value verification treats signed zeros as equal and pairs NaNs "
        "at matching positions. Sizes include stream framing. Throughout, MB means 1,000,000 bytes.", "",
        "Macro CR and mean bpv weight each dataset equally. Pooled CR divides total input bytes by "
        "total compressed bytes. Pooled throughput divides total input bytes by the sum of the "
        "per-dataset median times. W/T/L compares compressed byte counts with M2S-CR.", "",
        "M2S-Uni disables multivariate prediction and retains routing. The fixed univariate anchors "
        "use the existing 1,024-row codec path. FPZIP-2D uses 1,024-row matrix blocks. "
        "Parquet uses Zstd level 3 with dictionary encoding and statistics enabled.", "",
        "FastLanes uses the upstream adaptive wizard with an inline footer and Linux memfd files. "
        "Its last vector repeats the final value as upstream CSV ingestion does. Logical row counts "
        "exclude padding. Row-group columns containing non-finite values, negative zero or "
        "subnormals use upstream INT64 encoding of the original words, counted below. ndzip-1D, "
        "FPC and SPDP use whole-column streams. ndzip-2D uses a whole row-major matrix. FPC uses "
        "65,536 entries per predictor table and SPDP uses level 5. Camel uses per-column blocks of "
        "1,000 values, one flag per value, a raw 64-bit word on escape, and the Java int conversion "
        "for the next delta after an escape. Column/block streams include an eight-byte length prefix.", "",
    ]
    for cohort, (title, _) in COHORTS.items():
        group = [row for row in aggregates if row["cohort"] == cohort]
        if not group:
            continue
        lines.extend([
            f"## {title} ({group[0]['raw_bytes'] / 1e6:,.3f} MB)", "",
            "| Method | Macro CR | Pooled CR | Mean bpv | Encode MB/s | Decode MB/s | W/T/L | Bit exact | Value exact |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ])
        for row in group:
            lines.append(
                f"| {row['method']} | {row['macro_cr']:.9f} | {row['pooled_cr']:.9f} | "
                f"{row['mean_bpv']:.9f} | {row['pooled_encode_mbs']:.6f} | {row['pooled_decode_mbs']:.6f} | "
                f"{row['wins']}/{row['ties']}/{row['losses']} | {row['bit_exact_datasets']}/{row['datasets']} | "
                f"{row['value_exact_datasets']}/{row['datasets']} |"
            )
        lines.append("")
    lines.extend([
        "## Camel-Lossless escape rates", "",
        "| Dataset | Escapes | Values | Escape rate |",
        "| --- | ---: | ---: | ---: |",
    ])
    camel = [row for row in summary if row["method"] == "Camel-Lossless"]
    for row in camel:
        lines.append(f"| {row['dataset']} | {row['escape_count']:,} | {row['raw_bytes'] // 8:,} | "
                     f"{row['escape_rate']:.6%} |")
    for title, datasets in COHORTS.values():
        group = [row for row in camel if row["dataset"] in datasets]
        if group:
            escapes = sum(row["escape_count"] for row in group)
            values = sum(row["raw_bytes"] // 8 for row in group)
            lines.append(f"| **{title}** | {escapes:,} | {values:,} | {escapes / values:.6%} |")
    lines.extend(["", "## FastLanes row-group comparison", "",
                  "| Dataset | 1K CR | 64K CR | 1K encode MB/s | 64K encode MB/s | 1K INT64 columns | 64K INT64 columns |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"])
    fastlanes = {(row["dataset"], row["method"]): row for row in summary
                 if row["method"].startswith("FastLanes")}
    for dataset in dict.fromkeys(row["dataset"] for row in summary):
        first = fastlanes.get((dataset, "FastLanes-1K"))
        second = fastlanes.get((dataset, "FastLanes-64K"))
        if first and second:
            lines.append(f"| {dataset} | {first['compression_ratio']:.6f} | {second['compression_ratio']:.6f} | "
                         f"{first['encode_mbs']:.3f} | {second['encode_mbs']:.3f} | "
                         f"{first['fastlanes_ieee_columns']:,} | {second['fastlanes_ieee_columns']:,} |")
    failures = [row for row in summary if not row["verified_bit_exact"]]
    if failures:
        lines.extend(["", "## Verification differences", "",
                      "| Dataset | Method | Max differing words per trial | Value exact |",
                      "| --- | --- | ---: | --- |"])
        for row in failures:
            lines.append(f"| {row['dataset']} | {row['method']} | {row['mismatched_words']:,} | "
                         f"{row['verified_value_exact']} |")
    path.write_text("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--dataset", action="append", choices=COHORTS["all"][1])
    all_names = tuple(name for name, *_ in methods((1, 1)))
    parser.add_argument("--method", action="append", choices=all_names)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    datasets = tuple(args.dataset or COHORTS["all"][1])
    names = tuple(args.method or all_names)
    if (args.dataset or args.method) and args.output_dir.resolve() == (ROOT / "results").resolve():
        parser.error("a subset requires a separate --output-dir")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    trials = run_trials(args.output_dir / f"{PREFIX}_trials.csv", datasets, args.resume, args.method)
    summary = list(summarize(trials, datasets, names))
    aggregates = list(aggregate(summary, names))
    write_csv(args.output_dir / f"{PREFIX}_summary.csv", summary)
    write_csv(args.output_dir / f"{PREFIX}_method_summary.csv", aggregates)
    write_report(args.output_dir / f"{PREFIX}_report.md", summary, aggregates)
    if not args.dataset and not args.method:
        from plot_paper_baselines_expanded import plot
        plot(args.output_dir, summary, aggregates)


if __name__ == "__main__":
    main()
