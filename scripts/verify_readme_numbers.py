#!/usr/bin/env python3
"""Check or refresh the CSV-derived publication results in both project docs."""

import argparse
from io import BytesIO
import json
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tarfile
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
PUBLISHED_CSVS = {
    "ablation_summary", "benchmark_method_summary", "benchmark_summary", "benchmark_trials",
    "dynamic_controlled_phases", "dynamic_controlled_summary", "dynamic_trace_chunks",
    "dynamic_trace_summary", "group_lodo_granularity_summary", "high_precision_path_b_summary",
    "multicore_scaling_summary", "precision_sensitivity_summary", "queries_q1_q7_summary",
    "query_memory_summary", "sprint_batch_1", "sprint_batch_2", "storage_query_tradeoff_summary",
    "tree_depth_summary", "univariate_sanity_summary",
    "file_formats_summary", "file_formats_method_summary", "causal_ablations_summary",
    "storage_query_random_q5", "storage_query_trials", "causal_ablations_trials", "file_formats_trials",
    "granularity_tradeoff_summary", "granularity_tradeoff_trials",
}
EXPANDED_CSVS = {
    "paper_baselines_expanded_summary", "paper_baselines_expanded_method_summary",
    "paper_baselines_expanded_trials",
}
BEGIN = "<!-- wave3-results:start -->"
END = "<!-- wave3-results:end -->"


def table(headers, rows):
    return "\n".join("| " + " | ".join(map(str, row)) + " |"
                     for row in (headers, ["---"] * len(headers), *rows))


def pooled(group):
    return group.raw_bytes.sum() / group.compressed_bytes.sum()


def speed(group, field):
    return group.raw_bytes.sum() / (group.raw_bytes / group[field]).sum()


def span(values, digits=3):
    return f"{min(values):.{digits}g}–{max(values):.{digits}g}"


def read_results():
    frames = {}
    for path in sorted(RESULTS.glob("*.csv")):
        if path.stem in EXPANDED_CSVS:
            continue
        frame = pd.read_csv(path, keep_default_na=False)
        if frame.empty:
            raise ValueError(f"{path.name} is empty")
        for flag in ("verified", "lossless", "verified_bit_exact", "verified_numeric_exact"):
            if flag not in frame:
                continue
            eligible = frame
            if path.stem == "storage_query_tradeoff_summary" and flag == "verified":
                eligible = frame[~frame.regime.isin(("Bandwidth model", "Crossover"))]
            if not eligible[flag].astype(str).isin(("True", "N/A")).all():
                raise ValueError(f"{path.name} contains failed {flag} rows")
        cr = next((field for field in ("compression_ratio", "CR", "cr") if field in frame), None)
        size = next((field for field in ("compressed_bytes", "stored_bytes") if field in frame), None)
        if cr and size and "raw_bytes" in frame:
            measured = frame.loc[frame[cr].ne("") & frame[size].ne("") & frame.raw_bytes.ne("")]
            if not np.allclose(measured.raw_bytes.astype(float) / measured[size].astype(float),
                               measured[cr].astype(float), rtol=1e-9):
                raise ValueError(f"{path.name} contains inconsistent compression ratios")
        frames[path.stem] = frame
    if missing := PUBLISHED_CSVS - frames.keys():
        raise ValueError(f"Missing published CSVs: {', '.join(sorted(missing))}")
    return frames


def benchmark_tables(csv):
    benchmark = csv["benchmark_summary"]
    trials = csv["benchmark_trials"]
    native = benchmark[benchmark.method == "M2S-CR"]
    if native.dataset.nunique() != 18 or not trials.groupby(["dataset", "method"]).trial.apply(
        lambda values: sorted(values) == [1, 2, 3, 4, 5]
    ).all():
        raise ValueError("Incomplete 18-dataset, five-trial benchmark")
    ablations = csv["ablation_summary"]
    canonical = pd.concat([benchmark, ablations[~ablations.method.isin(("Static-CrossColumn-ALP", "M2S-Full-CR"))]]).set_index(["dataset", "method"])
    for key, group in trials.groupby(["dataset", "method"]):
        if key not in canonical.index:
            raise ValueError(f"Missing summary for {key}")
        row = canonical.loc[key]
        encode_iqr = np.percentile(group["Encode MB/s"], 75) - np.percentile(group["Encode MB/s"], 25)
        decode_iqr = np.percentile(group["Decode MB/s"], 75) - np.percentile(group["Decode MB/s"], 25)
        actual = [group["Encode MB/s"].median(), group["Decode MB/s"].median(), encode_iqr,
                  decode_iqr, 1000 * np.percentile(group.encode_wall_s, 95), group.compressed_bytes.median()]
        fields = ["Encode MB/s", "Decode MB/s", "encode_mbs_iqr", "decode_mbs_iqr",
                  "encode_ms_p95", "compressed_bytes"]
        if not np.allclose(row[fields].astype(float), actual, rtol=1e-10):
            raise ValueError(f"Benchmark summary disagrees with raw trials for {key}")
    computed = [native.compression_ratio.mean(), pooled(native), native["Bits/val"].mean(),
                native["Encode MB/s"].mean(), speed(native, "Encode MB/s"), native["Decode MB/s"].mean()]
    fields = ["macro_cr", "pooled_cr", "mean_bpv", "equal_weight_encode_mbs", "pooled_encode_mbs",
              "equal_weight_decode_mbs"]
    methods = csv["benchmark_method_summary"].set_index("method")
    if not np.allclose(methods.loc["M2S-CR", fields].astype(float), computed, rtol=1e-12):
        raise ValueError("Method summary disagrees with dataset rows")
    macro, pool, bpv, encode, pool_speed, decode = computed
    route = native.route_s.sum() * 1e6 / native.routed_columns.sum()
    traffic = native.set_index("dataset").loc["Traffic"]
    lines = [
        "### Main benchmark",
        "",
        f"The [benchmark report](results/report.md) covers 18 uncapped datasets ({native.raw_bytes.sum() / 1e6:.2f} MB), with one warm-up and five "
        "timed repetitions per method in randomized order (seed 42). "
        "Static E2E takes the median of encode plus transmission time paired within each trial. "
        "The raw trials support per-dataset median throughput, IQR and encode P95. "
        "Macro metrics weight datasets equally. Pooled CR divides total raw bytes by total compressed "
        "bytes. Pooled encode divides total raw bytes by summed dataset median encode times.",
        "",
        f"M2S-CR achieved **{macro:.4f}× Macro CR**, **{pool:.4f}× Pooled CR**, **{bpv:.4f} mean bpv**, "
        f"**{encode:.2f} MB/s equal-weight encode**, **{pool_speed:.2f} MB/s pooled encode**, "
        f"**{decode:.2f} MB/s equal-weight decode** and **{speed(native, 'Decode MB/s'):.2f} MB/s pooled decode**. Native routing took "
        f"**{route:.3f} μs/routed-column** across univariate codec routes, excluding MV and "
        f"Constant/RLE frames. Traffic encoded at **{traffic['Encode MB/s']:.2f} MB/s** with graph "
        f"construction at **{traffic.graph_s / traffic.encode_wall_s:.2%}** of median encode time.",
        "",
    ]
    baseline_names = ("OfflineTree-Standard-LODO", "Sample-and-Select", "AdaEdge-inspired UCB",
                      "Static-CrossColumn-ALP")
    lines += [table(("Method", "Execution path", "Macro CR", "Pooled CR", "W/T/L vs M2S-CR"), [
        (name, r.execution_path, f"{r.macro_cr:.4f}", f"{r.pooled_cr:.4f}", f"{r.wins}/{r.ties}/{r.losses}")
        for name, r in methods.loc[list(baseline_names)].iterrows()
    ]), ""]
    candidates = pd.concat([benchmark, csv["ablation_summary"].query("method == 'M2S-Uni-Router'")])
    rankings = []
    for rate in (1, 10, 100):
        latency = candidates[f"e2e_{rate}mbps_s"]
        best = (latency / latency.groupby(candidates.dataset).transform("min")).groupby(
            candidates.method).mean().sort_values()
        rankings.append((f"{rate} Mbps", best.index[0], f"{best.iloc[0]:.3f}×"))
    lines += [table(("Uplink", "Lowest mean normalized E2E", "Mean normalized E2E"), rankings), "",
              table(("Dataset", "M2S-CR", "ALP CR", "Zstd CR"), [
        (name, *(f"{v:.4f}" for v in benchmark[benchmark.dataset == name].set_index("method")
                 .loc[["M2S-CR", "alp", "zstd"], "compression_ratio"]))
        for name in ("JenaClimate", "Traffic", "ElectricityLD", "UCIHydraulic", "UCIGasDrift", "UCIHARInertial")
    ]), ""]
    sprint = csv["sprint_batch_2"].query("method == 'M2S-ColumnCache (M2S-CR)'")
    edges, negative = sprint.mv_edges.sum(), sprint.negative_mv_edges.sum()
    lines += [f"The [Sprint diagnostic](results/sprint_batch_2.md) found {negative:,} negative-gain "
              f"MV edges out of {edges:,} ({negative / edges:.2%}) against the native v4 oracle, wasting {sprint.negative_mv_wasted_bytes.sum():,} bytes.", ""]
    return lines, route, pool_speed


def granularity_tables(csv):
    groups = csv["group_lodo_granularity_summary"]
    lodo = groups[groups.section == "Group-LODO"]
    ref = lodo[lodo.method == "M2S-CR"].set_index("dataset").CR
    lines = ["### Group holdout and native-bulk baselines", "",
             "Group-LODO holds out one of 12 real-world source families or SyntheticDrift. The two air-quality sources are grouped separately as chemical sensors and urban monitoring. The native-bulk runs use all 18 uncapped inputs.", "",
             table(("Group-LODO method", "Macro CR", "Pooled CR", "Overall firsts", "Wins vs M2S-CR"), [
        (name, f"{group.CR.mean():.4f}", f"{pooled(group):.4f}",
         sum(group.CR == group.dataset.map(lodo.groupby("dataset").CR.max())),
         sum(group.CR > group.dataset.map(ref)))
        for name, group in lodo.groupby("method") if name.startswith("OfflineTree")
    ]), ""]
    lines += [table(("Hygiene dataset", "Method", "CR", "Encode MB/s", "MV edge %"), [
        (r.dataset, r.method, f"{r.CR:.4f}", f"{r.encode_MB_s:.2f}", f"{r.mv_edge_pct:.2f}")
        for r in groups[groups.section == "Hygiene"].itertuples()
        if r.method in ("M2S-CR", "Static-CrossColumn-ALP")
    ]), ""]
    bulk = groups[groups.section == "Native-Bulk"]
    tiers = [bulk[bulk.method == name] for name in
             ("ALP-Independent (N=1024)", "ALP-Stateful", "ALP-Native-Bulk")]
    lines += [table(("ALP method", "Tier", "Macro CR", "Pooled CR", "Pooled encode MB/s",
                     "Pooled decode MB/s"), [
        (g.method.iloc[0], g.granularity.iloc[0], f"{g.CR.mean():.4f}", f"{pooled(g):.4f}",
         f"{speed(g, 'encode_MB_s'):.2f}", f"{speed(g, 'decode_MB_s'):.2f}") for g in tiers
    ]), "", f"Stateful ALP encode reached **{speed(tiers[1], 'encode_MB_s') / speed(tiers[0], 'encode_MB_s'):.3f}×** "
            "the independent tier's pooled throughput. Both use the same length-prefixed native ALP "
            "chunk stream and independently decodable payloads.", "", "### Univariate sanity", ""]
    uni = csv["univariate_sanity_summary"]
    subset = uni[uni.method.isin(("M2S-CR", "Best-Fixed-Univariate", "alp", "elf", "zstd", "chimp128"))]
    lines += [table(("Suite", "Method", "Files", "Mean raw-payload bpv", "Mean same-framing bpv"), [
        (suite, name, len(g), f"{g.raw_payload_bpv.mean():.4f}",
         f"{g.same_framing_bpv.astype(float).mean():.4f}")
        for (suite, name), g in subset.groupby(["suite", "method"])
    ]), "", "Same-framing accounts for the M2S v4 stream header, chunk headers, directory and "
            "terminator. A single univariate chunk has 36 B of framing. Native root payloads can omit redundant row counts. Best-Fixed-Univariate selects the "
            "smallest fixed result per file from the complete canonical codec set.", ""]
    return lines


def query_tables(csv):
    queries = csv["queries_q1_q7_summary"]
    formats = ("M2S-Star", "M2S-MST", "M2S-DeepBounded")
    ranges = queries[queries["format"].isin(formats)].copy()
    ranges["family"] = ranges["query"].str[:2]
    lines = ["### Selective queries and multicore", "",
             "M2S-MST uses the unbounded forest (max_depth=0). M2S-DeepBounded uses max_depth=cols. "
             "__rdtsc() measures calibrated TSC ticks. SCAN, Point, Slice and Decode check "
             "verified_bit_exact via IEEE-754 uint64 comparison. SUM and FilterSUM check "
             "verified_numeric_exact with allclose(atol=1e-9, rtol=1e-11, equal_nan=True). "
             "Each inapplicable check is N/A.", "",
             table(("Query", *(f"{name} GB/s · TSC ticks/value" for name in formats)), [
        (family, *(f"{span(g.throughput_gbs)} · {span(g.tsc_ticks_per_value)}"
                   for name in formats for g in [rows[rows["format"] == name]]))
        for family, rows in ranges.groupby("family")
    ]), "", "Ranges cover all applicable datasets, variants and selectivities. See the "
             "[query report](results/queries_and_multicore_report.md) for per-dataset results.", ""]
    filtered = queries[(queries["format"] == "M2S-Star") & (queries["query"] == "Q5-FilterSUM")]
    skips = 100 * filtered.chunks_target_payload_actually_avoided.astype(float) / np.ceil(filtered.rows_queried / 1024)
    ancestor = filtered.chunks_target_already_decoded_as_ancestor.astype(float).sum()
    lines += [f"Q5 avoided reading the target payload on {min(skips):.1f}–{max(skips):.1f}% of chunks "
              f"after reading the predicate with `M2S\\x04`. The predicate decoded the target as an ancestor in "
              f"{ancestor:.0f} Star chunks. With `M2S\\x05`, a conservative min/max "
              "Zone-Map (8 B/column per chunk) can prune whole chunks before payload reads.", ""]
    scaling = csv["multicore_scaling_summary"]
    if set(scaling.chunk_size) != {1024}:
        raise ValueError("Multicore chunk size must be uniform")
    scale = scaling[scaling["format"] == "M2S-CR"]
    threads = (1, 2, 4, 8, 16)
    lines += [table(("Dataset · chunks", "Operation", *(f"{t}T GB/s" for t in threads), "16T speedup"), [
        (f"{name} · {g.num_chunks.iloc[0]}", op,
         *(f"{g.set_index('threads').loc[t, 'throughput_gbs']:.3f}" for t in threads),
         f"{g.set_index('threads').loc[16, 'speedup_vs_1t']:.2f}×")
        for (name, op), g in scale.groupby(["dataset", "operation"])
    ]), ""]
    cr = scale[(scale.dataset == "Electricity") & (scale.operation == "encode")].set_index("threads").cr
    delta = cr[16] / cr[1] - 1
    lines += [f"With uniform N=1024, Electricity encode CR went from {cr[1]:.6f}× at 1T to "
              f"{cr[16]:.6f}× at 16T ({delta:+.3%}). The CSV includes summed worker ticks per value "
              "and the same quantity divided by the worker count.", ""]
    depths = csv["tree_depth_summary"]
    retention = 100 * depths[depths.depth.astype(float) == 1].set_index("dataset").cr / (
        depths[np.isinf(depths.depth.astype(float))].set_index("dataset").cr)
    if len(retention) != depths.dataset.nunique() or not np.isfinite(retention).all():
        raise ValueError("Missing matched Star or MST tree-depth rows")
    lines += [f"On the matched tree-depth inputs, Star retained {retention.min():.2f}–{retention.max():.2f}% "
              "of MST CR. All four depths use the unified top-16 parent shortlist. "
              "[Tree-depth report](results/tree_depth_report.md)", ""]
    return lines, delta


def storage_tables(csv):
    storage = csv["storage_query_tradeoff_summary"]
    cross = storage[storage.regime.eq("Crossover") & storage.threads.isin((1, 16))
                    & storage.dataset.isin(("JenaClimate", "Traffic"))]
    pairs = []
    for r in cross.itertuples():
        if "M2S-Star" not in (r.format, r.competitor):
            continue
        opponent = r.competitor if r.format == "M2S-Star" else r.format
        if opponent in ("ALP", "Uncompressed-Columnar"):
            opposite = {"all": "none", "none": "all", "below": "above", "above": "below", "tie": "tie"}
            direction = r.format_faster if r.format == "M2S-Star" else opposite[r.format_faster]
            crossing = f"{float(r.crossover_MB_s):.4f}" if r.crossover_MB_s != "" else "—"
            pairs.append((r.dataset, int(r.threads), opponent, crossing, direction))
    cold = storage[(storage.regime == "Cold pread") & (storage["query"] == "Q5 Filter-SUM")]
    zm = cold[cold["format"] == "M2S-Star-ZM"]
    envelope = storage[storage.global_best.astype(str).eq("True") & storage.threads.eq(16)
                       & storage.dataset.isin(("JenaClimate", "Traffic"))]
    frontier = envelope[envelope.bandwidth_MB_s.astype(float).isin((100, 1000, 50000))]
    return ["### Storage and cold reads", "",
            table(("Dataset", "Threads", "Competitor", "B* (MB/s)", "Star faster"), sorted(pairs)), "",
            table(("Dataset · 16T", "100 MB/s", "1 GB/s", "50 GB/s"), [
                (name, *(group.set_index(group.bandwidth_MB_s.astype(float)).loc[rate, "format"]
                         for rate in (100, 1000, 50000))) for name, group in frontier.groupby("dataset")
            ]), "",
            table(("High-pruning cold Q5 · P50/P95 ms", *cold.dataset.unique()), [
        (name, *(f"{float(r.p50_ms):.3f} / {float(r.p95_ms):.3f}"
                 for r in g.set_index("dataset").loc[cold.dataset.unique()].itertuples()))
        for name, g in cold.groupby("format")
    ]), "", f"Star Zone-Map storage overhead was {zm.zone_overhead_pct.astype(float).min():.2f}–"
            f"{zm.zone_overhead_pct.astype(float).max():.2f}%. The [storage report](results/storage_query_tradeoff_report.md) "
            "documents 20 seeded predicates per dataset, cache residency checks and the serialized pread-byte plus decode-CPU bandwidth "
            "model. [Figure 10](results/figures/fig10_storage_query_pareto.png) shows the capacity–latency frontier, "
            "random cold Q5 distributions and same-input ablations.", ""]


def dynamic_tables(csv):
    dynamic = csv["dynamic_controlled_summary"]
    methods = ("M2S-Dynamic-DualCost", "M2S-Dynamic-NoBypass", "M2S-Static-CR")
    dynamic = dynamic[(dynamic.dataset == "All") & dynamic.method.isin(methods)]
    lines = ["### Controlled dynamic traces", "",
             table(("Trace · normalized E2E / mean E2E ms", *methods), [
        (trace, *(f"{r.macro_phase_norm_e2e:.3f}× / {r.mean_e2e_ms:.3f}"
                  for r in g.set_index("method").loc[list(methods)].itertuples()))
        for trace, g in dynamic.groupby("trace", sort=False)
    ]), ""]
    phases = csv["dynamic_controlled_phases"]
    traffic = phases[(phases.dataset == "Traffic") & (phases.trace == "A")
                     & (phases.method == "M2S-Static-CR")].set_index("bandwidth_mbps")
    shares = [1 - traffic.loc[rate, "phase_enc_ms"] / traffic.loc[rate, "phase_e2e_ms"]
              for rate in (5, 10)]
    lines += [f"On Trace A, Traffic Static-CR "
              f"wire-time shares were {shares[0]:.2%} at 5 Mbps and {shares[1]:.2%} at 10 Mbps. "
              "Low bandwidth reduces the impact of encode latency. Narrow streams offer less graph "
              "work for bypass to save. See the [controlled report](results/dynamic_controlled_report.md).", ""]
    return lines


def precision_tables(csv):
    sdr = csv["high_precision_path_b_summary"]
    methods = ("M2S-CR", "FPZIP", "Delta-Shuffle-Zstd", "ALP", "Chimp128", "Zstd")
    beta = csv["precision_sensitivity_summary"].query("beta == 16").set_index("method")
    return ["### Native float64 and precision sensitivity", "",
            table(("SDRBench dataset · CR", *methods, "M2S Path B"), [
        (name, *(f"{value:.4f}" for value in g.set_index("method").loc[list(methods), "cr"]),
         f"{g.set_index('method').loc['M2S-CR', 'path_b_pct']:.2f}%")
        for name, g in sdr.groupby("dataset")
    ]), "", table(("SDRBench method", "Macro CR", "Pooled CR", "Equal-weight encode MB/s",
                  "Equal-weight decode MB/s"), [
        (name, f"{g.cr.mean():.4f}", f"{pooled(g):.4f}", f"{g.encode_MB_s.mean():.2f}",
         f"{g.decode_MB_s.mean():.2f}") for name, g in sdr.groupby("method") if name in methods
    ]), "", f"At the unrounded β=16 endpoint, M2S-CR reached "
            f"{beta.loc['M2S-CR', 'compression_ratio']:.4f}× CR with "
            f"{beta.loc['M2S-CR', 'path_b_pct']:.2f}% Path B. "
            f"FPZIP reached {beta.loc['fpzip', 'compression_ratio']:.4f}×, ALP "
            f"{beta.loc['alp', 'compression_ratio']:.4f}× and Zstd "
            f"{beta.loc['zstd', 'compression_ratio']:.4f}×.", ""]


def verify_evidence(csv):
    manifest = json.loads((ROOT / "configs/dataset_manifest.json").read_text())
    sizes = {name: row["raw_bytes"] for name, row in manifest["main"].items()}
    main = pd.concat([csv["benchmark_summary"],
                      csv["ablation_summary"].query("method != 'Static-CrossColumn-ALP'")])
    formats = csv["file_formats_summary"]
    sprint = csv["sprint_batch_1"]
    for frame in (main, formats, sprint):
        for name, group in frame.groupby("method"):
            if len(group) != 18 or group.set_index("dataset").raw_bytes.to_dict() != sizes:
                raise ValueError(f"incomplete uncapped dataset coverage for {name}")
    granularity = csv["group_lodo_granularity_summary"]
    for (section, method, chunk), group in granularity[granularity.section.ne("Hygiene")].groupby(
        ["section", "method", "chunk_size"], dropna=False
    ):
        if len(group) != 18 or group.set_index("dataset").raw_bytes.to_dict() != sizes:
            raise ValueError(f"incomplete {section} coverage for {method}/{chunk}")
    if formats.method.nunique() != 15 or formats.single_column_access.nunique() != 4:
        raise ValueError("incomplete file-format matrix")
    repeats = np.where(formats.method.isin(("WholeFile-Zstd-L9", "WholeFile-LZMA", "WholeFile-Brotli"))
                       & (formats.raw_bytes > 50_000_000), 1, 3)
    if not np.array_equal(repeats, formats.timed_trials):
        raise ValueError("incorrect file-format trial counts")
    if formats.groupby("method").single_column_access.nunique().ne(1).any() or (
        formats.groupby("method").single_column_access.first().to_dict() !=
        csv["file_formats_method_summary"].set_index("method").single_column_access.to_dict()
    ):
        raise ValueError("file-format access tags disagree")
    for detail, summary in ((main, csv["benchmark_method_summary"]),
                            (formats, csv["file_formats_method_summary"])):
        if set(detail.method) != set(summary.method) or summary.method.duplicated().any():
            raise ValueError("method summary coverage mismatch")
        reference = detail[detail.method.eq("M2S-CR")].set_index("dataset").compressed_bytes
        for row in summary.itertuples():
            group = detail[detail.method.eq(row.method)]
            diff = group.compressed_bytes - group.dataset.map(reference)
            metrics = dict(macro_cr=group.compression_ratio.mean(), pooled_cr=pooled(group),
                           mean_bpv=group["Bits/val"].mean(), equal_weight_encode_mbs=group["Encode MB/s"].mean(),
                           pooled_encode_mbs=speed(group, "Encode MB/s"),
                           equal_weight_decode_mbs=group["Decode MB/s"].mean(),
                           pooled_decode_mbs=speed(group, "Decode MB/s"), wins=(diff < 0).sum(),
                           ties=(diff == 0).sum(), losses=(diff > 0).sum())
            if any(not np.isclose(getattr(row, field), value, rtol=1e-11) for field, value in metrics.items()):
                raise ValueError(f"method summary mismatch for {row.method}")

    trials = csv["benchmark_trials"]
    keys = ["dataset", "method"]
    lookup = main[~main.method.eq("M2S-Full-CR")].set_index(keys)
    if not trials.groupby(["dataset", "trial"]).method_order.apply(
        lambda order: sorted(order) == list(range(1, len(order) + 1))
    ).all():
        raise ValueError("invalid benchmark method order")
    if set(trials.groupby(keys).groups) != set(lookup.index):
        raise ValueError("benchmark trial coverage mismatch")
    for rate in (1, 10, 100):
        field = f"e2e_{rate}mbps_s"
        paired = trials.encode_wall_s + trials.compressed_bytes / (125_000 * rate)
        median = paired.groupby([trials.dataset, trials.method]).median()
        if not (np.allclose(paired, trials[field], rtol=1e-11) and
                np.allclose(lookup.loc[median.index, field], median, rtol=1e-11)):
            raise ValueError(f"paired E2E mismatch at {rate} Mbps")
    from run_benchmark import add_encode_intervals

    interval_columns = [c for c in csv["benchmark_method_summary"] if "_ci95_" in c]
    intervals = csv["benchmark_method_summary"][["method", *interval_columns]].to_dict("records")
    add_encode_intervals(intervals, trials.to_dict("records"))
    if not np.allclose(pd.DataFrame(intervals)[interval_columns],
                       csv["benchmark_method_summary"][interval_columns], rtol=1e-10):
        raise ValueError("bootstrap confidence intervals disagree with raw trials")
    for row in csv["benchmark_method_summary"].itertuples():
        for mode in ("equal_weight", "pooled"):
            low = getattr(row, f"{mode}_encode_ci95_low")
            high = getattr(row, f"{mode}_encode_ci95_high")
            if not 0 < low <= high:
                raise ValueError(f"invalid encode confidence interval for {row.method}")
    if not sprint.equals(csv["sprint_batch_2"]) or not (
        (sprint.negative_mv_edges <= sprint.mv_edges) &
        (sprint.negative_mv_wasted_bytes >= sprint.negative_mv_edges) &
        ((sprint.negative_mv_wasted_bytes == 0) == (sprint.negative_mv_edges == 0))
    ).all():
        raise ValueError("inconsistent Sprint edge counts or bytes")

    queries = csv["queries_q1_q7_summary"]
    numeric = queries["query"].str.startswith(("Q4", "Q5", "Q7-SUM"))
    if not (queries.verified_numeric_exact.astype(str).eq(np.where(numeric, "True", "N/A")).all() and
            queries.verified_bit_exact.astype(str).eq(np.where(numeric, "N/A", "True")).all()):
        raise ValueError("incorrect Q1–Q7 verification semantics")
    for name in ("queries_q1_q7_summary", "storage_query_random_q5", "storage_query_trials"):
        frame = csv[name]
        q5 = frame[frame["query"].str.startswith("Q5")]
        skipped = q5.chunks_without_target_request.astype(float)
        ancestor = q5.chunks_target_already_decoded_as_ancestor.astype(float)
        if not ((skipped >= ancestor) & (ancestor >= 0) &
                (q5.chunks_target_payload_actually_avoided.astype(float) == skipped - ancestor)).all():
            raise ValueError(f"invalid Q5 ancestor accounting in {name}")


def verify_storage_and_causal(csv):
    keys = ["dataset", "format", "regime", "query", "predicate_id", "threads"]
    measured = csv["storage_query_tradeoff_summary"]
    measured = measured[measured.regime.isin(("Hot", "Cold pread", "Decode CPU"))]
    summaries = pd.concat([measured, csv["storage_query_random_q5"]]).set_index(keys)
    trials = csv["storage_query_trials"]
    cold_trials = trials[trials.regime.eq("Cold pread")]
    if cold_trials.cache_resident_pages.astype(int).ne(0).any():
        raise ValueError("cold pread began with resident file pages")
    for key, group in csv["storage_query_trials"].query("trial > 0").groupby(keys):
        summary = summaries.loc[key]
        percentiles = np.percentile(group.wall_s * 1000, [50, 95, 99])
        if int(summary.trials) != len(group) or not np.allclose(
            summary[["p50_ms", "p95_ms", "p99_ms"]].astype(float), percentiles
        ):
            raise ValueError(f"incorrect storage quantiles for {key}")
    storage = csv["storage_query_tradeoff_summary"]
    q1 = storage[storage["query"].eq("Q1 Full")]
    cpu = q1[q1.regime.eq("Decode CPU")].set_index(["dataset", "threads", "format"]).p50_ms
    cold = q1[q1.regime.eq("Cold pread")].set_index(["dataset", "format"]).pread_bytes
    for (dataset, threads, rate), group in q1[q1.regime.eq("Bandwidth model")].groupby(
        ["dataset", "threads", "bandwidth_MB_s"]
    ):
        costs = np.array([float(cpu.loc[dataset, threads, fmt]) +
                          float(cold.loc[dataset, fmt]) / (float(rate) * 1000) for fmt in group.format])
        if not np.allclose(costs, group.modeled_ms.astype(float)) or (
            group.global_best.astype(str).eq("True").to_numpy().nonzero()[0].tolist() != [int(costs.argmin())]
        ):
            raise ValueError(f"incorrect global bandwidth envelope for {dataset}/{threads}/{rate}")
    for row in q1[q1.regime.eq("Crossover")].itertuples():
        t = float(cpu.loc[row.dataset, row.threads, row.format]) - float(cpu.loc[row.dataset, row.threads, row.competitor])
        s = float(cold.loc[row.dataset, row.format]) - float(cold.loc[row.dataset, row.competitor])
        expected = -s / (1000 * t) if t else 0
        if ((expected > 0 and (row.crossover_MB_s == "" or
                              not np.isclose(float(row.crossover_MB_s), expected))) or
                (expected <= 0 and row.crossover_MB_s != "")):
            raise ValueError(f"invalid crossover for {row.dataset}/{row.format}/{row.competitor}")
    random_q5 = csv["storage_query_random_q5"]
    if random_q5.dataset.nunique() != 5 or not random_q5.groupby("dataset").predicate_id.nunique().eq(20).all():
        raise ValueError("incomplete randomized Q5 predicates")
    causal = csv["causal_ablations_summary"]
    if set(causal.suite) != {"Forest", "Parallel", "Router", "Shortlist"}:
        raise ValueError("incomplete causal ablation matrix")
    for key, group in causal.groupby(["dataset", "suite"]):
        if group.raw_bytes.nunique() != 1 or (group.trials <= 0).any():
            raise ValueError(f"causal inputs or trial counts disagree for {key}")
    parallel = causal[causal.suite.eq("Parallel")]
    for key, group in parallel.groupby(["dataset", "chunk_size", "threads"]):
        group = group.set_index(group.warm_start.astype(str))
        observed = float(group.loc["True", "warm_vs_cold_cr_pct"])
        if not np.isclose(observed, 100 * (group.loc["True", "cr"] / group.loc["False", "cr"] - 1)):
            raise ValueError(f"warm-start delta mismatch for {key}")


def verify_round4(csv):
    from eval_granularity_tradeoff import FORMATS, LENGTHS, QUERIES, QUERY_FORMATS, REGIMES, summarize
    from eval_storage_query_tradeoff import DATASETS, PARQUET, RANDOM_FORMATS
    from verify_datasets import source_digest

    config = ROOT / "configs"
    env = json.loads((config / "environment_manifest.json").read_text())
    for field, path in {
        "native_so_sha256": ROOT / "src/m2s_compress/codecs/native/libm2s_codecs.so",
        "dataset_manifest_sha256": config / "dataset_manifest.json",
        "benchmark_config_sha256": config / "benchmark_config.yaml",
    }.items():
        if env.get(field) != sha256(path.read_bytes()).hexdigest():
            raise ValueError(f"environment manifest hash mismatch for {path.name}")
    if not re.fullmatch(r"[0-9a-f]{40}", env.get("base_commit", "")) or not isinstance(env.get("dirty"), bool):
        raise ValueError("invalid source provenance")
    expected_source = env["source_snapshot_sha256"]
    if expected_source != source_digest(ROOT):
        # The published evidence can refer to a historical snapshot. Check its
        # recorded commit without changing either the manifest or the workspace.
        try:
            archive = subprocess.check_output(
                ["git", "archive", env["base_commit"], "src", "scripts", "tests", "pyproject.toml"],
                cwd=ROOT, stderr=subprocess.PIPE,
            )
        except (OSError, subprocess.CalledProcessError) as exc:
            raise ValueError("cannot verify the published source snapshot") from exc
        with TemporaryDirectory() as directory, tarfile.open(fileobj=BytesIO(archive)) as tree:
            tree.extractall(directory, filter="data")
            if expected_source != source_digest(Path(directory)):
                raise ValueError("environment manifest source snapshot hash mismatch")

    for summary_name, raw_name, keys, count, metrics in (
        ("file_formats_summary", "file_formats_trials", ["dataset", "method"], "timed_trials",
         ("compressed_bytes", "encode_wall_s", "decode_wall_s")),
        ("causal_ablations_summary", "causal_ablations_trials", ["dataset", "suite", "variant"], "trials",
         ("compressed_bytes", "encode_wall_s", "encode_MB_s", "cr", "graph_ms", "route_ms",
          "forest_reused_chunks", "forest_rebuilt_chunks")),
    ):
        summary = csv[summary_name].set_index(keys)
        groups = csv[raw_name].groupby(keys)
        if set(summary.index) != set(groups.groups) or summary.index.has_duplicates:
            raise ValueError(f"trial coverage mismatch in {raw_name}")
        for key, group in groups:
            row = summary.loc[key]
            if sorted(group.trial) != list(range(int(row[count]) + 1)):
                raise ValueError(f"trial count mismatch in {raw_name} for {key}")
            for field in metrics:
                if row[field] != "" and not np.isclose(float(row[field]),
                        group.loc[group.trial.gt(0), field].astype(float).median(), rtol=1e-10):
                    raise ValueError(f"median mismatch in {raw_name} for {key}/{field}")

    causal = csv["causal_ablations_summary"]
    reuse = causal[causal.dataset.eq("ElectricityLD") & causal.variant.eq("Forest-Reuse")].iloc[0]
    if int(reuse.forest_reused_chunks) + int(reuse.forest_rebuilt_chunks) != 137 or int(reuse.forest_reused_chunks) <= 0:
        raise ValueError("ElectricityLD reuse chunk counts must sum to 137 with positive reuse")
    raw = csv["granularity_tradeoff_trials"]
    datasets = json.loads((config / "dataset_manifest.json").read_text())["main"]
    cap, query = (raw[raw.suite.eq(suite)] for suite in ("Capacity", "Query"))
    cap_keys = ["dataset", "format", "chunk_size"]
    query_keys = cap_keys + ["query", "regime"]
    expected_cap = {(d, f, n) for d in datasets for f in FORMATS for n in LENGTHS}
    expected_query = {(d, f, n, q, r) for d in DATASETS for f in QUERY_FORMATS
                      for n in LENGTHS for q in QUERIES for r in REGIMES}
    for groups, keys in ((cap.groupby(cap_keys), expected_cap), (query.groupby(query_keys), expected_query)):
        if set(groups.groups) != keys or not groups.trial.apply(lambda g: sorted(g) == [0, 1, 2, 3]).all():
            raise ValueError("incomplete granularity benchmark matrix")
    if not raw.raw_bytes.eq(raw.dataset.map({d: info["raw_bytes"] for d, info in datasets.items()})).all():
        raise ValueError("granularity input sizes differ from dataset manifest")
    if query.loc[query.regime.eq("Cold file"), "cache_resident_pages"].astype(int).ne(0).any():
        raise ValueError("granularity cold files began with resident pages")
    records = [{key: value for key, value in row.items() if value != ""} for row in raw.to_dict("records")]
    for row in records:
        for field in ("mv_a_pct", "wall_s", "encode_wall_s", "decode_wall_s"):
            if field in row:
                row[field] = float(row[field])
    keys = ["suite", *query_keys]
    actual = csv["granularity_tradeoff_summary"].set_index(keys).sort_index()
    calculated = pd.DataFrame(summarize(records)).astype(object).fillna("").set_index(keys).sort_index()
    if not actual.index.equals(calculated.index):
        raise ValueError("granularity summary keys differ from raw trials")
    for field in calculated:
        expected, observed = calculated[field], actual[field]
        valid = expected.ne("")
        if not valid.equals(observed.ne("")):
            raise ValueError(f"granularity summary missing values in {field}")
        if field in {"verified", "execution_path", "pareto"}:
            equal = observed[valid].astype(str).equals(expected[valid].astype(str))
        else:
            equal = np.allclose(observed[valid].astype(float), expected[valid].astype(float), rtol=1e-10)
        if not equal:
            raise ValueError(f"granularity summary mismatch in {field}")

    reference = csv["benchmark_summary"].query("method == 'M2S-CR'").set_index("dataset").compressed_bytes
    measured = cap[cap.format.eq("M2S-CR") & cap.chunk_size.eq(1024)]
    if not measured.compressed_bytes.eq(measured.dataset.map(reference)).all():
        raise ValueError("granularity reference disagrees with published dataset bytes")
    parquet = cap[cap.format.isin(PARQUET) & cap.chunk_size.eq(1024) & cap.trial.eq(0)]
    parquet_sizes = parquet.set_index(["dataset", "format"]).compressed_bytes
    storage = csv["storage_query_tradeoff_summary"]
    stored = storage[storage.format.isin(PARQUET) & storage.regime.eq("Cold pread")
                     & storage["query"].eq("Q1 Full")].set_index(["dataset", "format"]).stored_bytes
    files = csv["file_formats_summary"]
    file_sizes = files[files.method.isin(PARQUET)].set_index(["dataset", "method"]).compressed_bytes
    for sizes in (stored, file_sizes):
        if not np.array_equal(sizes.to_numpy(dtype="int64"),
                              parquet_sizes.loc[list(sizes.index)].to_numpy(dtype="int64")):
            raise ValueError("Parquet 1,024-row layout bytes differ across studies")

    manifest = pd.DataFrame(json.loads((RESULTS / "storage_query_random_q5_manifest.json").read_text()))
    keys = ["dataset", "predicate_id"]
    if len(manifest) != 100 or manifest.duplicated(keys).any() or not manifest.seed.eq(
            manifest.dataset.map({d: 42 + i * 1009 for i, d in enumerate(DATASETS)})).all():
        raise ValueError("invalid random Q5 manifest or dataset seeds")
    random = csv["storage_query_random_q5"]
    if set(random.groupby(keys).groups) != set(manifest.set_index(keys).index):
        raise ValueError("random Q5 measurements do not match the manifest")
    merged = random.merge(manifest, on=keys, suffixes=("", "_manifest"), validate="many_to_one")
    for field in ("filter_col", "target_col", "threshold", "rows_matched"):
        if not np.allclose(merged[field].astype(float), merged[f"{field}_manifest"].astype(float), rtol=1e-14):
            raise ValueError(f"random Q5 {field} differs from the manifest")
    groups = merged.groupby(keys + ["regime"]).format.agg(list)
    if len(groups) != 200 or not groups.map(lambda formats: sorted(formats) == sorted(RANDOM_FORMATS)).all():
        raise ValueError("missing random Q5 layout or regime")

    uni = csv["univariate_sanity_summary"]
    framed = uni[uni.same_framing_bpv.ne("")]
    if uni.loc[uni.same_framing_bpv.eq(""), "gap_to_best_fixed_bpv"].ne("").any() or not np.allclose(
        framed.gap_to_best_fixed_bpv.astype(float),
        framed.same_framing_bpv.astype(float) - framed.best_fixed_same_framing_bpv.astype(float),
    ):
        raise ValueError("univariate gap must use same-framing bpv")
    traffic = csv["query_memory_summary"].set_index("dataset").loc["Traffic"]
    if (traffic.rows, traffic.channels, traffic.query_verified_chunks) != (17544, 862, 18):
        raise ValueError("query/memory Traffic row does not cover the full workload")


def round4_tables(csv):
    summary = csv["granularity_tradeoff_summary"]
    pooled = summary[summary.dataset.eq("All")]
    electricity = summary[summary.dataset.eq("ElectricityLD") & summary.format.eq("M2S-CR")]
    memory = csv["query_memory_summary"].set_index("dataset").loc["Traffic"]
    uni = csv["univariate_sanity_summary"].query("method == 'M2S-CR'")
    gap = uni.groupby("suite").gap_to_best_fixed_bpv.apply(lambda values: values.astype(float).mean())
    rates = pooled.pivot(index="chunk_size", columns="format", values="pooled_cr")
    random = csv["storage_query_random_q5"]
    random = random[random.format.isin(("M2S-Star-ZM", "ALP-ZM"))].pivot(
        index=["dataset", "predicate_id", "regime"], columns="format", values="p50_ms")
    wins = (random["M2S-Star-ZM"] < random["ALP-ZM"]).groupby("regime").sum()
    return [
        "### Matched chunk and row-group sweep", "",
        table(("Rows", *rates.columns), [(f"{n:,}", *(f"{float(value):.4f}" for value in row))
                                        for n, row in rates.iterrows()]), "",
        "Values are pooled compression ratios across 18 uncapped datasets. The sweep also reports "
        "encode and decode throughput and Q1/Q3/Q5 across five full datasets. The Parquet query path "
        "preloads metadata and uses Arrow C++ compute. [Sweep report](results/granularity_tradeoff_report.md) "
        "· [Figure 11](results/figures/fig11_fullscale_and_file_formats.png)", "",
        "ElectricityLD M2S-CR bytes at 1,024 / 2,048 / 4,096 / 16,384 / 65,536 rows are "
        + " / ".join(f"{int(row.compressed_bytes):,}" for row in electricity.sort_values("chunk_size").itertuples())
        + ".", "",
        f"Full Traffic ({memory.rows:,} × {memory.channels}) measured {memory.query_speedup:.2f}× "
        f"single-column scan speedup over decoding its stream and {memory.peak_kb_per_stream / 1024:.2f} MiB "
        "peak traced Python allocations. [Query and memory report](results/query_memory_report.md)", "",
        f"The mean univariate M2S-CR gap to the same-framing fixed oracle was {gap['Suite1']:.3f} bpv "
        f"in Suite 1 and {gap['Suite2']:.3f} bpv in Suite 2.", "",
        f"The fixed 100-predicate Random Q5 workload covers nine native layouts. Star-ZM beat ALP-ZM "
        f"on {wins['Hot']}/100 hot and {wins['Cold pread']}/100 cold predicates by median latency. "
        "[Predicate manifest](results/storage_query_random_q5_manifest.json)", "",
        f"At 65,536 rows, M2S-CR achieved {float(rates.loc[65536, 'M2S-CR']):.4f}× pooled CR, "
        f"and Parquet-Zstd-Dict achieved {float(rates.loc[65536, 'Parquet-Zstd-Dict']):.4f}×. "
        "Parquet-Zstd-Dict had the higher macro CR at that size. "
        "[Granularity report](results/granularity_tradeoff_report.md)", "",
    ]


def format_and_causal_tables(csv):
    formats = csv["file_formats_method_summary"]
    causal = csv["causal_ablations_summary"]
    shortlist = causal[causal.suite.eq("Shortlist") & causal.dataset.eq("Traffic")].set_index("variant")
    warm = causal[causal.suite.eq("Parallel") & causal.dataset.eq("Electricity") &
                  causal.threads.eq(16) & causal.warm_start.astype(str).eq("True")]
    reuse = causal[causal.dataset.eq("ElectricityLD") & causal.variant.eq("Forest-Reuse")].iloc[0]
    return ["### File-format comparison", "",
            table(("Format", "Single-column access", "Macro CR", "Pooled CR", "Mean bpv",
                   "Equal-weight encode/decode MB/s", "Pooled encode/decode MB/s", "W/T/L"), [
        (r.method, r.single_column_access, f"{r.macro_cr:.4f}", f"{r.pooled_cr:.4f}", f"{r.mean_bpv:.4f}",
         f"{r.equal_weight_encode_mbs:.2f} / {r.equal_weight_decode_mbs:.2f}",
         f"{r.pooled_encode_mbs:.2f} / {r.pooled_decode_mbs:.2f}", f"{r.wins}/{r.ties}/{r.losses}")
        for r in formats.itertuples()
    ]), "", "The requested method list contains 15 formats across four access categories. The file-format report gives codec settings and trial counts. Wins, ties, and losses use compressed bytes versus M2S-CR. [Report](results/file_formats_report.md) · [Figure 11](results/figures/fig11_fullscale_and_file_formats.png)", "",
            "Blosc2 traded compression ratio for throughput. The archival LZMA runs use preset 3. The Parquet file-format benchmark enables dictionaries for Zstd-Dict and Snappy. The storage query study names each Parquet encoding and times the PythonFile adapter with metadata opened per file query.", "",
            "### Same-input causal ablations", "",
            table(("Traffic parent shortlist", "Encode MB/s", "CR"), [
                (name, f"{shortlist.loc[name, 'encode_MB_s']:.2f}", f"{shortlist.loc[name, 'cr']:.4f}")
                for name in ("Full", "Top-32", "Top-16", "Top-8")
            ]), "", table(("Electricity rows/chunk · 24,576 rows · 16T", "Warm-start CR change vs independent"), [
                (int(r.chunk_size), f"{float(r.warm_vs_cold_cr_pct):+.4f}%")
                for r in warm.sort_values("chunk_size").itertuples()
            ]), "", f"ElectricityLD reused {int(reuse.forest_reused_chunks)}/{int(reuse.forest_reused_chunks) + int(reuse.forest_rebuilt_chunks)} forests ({float(reuse.reuse_hit_pct):.2f}%) with "
            f"{float(reuse.graph_speedup_vs_rebuild):.2f}× graph-time speedup over Force-Rebuild. "
            "Greedy, SlowDecay and ColumnCache use the same native engine. [Report](results/causal_ablations_report.md)", ""]


def sync(path, content, write):
    original = path.read_text(encoding="utf-8")
    pattern = re.escape(BEGIN) + r".*?" + re.escape(END)
    expected = BEGIN + "\n\n" + "\n".join(content).rstrip() + "\n\n" + END
    matches = re.findall(pattern, original, re.DOTALL)
    if len(matches) != 1:
        raise ValueError(f"{path.name} needs one publication results block")
    if write:
        path.write_text(re.sub(pattern, lambda _: expected, original, flags=re.DOTALL), encoding="utf-8")
    elif matches[0] != expected:
        raise ValueError(f"{path.name} differs from CSV values at published rounding precision")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh both documentation blocks")
    args = parser.parse_args()
    csv = read_results()
    verify_evidence(csv)
    verify_storage_and_causal(csv)
    verify_round4(csv)
    benchmark, route, pooled_mb_s = benchmark_tables(csv)
    query, delta = query_tables(csv)
    sync(ROOT / "README.md", benchmark + granularity_tables(csv) + query + storage_tables(csv)
         + dynamic_tables(csv) + precision_tables(csv) + format_and_causal_tables(csv) + round4_tables(csv), args.write)
    reuse_row = csv["causal_ablations_summary"].query("dataset == 'ElectricityLD' and variant == 'Forest-Reuse'").iloc[0]
    reuse_hit = int(reuse_row.forest_reused_chunks)
    reuse_tot = reuse_hit + int(reuse_row.forest_rebuilt_chunks)
    sync(ROOT / "docs/research_proposal.md", [
        "18 个未截断数据集（760.21 MB）的主基准采用 1 次预热和 5 次随机顺序计时。",
        "所有主基准轮次均按 IEEE-754 uint64 比较。静态 1、10、100 Mbps 的 E2E 使用每轮编码耗时与该轮发送耗时之和的中位数。",
        next(line for line in benchmark if line.startswith("M2S-CR achieved")),
        next(line.replace("(results/", "(../results/") for line in benchmark if "negative-gain" in line),
        "15 种文件格式涵盖 Parquet、Blosc2、FPZIP-2D、整文件压缩以及 M2S/单变量列式布局。",
        "五个真实数据集的每集 20 个固定随机 Q5 谓词覆盖九种原生布局，并核验冷读前文件页驻留为零。带宽交叉点基于串行 I/O 和 CPU 模型。",
        f"同输入消融覆盖 Top-8/16/32/Full、森林复用、原生路由和 24,576 行 Electricity 上不同块长的 warm-start。ElectricityLD 的森林复用命中率为 {reuse_hit}/{reuse_tot}（{float(reuse_row.reuse_hit_pct):.2f}%）。",
        "M2S 与 Parquet 的粒度比较覆盖 1,024、2,048、4,096、16,384、65,536 行。"
        "Parquet 查询预载元数据并由 Arrow C++ 执行计算。"
        "[粒度实验](../results/granularity_tradeoff_report.md)",
        *[line.replace("(results/", "(../results/") for line in round4_tables(csv)
          if line.startswith(("Full Traffic", "The mean univariate", "ElectricityLD M2S-CR"))],
        "复现步骤包括第三方依赖获取、主数据及 SDRBench 获取、22 个规范化数组的哈希校验。详见 [环境清单](../configs/environment_manifest.json) 和 [数据集清单](../configs/dataset_manifest.json)。",
        f"M2S-CR 的原生路由耗时为 {route:.3f} μs/实际路由列，汇总编码吞吐为 {pooled_mb_s:.2f} MB/s。",
        f"统一 N=1024 时，Electricity 的 1T→16T 编码压缩率变化为 {delta:+.3%}。",
        "Q1–Q7 的无界对照使用 max_depth=0。SCAN、Point、Slice 与 Decode 进行按位校验，"
        "SUM 和 FilterSUM 使用 allclose(atol=1e-9, rtol=1e-11, equal_nan=True)。"
        "TSC ticks 来自校准后的 __rdtsc()。M2S v5 的 Zone-Map 支持整块裁剪，"
        "v4 的过滤聚合可在计算谓词后跳过目标列。完整数据及复现入口见 [README](../README.md)。",
    ], args.write)
    for number in range(1, 12):
        figures = list((RESULTS / "figures").glob(f"fig{number}_*.png"))
        if len(figures) != 1:
            raise ValueError(f"Expected one figure for fig{number}")
        if not figures[0].stat().st_size:
            raise ValueError(f"Empty figure {number}")
        with Image.open(figures[0]) as figure:
            if figure.format != "PNG" or not np.allclose(figure.info.get("dpi", (0, 0)), 300, atol=.1):
                raise ValueError(f"Expected 300 DPI PNG for fig{number}")
            sources = json.loads(figure.info.get("BenchmarkSources", "{}"))
            if not sources or any(sha256((RESULTS / name).read_bytes()).hexdigest() != digest
                                  for name, digest in sources.items()):
                raise ValueError(f"Figure {number} is missing current CSV source digests")
            figure.verify()
    from generate_figures import VECTOR_FIGURES
    for name in VECTOR_FIGURES.values():
        if not (RESULTS / "figures" / "pdf" / name).read_bytes().startswith(b"%PDF-"):
            raise ValueError(f"Invalid vector figure {name}")
    print(f"PASS: both docs match {len(PUBLISHED_CSVS)} published CSVs and fig1–fig11 exist")


if __name__ == "__main__":
    main()
