"""Render the expanded paper benchmark as PNG and vector PDF."""

from hashlib import sha256
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import ScalarFormatter
import numpy as np

from m2s_compress.datasets import PAPER_SUITE_DATASETS

BAR_METHODS = (
    "M2S-CR", "M2S-CR-64K", "FastLanes-1K", "FastLanes-64K",
    "Parquet-Zstd-Dict-64K", "ALP", "Camel-Lossless", "ndzip-2D",
)
LABELS = ("MLB", "Arade", "Medicare1", "CMSprovider", "CommonGov.",
          "Household", "MetroPT-3", "Gas Dynamic")
COLORS = ("#184987", "#5692ce", "#b44c0c", "#ee9e4c",
          "#765593", "#5e6774", "#a2385e", "#22816f")


def style(method):
    if method.startswith("M2S"):
        return "#184987", "o"
    if method.startswith("FastLanes"):
        return "#b44c0c", "^"
    if method.startswith("Parquet"):
        return "#765593", "s"
    if method.startswith("ndzip"):
        return "#22816f", "D"
    if method.startswith("Camel"):
        return "#a2385e", "P"
    return "#5e6774", "o"


def plot(output, summary, aggregates):
    matplotlib.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
        "axes.spines.right": False, "axes.labelcolor": "#172337", "text.color": "#172337",
        "axes.titleweight": "bold", "pdf.fonttype": 42, "savefig.facecolor": "white",
    })
    overall = [row for row in aggregates if row["cohort"] == "all"]
    fig, (pareto, bars) = plt.subplots(1, 2, figsize=(14.0, 6.2),
                                     gridspec_kw={"width_ratios": (0.96, 1.32)})
    fig.subplots_adjust(left=.065, right=.987, top=.91, bottom=.35, wspace=.24)
    rank = sorted(overall, key=lambda row: row["pooled_encode_mbs"], reverse=True)
    frontier = []
    for row in rank:
        if not frontier or row["pooled_cr"] > frontier[-1]["pooled_cr"]:
            frontier.append(row)
    pareto.plot([row["pooled_encode_mbs"] for row in frontier],
                [row["pooled_cr"] for row in frontier], color="#8994a2",
                ls="--", lw=1.1, zorder=1)
    pareto.set_xscale("log")
    pareto.set_yscale("log")
    pareto.yaxis.set_major_formatter(ScalarFormatter())
    handles = []
    points = []
    for index, row in enumerate(overall, 1):
        name = row["method"]
        color, marker = style(name)
        x, y = row["pooled_encode_mbs"], row["pooled_cr"]
        pareto.scatter(x, y, marker=marker, color=color, edgecolor="white", linewidth=.5,
                       s=41, zorder=3)
        points.append((index, x, y, color))
        handles.append(Line2D([], [], color=color, marker=marker, ls="", markersize=5,
                              label=f"{index}. {name}"))
    pareto.set_title(f"(a) Pooled Pareto · {overall[0]['datasets']} datasets · {overall[0]['raw_bytes'] / 1e9:.2f} GB",
                     loc="left", pad=12)
    pareto.set_xlabel("Pooled encode throughput (MB/s, log scale)")
    pareto.set_ylabel("Pooled compression ratio (log scale)")
    pareto.margins(x=.13, y=.16)

    cr = {(row["dataset"], row["method"]): row["compression_ratio"] for row in summary}
    positions = np.arange(len(LABELS))
    width = 0.105
    for index, (name, color) in enumerate(zip(BAR_METHODS, COLORS)):
        scores = [cr[dataset, name] for dataset in PAPER_SUITE_DATASETS]
        bars.bar(positions + (index - 3.5) * width, np.array(scores) - 1, width,
                 bottom=1, color=color, label=name)
    bars.set_yscale("log")
    bars.yaxis.set_major_formatter(ScalarFormatter())
    bars.axhline(1, lw=.7, color="#8994a2")
    bars.set_xticks(positions, LABELS, rotation=25, ha="right", rotation_mode="anchor")
    bars.set_ylabel("Compression ratio (log scale)")
    bars.set_title("(b) PublicBI and large UCI datasets", loc="left", pad=12)
    for axis in (pareto, bars):
        axis.set_axisbelow(True)
        axis.grid(axis="y", color="#dbe2ea", lw=.6)
    pareto.legend(handles=handles, ncol=3, frameon=False, loc="upper left",
                  bbox_to_anchor=(-.016, -.22), fontsize=7.1, columnspacing=.85,
                  handletextpad=.35, handlelength=1)
    bars.legend(ncol=3, frameon=False, loc="upper left", bbox_to_anchor=(-.015, -.27),
                fontsize=8, columnspacing=1.0, handlelength=1.1)

    # Put point numbers in nearby unoccupied display positions at the export size.
    fig.canvas.draw()
    coordinates = [pareto.transData.transform((x, y)) for _, x, y, _ in points]
    placed = []
    for (index, x, y, color), (px, py) in zip(points, coordinates):
        for dx, dy in ((7, 5), (7, -8), (-13, 6), (-13, -8), (7, 15), (-13, 15),
                       (17, 1), (7, -18), (-22, 1), (17, 15), (-22, 15), (17, -13),
                       (25, 8), (-25, 8), (0, 26), (0, -24)):
            tx, ty = px + dx * fig.dpi / 72, py + dy * fig.dpi / 72
            if (all(abs(tx - ux) > 12 or abs(ty - uy) > 10 for ux, uy in placed) and
                all(abs(tx - ux) > 9 or abs(ty - uy) > 8 for ux, uy in coordinates)):
                break
        placed.append((tx, ty))
        pareto.annotate(str(index), (x, y), xytext=(dx, dy), textcoords="offset points",
                        ha="center", va="center", fontsize=6.8, color=color,
                        arrowprops={"arrowstyle": "-", "color": color, "lw": .35, "alpha": .55},
                        zorder=4)
    figures = output / "figures"
    (figures / "pdf").mkdir(parents=True, exist_ok=True)
    sources = ("paper_baselines_expanded_summary.csv", "paper_baselines_expanded_method_summary.csv")
    provenance = {name: sha256((output / name).read_bytes()).hexdigest() for name in sources}
    fig.savefig(figures / "fig12_expanded_26datasets_paper_baselines.png", dpi=300,
                metadata={"BenchmarkSources": json.dumps(provenance, sort_keys=True)})
    fig.savefig(figures / "pdf" / "fig_expanded_26datasets.pdf")
    plt.close(fig)
