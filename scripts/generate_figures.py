#!/usr/bin/env python3
"""Render the six M2S publication figures from benchmark CSVs."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import NullFormatter, PercentFormatter
import numpy as np
import pandas as pd

from codec_families import UNIVARIATE_FAMILIES

RESULTS = Path(__file__).resolve().parents[1] / "results"
BLUE, ORANGE, GREEN, PINK, SKY, VERMILION, BLACK = (
    "#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#253047",
)
COLORS = (BLUE, ORANGE, GREEN, PINK, SKY, VERMILION, BLACK)
GRID = "#dfe5ed"
CR_METHODS = ("gorilla", "chimp", "chimp128", "patas", "elf", "alp", "fpzip",
              "zstd", "lz4", "shuffle_zstd", "shuffle_lz4", "delta_shuffle_zstd",
              "C3-Static-MCC", "M2S-CR")
CR_COLORS = (BLUE, "#59439b", ORANGE, SKY, GREEN, PINK, VERMILION,
             "#50799b", "#849541", "#6fa5bb", "#b7a446", "#486f65", "#8894a5", BLACK)
ABLATIONS = ("M2S-Uni-Router", "C3-Static-MCC", "M2S-MV-Fixed-ALP",
             "M2S-MV-Fixed-ShuffleZstd", "M2S-MV-NoFallback", "M2S-Full-CR")
ABLATION_DATA = ("ETTh1", "AppliancesEnergy", "AirQualityUCI", "JenaClimate",
                 "Weather", "Electricity", "Traffic", "SyntheticDrift")
DYNAMIC = "M2S-Dynamic-LinUCB"
PROFILES = (1, 10, 100)
FAMILY_LABELS = {"alp": "ALP", "xor": "XOR", "fpzip": "FPzip",
                 "zstd": "Zstd family", "lz4": "LZ4 family"}
FAMILY_COLORS = dict(zip(FAMILY_LABELS, (BLUE, ORANGE, SKY, GREEN, PINK), strict=True))
FAMILIES = {"MV residual": ("mv_a", "mv_b"),
            **{FAMILY_LABELS[key]: members for key, members in UNIVARIATE_FAMILIES.items()}}

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 300, "font.family": "DejaVu Sans",
    "font.size": 10, "text.color": BLACK, "axes.labelcolor": BLACK,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.spines.top": False,
    "axes.spines.right": False, "axes.edgecolor": "#a0adbd", "axes.axisbelow": True,
    "xtick.color": BLACK, "ytick.color": BLACK, "grid.color": GRID,
    "grid.linewidth": .7, "legend.frameon": False,
})


def title(ax, text):
    ax.set_title(text, loc="left", pad=12)


def save(fig, output, filename):
    fig.savefig(output / filename, dpi=300, facecolor="white")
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
    title(ax, "Compression ratio across 15 datasets")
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
    save(fig, output, "fig1_cr_15datasets.png")


def fig2(benchmark, output):
    all_methods = list(benchmark["method"].unique())
    baselines = [method for method in all_methods
                 if not method.startswith(("M2S-", "AdaEdge-MAB-"))]
    methods = [*baselines, "M2S-CR", "M2S-E2E-100Mbps"]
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
        subset["latency"] = subset["encode_wall_s"] + subset["compressed_bytes"] / (125_000 * bandwidth)
        subset["relative"] = subset["latency"] / subset.groupby("dataset")["latency"].transform("min")
        normalized[bandwidth] = subset.groupby("method")["relative"].mean()
    matrix = pd.DataFrame(normalized).loc[all_methods]
    image = heat.imshow(matrix, cmap="Blues", aspect="auto", vmin=1.)
    midpoint = (1 + matrix.to_numpy().max()) / 2
    for (i, j), value in np.ndenumerate(matrix.to_numpy()):
        heat.text(j, i, f"{value:.2f}×", ha="center", va="center",
                  color="white" if value > midpoint else BLACK, fontsize=9)
    heat.set_xticks(range(len(PROFILES)), [f"{rate} Mbps" for rate in PROFILES])
    heat.set_yticks(range(len(matrix)), matrix.index)
    heat.tick_params(length=0, pad=7)
    title(heat, "b  Mean normalized E2E latency")
    heat.set_xlabel("Uplink profile · 1× is fastest per dataset")
    fig.colorbar(image, ax=heat, shrink=.82, pad=.04, label="Latency relative to fastest (×)")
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
    for name, color in zip(datasets, (BLUE, GREEN, ORANGE, VERMILION, BLACK), strict=True):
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
        (DYNAMIC, BLUE, "-"), ("AdaEdge-MAB", VERMILION, "--"),
        ("BtrBlocks-Sampler", ORANGE, "-."), ("IoTDB-StaticTree", PINK, ":"),
        ("C3-Static-MCC", BLACK, "--"), ("zstd", GREEN, "-."), ("fpzip", SKY, "-"),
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
    curves = ("M2S-CR", "alp", "elf", "chimp128", "patas", "fpzip", "zstd", "C3-Static-MCC")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=RESULTS)
    args = parser.parse_args()
    results = args.results_dir
    output = results / "figures"
    output.mkdir(parents=True, exist_ok=True)
    benchmark = pd.read_csv(results / "benchmark_summary.csv")
    fig1(benchmark, output)
    fig2(benchmark, output)
    fig3(pd.read_csv(results / "ablation_summary.csv"),
         pd.read_csv(results / "tree_depth_summary.csv"), output)
    fig4(pd.read_csv(results / "dynamic_trace_chunks.csv"), output)
    fig5(pd.read_csv(results / "query_memory_summary.csv"), output)
    fig6(pd.read_csv(results / "precision_sensitivity_summary.csv"), output)


if __name__ == "__main__":
    main()
