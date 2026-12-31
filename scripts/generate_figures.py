#!/usr/bin/env python3
"""Render the M2S publication figures from benchmark CSVs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import NullFormatter, PercentFormatter
import numpy as np
import pandas as pd

from codec_families import UNIVARIATE_FAMILIES

RESULTS = Path(__file__).resolve().parents[1] / "results"
source_digests = {}
VECTOR_FIGURES = {
    "fig2_throughput_e2e_pareto.png": "fig_cr_pareto.pdf",
    "fig3_ablation_and_tree_depth.png": "fig_tree_depth.pdf",
    "fig8_queries_and_multicore.png": "fig_queries_multicore.pdf",
    "fig10_storage_query_pareto.png": "fig_storage_random_q5.pdf",
    "fig11_fullscale_and_file_formats.png": "fig_granularity_formats.pdf",
}
BLUE, ORANGE, GREEN, PINK, SKY, VERMILION, BLACK = (
    "#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#253047",
)
COLORS = (BLUE, ORANGE, GREEN, PINK, SKY, VERMILION, BLACK)
GRID = "#dfe5ed"
CR_METHODS = ("gorilla", "chimp", "chimp128", "patas", "elf", "alp", "fpzip",
              "zstd", "lz4", "shuffle_zstd", "shuffle_lz4", "delta_shuffle_zstd",
              "Static-CrossColumn-ALP", "M2S-CR")
CR_COLORS = (BLUE, "#59439b", ORANGE, SKY, GREEN, PINK, VERMILION,
             "#50799b", "#849541", "#6fa5bb", "#b7a446", "#486f65", "#8894a5", BLACK)
ABLATIONS = ("M2S-Uni-Router", "Static-CrossColumn-ALP", "M2S-MV-Fixed-ALP",
             "M2S-MV-Fixed-ShuffleZstd", "M2S-MV-NoFallback", "M2S-Full-CR")
ABLATION_DATA = ("ETTh1", "AppliancesEnergy", "AirQualityUCI", "JenaClimate",
                 "Weather", "Electricity", "Traffic", "SyntheticDrift")
DYNAMIC = "M2S-Dynamic-LinUCB"
PROFILES = (1, 10, 100)
FAMILY_LABELS = {"alp": "ALP", "xor": "XOR", "fpzip": "FPzip",
                 "zstd": "Zstd family", "lz4": "LZ4 family", "const_rle": "Constant/RLE"}
FAMILY_COLORS = dict(zip(FAMILY_LABELS, (BLUE, ORANGE, SKY, GREEN, PINK, "#9c755f"), strict=True))
FAMILIES = {"MV residual": ("mv_a", "mv_b"),
            **{FAMILY_LABELS[key]: members for key, members in UNIVARIATE_FAMILIES.items()}}

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 300, "pdf.fonttype": 42, "font.family": "DejaVu Sans",
    "font.size": 10, "text.color": BLACK, "axes.labelcolor": BLACK,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.spines.top": False,
    "axes.spines.right": False, "axes.edgecolor": "#a0adbd", "axes.axisbelow": True,
    "xtick.color": BLACK, "ytick.color": BLACK, "grid.color": GRID,
    "grid.linewidth": .7, "legend.frameon": False,
})


def title(ax, text):
    ax.set_title(text, loc="left", pad=12)


def save(fig, output, filename):
    fig.savefig(output / filename, dpi=300, facecolor="white",
                metadata={"BenchmarkSources": json.dumps(source_digests, sort_keys=True)})
    if filename in VECTOR_FIGURES:
        vector = output / "pdf"
        vector.mkdir(exist_ok=True)
        fig.savefig(vector / VECTOR_FIGURES[filename], facecolor="white",
                    metadata={"Subject": json.dumps(source_digests, sort_keys=True)})
    plt.close(fig)


def grouped(ax, table, colors, rotation=0):
    positions = np.arange(len(table))
    width = .84 / len(table.columns)
    for i, (method, color) in enumerate(zip(table.columns, colors, strict=True)):
        offset = (i - (len(table.columns) - 1) / 2) * width
        ax.bar(positions + offset, table[method], width * .95, label=method, color=color,
               edgecolor="white", linewidth=0)
    ax.set_xticks(positions, table.index, rotation=rotation,
                  ha="right" if rotation else "center", rotation_mode="anchor")
    ax.set_ylabel("Compression ratio (×)")
    ax.grid(axis="y")


def fig1(benchmark, output):
    datasets = benchmark["dataset"].unique()
    table = benchmark.pivot(index="dataset", columns="method", values="compression_ratio")
    table = table.loc[datasets].reindex(columns=CR_METHODS)
    fig, (ax, mean_ax) = plt.subplots(1, 2, figsize=(18, 6.4), layout="constrained",
                                      gridspec_kw={"width_ratios": [4.6, 1]})
    title(ax, f"Compression ratio across {len(datasets)} datasets")
    grouped(ax, table, CR_COLORS, rotation=38)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.29), ncols=5, columnspacing=1.1)
    title(mean_ax, "Mean across datasets")
    mean = table.mean()
    bars = mean_ax.barh(mean.index, mean, color=CR_COLORS,
                        edgecolor="white", linewidth=0, height=.62)
    mean_ax.bar_label(bars, fmt="%.2f", padding=4, fontsize=9)
    mean_ax.invert_yaxis()
    mean_ax.set_xlim(0, mean.max() * 1.25)
    mean_ax.set_xlabel("Mean compression ratio (×)")
    mean_ax.grid(axis="x")
    save(fig, output, "fig1_cr_18datasets.png")


def fig2(benchmark, ablation, output):
    benchmark = pd.concat([benchmark, ablation[ablation.method.eq("M2S-Uni-Router")]],
                          ignore_index=True)
    all_methods = list(benchmark["method"].unique())
    baselines = [method for method in all_methods
                 if not method.startswith(("M2S-", "AdaEdge-inspired UCB-"))]
    methods = [*baselines, "M2S-CR", "M2S-E2E-100Mbps", "M2S-Uni-Router"]
    averages = benchmark.groupby("method")[["Encode MB/s", "compression_ratio"]].mean().loc[methods]
    rates = averages["Encode MB/s"].to_numpy()
    ratios = averages["compression_ratio"].to_numpy()
    frontier = [i for i in range(len(methods))
                if not np.any((rates >= rates[i]) & (ratios >= ratios[i])
                              & ((rates > rates[i]) | (ratios > ratios[i])))]
    frontier.sort(key=rates.__getitem__)

    fig = plt.figure(figsize=(15, 8.8), layout="constrained")
    grid = fig.add_gridspec(2, 2, height_ratios=(3.8, 1), width_ratios=(1.25, 1))
    ax = fig.add_subplot(grid[0, 0])
    heat = fig.add_subplot(grid[:, 1])
    legend = fig.add_subplot(grid[1, 0])
    legend.set_axis_off()
    title(ax, "a  Encode throughput and compression")
    ax.plot(rates[frontier], ratios[frontier], ls="--", lw=1.15, color="#919eac",
            label="Pareto frontier", zorder=1)
    markers = ("o", "s", "^", "D", "v", "P", "X", "h")
    for i, method in enumerate(methods):
        highlight = i >= len(baselines)
        color = (BLACK if method == "M2S-CR" else VERMILION) if highlight else COLORS[i % 6]
        marker = ("o" if method == "M2S-CR" else "d") if highlight else markers[i % len(markers)]
        ring = method == "M2S-CR"
        ax.scatter(rates[i], ratios[i], marker=marker, facecolors="none" if ring else color,
                   s=226 if ring else 68, edgecolors=color if ring else "white",
                   linewidths=1.25 if ring else .65, label=method, zorder=5 if ring else 4)
    ax.set_xscale("log")
    ax.set_xlabel("Mean encode throughput (MB/s)")
    ax.set_ylabel("Mean compression ratio (×)")
    ax.grid()
    handles, labels = ax.get_legend_handles_labels()
    legend.legend(handles, labels, loc="center", ncols=4, fontsize=9,
                  handletextpad=.35, columnspacing=.9)

    # For each profile, normalize each dataset by its fastest measured method.
    normalized = {}
    for bandwidth in PROFILES:
        subset = benchmark.copy()
        subset["latency"] = subset[f"e2e_{bandwidth:g}mbps_s"]
        subset["relative"] = subset["latency"] / subset.groupby("dataset")["latency"].transform("min")
        normalized[bandwidth] = subset.groupby("method")["relative"].mean()
    matrix = pd.DataFrame(normalized).loc[all_methods]
    image = heat.pcolormesh(np.arange(len(PROFILES) + 1) - .5,
                            np.arange(len(matrix) + 1) - .5, matrix,
                            cmap="Blues", shading="flat", vmin=1.)
    heat.invert_yaxis()
    midpoint = (1 + matrix.to_numpy().max()) / 2
    for (i, j), value in np.ndenumerate(matrix.to_numpy()):
        heat.text(j, i, f"{value:.2f}×", ha="center", va="center",
                  color="white" if value > midpoint else BLACK, fontsize=9)
    heat.set_xticks(range(len(PROFILES)), [f"{rate} Mbps" for rate in PROFILES])
    heat.set_yticks(range(len(matrix)), matrix.index)
    heat.tick_params(length=0, pad=7)
    title(heat, "b  Mean normalized E2E latency")
    heat.set_xlabel("Uplink profile · 1× is fastest per dataset")
    colorbar = fig.colorbar(image, ax=heat, shrink=.82, pad=.04, label="Latency relative to fastest (×)")
    colorbar.solids.set_rasterized(False)
    save(fig, output, "fig2_throughput_e2e_pareto.png")


def fig3(ablation, depth, output):
    table = ablation.pivot(index="dataset", columns="method", values="compression_ratio")
    table = table.loc[list(ABLATION_DATA), list(ABLATIONS)]
    fig, (ax, pareto) = plt.subplots(1, 2, figsize=(15, 6.2), layout="constrained",
                                      gridspec_kw={"width_ratios": [1.12, 1]})
    title(ax, "a  Compression ablations")
    grouped(ax, table, (SKY, ORANGE, PINK, BLUE, GREEN, BLACK), rotation=35)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.26), ncols=2, fontsize=9)

    title(pareto, "b  Compression and read amplification by tree depth")
    markers = ("o", "^", "s", "D")
    datasets = depth["dataset"].unique()
    for name, color in zip(datasets, (BLUE, GREEN, ORANGE, VERMILION, BLACK, SKY, PINK), strict=True):
        subset = depth.loc[depth["dataset"] == name].sort_values("depth")
        pareto.plot(subset["max_raf"], subset["cr"], color=color, label=name, lw=1.45)
        if len(subset[["max_raf", "cr"]].drop_duplicates()) == 1:
            row = next(subset.itertuples())
            pareto.scatter(row.max_raf, row.cr, color=color, marker="*", s=95, zorder=3)
            pareto.annotate("All four depths", (row.max_raf, row.cr), xytext=(9, 0),
                            textcoords="offset points", va="center", fontsize=9)
            continue
        for row, marker in zip(subset.itertuples(), markers, strict=True):
            pareto.scatter(row.max_raf, row.cr, color=color, marker=marker, s=45,
                           linewidth=.6, edgecolor="white", zorder=3)
    pareto.axvline(2, color="#737d8b", ls="--", lw=1)
    pareto.set_xscale("log")
    pareto.set_xlim(1.65, depth["max_raf"].max() * 1.23)
    pareto.margins(y=.14)
    pareto.set_xticks([2, 3, 4, 10, 20, 40], ["2", "3", "4", "10", "20", "40"])
    pareto.xaxis.set_minor_formatter(NullFormatter())
    pareto.set_xlabel("Max single-column read amplification (×, log scale)")
    pareto.set_ylabel("Compression ratio (×)")
    pareto.grid(axis="y")
    dataset_legend = pareto.legend(loc="upper center", bbox_to_anchor=(.5, -.23), ncols=2, fontsize=9)
    pareto.add_artist(dataset_legend)
    handles = [Line2D([], [], color=BLACK, marker=marker, ls="none", label=f"D = {limit}")
               for limit, marker in zip(("1", "2", "3", "∞"), markers, strict=True)]
    pareto.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, -.12),
                  ncols=4, fontsize=8.5)
    save(fig, output, "fig3_ablation_and_tree_depth.png")


def fig5(query, output):
    fig, (speed, memory) = plt.subplots(1, 2, figsize=(16, 6.1), layout="constrained")
    title(speed, "a  Selective single-column queries")
    query = query.sort_values("channels")
    x = np.arange(len(query))
    bars = speed.bar(x, query["query_speedup"], width=.62, color=SKY, label="Speedup")
    speed.set_ylim(0, query["query_speedup"].max() * 1.17)
    speed.set_ylabel("Speedup vs. full-stream decode (×)")
    speed.bar_label(bars, fmt="%.1f×", padding=8, fontsize=8)
    speed.set_xticks(x, [f"{name}\n{channels} ch" for name, channels in
                         zip(query["dataset"], query["channels"], strict=True)], fontsize=8)
    speed.grid(axis="y")
    raf = speed.twinx()
    raf.spines["right"].set_visible(True)
    raf.set_ylabel("Read amplification factor (×)")
    raf.set_ylim(.8, 2.55)
    raf.set_yticks([1., 1.5, 2., 2.5])
    raf.axhline(2.0, color=VERMILION, lw=1.4, ls="--", label="2.0× theoretical bound")
    raf.scatter(x + .13, query["max_read_amplification_factor"], label="Max RAF", marker="D", s=58,
                facecolors="white", edgecolors=BLACK, linewidths=1.2, zorder=4)
    raf.scatter(x - .13, query["mean_read_amplification_factor"], label="Mean RAF", marker="o", s=22, color=BLACK, zorder=5)
    handles, labels = raf.get_legend_handles_labels()
    speed.legend([bars, *handles], ["Speedup", *labels], loc="upper center",
                 bbox_to_anchor=(.5, -.25), ncols=2, fontsize=9)
    title(memory, "b  Streaming memory per channel")
    traced = memory.bar(x - .19, query["peak_kb_per_channel"], width=.36, color=BLUE,
                        label="Peak traced")
    analytical = memory.bar(x + .19, query["analytical_state_kb"] / query["channels"],
                            width=.36, color=ORANGE, label="Analytical state")
    for bars in (traced, analytical):
        memory.bar_label(bars, fmt="%.1f", padding=3, fontsize=8)
    memory.set_ylim(0, query["peak_kb_per_channel"].max() * 1.18)
    memory.set_xticks(speed.get_xticks(), [tick.get_text() for tick in speed.get_xticklabels()], fontsize=8)
    memory.set_ylabel("Memory (KB/channel)")
    memory.grid(axis="y")
    memory.legend(loc="upper center", bbox_to_anchor=(.5, -.25), ncols=2, fontsize=9)
    save(fig, output, "fig5_query_and_memory.png")


def fig4(trace, output):
    trace = trace.loc[trace["dataset"] == "MixedDomain"].sort_values("chunk")
    dynamic = trace.loc[trace["method"] == DYNAMIC]
    x = dynamic["chunk"].to_numpy()
    fig, (network, codecs, regret) = plt.subplots(
        3, 1, figsize=(11.5, 9), sharex=True, layout="constrained",
        gridspec_kw={"height_ratios": [1, 1.15, 1.55]},
    )
    fig.suptitle("MixedDomain · LinUCB under simultaneous network and data shifts",
                 x=.09, ha="left", fontsize=15, weight="bold")
    for i, (_, phase) in enumerate(dynamic.groupby("phase", sort=True)):
        first, last = phase["chunk"].iloc[[0, -1]]
        for ax in (network, codecs, regret):
            ax.axvspan(first - .5, last + .5, color=("#edf4fa" if i % 2 == 0 else "#f7f2e9"), zorder=0)
            if i:
                ax.axvline(first - .5, color="#92a0af", lw=.65, zorder=2)
        row = phase.iloc[0]
        network.text((first + last) / 2, .98,
                     f"{row['network']} · {row['bandwidth_mbps']:g} Mbps\n{row['data_regime']}",
                     transform=network.get_xaxis_transform(), ha="center", va="top", fontsize=9)
    title(network, "a  Uplink bandwidth and source domain")
    network.stairs(dynamic["bandwidth_mbps"], np.r_[x - .5, x[-1] + .5], baseline=None,
                   color=BLUE, lw=2.3)
    network.set_yscale("log")
    network.set_ylim(.34, 1600)
    network.set_yticks([.5, 1, 10, 100], ["0.5", "1", "10", "100"])
    network.set_ylabel("Uplink (Mbps)")
    network.grid(axis="y")

    title(codecs, "b  Codec families selected by M2S-Dynamic-LinUCB")
    bottom = np.zeros(len(x))
    for (label, family), color in zip(FAMILIES.items(), (BLACK, *FAMILY_COLORS.values()), strict=True):
        share = dynamic[[f"count_{name}" for name in family]].sum(axis=1) / dynamic["channels"]
        codecs.bar(x, share, width=1, bottom=bottom, color=color, label=label)
        bottom += share.to_numpy()
    if not np.allclose(bottom, 1.):
        raise ValueError("Codec families must account for every routed column")
    codecs.set_ylim(0, 1)
    codecs.set_yticks([0, .5, 1])
    codecs.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    codecs.set_ylabel("Share of columns")
    codecs.legend(loc="upper center", bbox_to_anchor=(.5, -.06), ncols=6, fontsize=9)

    title(regret, "c  Cumulative average E2E regret")
    styles = (
        (DYNAMIC, BLUE, "-"), ("AdaEdge-inspired UCB", VERMILION, "--"),
        ("Sample-and-Select", ORANGE, "-."), ("OfflineTree-Standard-LODO", PINK, ":"),
        ("Static-CrossColumn-ALP", BLACK, "--"), ("zstd", GREEN, "-."), ("fpzip", SKY, "-"),
    )
    for method, color, linestyle in styles:
        curve = trace.loc[trace["method"] == method]
        regret.plot(curve["chunk"], 1000 * curve["cumulative_avg_regret_s"],
                    label=method, color=color, linestyle=linestyle, lw=2)
    regret.set_yscale("symlog", linthresh=2)
    regret.set_yticks([0, 2, 10, 50, 200], ["0", "2", "10", "50", "200"])
    regret.set_ylim(bottom=0)
    regret.set_ylabel("Regret (ms/chunk)\nLog scale above 2 ms")
    regret.set_xlabel("Chunk index")
    regret.set_xticks([0, 16, 32, 48, 64, 79])
    regret.set_xlim(-.5, 79.5)
    regret.grid(axis="y")
    regret.legend(loc="upper center", bbox_to_anchor=(.5, -.25), ncols=4, fontsize=9)
    save(fig, output, "fig4_dynamic_bandwidth_regret.png")


def fig6(precision, output):
    fig, (ratio, modes) = plt.subplots(1, 2, figsize=(13.8, 5.8), layout="constrained")
    title(ratio, "a  Compression by input precision")
    curves = ("M2S-CR", "alp", "elf", "chimp128", "patas", "fpzip", "zstd", "Static-CrossColumn-ALP")
    colors = (BLACK, PINK, GREEN, ORANGE, SKY, VERMILION, BLUE, "#6d60a9")
    markers = ("o", "s", "^", "v", "P", "D", "X", "h")
    for method, color, marker in zip(curves, colors, markers, strict=True):
        data = precision.loc[precision["method"] == method].sort_values("beta")
        ratio.plot(data["beta"], data["compression_ratio"], color=color, marker=marker,
                   label=method, lw=2 if method == "M2S-CR" else 1.3, ms=4,
                   ls="-" if method == "M2S-CR" else "--")
    ratio.set_yscale("log")
    ratio.set_ylabel("Compression ratio (×, log scale)")
    ratio.set_yticks([1, 2, 5, 10, 20, 30], ["1", "2", "5", "10", "20", "30"])
    ratio.yaxis.set_minor_formatter(NullFormatter())
    ratio.legend(loc="upper center", bbox_to_anchor=(.5, -.25), ncols=4, fontsize=9)

    title(modes, "b  M2S-CR modes and univariate codec families")
    routing = precision.loc[precision["method"] == "M2S-CR"].sort_values("beta")
    beta = routing["beta"].to_numpy()
    bottom = np.zeros(len(beta))
    parts = [("path_a", "Path A", BLACK), ("path_b", "Path B", "#7484a2")]
    parts.extend((key, f"Uni. {label}", FAMILY_COLORS[key])
                 for key, label in FAMILY_LABELS.items())
    for key, label, color in parts:
        share = routing[f"{key}_pct"]
        modes.bar(beta, share, width=.75, bottom=bottom, color=color, label=label)
        bottom += share.to_numpy()
    if not np.allclose(bottom, 100.):
        raise ValueError("Precision routing shares must sum to 100%")
    modes.set_ylim(0, 100)
    modes.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    modes.set_ylabel("Share of channel frames")
    modes.legend(loc="upper center", bbox_to_anchor=(.5, -.25), ncols=4, fontsize=9)

    for ax in (ratio, modes):
        ax.set_xticks(beta, [str(b) if b != 16 else "16*" for b in beta])
        ax.set_xlim(.45, 16.65)
        ax.set_xlabel(r"Decimal places ($\beta$)   ·   *Unrounded binary64")
        ax.grid(axis="y")
    save(fig, output, "fig6_precision_sensitivity.png")


def fig7(univariate, group_lodo, output):
    fig, (sanity, lodo) = plt.subplots(1, 2, figsize=(13, 5.2), layout="constrained",
                                      width_ratios=(1.25, 1))
    methods = {
        "M2S-CR": "M2S-CR", "alp": "ALP", "elf": "Elf", "chimp128": "Chimp128",
        "zstd": "Zstd", "Best-Fixed-Univariate": "Best-Fixed",
    }
    source = univariate[univariate["granularity"].eq("chunked-1024")]
    suite1 = source[source["suite"].eq("Suite1")].pivot(index="dataset", columns="method", values="same_framing_bpv")
    suite2 = source[source["suite"].eq("Suite2")].groupby("method")["same_framing_bpv"].mean()
    suite1 = suite1.rename(index={
        "bitcoin_transactions_f_tw": "Bitcoin", "city_temperature_f_tw": "City temp.",
        "food_prices_tw": "Food prices", "gov26_tw": "Gov26", "nyc29_tw": "NYC29",
    })
    suite1.loc["Suite 2 mean\n(31 datasets)"] = suite2
    table = suite1[list(methods)].rename(columns=methods)
    grouped(sanity, table, (BLACK, BLUE, GREEN, ORANGE, VERMILION, PINK))
    sanity.set_ylabel("M2S v4 bits per value")
    sanity.tick_params(axis="x", labelsize=8)
    sanity.legend(ncol=3, fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.11))
    title(sanity, r"a   Univariate sanity check ($M=1$)")

    protocol = group_lodo[group_lodo["section"].eq("Group-LODO")]
    entries = {
        "ALP": "ALP", "Zstd": "Zstd", "AdaEdge-inspired UCB": "AdaEdge-inspired UCB",
        "Sample-and-Select": "Sample-and-Select",
        "OfflineTree-Family-GroupLODO": "OfflineTree · Family Group-LODO",
        "OfflineTree-Balanced-GroupLODO": "OfflineTree · Balanced Group-LODO",
        "OfflineTree-Standard-LODO": "OfflineTree · Standard LODO", "M2S-CR": "M2S-CR",
    }
    stats = protocol.groupby("method")[["CR", "raw_bytes", "compressed_bytes"]]
    pooled = stats.sum()
    positions = np.arange(len(entries))
    lodo.barh(positions - .18, stats.mean()["CR"].loc[list(entries)], .34, color=BLUE, label="Macro CR")
    lodo.barh(positions + .18, (pooled["raw_bytes"] / pooled["compressed_bytes"]).loc[list(entries)],
              .34, color=ORANGE, label="Pooled CR")
    lodo.set_yticks(positions, list(entries.values()), fontsize=8)
    lodo.invert_yaxis()
    lodo.set_xlabel("Compression ratio (×)")
    lodo.grid(axis="x")
    lodo.legend(ncol=2, fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.11))
    title(lodo, "b   Strict generalization protocol")

    save(fig, output, "fig7_univariate_and_group_lodo.png")


def fig8(queries, scaling, output):
    fig, (projection, selective, parallel) = plt.subplots(1, 3, figsize=(17.5, 5.3),
                                                           layout="constrained")
    traffic = queries[queries["dataset"].eq("Traffic")]
    fractions = [.01, .05, .10, .25, .50, 1.]
    methods = {
        "Uncompressed-Columnar": (BLACK, "o"), "ALP": (BLUE, "^"), "Zstd": (VERMILION, "v"),
        "M2S-Star": (GREEN, "s"), "M2S-MST": (PINK, "D"),
    }
    for method, (color, marker) in methods.items():
        series = traffic[traffic["query"].eq("Q3") & traffic["format"].eq(method)]
        projection.plot(series["selectivity"], series["throughput_gbs"], label=method,
                        color=color, marker=marker)
    projection.set_xscale("log")
    projection.set_yscale("log")
    projection.set_xticks(fractions, [f"{fraction:.0%}" for fraction in fractions])
    projection.xaxis.set_minor_formatter(NullFormatter())
    projection.set_xlabel("Projected columns")
    projection.set_ylabel("Throughput (GB/s)")
    projection.grid(axis="y", which="both")
    projection.legend(ncol=2, fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.16))
    title(projection, "a   Projection on Traffic (862 columns)")

    groups = {
        "Q2a-Anchor": "Q2a\nAnchor", "Q2b-Dependent": "Q2b\nDependent",
        "Q2c-WorstLeaf": "Q2c\nWorst leaf", "Q5-FilterSUM": "Q5\nFilter SUM",
        "Q7-SCAN-Reuse": "Q7 scan\nReuse", "Q7-SCAN-NoReuse": "Q7 scan\nNo reuse",
    }
    latency = traffic.pivot_table(index="query", columns="format", values="tsc_ticks_per_value")
    latency = latency.loc[list(groups), ["M2S-Star", "M2S-MST"]].rename(index=groups)
    grouped(selective, latency, (GREEN, PINK))
    selective.set_ylabel("TSC ticks per queried value")
    selective.set_yscale("log")
    selective.tick_params(axis="x", labelsize=8)
    selective.legend(ncol=2, fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.16))
    title(selective, "b   Selective query cost on Traffic")

    scaling = scaling[scaling["dataset"].eq("Electricity")]
    annotations = []
    for fmt, color in (("M2S-CR", GREEN), ("ALP", BLUE), ("Zstd", VERMILION)):
        operations = [("encode", "Encode", "o", "--"), ("decode", "Decode", "s", "-")]
        if fmt == "M2S-CR":
            operations.append(("sum_all", "SUM", "D", "-."))
        for op, label, marker, style in operations:
            series = scaling[scaling["format"].eq(fmt) & scaling["operation"].eq(op)].sort_values("threads")
            parallel.plot(series["threads"], series["throughput_gbs"], color=color, linestyle=style,
                          marker=marker, label=f"{fmt} {label}")
            last = series.iloc[-1]
            annotations.append((last["throughput_gbs"], last["speedup_vs_1t"], color))

    parallel.set_xscale("log", base=2)
    parallel.set_xticks([1, 2, 4, 8, 16], ["1", "2", "4", "8", "16"])
    parallel.set_xlim(.9, 25)
    top = max(max(line.get_ydata()) for line in parallel.lines)
    gap = top * .055
    label_y = -gap
    for y, speedup, color in sorted(annotations):
        label_y = max(y, label_y + gap)
        parallel.annotate(f"{speedup:.1f}×", (16, y), (18.2, label_y), color=color,
                          va="center", fontsize=8,
                          arrowprops={"arrowstyle": "-", "color": color, "lw": .7})
    parallel.set_ylim(0, max(top, label_y) * 1.10)
    parallel.set_xlabel("Worker threads")
    parallel.set_ylabel("Throughput (GB/s)")
    parallel.grid(axis="y")
    parallel.legend(ncol=2, fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.16))
    title(parallel, "c   Electricity scaling and 16T speedup")
    save(fig, output, "fig8_queries_and_multicore.png")


def fig9(phases, dynamic, precision, output):
    dual = "M2S-Dynamic-DualCost"
    dynamic_methods = (dual, "M2S-Dynamic-NoBypass", "M2S-Static-CR", "ALP", "LZ4", "AdaEdge-inspired UCB")
    palette = (BLUE, ORANGE, BLACK, GREEN, PINK, VERMILION)
    fig = plt.figure(figsize=(15, 9.4), layout="constrained")
    grid = fig.add_gridspec(2, 2, height_ratios=(1, 1.15))
    ladder = fig.add_subplot(grid[0, :])
    normalized = fig.add_subplot(grid[1, 0])
    sdr = fig.add_subplot(grid[1, 1])

    trace = phases[(phases.trace == "A") & (phases.dataset == "Traffic")]
    for method, color in zip(dynamic_methods, palette, strict=True):
        rows = trace[trace.method == method].sort_values("phase")
        boundaries = np.r_[rows.start_chunk, rows.start_chunk.iloc[-1] + rows.chunks.iloc[-1]]
        ladder.stairs(rows.phase_e2e_ms, boundaries, color=color, label=method,
                      linewidth=2.4 if method == dual else 1.45)
        if method == dual:
            for row in rows.itertuples():
                if row.mv_bypass_pct:
                    ladder.axvspan(row.start_chunk, row.start_chunk + row.chunks,
                                   color=BLUE, alpha=.17 * row.mv_bypass_pct / 100, linewidth=0)
            centers = rows.start_chunk + rows.chunks / 2
            rate_axis = ladder.secondary_xaxis("top")
            rate_axis.set_xticks(centers, [f"{v:g}" for v in rows.bandwidth_mbps])
            rate_axis.set_xlabel("Uplink rate (Mbps)")

    ladder.set(xlim=(0, 80), yscale="log", xlabel="Chunk index", ylabel="E2E latency (ms/chunk)")
    ladder.set_title("(a) Traffic bandwidth ladder", loc="left", pad=10, y=1.20)
    ladder.grid(axis="y", which="both")
    handles, _ = ladder.get_legend_handles_labels()
    handles.append(Patch(facecolor=BLUE, alpha=.17, label="MV bypass share (shading)"))
    ladder.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, -.21), ncol=7, fontsize=8.5)

    traces = ("A", "B-2Mbps", "B-50Mbps", "B-500Mbps", "C")
    norm_table = (dynamic[dynamic.dataset == "All"].pivot(
        index="trace", columns="method", values="macro_phase_norm_e2e")
        .loc[list(traces), list(dynamic_methods)])
    norm_table.index = ("A\nLadder", "B\n2 Mbps", "B\n50 Mbps", "B\n500 Mbps", "C\nDual drift")
    grouped(normalized, norm_table, palette)
    normalized.set_ylabel("Macro phase-normalized E2E (× oracle)")
    normalized.axhline(1, color=BLACK, linestyle="--", linewidth=1)
    normalized.grid(axis="y")
    title(normalized, "(b) Controlled traces")
    normalized.text(.99, .98, "Lower is better", transform=normalized.transAxes,
                    ha="right", va="top", fontsize=8.5)

    names = ("S3D-11ch", "Miranda-7ch", "Miranda-16ch", "XGC-dpot-64ch")
    sdr_methods = ("M2S-CR", "FPZIP", "Delta-Shuffle-Zstd", "Chimp128", "ALP", "Zstd")
    table = precision.pivot(index="dataset", columns="method", values="cr").loc[list(names), list(sdr_methods)]
    grouped(sdr, table, (BLUE, ORANGE, GREEN, PINK, SKY, VERMILION))
    path_b = precision[precision.method == "M2S-CR"].set_index("dataset").path_b_pct
    for name, bar in zip(names, sdr.containers[0], strict=True):
        sdr.annotate(f"{path_b[name]:.0f}%", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                     xytext=(0, 4), textcoords="offset points", ha="center", va="bottom", fontsize=8)
    sdr.set_ylim(top=table.to_numpy().max() * 1.17)
    sdr.grid(axis="y")
    title(sdr, "(c) SDRBench float64")
    sdr.text(.99, .98, "Blue bar labels show Path B share", transform=sdr.transAxes,
             ha="right", va="top", fontsize=8.5)
    sdr.legend(loc="upper center", bbox_to_anchor=(.5, -.10), ncol=3, fontsize=8.5)
    save(fig, output, "fig9_dynamic_bypass_and_path_b.png")


def fig10(storage, random, causal, output):
    fig = plt.figure(figsize=(22, 7), layout="constrained")
    outer = fig.add_gridspec(1, 3, width_ratios=(1.1, 1.7, 1))
    pareto = fig.add_subplot(outer[0])
    cold = fig.add_subplot(outer[1])
    gains = outer[2].subgridspec(2, 1, height_ratios=(2, 1))
    parallel = fig.add_subplot(gains[0])
    reuse = fig.add_subplot(gains[1])
    datasets = ["JenaClimate", "Weather", "Electricity", "Traffic", "UCIHydraulic"]
    indexed = ("ALP-ZM", "Zstd-ZM", "M2S-Uni-ZM", "M2S-Star-ZM", "M2S-MST-ZM")
    colors = dict(zip(indexed, (BLUE, VERMILION, SKY, GREEN, PINK), strict=True))
    rows = storage[storage.dataset.eq("Traffic") & storage.regime.eq("Storage-latency Pareto")
                   & storage.query_regime.eq("Cold pread") & storage["query"].eq("Q5 Filter-SUM")]
    for row in rows.itertuples():
        pareto.scatter(row.stored_bytes / 1e6, row.p50_ms, s=29, color=colors.get(row.format, BLACK))
    frontier = rows[rows.pareto.astype(str).eq("True")].sort_values("stored_bytes")
    pareto.plot(frontier.stored_bytes / 1e6, frontier.p50_ms, "--", color=BLACK, alpha=.6)
    crowded = {"M2S-Uni": (25, 4), "M2S-Uni-ZM": (25, -5), "ALP-ZM": (25, -14)}
    for row in frontier.itertuples():
        label = row.format
        if label in crowded:
            pareto.annotate(label, (row.stored_bytes / 1e6, row.p50_ms),
                            xytext=crowded[label], textcoords="offset points", fontsize=8,
                            arrowprops={"arrowstyle": "-", "lw": .55, "color": BLACK})
        else:
            raw = label == "Uncompressed-Columnar"
            pareto.annotate(label, (row.stored_bytes / 1e6, row.p50_ms),
                            xytext=(-4, -9) if raw else (4, 4), textcoords="offset points",
                            ha="right" if raw else "left", fontsize=8)
    pareto.set(xlabel="Stored size (MB)", ylabel="Cold Q5 P50 (ms)", yscale="log")
    pareto.grid(axis="y")
    title(pareto, "(a) Capacity–latency frontier · Traffic")

    high = storage[storage.regime.eq("Cold pread") & storage["query"].eq("Q5 Filter-SUM")
                   & storage.predicate_id.eq("High-pruning")].set_index(["dataset", "format"])
    random = random[random.regime.eq("Cold pread")]
    ticks = np.arange(len(datasets))
    jitter = np.random.default_rng(42)
    for offset, fmt in zip(np.linspace(-.34, .34, len(indexed)), indexed, strict=True):
        data = [random.loc[random.dataset.eq(name) & random.format.eq(fmt), "p50_ms"] for name in datasets]
        positions = ticks + offset
        color = colors[fmt]
        cold.boxplot(data, positions=positions, widths=.13, manage_ticks=False, showfliers=False,
                     boxprops={"color": color}, whiskerprops={"color": color},
                     capprops={"color": color}, medianprops={"color": color, "linewidth": 1.6})
        for x, samples in zip(positions, data, strict=True):
            cold.scatter(x + jitter.uniform(-.047, .047, len(samples)), samples,
                         s=8, color=color, alpha=.42, linewidths=0)
        cold.scatter(positions, [high.loc[(name, fmt), "p50_ms"] for name in datasets],
                     marker="D", s=32, color=color, edgecolors=BLACK, linewidths=.6, zorder=4)
    cold.set_xticks(ticks, datasets, rotation=22)
    cold.set(ylabel="Predicate median latency (ms)", yscale="log")
    cold.grid(axis="y")
    title(cold, "(b) 20 random Q5 predicates per dataset · cold pread")
    handles = [Line2D([], [], color=color, label=name) for name, color in colors.items()]
    handles.append(Line2D([], [], color=BLACK, linestyle="none", marker="D", label="High-pruning"))
    cold.legend(handles=handles, ncol=3, fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.14))

    rows = causal[causal.dataset.eq("Electricity") & causal.suite.eq("Parallel")]
    for threads, warm, color, label in ((1, False, BLACK, "1T"),
                                        (16, False, BLUE, "16T independent"),
                                        (16, True, GREEN, "16T warm-start")):
        selection = rows[rows.threads.eq(threads) & rows.warm_start.eq(warm)].sort_values("chunk_size")
        parallel.plot(selection.chunk_size, selection.cr, "o-", color=color, label=label)
    parallel.set(xscale="log", xlabel="Rows per chunk", ylabel="Compression ratio (×)")
    parallel.set_xticks((256, 512, 1024, 2048), ("256", "512", "1,024", "2,048"))
    parallel.xaxis.set_minor_formatter(NullFormatter())
    parallel.grid(axis="y")
    parallel.legend(fontsize=8)
    title(parallel, "(c) Electricity parallel CR · 24,576 rows")
    forest = causal[causal.dataset.eq("ElectricityLD") & causal.suite.eq("Forest")].set_index("variant")
    order = ["Force-Rebuild", "Prev-Hint-Only", "Forest-Reuse"]
    bars = reuse.barh(["Rebuild", "Hint only", "Reuse"], forest.loc[order, "graph_ms"],
                      color=(BLUE, SKY, GREEN))
    hits = forest.loc["Forest-Reuse", "reuse_hit_pct"]
    reuse.bar_label(bars, labels=["", "", f"{hits:.2f}% hits"], padding=3, fontsize=8)
    reuse.set(xlabel="Median graph time (ms)", xlim=(0, 1.2 * forest.graph_ms.max()))
    title(reuse, "ElectricityLD forest reuse")
    save(fig, output, "fig10_storage_query_pareto.png")


def fig11(methods, granularity, output):
    fig = plt.figure(figsize=(19, 8), layout="constrained")
    left, right = fig.add_gridspec(1, 2, width_ratios=(1, 1.15))
    pareto = fig.add_subplot(left)
    sweep = right.subgridspec(2, 2)
    ratios = fig.add_subplot(sweep[0, :])
    q3 = fig.add_subplot(sweep[1, 0])
    q5 = fig.add_subplot(sweep[1, 1])
    markers = [("O(1)", "o", BLUE, "O(1) column access"),
               ("RowGroup", "s", ORANGE, "Row-group columnar"),
               ("None", "^", GREEN, "Whole matrix / block")]
    for prefix, marker, color, label in markers:
        rows = methods[methods.single_column_access.str.startswith(prefix)]
        pareto.scatter(rows.pooled_encode_mbs, rows.pooled_cr, marker=marker, color=color, label=label)
    offsets = {"M2S-CR": (7, 6), "M2S-Star-ZM": (7, -12), "WholeFile-Zstd-L3": (5, 8),
               "Blosc2-BitShuf-Zstd": (5, -13), "Parquet-Snappy": (5, -11),
               "Parquet-BSS-Zstd": (5, 14), "Parquet-Zstd-Dict": (5, 10),
               "Blosc2-ByteShuf-LZ4": (-105, 6)}
    for row in methods.itertuples():
        pareto.annotate(row.method, (row.pooled_encode_mbs, row.pooled_cr),
                        xytext=offsets.get(row.method, (5, 4)), textcoords="offset points", fontsize=8)
    frontier = methods.sort_values(["pooled_encode_mbs", "pooled_cr"], ascending=False)
    frontier = frontier[frontier.pooled_cr > frontier.pooled_cr.cummax().shift(fill_value=0)]
    pareto.plot(frontier.pooled_encode_mbs, frontier.pooled_cr, "--", color=BLACK, alpha=.45)
    pareto.set(xscale="log", xlabel="Pooled encode throughput (MB/s)", ylabel="Pooled compression ratio (×)")
    pareto.margins(x=.12, y=.10)
    pareto.grid(axis="y")
    pareto.legend(fontsize=8)
    title(pareto, "(a) 15 file formats · 18 full datasets")

    pooled = granularity[granularity.dataset.eq("All")]
    cold = granularity[granularity.suite.eq("Query") & granularity.regime.eq("Cold file")]
    colors = {"M2S-CR": BLACK, "M2S-Uni": SKY, "M2S-Star-ZM": GREEN,
              "Parquet-Zstd-Dict": BLUE, "Parquet-Zstd-Plain": ORANGE, "Parquet-BSS-Zstd": PINK}
    for fmt, color in colors.items():
        rows = pooled[pooled.format.eq(fmt)].sort_values("chunk_size")
        line = "--" if fmt.startswith("Parquet") else "-"
        ratios.plot(rows.chunk_size, rows.pooled_cr, marker="o", color=color, label=fmt,
                    linewidth=2.3 if fmt == "M2S-CR" else 1.25,
                    linestyle=":" if fmt == "M2S-Star-ZM" else line)
        for ax, query in ((q3, "Q3 Projection 1%"), (q5, "Q5 Filter-SUM")):
            sample = cold[cold.format.eq(fmt) & cold["query"].eq(query)]
            if len(sample):
                latency = sample.groupby("chunk_size").p50_ms.median()
                ax.plot(latency.index, latency, "o" + line, color=color)
    for ax in (ratios, q3, q5):
        ax.set(xscale="log", xlabel="Rows per chunk or row group")
        lengths = sorted(pooled.chunk_size.unique())
        ax.set_xticks(lengths, [f"{n // 1024}K" for n in lengths])
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.grid(axis="y")
    ratios.set_ylabel("Pooled compression ratio (×)")
    ratios.legend(fontsize=8, ncol=2)
    q3.set(ylabel="Median cold P50 (ms)", yscale="log")
    q5.set(yscale="log")
    title(ratios, "(b) Matched granularity sweep")
    title(q3, "Q3 · 1% projection")
    title(q5, "Q5 · Filter-SUM")
    save(fig, output, "fig11_fullscale_and_file_formats.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=RESULTS)
    parser.add_argument("--only", type=int, choices=range(1, 12), nargs="+")
    args = parser.parse_args()
    results = args.results_dir
    output = results / "figures"
    output.mkdir(parents=True, exist_ok=True)
    figures = {
        1: (fig1, ("benchmark_summary.csv",)),
        2: (fig2, ("benchmark_summary.csv", "ablation_summary.csv")),
        3: (fig3, ("ablation_summary.csv", "tree_depth_summary.csv")),
        4: (fig4, ("dynamic_trace_chunks.csv",)),
        5: (fig5, ("query_memory_summary.csv",)),
        6: (fig6, ("precision_sensitivity_summary.csv",)),
        7: (fig7, ("univariate_sanity_summary.csv", "group_lodo_granularity_summary.csv")),
        8: (fig8, ("queries_q1_q7_summary.csv", "multicore_scaling_summary.csv")),
        9: (fig9, ("dynamic_controlled_phases.csv", "dynamic_controlled_summary.csv",
                   "high_precision_path_b_summary.csv")),
        10: (fig10, ("storage_query_tradeoff_summary.csv", "storage_query_random_q5.csv",
                     "causal_ablations_summary.csv")),
        11: (fig11, ("file_formats_method_summary.csv", "granularity_tradeoff_summary.csv")),
    }
    for number in args.only or figures:
        plot, files = figures[number]
        source_digests.clear()
        source_digests.update({name: sha256((results / name).read_bytes()).hexdigest() for name in files})
        plot(*(pd.read_csv(results / name) for name in files), output)


if __name__ == "__main__":
    main()
