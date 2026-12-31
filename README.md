# M2S-Compress

**Multivariate Correlation-Aware & Streaming Adaptive Lossless Floating-Point Time-Series Compression**

A pure-CPU (C++17 / AVX2 + Python, compiled with `-fno-fast-math -ffp-contract=off`), strictly **IEEE-754 `uint64` bit-exact lossless** research and benchmarking framework for streaming multivariate floating-point time-series compression with bounded single-column decoding depth (`<= D + 1` column payloads per chunk) and an **$O(1)$ Column Offset Directory** (`M2S\x04`).

## Native Upstream Alignment & Verification Status

All **12 canonical codecs** run natively in C/C++ with **zero decode-and-compare inside timed encode paths**:
- **Official `cwida/ALP` (SIGMOD'24)**: `alp` (full `(exp, factor)` two-level sampling + `ALP_RD` + single-value `-0.0`/`NaN`/`Inf` exception patching).
- **Official DuckDB / SIGMOD'24 ALP Reproducibility Kernels**: `gorilla`, `chimp`, `chimp128`, `patas` (`third_party/ALP/publication/source_code/include/`).
- **1:1 C++17 Port of `Spatio-Temporal-Lab/elf` (VLDB'23)**: `elf` (`Elf64Utils` $O(1)$ lookup tables + `ElfXORCompressor` Algorithm 3/4).
- **Official `LLNL/fpzip` (IEEE TVCG'06)**: `fpzip` (`third_party/fpzip/`).
- **Official C Libraries (`libzstd.so.1`, `liblz4.so.1`)**: `zstd`, `lz4`, `shuffle_zstd`, `shuffle_lz4`, `delta_shuffle_zstd`.

Verification: **506/506 pytest lossless unit tests passed** (`2.58s`) + **1,000 randomized residual round trips** + **100% IEEE-754 `uint64` bit-exact verification** across all 15-dataset benchmark runs, ablations, tree-depth runs, selective queries (`Q1–Q7`), 1–16 thread multi-core scaling, $M=1$ univariate sanity checks (36 datasets), strict `Group-LODO` / granularity sweeps, controlled dynamic traces (`8,800` method–chunk pairs), authentic Argonne `SDRBench` native `float64` evaluations (`2,112` chunks), and precision sweeps (`β = 1..16`).

## Headline Results (All 6 Roadmap Steps Complete)

1. **15-Dataset Compression & Throughput ([sprint_batch_2.md](results/sprint_batch_2.md) · [report.md](results/report.md))**:
   - **M2S-CR (`M2S-ColumnCache` + C++17 Native Chunk Engine + Spatio-Temporal Path B)**:
     - **`4.811×`–`4.814×` Macro CR** | **`5.862×` Pooled CR** (improved from `5.846×` post-Step-6) | **`15.85` Mean bpv**
     - **`211–223 MB/s` Mean Encode Throughput** | **`1,295 MB/s` (`1.30 GB/s`) Mean Decode Throughput**
     - **Native C++ routing latency**: **`0.223 μs/column`** (112× faster than Python per-column routing)
   - **#1 Mean Normalized E2E Latency across ALL 3 uplink profiles**: **`1.04×` (1 Mbps), `1.05×` (10 Mbps), `1.15×–1.17×` (100 Mbps)** — outperforming `OfflineTree-Standard-LODO` (`4.70×` CR), `Sample-and-Select` (`4.34×`), `AdaEdge-inspired UCB` (`3.29×`), `Static-CrossColumn-ALP` (`C3-Static-MCC`), `Zstd` (`3.52×`), and `ALP` (`3.35×`).
   - Standout multivariate datasets: **`JenaClimate` `7.407×`** (vs ALP `5.565×`, Zstd `3.243×`), **`Traffic (862 ch)` `6.141×`** (vs ALP `5.013×`, Zstd `2.170×`), **`ElectricityLD (370 ch)` `7.376×`** (matching Zstd `7.363×`).
   - Negative-gain MV edges slashed from `29.7%` → **`5.06%`** via gain-driven star forest + multi-mode residual backend (`FOR`, `128-MiniBlock-FOR`, `Delta+MiniBlock-FOR`, `[Delta+] Byte-Shuffle+Zstd`).
2. **Strict `Group-LODO`, Data Hygiene & 3-Tier Granularity ([group_lodo_granularity_report.md](results/group_lodo_granularity_report.md) · [fig7](results/figures/fig7_univariate_and_group_lodo.png))**:
   - Under strict family-level generalization, `OfflineTree-Family-GroupLODO` drops to **`4.253×` Macro / `4.867×` Pooled CR** (0/15 wins) and `OfflineTree-Balanced-GroupLODO` achieves **`4.418×` / `5.075×`** (`153.8 MB/s`), while **`M2S-CR` achieves `4.814×` / `5.846×`** (`215.5 MB/s`) — **+9.0% Macro CR, +15.2% Pooled CR, and +40% faster encode**.
   - Chunk-size sweep ($N \in \{256, 512, 1024, 2048, 4096\}$): `M2S-CR` peaks at **`N=2048`** with **`5.057×` Macro CR / `6.186×` Pooled CR (`15.29` bpv) at `291.2 MB/s` encode**, outperforming even full-column unchunked **`Zstd-Native-Bulk` (`4.370×` / `4.485×`)** and **`ALP-Native-Bulk` (`3.269×` / `3.489×`)**.
   - Clean-data hygiene: `AppliancesEnergy-NoDup` (dropping duplicate `rv2 == rv1`) achieves `3.038×` (`316.6 MB/s`, `0%` MV edges); `ElectricityLD-Active` (skipping zero-heavy prefix) achieves `3.079×` while `C3-Static-MCC` collapses to `1.403×`.
3. **Standard $M=1$ Chimp/Elf/ALP Univariate Sanity-Check ([univariate_sanity_report.md](results/univariate_sanity_report.md) · [fig7](results/figures/fig7_univariate_and_group_lodo.png))**:
   - Verified 100% bit-exact (`mv_edge_activation_ratio == 0.0`) on all **36** standard univariate datasets (`5` full 1-MB ALP Row-Groups + `31` Chimp/Elf/ALP sample datasets): `M2S-CR` tracks `Best-Fixed-Univariate` closely (`city_temperature` `10.78` vs `10.83` bpv; `gov26` `0.84` vs `0.60`; `nyc29` `30.28` vs `28.89`; `bitcoin` `39.34` vs `37.47`; Suite-2 31-dataset mean `22.92` vs `ALP 22.42` / `Elf 23.43` / `Zstd 25.56` / `Chimp128 29.21` bpv).
4. **Operator-Level Queries (`Q1–Q7`), `cycles/tuple` & 1–16 Thread Multi-Core Scaling ([queries_and_multicore_report.md](results/queries_and_multicore_report.md) · [fig8](results/figures/fig8_queries_and_multicore.png))**:
   - Native C++17 query operators (`query_ops.hpp`) over `M2S\x04`'s $O(1)$ Column Offset Directory with calibrated `__rdtsc` hardware cycle counting (`2.461 GHz` TSC on Intel i7-14650HX):
     - **Bounded Star vs Unbounded MST worst-leaf depth**: `JenaClimate` `0 vs 8`, `Weather` `0 vs 7`, `Electricity` `0 vs 19`, `Traffic` `1 vs 36`. On 862-ch `Traffic`, `M2S-Star` sustains **`0.774–1.394 GB/s` (`14.1–25.4 cycles/tuple`)** across `Q2a/Q2b/Q2c/Q3(1%)/Q4b/Q5/Q6b`, whereas `M2S-MST` degrades **6.1×–12.0×** (`0.059–0.176 GB/s`, `111.7–335.9 cycles/tuple`).
     - **`Q5` Range-Filtered `SUM`**: skips **`61.1%–73.1%` of chunks** completely at ~10% selectivity across all 4 datasets.
     - **`Q7` Shared-Anchor Reuse**: boosts `Traffic M2S-MST` by **`6.09×–6.68×`** (`9,623` vs `71,678` decoded column frames) and `Electricity M2S-MST` by **`2.84×–2.94×`**, while `M2S-Star` stays fast with or without reuse (`1.04×–1.10×`).
     - **Zero-GIL Native `std::thread` Multi-Core Scaling (1 → 16 threads)**:
       - `JenaClimate` (100 MB): `M2S-CR` reaches **`2.864 GB/s` encode (`11.62×`)**, **`11.407 GB/s` decode (`7.74×`)**, **`13.086 GB/s` full SUM (`7.84×`)**.
       - `Electricity` (101 MB): `M2S-CR` reaches **`0.538 GB/s` encode (`7.80×`)**, **`6.505 GB/s` decode (`8.41×`)**, **`7.587 GB/s` full SUM (`9.12×`)**.
       - `Traffic` (113 MB): `M2S-CR` reaches **`3.852 GB/s` decode (`9.55×`)**, **`4.234 GB/s` full SUM (`9.59×`)**.
5. **Decoupled Dual-Predictor + Chunk-Level MV Bypass & Controlled Dynamic Traces ([dynamic_controlled_report.md](results/dynamic_controlled_report.md) · [fig9](results/figures/fig9_dynamic_bypass_and_path_b.png))**:
   - Decoupled $(\hat{s}_a(x), \hat{t}_a(x))$ predictors with non-saturating bandwidth repricing plus a chunk-level dual-cost MV bypass gate (accounting for graph-build and residual self-overhead):
     - **Trace A (Bandwidth Ladder `1 → 10 → 100 → 500 → 1000 → 5 → 500 → 1 Mbps`)**: **`M2S-Dynamic-DualCost` achieves `1.058×` vs oracle** (beating `M2S-Dynamic-NoBypass` `1.367×` and `M2S-Static-CR` `1.461×`). On 862-ch `Traffic`, MV Bypass delivers **`2.48×`–`2.53×` E2E speedup** (`2.86×`–`3.25×` encode speedup, `90%–95%` bypass) at 500–1000 Mbps and automatically re-enables MV at 1–5 Mbps; on 321-ch `Electricity`, **`1.38×`–`1.65×` E2E speedup** at 500–1000 Mbps.
     - **All Controlled Traces Combined (Trace A + Trace B at 2/50/500 Mbps + Trace C Unsynchronized Dual Drift)**: **`M2S-Dynamic-DualCost` ranks #1 at `1.083×` vs oracle** (vs `NoBypass` `1.195×`, `Static-CR` `1.249×`, `OfflineTree-GroupLODO` `1.414×`, `AdaEdge-inspired UCB` `1.676×`, `Sample-and-Select` `1.742×`).
     - **Documented operating boundary**: at low bandwidths (`<= 10 Mbps`, including the low-bandwidth-dominated 5-phase trace in [dynamic_trace_report.md](results/dynamic_trace_report.md)) wire time dominates (`>95%` of E2E), so `Static-CR` already sits near the optimum (`Trace B 2 Mbps`: both `1.096×`), whereas `Dynamic-DualCost + MV Bypass` unlocks large gains on medium/wide streams at `>= 100–1000 Mbps`.
6. **Real High-Precision `SDRBench` Native `float64` Path B Validation & Precision Sweep ([high_precision_path_b_report.md](results/high_precision_path_b_report.md) · [precision_sensitivity_report.md](results/precision_sensitivity_report.md) · [fig6](results/figures/fig6_precision_sensitivity.png) · [fig9](results/figures/fig9_dynamic_bypass_and_path_b.png))**:
   - Spatio-Temporal Path B (Modes 0–4: `FOR`, `MiniBlock-FOR`, `Delta+MiniBlock-FOR`, `Byte-Shuffle+Zstd`, and `2D Spatio-Temporal Delta+Byte-Shuffle+Zstd`) validated on **4 authentic Argonne National Lab `SDRBench` native IEEE-754 `float64` datasets** (`2,112` chunks, 100% bit-exact):
     - `SDRBench-S3D-11ch` (`fit=0.091`): **`1.438×`** (**48.9% Path B**), `936 MB/s` decode (vs `FPZIP` `1.458×` @ `96 MB/s`, `ALP` `1.157×`, `Chimp128` `1.326×`, `Zstd` `1.187×`).
     - `SDRBench-Miranda-16ch` (`fit=0.142`): **`1.185×`** (**82.8% Path B**), `912 MB/s` decode (vs `FPZIP` `1.211×` @ `87 MB/s`, `Delta-Shuffle-Zstd` `1.171×`, `Chimp128` `1.148×`, `ALP` `1.132×`).
     - `SDRBench-Miranda-7ch` (`fit=0.100`): **`1.134×`** (**28.6% Path B**), `879 MB/s` decode; `SDRBench-XGC-dpot-64ch`: **`1.087×`** (**54.3% Path B**), `1,062 MB/s` decode.
     - **4-Dataset Aggregate**: `M2S-CR` achieves **`1.211×` Macro / `1.190×` Pooled CR** at **`180 MB/s` encode / `947 MB/s` decode** — outperforming `ALP` (`1.125×`), `Chimp128` (`1.167×`), `Zstd` (`1.079×`), and reaching **97.2% of `FPZIP`'s CR (`1.246×`) at `11.0×` faster decode (`947` vs `86 MB/s`)** with $O(1)$ bounded single-column access.
   - **Decimal Precision Sweep (`β = 1..16`, `CoupledSensors`)**: at unrounded binary64 (`β = 16`), Path B activates on **`79.69%`** of channel frames and achieves **`1.412×` CR**, outperforming `FPZIP` (`1.408×`), `Chimp128` (`1.340×`), `ALP` (`1.248×`), and `Zstd` (`1.086×`).
7. **Selective Query Speedup, Streaming Memory & Tree-Depth Pareto**:
   - Whole-column selective scan speedups vs full-stream decode: **`690.3×`** on 862-ch `Traffic` (`0.27%` bytes read), **`368.0×`** on `Electricity`, **`243.8×`** on `ElectricityLD`; traced streaming memory **`16.0–17.8 KB/channel`** ([query_memory_report.md](results/query_memory_report.md)).
   - Tree-depth Pareto ([tree_depth_report.md](results/tree_depth_report.md)): $D=1$ Star caps decoded column payloads per chunk at `<= 2` while retaining >96% of unbounded MST compression ratio.

## Quickstart (`compress` Conda Environment)

```bash
# 1. Fetch upstream C++ repos (ALP, fpzip, elf, chimp) if third_party/ is absent
bash scripts/fetch_third_party.sh

# 2. Build native C++17/AVX2 codec, chunk engine & parallel query library
make -C src/m2s_compress/codecs/native clean && make -C src/m2s_compress/codecs/native

# 3. Run all 506 strict bit-exact lossless tests
conda run -n compress pytest -v

# 4. Run benchmarks & regenerate all 9 publication figures (fig1–fig9)
conda run -n compress python scripts/benchmark_sprint_batch_1.py
conda run -n compress python scripts/run_benchmark.py
conda run -n compress python scripts/eval_univariate_sanity.py
conda run -n compress python scripts/eval_group_lodo_and_granularity.py
conda run -n compress python scripts/eval_queries_and_multicore.py
conda run -n compress python scripts/eval_dynamic_controlled.py
conda run -n compress python scripts/eval_high_precision_path_b.py
conda run -n compress python scripts/eval_tree_depth.py
conda run -n compress python scripts/eval_query_and_memory.py
conda run -n compress python scripts/eval_dynamic_bandwidth.py
conda run -n compress python scripts/eval_precision_sensitivity.py
conda run -n compress python scripts/generate_alignment_audit.py
conda run -n compress python scripts/generate_figures.py
```
