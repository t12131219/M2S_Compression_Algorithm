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

M2S-CR achieved **4.4523× Macro CR**, **4.4542× Pooled CR**, **17.1087 mean bpv**, **253.49 MB/s equal-weight encode**, **261.12 MB/s pooled encode**, **2236.66 MB/s equal-weight decode** and **1577.79 MB/s pooled decode**. Native routing took **0.190 μs/routed-column** across univariate codec routes, excluding MV and Constant/RLE frames. Traffic encoded at **193.86 MB/s** with graph construction at **37.29%** of median encode time.

| Method | Execution path | Macro CR | Pooled CR | W/T/L vs M2S-CR |
| --- | --- | --- | --- | --- |
| OfflineTree-Standard-LODO | Python-Router | 4.3341 | 2.6115 | 7/1/10 |
| Sample-and-Select | Python-Router | 4.0409 | 3.7506 | 2/0/16 |
| AdaEdge-inspired UCB | Python-Router | 3.0430 | 2.7541 | 0/0/18 |
| Static-CrossColumn-ALP | Native-C++ | 3.6035 | 2.1254 | 5/0/13 |

| Uplink | Lowest mean normalized E2E | Mean normalized E2E |
| --- | --- | --- |
| 1 Mbps | M2S-CR | 1.037× |
| 10 Mbps | M2S-CR | 1.036× |
| 100 Mbps | M2S-E2E-100Mbps | 1.050× |

| Dataset | M2S-CR | ALP CR | Zstd CR |
| --- | --- | --- | --- |
| JenaClimate | 7.4082 | 5.5662 | 3.2075 |
| Traffic | 5.9212 | 4.8648 | 2.1017 |
| ElectricityLD | 4.3579 | 1.4475 | 4.3633 |
| UCIHydraulic | 6.4001 | 5.7929 | 4.0582 |
| UCIGasDrift | 2.6509 | 2.3177 | 1.0842 |
| UCIHARInertial | 2.1041 | 2.0323 | 1.0505 |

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
| Q1 | 2.16–4.83 · 4.16–8.81 | 1.73–4.54 · 4.42–11 | 1.52–4.31 · 4.66–11.7 |
| Q2 | 1.92–6.24 · 3.13–9.87 | 0.127–2.57 · 7.81–150 | 0.0895–3.56 · 5.65–199 |
| Q3 | 2.09–4.9 · 3.99–9.1 | 0.392–2.84 · 6.89–48.5 | 0.264–2.94 · 6.66–67.7 |
| Q4 | 1.94–4.63 · 4.29–9.8 | 0.146–3.9 · 5.15–122 | 0.117–3.92 · 5.12–168 |
| Q5 | 2.2–5.09 · 3.84–8.64 | 0.261–3.44 · 5.84–68.5 | 0.0967–3.39 · 5.92–203 |
| Q6 | 0.00241–2.59 · 7.77–7.89e+03 | 0.000208–1.43 · 14.1–8.58e+04 | 0.000121–2.11 · 9.52–1.62e+05 |
| Q7 | 1.78–3.82 · 5.12–10.7 | 0.275–2.65 · 7.37–65 | 0.112–2.96 · 6.61–176 |

Ranges cover all applicable datasets, variants and selectivities. See the [query report](results/queries_and_multicore_report.md) for per-dataset results.

Q5 avoided reading the target payload on 24.8–73.1% of chunks after reading the predicate with `M2S\x04`. The predicate decoded the target as an ancestor in 161 Star chunks. With `M2S\x05`, a conservative min/max Zone-Map (8 B/column per chunk) can prune whole chunks before payload reads.

| Dataset · chunks | Operation | 1T GB/s | 2T GB/s | 4T GB/s | 8T GB/s | 16T GB/s | 16T speedup |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Electricity · 64 | decode | 3.359 | 6.621 | 10.782 | 13.271 | 11.504 | 3.42× |
| Electricity · 64 | encode | 0.343 | 0.641 | 1.166 | 2.031 | 2.497 | 7.29× |
| Electricity · 64 | sum_10pct | 4.163 | 7.261 | 12.602 | 22.963 | 25.021 | 6.01× |
| Electricity · 64 | sum_all | 4.865 | 9.898 | 17.665 | 31.937 | 37.538 | 7.72× |
| JenaClimate · 872 | decode | 3.101 | 5.419 | 9.208 | 15.115 | 11.760 | 3.79× |
| JenaClimate · 872 | encode | 0.523 | 1.012 | 1.840 | 3.267 | 4.422 | 8.45× |
| JenaClimate · 872 | sum_10pct | 3.140 | 6.216 | 11.474 | 17.932 | 19.180 | 6.11× |
| JenaClimate · 872 | sum_all | 4.373 | 8.461 | 17.124 | 33.644 | 41.831 | 9.56× |
| Traffic · 32 | decode | 2.364 | 3.872 | 6.543 | 8.784 | 9.254 | 3.91× |
| Traffic · 32 | encode | 0.225 | 0.407 | 0.684 | 1.061 | 1.437 | 6.38× |
| Traffic · 32 | sum_10pct | 2.485 | 4.471 | 8.779 | 13.198 | 17.520 | 7.05× |
| Traffic · 32 | sum_all | 2.988 | 5.420 | 10.513 | 16.340 | 22.640 | 7.58× |

With uniform N=1024, Electricity encode CR went from 6.335989× at 1T to 6.323063× at 16T (-0.204%). The CSV includes summed worker ticks per value and the same quantity divided by the worker count.

On the matched tree-depth inputs, Star retained 92.06–100.00% of MST CR. All four depths use the unified top-16 parent shortlist. [Tree-depth report](results/tree_depth_report.md)

### Storage and cold reads

| Dataset | Threads | Competitor | B* (MB/s) | Star faster |
| --- | --- | --- | --- | --- |
| JenaClimate | 1 | ALP | 412.8011 | below |
| JenaClimate | 1 | Uncompressed-Columnar | 35925.3395 | below |
| JenaClimate | 16 | ALP | 8430.8268 | below |
| JenaClimate | 16 | Uncompressed-Columnar | — | all |
| Traffic | 1 | ALP | 164.0076 | below |
| Traffic | 1 | Uncompressed-Columnar | 7926.5040 | below |
| Traffic | 16 | ALP | 3310.8890 | below |
| Traffic | 16 | Uncompressed-Columnar | — | all |

| Dataset · 16T | 100 MB/s | 1 GB/s | 50 GB/s |
| --- | --- | --- | --- |
| JenaClimate | M2S-MST-ZM | M2S-MST-ZM | ALP-ZM |
| Traffic | M2S-MST | M2S-Star-ZM | ALP |

| High-pruning cold Q5 · P50/P95 ms | JenaClimate | Weather | Electricity | Traffic | UCIHydraulic |
| --- | --- | --- | --- | --- | --- |
| ALP | 7.127 / 7.434 | 8.995 / 11.243 | 7.893 / 7.957 | 5.654 / 6.315 | 13.729 / 15.365 |
| ALP-ZM | 5.303 / 5.734 | 7.027 / 9.480 | 6.716 / 6.795 | 5.492 / 5.772 | 13.535 / 14.375 |
| M2S-MST | 4.272 / 4.651 | 1.175 / 1.642 | 12.315 / 12.576 | 21.372 / 21.440 | 17.780 / 19.298 |
| M2S-MST-ZM | 5.002 / 5.376 | 1.247 / 1.326 | 11.453 / 11.563 | 12.889 / 14.456 | 4.260 / 5.288 |
| M2S-Star | 3.727 / 3.923 | 7.256 / 8.405 | 9.582 / 9.704 | 8.159 / 9.455 | 5.399 / 5.537 |
| M2S-Star-ZM | 5.483 / 5.604 | 1.133 / 1.259 | 8.053 / 8.077 | 6.675 / 7.310 | 4.069 / 4.128 |
| M2S-Uni | 7.116 / 7.408 | 8.764 / 9.194 | 8.038 / 8.217 | 5.755 / 6.146 | 5.963 / 6.676 |
| M2S-Uni-ZM | 5.285 / 82.585 | 6.880 / 7.401 | 6.714 / 6.791 | 6.083 / 6.302 | 4.147 / 4.648 |
| Parquet-BSS-Zstd | 61.100 / 61.883 | 6.459 / 6.861 | 6.879 / 7.391 | 11.022 / 11.358 | 8.599 / 9.525 |
| Parquet-Zstd-Dict | 48.389 / 52.563 | 7.529 / 8.952 | 7.211 / 8.242 | 11.491 / 12.283 | 6.266 / 6.721 |
| Parquet-Zstd-Plain | 51.194 / 52.412 | 6.587 / 8.258 | 7.146 / 7.388 | 10.521 / 10.836 | 7.200 / 7.377 |
| Uncompressed-Columnar | 61.447 / 62.016 | 9.226 / 9.565 | 4.994 / 5.039 | 3.467 / 4.382 | 15.047 / 15.664 |
| Zstd | 59.353 / 62.284 | 10.076 / 10.612 | 8.365 / 8.631 | 7.844 / 8.114 | 21.956 / 23.294 |
| Zstd-ZM | 43.698 / 44.613 | 8.314 / 9.829 | 6.895 / 7.168 | 6.931 / 8.010 | 14.571 / 14.829 |

Star Zone-Map storage overhead was 0.61–0.72%. The [storage report](results/storage_query_tradeoff_report.md) documents 20 seeded predicates per dataset, cache residency checks and the serialized pread-byte plus decode-CPU bandwidth model. [Figure 10](results/figures/fig10_storage_query_pareto.png) shows the capacity–latency frontier, random cold Q5 distributions and same-input ablations.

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
| Full | 41.10 | 5.9053 |
| Top-32 | 171.17 | 5.9230 |
| Top-16 | 219.29 | 5.9426 |
| Top-8 | 252.28 | 5.9488 |

| Electricity rows/chunk · 24,576 rows · 16T | Warm-start CR change vs independent |
| --- | --- |
| 256 | +1.8397% |
| 512 | +4.4778% |
| 1024 | -0.0620% |
| 2048 | -0.2157% |

ElectricityLD reused 84/137 forests (61.31%) with 2.40× graph-time speedup over Force-Rebuild. Greedy, SlowDecay and ColumnCache use the same native engine. [Report](results/causal_ablations_report.md)

### Matched chunk and row-group sweep

| Rows | M2S-CR | M2S-Star-ZM | M2S-Uni | Parquet-BSS-Zstd | Parquet-Zstd-Dict | Parquet-Zstd-Plain |
| --- | --- | --- | --- | --- | --- | --- |
| 1,024 | 4.4542 | 4.4347 | 4.2045 | 1.5874 | 2.7562 | 2.8177 |
| 2,048 | 4.9245 | 4.9125 | 4.5711 | 1.6384 | 3.2985 | 3.2386 |
| 4,096 | 5.1746 | 5.1677 | 4.8107 | 1.6445 | 3.7499 | 3.5570 |
| 16,384 | 5.3373 | 5.3352 | 5.0449 | 1.6667 | 4.2950 | 3.9353 |
| 65,536 | 5.5392 | 5.5383 | 5.2197 | 1.7107 | 4.4656 | 3.9747 |

Values are pooled compression ratios across 18 uncapped datasets. The sweep also reports encode and decode throughput and Q1/Q3/Q5 across five full datasets. The Parquet query path preloads metadata and uses Arrow C++ compute. [Sweep report](results/granularity_tradeoff_report.md) · [Figure 11](results/figures/fig11_fullscale_and_file_formats.png)

ElectricityLD M2S-CR bytes at 1,024 / 2,048 / 4,096 / 16,384 / 65,536 rows are 95,266,578 / 80,005,740 / 70,590,899 / 64,534,124 / 59,521,066.

Full Traffic (17,544 × 862) measured 306.29× single-column scan speedup over decoding its stream and 13.48 MiB peak traced Python allocations. [Query and memory report](results/query_memory_report.md)

The mean univariate M2S-CR gap to the same-framing fixed oracle was 2.215 bpv in Suite 1 and 2.939 bpv in Suite 2.

The fixed 100-predicate Random Q5 workload covers nine native layouts. Star-ZM beat ALP-ZM on 1/100 hot and 45/100 cold predicates by median latency. [Predicate manifest](results/storage_query_random_q5_manifest.json)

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
