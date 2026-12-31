# M2S-Compress

**Multivariate Correlation-Aware & Streaming Adaptive Lossless Floating-Point Time-Series Compression**

A pure-CPU (C++17 / AVX2 + Python, compiled with `-fno-fast-math -ffp-contract=off`), strictly **IEEE-754 `uint64` bit-exact lossless** research and benchmarking framework for streaming multivariate floating-point time-series compression with bounded single-column decoding depth (`<= D + 1` column payloads per chunk) and an **$O(1)$ Column Offset Directory** (`M2S\x04`).

## Native Upstream Alignment & Verification Status

All **12 canonical codecs** run natively in C/C++ with **zero decode-and-compare inside timed encode paths**:
- **Official `cwida/ALP` (SIGMOD'24)**: `alp` (full `(exp, factor)` two-level sampling + `ALP_RD` + single-value `-0.0`/`NaN`/`Inf` exception patching).
- **Official DuckDB / SIGMOD'24 ALP Reproducibility Kernels**: `gorilla`, `chimp`, `chimp128`, `patas` (`third_party/ALP/publication/source_code/include/`).
- **C++17 implementation based on `Spatio-Temporal-Lab/elf` (VLDB'23)**: `elf` (`Elf64Utils` $O(1)$ lookup tables + `ElfXORCompressor` Algorithm 3/4).
- **Official `LLNL/fpzip` (IEEE TVCG'06)**: `fpzip` (`third_party/fpzip/`).
- **Official C Libraries (`libzstd.so.1`, `liblz4.so.1`)**: `zstd`, `lz4`, `shuffle_zstd`, `shuffle_lz4`, `delta_shuffle_zstd`.

Compression round trips compare IEEE-754 binary64 bit patterns. Query aggregation has a separate numerical verification contract.

## Headline results

<!-- wave3-results:start -->

### Main benchmark

The [benchmark report](results/report.md) covers 18 uncapped datasets (760.21 MB), with one warm-up and five timed repetitions per method in randomized order (seed 42). Static E2E takes the median of encode plus transmission time paired within each trial. The raw trials support per-dataset median throughput, IQR and encode P95. Macro metrics weight datasets equally. Pooled CR divides total raw bytes by total compressed bytes. Pooled encode divides total raw bytes by summed dataset median encode times.

M2S-CR achieved **4.4460× Macro CR**, **4.4556× Pooled CR**, **17.1056 mean bpv**, **183.38 MB/s equal-weight encode**, **184.01 MB/s pooled encode**, **940.19 MB/s equal-weight decode** and **749.50 MB/s pooled decode**. Native routing took **0.303 μs/routed-column** across univariate codec routes, excluding MV and Constant/RLE frames. Traffic encoded at **149.22 MB/s** with graph construction at **38.67%** of median encode time.

| Method | Execution path | Macro CR | Pooled CR | W/T/L vs M2S-CR |
| --- | --- | --- | --- | --- |
| OfflineTree-Standard-LODO | Python-Router | 4.3341 | 2.6115 | 7/1/10 |
| Sample-and-Select | Python-Router | 4.0409 | 3.7506 | 2/0/16 |
| AdaEdge-inspired UCB | Python-Router | 3.0480 | 2.7542 | 0/0/18 |
| Static-CrossColumn-ALP | Native-C++ | 3.6035 | 2.1237 | 5/0/13 |

| Uplink | Lowest mean normalized E2E | Mean normalized E2E |
| --- | --- | --- |
| 1 Mbps | M2S-E2E-1Mbps | 1.038× |
| 10 Mbps | M2S-E2E-1Mbps | 1.038× |
| 100 Mbps | M2S-E2E-100Mbps | 1.064× |

| Dataset | M2S-CR | ALP CR | Zstd CR |
| --- | --- | --- | --- |
| JenaClimate | 7.4198 | 5.5584 | 3.2075 |
| Traffic | 5.9163 | 4.8264 | 2.1017 |
| ElectricityLD | 4.3578 | 1.4449 | 4.3633 |
| UCIHydraulic | 6.3199 | 5.6819 | 4.0582 |
| UCIGasDrift | 2.6759 | 2.3071 | 1.0842 |
| UCIHARInertial | 2.1139 | 2.0656 | 1.0505 |

The [Sprint diagnostic](results/sprint_batch_2.md) found 900 negative-gain MV edges out of 25,768 (3.49%) against the native v4 oracle, wasting 316,338 bytes.

### Group holdout and native-bulk baselines

Group-LODO holds out one of 12 real-world source families or SyntheticDrift. The two air-quality sources are grouped separately as chemical sensors and urban monitoring. The native-bulk runs use all 18 uncapped inputs.

| Group-LODO method | Macro CR | Pooled CR | Overall firsts | Wins vs M2S-CR |
| --- | --- | --- | --- | --- |
| OfflineTree-Balanced-GroupLODO | 4.1313 | 2.7989 | 6 | 8 |
| OfflineTree-Family-GroupLODO | 4.0794 | 2.5942 | 4 | 8 |
| OfflineTree-Standard-LODO | 4.3341 | 2.6115 | 4 | 7 |

| Hygiene dataset | Method | CR | Encode MB/s | MV edge % |
| --- | --- | --- | --- | --- |
| AppliancesEnergy-NoDup | M2S-CR | 3.0381 | 308.67 | 0.00 |
| ElectricityLD-Active | M2S-CR | 3.0789 | 292.57 | 0.57 |
| ElectricityLD-Active | Static-CrossColumn-ALP | 1.4025 | 224.49 | 75.34 |

| ALP method | Tier | Macro CR | Pooled CR | Pooled encode MB/s | Pooled decode MB/s |
| --- | --- | --- | --- | --- | --- |
| ALP-Independent (N=1024) | Independent-Chunk | 3.2797 | 2.0115 | 199.73 | 1477.10 |
| ALP-Stateful | Stateful-Streaming | 3.1982 | 2.0015 | 246.86 | 1480.96 |
| ALP-Native-Bulk | Native-Bulk | 3.2218 | 2.0724 | 279.14 | 1466.94 |

Stateful ALP encode reached **1.236×** the independent tier's pooled throughput. Both use the same length-prefixed native ALP chunk stream and independently decodable payloads.

### Univariate sanity

| Suite | Method | Files | Mean raw-payload bpv | Mean same-framing bpv |
| --- | --- | --- | --- | --- |
| Suite1 | Best-Fixed-Univariate | 5 | 18.2618 | 18.4000 |
| Suite1 | M2S-CR | 5 | 20.4268 | 20.6150 |
| Suite1 | alp | 5 | 21.7967 | 21.9224 |
| Suite1 | chimp128 | 5 | 26.9516 | 27.0774 |
| Suite1 | elf | 5 | 20.7889 | 20.9146 |
| Suite1 | zstd | 5 | 22.6783 | 22.8822 |
| Suite2 | Best-Fixed-Univariate | 31 | 19.6941 | 19.9302 |
| Suite2 | M2S-CR | 31 | 22.5880 | 22.8692 |
| Suite2 | alp | 31 | 22.4340 | 22.6527 |
| Suite2 | chimp128 | 31 | 29.2235 | 29.4423 |
| Suite2 | elf | 31 | 23.4231 | 23.6419 |
| Suite2 | zstd | 31 | 25.5335 | 25.8291 |

Same-framing accounts for the M2S v4 stream header, chunk headers, directory and terminator. A single univariate chunk has 36 B of framing. Native root payloads can omit redundant row counts. Best-Fixed-Univariate selects the smallest fixed result per file from the complete canonical codec set.

### Selective queries and multicore

M2S-MST uses the unbounded forest (max_depth=0). M2S-DeepBounded uses max_depth=cols. __rdtsc() measures calibrated TSC ticks. SCAN, Point, Slice and Decode check verified_bit_exact via IEEE-754 uint64 comparison. SUM and FilterSUM check verified_numeric_exact with allclose(atol=1e-9, rtol=1e-11, equal_nan=True). Each inapplicable check is N/A.

| Query | M2S-Star GB/s · TSC ticks/value | M2S-MST GB/s · TSC ticks/value | M2S-DeepBounded GB/s · TSC ticks/value |
| --- | --- | --- | --- |
| Q1 | 0.814–1.71 · 11.8–24.8 | 0.649–1.43 · 14.1–31.9 | 0.681–1.57 · 12.8–30 |
| Q2 | 0.446–2.55 · 7.89–45.1 | 0.0309–1.16 · 17.3–670 | 0.0363–1.51 · 13.3–562 |
| Q3 | 0.831–1.68 · 12.1–24.9 | 0.125–1.13 · 17.9–166 | 0.104–1.27 · 16.4–197 |
| Q4 | 0.478–2.22 · 9.06–42.1 | 0.0407–1.34 · 15–509 | 0.047–1.5 · 13.5–435 |
| Q5 | 0.903–2.49 · 8.11–22.9 | 0.12–0.842 · 23.9–173 | 0.0283–1.49 · 13.5–722 |
| Q6 | 0.000998–1.12 · 18–2.07e+04 | 8.93e-05–0.444 · 45.4–2.32e+05 | 4.56e-05–0.778 · 25.9–4.48e+05 |
| Q7 | 0.675–1.12 · 18–30.7 | 0.1–0.949 · 21.3–204 | 0.0361–1.13 · 18.4–557 |

Ranges cover all applicable datasets, variants and selectivities. See the [query report](results/queries_and_multicore_report.md) for per-dataset results.

Q5 avoided reading the target payload on 24.8–73.1% of chunks after reading the predicate with `M2S\x04`. The predicate decoded the target as an ancestor in 161 Star chunks. With `M2S\x05`, a conservative min/max Zone-Map (8 B/column per chunk) can prune whole chunks before payload reads.

| Dataset · chunks | Operation | 1T GB/s | 2T GB/s | 4T GB/s | 8T GB/s | 16T GB/s | 16T speedup |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Electricity · 64 | decode | 1.467 | 2.409 | 4.417 | 6.070 | 6.946 | 4.74× |
| Electricity · 64 | encode | 0.200 | 0.383 | 0.709 | 1.140 | 1.587 | 7.92× |
| Electricity · 64 | sum_10pct | 1.607 | 2.922 | 3.086 | 5.244 | 6.512 | 4.05× |
| Electricity · 64 | sum_all | 1.652 | 3.001 | 6.010 | 7.469 | 11.641 | 7.05× |
| JenaClimate · 872 | decode | 1.263 | 2.346 | 3.398 | 5.776 | 9.151 | 7.25× |
| JenaClimate · 872 | encode | 0.293 | 0.508 | 0.851 | 1.376 | 2.335 | 7.98× |
| JenaClimate · 872 | sum_10pct | 1.117 | 1.550 | 2.423 | 4.073 | 5.348 | 4.79× |
| JenaClimate · 872 | sum_all | 1.357 | 2.593 | 3.983 | 7.257 | 11.184 | 8.24× |
| Traffic · 32 | decode | 0.640 | 1.331 | 2.512 | 3.959 | 5.245 | 8.20× |
| Traffic · 32 | encode | 0.149 | 0.246 | 0.520 | 0.766 | 0.904 | 6.05× |
| Traffic · 32 | sum_10pct | 0.797 | 1.157 | 2.318 | 3.693 | 6.489 | 8.14× |
| Traffic · 32 | sum_all | 0.820 | 1.294 | 2.805 | 4.204 | 7.538 | 9.19× |

With uniform N=1024, Electricity encode CR went from 6.299312× at 1T to 6.297484× at 16T (-0.029%). The CSV includes summed worker ticks per value and the same quantity divided by the worker count.

On the matched tree-depth inputs, Star retained 92.06–100.00% of MST CR. All four depths use the unified top-16 parent shortlist. [Tree-depth report](results/tree_depth_report.md)

### Storage and cold reads

| Dataset | Threads | Competitor | B* (MB/s) | Star faster |
| --- | --- | --- | --- | --- |
| JenaClimate | 1 | ALP | 97.6677 | below |
| JenaClimate | 1 | Uncompressed-Columnar | 2186.3795 | below |
| JenaClimate | 16 | ALP | 928.6307 | below |
| JenaClimate | 16 | Uncompressed-Columnar | — | all |
| Traffic | 1 | ALP | 47.5120 | below |
| Traffic | 1 | Uncompressed-Columnar | 1148.1162 | below |
| Traffic | 16 | ALP | 453.4971 | below |
| Traffic | 16 | Uncompressed-Columnar | — | all |

| Dataset · 16T | 100 MB/s | 1 GB/s | 50 GB/s |
| --- | --- | --- | --- |
| JenaClimate | M2S-MST-ZM | ALP | ALP |
| Traffic | M2S-MST | ALP | ALP |

| High-pruning cold Q5 · P50/P95 ms | JenaClimate | Weather | Electricity | Traffic | UCIHydraulic |
| --- | --- | --- | --- | --- | --- |
| ALP | 6.810 / 6.838 | 8.122 / 8.484 | 8.706 / 9.161 | 6.882 / 7.602 | 22.327 / 23.311 |
| ALP-ZM | 5.623 / 6.288 | 6.638 / 6.813 | 7.313 / 7.819 | 5.595 / 6.010 | 14.134 / 15.008 |
| M2S-MST | 6.226 / 6.298 | 1.210 / 1.284 | 13.952 / 14.608 | 22.104 / 22.795 | 7.486 / 8.322 |
| M2S-MST-ZM | 5.392 / 5.557 | 1.256 / 1.272 | 12.305 / 12.679 | 13.026 / 13.384 | 4.946 / 6.245 |
| M2S-Star | 4.672 / 5.078 | 2.814 / 2.852 | 10.216 / 10.802 | 8.107 / 8.397 | 7.061 / 7.639 |
| M2S-Star-ZM | 7.797 / 9.973 | 1.129 / 1.206 | 8.826 / 9.653 | 6.716 / 6.949 | 4.315 / 4.398 |
| M2S-Uni | 6.927 / 7.108 | 7.406 / 7.626 | 8.533 / 8.774 | 6.048 / 6.916 | 22.397 / 22.626 |
| M2S-Uni-ZM | 5.496 / 6.272 | 6.316 / 6.814 | 7.132 / 7.515 | 5.737 / 6.181 | 5.297 / 5.380 |
| Parquet-BSS-Zstd | 62.558 / 62.892 | 5.780 / 6.020 | 6.751 / 7.120 | 11.092 / 11.574 | 9.464 / 9.706 |
| Parquet-Zstd-Dict | 50.655 / 59.040 | 7.649 / 8.144 | 7.059 / 7.171 | 11.328 / 12.025 | 6.606 / 7.614 |
| Parquet-Zstd-Plain | 52.859 / 63.161 | 6.707 / 7.057 | 6.939 / 7.079 | 10.854 / 11.262 | 7.675 / 8.637 |
| Uncompressed-Columnar | 68.809 / 72.554 | 8.029 / 8.789 | 5.341 / 5.782 | 3.729 / 4.478 | 16.548 / 18.564 |
| Zstd | 61.862 / 94.425 | 9.636 / 9.701 | 9.249 / 9.560 | 7.272 / 7.899 | 23.619 / 25.604 |
| Zstd-ZM | 44.334 / 45.596 | 7.644 / 7.849 | 7.689 / 8.155 | 6.495 / 6.925 | 15.863 / 16.618 |

Star Zone-Map storage overhead was 0.61–0.73%. The [storage report](results/storage_query_tradeoff_report.md) documents 20 seeded predicates per dataset, cache residency checks and the serialized pread-byte plus decode-CPU bandwidth model. [Figure 10](results/figures/fig10_storage_query_pareto.png) shows the capacity–latency frontier, random cold Q5 distributions and same-input ablations.

### Controlled dynamic traces

| Trace · normalized E2E / mean E2E ms | M2S-Dynamic-DualCost | M2S-Dynamic-NoBypass | M2S-Static-CR |
| --- | --- | --- | --- |
| A | 1.059× / 1245.809 | 1.019× / 1243.612 | 1.128× / 1246.184 |
| All | 1.092× / 402.378 | 1.060× / 401.643 | 1.122× / 402.419 |
| B-2Mbps | 1.096× / 124.309 | 1.096× / 124.296 | 1.096× / 124.296 |
| B-50Mbps | 1.142× / 5.565 | 1.095× / 5.388 | 1.093× / 5.388 |
| B-500Mbps | 1.121× / 0.811 | 1.112× / 0.822 | 1.215× / 0.924 |
| C | 1.085× / 24.989 | 1.033× / 24.584 | 1.053× / 24.422 |

On Trace A, Traffic Static-CR wire-time shares were 97.59% at 5 Mbps and 95.30% at 10 Mbps. Low bandwidth reduces the impact of encode latency. Narrow streams offer less graph work for bypass to save. See the [controlled report](results/dynamic_controlled_report.md).

### Native float64 and precision sensitivity

| SDRBench dataset · CR | M2S-CR | FPZIP | Delta-Shuffle-Zstd | ALP | Chimp128 | Zstd | M2S Path B |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Miranda-16ch | 1.1853 | 1.2107 | 1.1714 | 1.1315 | 1.1484 | 1.0518 | 82.81% |
| Miranda-7ch | 1.1339 | 1.1861 | 1.1407 | 1.1063 | 1.1262 | 1.0406 | 28.57% |
| S3D-11ch | 1.4384 | 1.4584 | 1.5464 | 1.1570 | 1.3263 | 1.1870 | 48.86% |
| XGC-dpot-64ch | 1.0882 | 1.1282 | 1.0688 | 1.1055 | 1.0664 | 1.0351 | 30.08% |

| SDRBench method | Macro CR | Pooled CR | Equal-weight encode MB/s | Equal-weight decode MB/s |
| --- | --- | --- | --- | --- |
| ALP | 1.1251 | 1.1237 | 305.44 | 3005.12 |
| Chimp128 | 1.1668 | 1.1513 | 388.74 | 500.92 |
| Delta-Shuffle-Zstd | 1.2318 | 1.1983 | 332.48 | 1299.03 |
| FPZIP | 1.2458 | 1.2268 | 132.26 | 83.42 |
| M2S-CR | 1.2114 | 1.1907 | 192.76 | 898.05 |
| Zstd | 1.0786 | 1.0753 | 361.33 | 864.70 |

At the unrounded β=16 endpoint, M2S-CR reached 1.4117× CR with 79.69% Path B. FPZIP reached 1.4082×, ALP 1.2479× and Zstd 1.0858×.

### File-format comparison

| Format | Single-column access | Macro CR | Pooled CR | Mean bpv | Equal-weight encode/decode MB/s | Pooled encode/decode MB/s | W/T/L |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M2S-CR | O(1)-Bounded (<=2 cols) | 4.4460 | 4.4556 | 17.1056 | 241.49 / 1085.36 | 218.04 / 771.85 | 0/18/0 |
| M2S-Star-ZM | O(1)-Bounded (<=2 cols) | 4.4231 | 4.4361 | 17.1700 | 232.08 / 1101.05 | 207.66 / 806.03 | 0/0/18 |
| ALP | O(1)-Independent (1 col) | 3.2572 | 2.0055 | 28.7240 | 320.86 / 2725.68 | 306.87 / 1362.38 | 1/0/17 |
| Zstd | O(1)-Independent (1 col) | 3.0941 | 2.9801 | 26.0304 | 275.73 / 791.90 | 285.60 / 717.05 | 6/0/12 |
| Parquet-Zstd-Dict | RowGroup-Columnar | 2.9732 | 2.7562 | 29.4577 | 153.75 / 530.15 | 165.29 / 555.71 | 5/0/13 |
| Parquet-BSS-Zstd | RowGroup-Columnar | 2.2356 | 1.5874 | 35.1385 | 236.67 / 553.28 | 240.85 / 550.59 | 0/0/18 |
| Parquet-Snappy | RowGroup-Columnar | 2.4825 | 2.4190 | 34.1965 | 245.73 / 805.93 | 263.69 / 796.04 | 2/0/16 |
| FPZIP-2D | None (Whole-Matrix/Block) | 1.3048 | 1.3600 | 49.3297 | 135.37 / 96.03 | 136.83 / 97.59 | 0/0/18 |
| Blosc2-BitShuf-Zstd | None (Whole-Matrix/Block) | 1.9198 | 1.3693 | 38.9547 | 569.29 / 2444.29 | 498.36 / 1875.33 | 0/0/18 |
| Blosc2-ByteShuf-LZ4 | None (Whole-Matrix/Block) | 1.5081 | 1.3210 | 46.1123 | 1571.12 / 4069.92 | 1430.66 / 3171.13 | 0/0/18 |
| WholeFile-Zstd-L3 | None (Whole-Matrix/Block) | 3.0291 | 2.6583 | 25.3865 | 346.52 / 1431.47 | 310.80 / 1163.94 | 5/0/13 |
| WholeFile-Zstd-L9 | None (Whole-Matrix/Block) | 3.2747 | 3.3700 | 22.5852 | 75.73 / 1501.45 | 72.60 / 1045.62 | 5/0/13 |
| WholeFile-LZ4 | None (Whole-Matrix/Block) | 1.9200 | 1.5775 | 36.4645 | 765.73 / 3153.93 | 631.07 / 1275.21 | 0/0/18 |
| WholeFile-LZMA | None (Whole-Matrix/Block) | 3.9791 | 4.1848 | 19.1029 | 9.62 / 151.45 | 4.94 / 149.42 | 6/0/12 |
| WholeFile-Brotli | None (Whole-Matrix/Block) | 3.2143 | 3.0067 | 23.2429 | 68.45 / 520.96 | 78.14 / 441.49 | 5/0/13 |

The requested method list contains 15 formats across four access categories. The file-format report gives codec settings and trial counts. Wins, ties, and losses use compressed bytes versus M2S-CR. [Report](results/file_formats_report.md) · [Figure 11](results/figures/fig11_fullscale_and_file_formats.png)

Blosc2 traded compression ratio for throughput. The archival LZMA runs use preset 3. The Parquet file-format benchmark enables dictionaries for Zstd-Dict and Snappy. The storage query study names each Parquet encoding and times the PythonFile adapter with metadata opened per file query.

### Same-input causal ablations

| Traffic parent shortlist | Encode MB/s | CR |
| --- | --- | --- |
| Full | 37.74 | 5.9031 |
| Top-32 | 142.35 | 5.9190 |
| Top-16 | 174.39 | 5.9371 |
| Top-8 | 194.10 | 5.9420 |

| Electricity rows/chunk · 24,576 rows · 16T | Warm-start CR change vs independent |
| --- | --- |
| 256 | +1.8504% |
| 512 | +4.5045% |
| 1024 | -0.2684% |
| 2048 | -0.2157% |

ElectricityLD reused 44/137 forests (32.12%) with 1.25× graph-time speedup over Force-Rebuild. Greedy, SlowDecay and ColumnCache use the same native engine. [Report](results/causal_ablations_report.md)

### Matched chunk and row-group sweep

| Rows | M2S-CR | M2S-Star-ZM | M2S-Uni | Parquet-BSS-Zstd | Parquet-Zstd-Dict | Parquet-Zstd-Plain |
| --- | --- | --- | --- | --- | --- | --- |
| 1,024 | 4.4556 | 4.4361 | 4.2031 | 1.5874 | 2.7562 | 2.8177 |
| 2,048 | 4.9221 | 4.9102 | 4.5711 | 1.6384 | 3.2985 | 3.2386 |
| 4,096 | 5.1797 | 5.1728 | 4.8107 | 1.6445 | 3.7499 | 3.5570 |
| 16,384 | 5.3374 | 5.3353 | 5.0449 | 1.6667 | 4.2950 | 3.9353 |
| 65,536 | 5.5392 | 5.5383 | 5.2197 | 1.7107 | 4.4656 | 3.9747 |

Values are pooled compression ratios across 18 uncapped datasets. The sweep also reports encode and decode throughput and Q1/Q3/Q5 across five full datasets. The Parquet query path preloads metadata and uses Arrow C++ compute. [Sweep report](results/granularity_tradeoff_report.md) · [Figure 11](results/figures/fig11_fullscale_and_file_formats.png)

ElectricityLD M2S-CR bytes at 1,024 / 2,048 / 4,096 / 16,384 / 65,536 rows are 95,267,384 / 80,094,840 / 70,580,368 / 64,531,781 / 59,521,066.

Full Traffic (17,544 × 862) measured 742.33× single-column scan speedup over decoding its stream and 13.48 MiB peak traced Python allocations. [Query and memory report](results/query_memory_report.md)

The mean univariate M2S-CR gap to the same-framing fixed oracle was 2.215 bpv in Suite 1 and 2.939 bpv in Suite 2.

The fixed 100-predicate Random Q5 workload covers nine native layouts. Star-ZM beat ALP-ZM on 1/100 hot and 32/100 cold predicates by median latency. [Predicate manifest](results/storage_query_random_q5_manifest.json)

At 65,536 rows, M2S-CR achieved 5.5392× pooled CR, and Parquet-Zstd-Dict achieved 4.4656×. Parquet-Zstd-Dict had the higher macro CR at that size. [Granularity report](results/granularity_tradeoff_report.md)

<!-- wave3-results:end -->

The five core paper figures are available as [vector PDFs](results/figures/pdf/).

## Quickstart
The forecast datasets can also be supplied with `download_datasets.py --forecast-archive`. Use `--raw-dir` for a separate staging directory and pass it to the dataset verifier with the SDRBench directory as needed.
Hydraulic channels are aligned at 60 samples per cycle. Gas drift preserves batch order and the 128 sensor features. HAR preserves train-then-test window order and takes the first 64 samples of each 50%-overlapping window. The normalized manifest is the check on source and preprocessing equivalence.

Run from a clean checkout of `m2s-compress` with a `compress` Conda environment.
The [environment manifest](configs/environment_manifest.json) pins Python, package and system library versions, GCC and compiler flags. The [dataset manifest](configs/dataset_manifest.json) records the shape, dtype and SHA-256 of normalized binary64 arrays. The dataset verifier reads the source data directly.
On Ubuntu, install GCC/G++, Make, binutils, Git, and the libzstd and liblz4 runtimes. Install the listed Python package versions into the environment before building. Native compilation requires AVX2 and FMA on the target CPU.

```bash
bash scripts/fetch_third_party.sh
conda run -n compress env PYTHONPATH=src python scripts/download_datasets.py
conda run -n compress env PYTHONPATH=src python scripts/fetch_sdrbench.py
conda run -n compress env PYTHONPATH=src python scripts/verify_datasets.py --verify

# Build only when the native library is missing or the native sources changed.
make -C src/m2s_compress/codecs/native
conda run -n compress pytest -q

for script in run_benchmark benchmark_sprint_batch_1 eval_univariate_sanity \
  eval_group_lodo_and_granularity eval_queries_and_multicore eval_tree_depth \
  eval_query_and_memory eval_dynamic_controlled eval_dynamic_bandwidth \
  eval_high_precision_path_b eval_precision_sensitivity eval_storage_query_tradeoff \
  eval_causal_ablations eval_file_formats eval_granularity_tradeoff \
  generate_alignment_audit generate_figures; do
  conda run -n compress env PYTHONPATH=src python "scripts/$script.py" || break
done
conda run -n compress env PYTHONPATH=src python scripts/run_clean_room_repro.py --manifest-only
conda run -n compress env PYTHONPATH=src python scripts/verify_readme_numbers.py --write
conda run -n compress env PYTHONPATH=src python scripts/verify_readme_numbers.py
```

The [staged-input clean-room audit](results/clean_room_repro_log.md) records the fresh build, tests,
dataset checks, publication checks and the 18-dataset M2S-CR byte comparison.

```bash
conda run -n compress env PYTHONPATH=src python scripts/run_clean_room_repro.py
```
