#!/usr/bin/env python3
"""Check or refresh the CSV-derived publication results in both project docs."""

import argparse
from pathlib import Path
import re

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
        frame = pd.read_csv(path, keep_default_na=False)
        if frame.empty:
            raise ValueError(f"{path.name} is empty")
        for flag in ("verified", "lossless", "verified_bit_exact", "verified_numeric_exact"):
            if flag in frame and not frame[flag].astype(str).isin(("True", "N/A")).all():
                raise ValueError(f"{path.name} contains failed {flag} rows")
        cr = next((field for field in ("compression_ratio", "CR", "cr") if field in frame), None)
        size = next((field for field in ("compressed_bytes", "stored_bytes") if field in frame), None)
        if cr and size and not np.allclose(frame.raw_bytes / frame[size], frame[cr], rtol=1e-9):
            raise ValueError(f"{path.name} contains inconsistent compression ratios")
        frames[path.stem] = frame
    if missing := PUBLISHED_CSVS - frames.keys():
        raise ValueError(f"Missing published CSVs: {', '.join(sorted(missing))}")
    return frames


def benchmark_tables(csv):
    benchmark = csv["benchmark_summary"]
    trials = csv["benchmark_trials"]
    native = benchmark[benchmark.method == "M2S-CR"]
    if native.dataset.nunique() != 15 or not trials.groupby(["dataset", "method"]).trial.apply(
        lambda values: sorted(values) == [1, 2, 3, 4, 5]
    ).all():
        raise ValueError("Incomplete 15-dataset, five-trial benchmark")
    canonical = benchmark.set_index(["dataset", "method"])
    for key, group in trials.groupby(["dataset", "method"]):
        if key not in canonical.index:
            continue  # Most ablations are published in their own summary.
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
        "The [benchmark report](results/report.md) covers 15 datasets, with one warm-up and five "
        "timed repetitions per method in randomized order (seed 42). It publishes the raw trials, "
        "median encode and decode throughput, IQR and encode P95 for each dataset and method. "
        "Macro metrics weight datasets equally. Pooled CR divides total raw bytes by total compressed "
        "bytes. Pooled encode divides total raw bytes by summed dataset median encode times.",
        "",
        f"M2S-CR achieved **{macro:.4f}× Macro CR**, **{pool:.4f}× Pooled CR**, **{bpv:.4f} mean bpv**, "
        f"**{encode:.2f} MB/s equal-weight encode**, **{pool_speed:.2f} MB/s pooled encode**, "
        f"and **{decode:.2f} MB/s equal-weight decode**. Native routing took "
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
        latency = candidates.encode_wall_s + candidates.compressed_bytes / (125000 * rate)
        best = (latency / latency.groupby(candidates.dataset).transform("min")).groupby(
            candidates.method).mean().sort_values()
        rankings.append((f"{rate} Mbps", best.index[0], f"{best.iloc[0]:.3f}×"))
    lines += [table(("Uplink", "Lowest mean normalized E2E", "Mean normalized E2E"), rankings), "",
              table(("Dataset", "M2S-CR", "ALP CR", "Zstd CR"), [
        (name, *(f"{v:.4f}" for v in benchmark[benchmark.dataset == name].set_index("method")
                 .loc[["M2S-CR", "alp", "zstd"], "compression_ratio"]))
        for name in ("JenaClimate", "Traffic", "ElectricityLD")
    ]), ""]
    sprint = csv["sprint_batch_2"].query("method == 'M2S-ColumnCache (M2S-CR)'")
    edges, negative = sprint.mv_edges.sum(), sprint.negative_mv_edges.sum()
    lines += [f"The [Sprint diagnostic](results/sprint_batch_2.md) found {negative:,} negative-gain "
              f"MV edges out of {edges:,} ({negative / edges:.2%}) against the univariate oracle.", ""]
    return lines, route, pool_speed


def granularity_tables(csv):
    groups = csv["group_lodo_granularity_summary"]
    lodo = groups[groups.section == "Group-LODO"]
    ref = lodo[lodo.method == "M2S-CR"].set_index("dataset").CR
    lines = ["### Group holdout and granularity", "",
             table(("Group-LODO method", "Macro CR", "Pooled CR", "Overall firsts", "Wins vs M2S-CR"), [
        (name, f"{group.CR.mean():.4f}", f"{pooled(group):.4f}",
         sum(group.CR == group.dataset.map(lodo.groupby("dataset").CR.max())),
         sum(group.CR > group.dataset.map(ref)))
        for name, group in lodo.groupby("method") if name.startswith("OfflineTree")
    ]), ""]
    sweep = groups[(groups.section == "Chunk-Sweep") & (groups.method == "M2S-CR")]
    lines += [table(("Rows per chunk", "Macro CR", "Pooled CR", "Mean bpv"), [
        (int(n), f"{group.CR.mean():.4f}", f"{pooled(group):.4f}", f"{group.bpv.mean():.4f}")
        for n, group in sweep.groupby("chunk_size")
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
    skips = 100 * filtered.chunks_skipped / np.ceil(filtered.rows_queried / 1024)
    lines += [f"Q5 skipped target-column decode on {min(skips):.1f}–{max(skips):.1f}% of chunks "
              "after reading the predicate with `M2S\\x04`. With `M2S\\x05`, a conservative min/max "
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
    memory = csv["query_memory_summary"].set_index("dataset")
    lines += [f"On the [matched tree-depth inputs](results/tree_depth_report.md), Star retained "
              f"{retention.min():.2f}–{retention.max():.2f}% of MST CR. All four depths use the "
              "unified top-16 parent shortlist. Traffic selective column scan was "
              f"{memory.loc['Traffic', 'query_speedup']:.2f}× faster than full decode of its own stream.", ""]
    return lines, delta


def storage_tables(csv):
    storage = csv["storage_query_tradeoff_summary"]
    cross = storage[(storage.regime == "Crossover") & (storage["format"] == "M2S-Star")
                    & (storage.threads == 16) & storage.dataset.isin(("JenaClimate", "Traffic"))]
    cold = storage[(storage.regime == "Cold pread") & (storage["query"] == "Q5 Filter-SUM")]
    zm = cold[cold["format"] == "M2S-Star-ZM"]
    return ["### Storage and cold reads", "", table(("Dataset", "Competitor", "B* (MB/s)", "Star faster"), [
        (r.dataset, r.competitor, f"{float(r.crossover_MB_s):.4f}", r.star_faster)
        for r in cross.itertuples() if r.competitor in ("ALP", "Uncompressed-Columnar")
    ]), "", table(("Cold Q5 format · P50/P95 ms", *cold.dataset.unique()), [
        (name, *(f"{r.p50_ms:.3f} / {r.p95_ms:.3f}"
                 for r in g.set_index("dataset").loc[cold.dataset.unique()].itertuples()))
        for name, g in cold.groupby("format")
    ]), "", f"Zone-Map storage overhead was {zm.zone_overhead_pct.min():.2f}–"
            f"{zm.zone_overhead_pct.max():.2f}%. The [storage report](results/storage_query_tradeoff_report.md) "
            "documents cache residency checks and the serialized pread-byte plus decode-CPU bandwidth "
            "model. [Figure 10](results/figures/fig10_storage_query_pareto.png) shows the crossover curves, "
            "cold reads and engineering gains.", ""]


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
    benchmark, route, pooled_mb_s = benchmark_tables(csv)
    query, delta = query_tables(csv)
    sync(ROOT / "README.md", benchmark + granularity_tables(csv) + query + storage_tables(csv)
         + dynamic_tables(csv) + precision_tables(csv), args.write)
    sync(ROOT / "docs/research_proposal.md", [
        "15 个数据集的主基准采用 1 次预热和 5 次随机顺序计时。",
        f"M2S-CR 的原生路由耗时为 {route:.3f} μs/实际路由列，汇总编码吞吐为 {pooled_mb_s:.2f} MB/s。",
        f"统一 N=1024 时，Electricity 的 1T→16T 编码压缩率变化为 {delta:+.3%}。",
        "Q1–Q7 的无界对照使用 max_depth=0。SCAN、Point、Slice 与 Decode 进行按位校验，"
        "SUM 和 FilterSUM 使用 allclose(atol=1e-9, rtol=1e-11, equal_nan=True)。"
        "TSC ticks 来自校准后的 __rdtsc()。M2S v5 的 Zone-Map 支持整块裁剪，"
        "v4 的过滤聚合可在计算谓词后跳过目标列。完整数据及复现入口见 [README](../README.md)。",
    ], args.write)
    for number in range(1, 11):
        figures = list((RESULTS / "figures").glob(f"fig{number}_*.png"))
        if len(figures) != 1:
            raise ValueError(f"Expected one figure for fig{number}")
        with Image.open(figures[0]) as figure:
            if figure.format != "PNG" or not np.allclose(figure.info.get("dpi", (0, 0)), 300, atol=.1):
                raise ValueError(f"Expected 300 DPI PNG for fig{number}")
            figure.verify()
    print(f"PASS: both docs match {len(csv)} published CSVs and fig1–fig10 exist")


if __name__ == "__main__":
    main()
