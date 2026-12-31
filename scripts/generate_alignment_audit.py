#!/usr/bin/env python3
"""Compare paired dataset measurements across native codec alignment."""

import argparse
import csv
from pathlib import Path
from statistics import mean

RESULTS = Path(__file__).resolve().parents[1] / "results"
METHOD_PAIRS = (
    ("gorilla", "gorilla"), ("chimp", "chimp"), ("chimp128", "chimp128"),
    ("elf", "elf"), ("alp", "alp"), ("alp_official", "alp"), (None, "patas"),
    ("M2S-CR", "M2S-CR"),
    ("M2S-E2E-10Mbps", "M2S-E2E-10Mbps"), ("M2S-E2E-100Mbps", "M2S-E2E-100Mbps"),
    ("C3-Static-MCC", "Static-CrossColumn-ALP"), ("BtrBlocks-Sampler", "Sample-and-Select"),
    ("IoTDB-StaticTree", "OfflineTree-Standard-LODO"), ("AdaEdge-MAB-1Mbps", "AdaEdge-inspired UCB-1Mbps"),
    ("AdaEdge-MAB", "AdaEdge-inspired UCB"), ("AdaEdge-MAB-100Mbps", "AdaEdge-inspired UCB-100Mbps"),
)
METRICS = ("compression_ratio", "Encode MB/s", "Decode MB/s")
HIGHLIGHTS = ("BeijingAirQuality", "JenaClimate", "Traffic", "Electricity", "ETTh1")


def read_results(path):
    results = {}
    with path.open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            by_dataset = results.setdefault(row["method"], {})
            if row["dataset"] in by_dataset:
                raise ValueError(f"duplicate benchmark row in {path}: {row['method']}/{row['dataset']}")
            by_dataset[row["dataset"]] = row
    return results


def measurement_cell(before, after):
    if before is None:
        return f"— → {after:.3f}"
    delta = after - before
    return f"{before:.3f} → {after:.3f} ({delta:+.3f}, {delta / before:+.1%})"


def report(before, after):
    datasets = set(after["M2S-CR"])
    if len(datasets) != 15 or any(set(rows) != datasets for rows in after.values()):
        raise ValueError("expected a complete 15-dataset benchmark")
    after_rows = [row for rows in after.values() for row in rows.values()]
    if any(row["lossless"] != "True" or int(row["verified_chunks"]) <= 0 for row in after_rows):
        raise ValueError("current benchmark contains unverified rows")
    chunks = sum(int(row["verified_chunks"]) for row in after_rows)
    for old, new in METHOD_PAIRS:
        if old is None:
            continue
        if set(before[old]) != datasets:
            raise ValueError(f"incomplete backup coverage for {old}")
        for dataset in datasets:
            lhs, rhs = before[old][dataset], after[new][dataset]
            if any(lhs[key] != rhs[key] for key in ("rows", "channels", "raw_bytes", "bandwidth_mbps")):
                raise ValueError(f"unmatched inputs or bandwidth for {dataset}/{old}/{new}")

    lines = [
        "# Before-vs-After Native Alignment Audit", "",
        f"100% IEEE-754 uint64 bit-exact verification across all {len(after_rows)} current "
        f"benchmark runs and {chunks:,} chunks, as recorded by the benchmark runner.", "",
        "Source CSVs: `pre_alignment_backup/benchmark_summary.csv` and `benchmark_summary.csv`. "
        "The audit pairs datasets by name and checks row counts, channel counts, raw bytes and "
        "bandwidth settings. Means weight the 15 datasets equally. Each cell shows before → after "
        "with the absolute and relative change in parentheses. AdaEdge-inspired UCB without a suffix is 10 Mbps.", "",
        "The current native bridge uses the vendored ALP benchmark kernels for Gorilla, Chimp, "
        "Chimp128 and Patas, the upstream ALP and FPZIP integrations, and the repository’s native "
        "C++ Elf implementation. Zstd and LZ4 use their library bindings, with project-side "
        "preprocessing for the shuffle and delta variants.", "",
        "Both historical ALP entries are compared with the current canonical ALP. Patas has no "
        "historical row. Measurements include the M2S stream format and, where applicable, "
        "routing overhead. Wall-clock throughput can vary with run conditions. The audit compares "
        "the recorded historical run with the current run.", "",
    ]
    headings = ["| Backup method | Current method | CR (×) | Encode MB/s | Decode MB/s |",
                "| --- | --- | ---: | ---: | ---: |"]
    for dataset in (None, *HIGHLIGHTS):
        lines.extend([f"## {dataset or 'Mean across 15 datasets'}", "", *headings])
        names = [dataset] if dataset else sorted(datasets)
        for old, new in METHOD_PAIRS:
            cells = [
                measurement_cell(
                    mean(float(before[old][name][metric]) for name in names) if old else None,
                    mean(float(after[new][name][metric]) for name in names),
                )
                for metric in METRICS
            ]
            lines.append("| " + " | ".join((old or "—", new, *cells)) + " |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=RESULTS)
    args = parser.parse_args()
    results = args.results_dir
    before = read_results(results / "pre_alignment_backup" / "benchmark_summary.csv")
    after = read_results(results / "benchmark_summary.csv")
    (results / "alignment_audit_report.md").write_text(report(before, after), encoding="utf-8")


if __name__ == "__main__":
    main()
