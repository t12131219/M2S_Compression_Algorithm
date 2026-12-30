# M2S-Compress

**Multivariate Correlation-Aware & Streaming Adaptive Lossless Floating-Point Time-Series Compression**

A pure-CPU (C++17 / AVX2 + Python, compiled with `-fno-fast-math -ffp-contract=off`), strictly **IEEE-754 `uint64` bit-exact lossless** research and benchmarking framework for streaming multivariate floating-point time-series compression with bounded single-column decoding depth.

## Native Upstream Alignment & Verification Status

All **12 canonical codecs** wrap official upstream C/C++ implementations (or a 1:1 C++17 port for Java-only VLDB'23 Elf) with **zero decode-and-compare inside timed encode paths**:
- **Official `cwida/ALP` (SIGMOD'24)**: `alp` (full `(exp, factor)` two-level sampling + `ALP_RD` + single-value `-0.0`/`NaN`/`Inf` exception patching; ~1.5 GB/s mean decode across 15 datasets).
- **Official DuckDB / SIGMOD'24 ALP Reproducibility Kernels**: `gorilla`, `chimp`, `chimp128`, `patas` (`third_party/ALP/publication/source_code/include/`).
- **1:1 C++17 Port of `Spatio-Temporal-Lab/elf` (VLDB'23)**: `elf` (`Elf64Utils` $O(1)$ lookup tables + `ElfXORCompressor` Algorithm 3/4).
- **Official `LLNL/fpzip` (IEEE TVCG'06)**: `fpzip` (`third_party/fpzip/`).
- **Official C Libraries**: `zstd`, `lz4`, `shuffle_zstd`, `shuffle_lz4`, `delta_shuffle_zstd`.

Verification: **449/449 pytest lossless unit tests passed**, plus **100% IEEE-754 `uint64` bit-exact verification** across all 330 primary benchmark runs (+75 ablations), 20 tree-depth runs, 121 selective column queries, 4,800 dynamic-trace method–chunk pairs, and 90 precision-sweep runs.

## Post-Alignment Results Summary (15 Datasets)

1. **15-Dataset Compression & E2E Latency ([report.md](results/report.md) · [alignment_audit_report.md](results/alignment_audit_report.md))**:
   - **M2S-CR**: **`4.341×` macro-mean CR** (**`5.233×` pooled CR**, `16.90` mean bpv) and **`1.09× / 1.11× / 1.24×`** mean normalized E2E latency (`M2S-E2E`: **`1.09× / 1.10× / 1.21×`**) across `1 / 10 / 100 Mbps`, outperforming every official univariate baseline: `Zstd` (`3.534×`), `ALP` (`3.345×`), `Elf` (`3.032×`), `Delta+Shuffle+Zstd` (`2.589×`), `Chimp128` (`2.323×`), `Patas` (`2.020×`), `Gorilla` (`1.782×`), `FPZIP` (`1.518×`), and `C3-Static-MCC` (`3.415×`).
   - Outperforms `BtrBlocks-Sampler` (`4.171×` CR, `1.15×/1.18×/1.49×` E2E) and `AdaEdge-MAB` (`3.157×` CR, `1.56×/1.55×/1.50×` E2E) across all bandwidths.
   - Note: `IoTDB-StaticTree` (offline decision tree over M2S's MV star forest) reaches `4.466×` macro-mean CR (`5.115×` pooled CR) on the static LODO split; see [docs/astra_review_report.md](docs/astra_review_report.md) for the Group-LODO analysis and router exploration/forgetting roadmap.
2. **Tree-Depth Pareto ($D=1$ Star vs $D=2, 3, \infty$ MST, [tree_depth_report.md](results/tree_depth_report.md))**:
   - Every chunk guarantees **at most $D+1$ decoded column payloads per single-column query** ($\le 2$ for $D=1$ Star).
   - `Electricity (321 ch)`: $D=1$ (`5.969×` CR, **Max RAF 2.00×**) vs $D=\infty$ (`6.108×` CR, **Max RAF 26.50×**).
   - `Traffic (862 ch)`: $D=1$ (`5.380×` CR, **Max RAF 2.00×**) vs $D=\infty$ (`5.686×` CR, **Max RAF 38.50×**).
3. **Decimal Precision Sensitivity ($\beta \in [1, 16]$, [precision_sensitivity_report.md](results/precision_sensitivity_report.md))**:
   - Path A handles `85.9%–87.5%` of channel frames for $\beta \in [1, 14]$, outperforming all univariate codecs across $\beta \in [2, 14]$ (from **+4.3%** at $\beta=14$ up to **2.25×** at $\beta=2$).
   - At unrounded `binary64` ($\beta=16^*$), M2S automatically shifts to **Path B (`67.97%`) + Univariate (`32.03%`)** (`1.387×`), avoiding `C3-Static-MCC`'s collapse (`1.122×`).
4. **5-Phase Dynamic Bandwidth + Domain Drift ([dynamic_trace_report.md](results/dynamic_trace_report.md))**:
   - Across 4,800 verified method–chunk pairs (`0.5 → 10 → 200 → 1 → 150 Mbps`), `M2S-Dynamic-LinUCB` achieves **`6.453 ms/chunk`** mean E2E regret on `MixedDomain` (vs `M2S-Static-CR` `6.018`, `BtrBlocks-Sampler` `12.69`, `Zstd` `15.42`, `IoTDB-StaticTree` `24.10`, `AdaEdge-MAB` `59.49`, `C3-Static-MCC` `109.76`, `FPZIP` `148.10 ms/chunk`).

## Repository Layout

```text
m2s-compress/
├── README.md
├── pyproject.toml
├── .gitignore
├── configs/benchmark_config.yaml
├── docs/
│   ├── research_proposal.md
│   └── astra_review_report.md
├── src/m2s_compress/
│   ├── codecs/native/           # C++17 native wrappers, MV Path-A/B & AVX2 sketch/forest
│   ├── multivariate/            # Correlation forest & exact residual transform
│   ├── router/                  # Sketch features, LinUCB & baseline routers
│   ├── pipeline.py              # M2SCompressor framing & selective column decode
│   └── datasets.py              # 15-dataset loaders & SyntheticDrift generator
├── scripts/
│   ├── fetch_third_party.sh     # Clone ALP, fpzip, elf, chimp into third_party/
│   ├── download_datasets.py     # Download public CSV datasets into data/raw/
│   ├── run_benchmark.py         # Full 15-dataset benchmark & ablations
│   ├── eval_tree_depth.py       # Tree-depth Pareto (D=1, 2, 3, inf)
│   ├── eval_query_and_memory.py # Selective single-column query & memory eval
│   ├── eval_dynamic_bandwidth.py# 5-phase dynamic bandwidth & drift trace
│   ├── eval_precision_sensitivity.py
│   ├── generate_alignment_audit.py
│   └── generate_figures.py      # 6 publication-ready 300 DPI PNGs
├── tests/test_lossless.py       # 449 strict IEEE-754 uint64 bit-exact tests
└── results/                     # CSVs, Markdown reports & 6 figures (300 DPI)
```

> **Note on heavy external assets**: `data/` and `third_party/` are intentionally listed in `.gitignore` so the repository stays lightweight (~4.5 MB) and clean for `git push`. On a fresh clone, run `scripts/fetch_third_party.sh` and `scripts/download_datasets.py` before compiling.

## Quickstart (`compress` Conda Environment)

```bash
# 1. Fetch upstream C++ repos (ALP, fpzip, elf, chimp) if third_party/ is absent
bash scripts/fetch_third_party.sh

# 2. Build native C++17/AVX2 codec library
make -C src/m2s_compress/codecs/native clean && make -C src/m2s_compress/codecs/native

# 3. Run all 449 strict bit-exact lossless tests
conda run -n compress pytest -v

# 4. Run benchmarks & regenerate all 6 figures
conda run -n compress env PYTHONPATH=src python scripts/run_benchmark.py
conda run -n compress env PYTHONPATH=src python scripts/eval_tree_depth.py
conda run -n compress env PYTHONPATH=src python scripts/eval_query_and_memory.py
conda run -n compress env PYTHONPATH=src python scripts/eval_dynamic_bandwidth.py
conda run -n compress env PYTHONPATH=src python scripts/eval_precision_sensitivity.py
conda run -n compress env PYTHONPATH=src python scripts/generate_alignment_audit.py
conda run -n compress env PYTHONPATH=src python scripts/generate_figures.py
```
