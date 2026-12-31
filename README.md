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

The [benchmark report](results/report.md) covers 15 datasets, with one warm-up and five timed repetitions per method in randomized order (seed 42). It publishes the raw trials, median encode and decode throughput, IQR and encode P95 for each dataset and method. Macro metrics weight datasets equally. Pooled CR divides total raw bytes by total compressed bytes. Pooled encode divides total raw bytes by summed dataset median encode times.

M2S-CR achieved **4.8144× Macro CR**, **5.8745× Pooled CR**, **15.7998 mean bpv**, **213.97 MB/s equal-weight encode**, **212.78 MB/s pooled encode**, and **1119.30 MB/s equal-weight decode**. Native routing took **0.242 μs/routed-column** across univariate codec routes, excluding MV and Constant/RLE frames. Traffic encoded at **161.07 MB/s** with graph construction at **38.39%** of median encode time.

| Method | Execution path | Macro CR | Pooled CR | W/T/L vs M2S-CR |
| --- | --- | --- | --- | --- |
| OfflineTree-Standard-LODO | Python-Router | 4.6959 | 5.3656 | 5/2/8 |
| Sample-and-Select | Python-Router | 4.3302 | 5.2206 | 2/0/13 |
| AdaEdge-inspired UCB | Python-Router | 3.2760 | 4.1288 | 0/0/15 |
| Static-CrossColumn-ALP | Native-C++ | 3.6922 | 3.7411 | 4/0/11 |

| Uplink | Lowest mean normalized E2E | Mean normalized E2E |
| --- | --- | --- |
| 1 Mbps | M2S-CR | 1.042× |
| 10 Mbps | M2S-CR | 1.041× |
| 100 Mbps | M2S-E2E-1Mbps | 1.068× |

| Dataset | M2S-CR | ALP CR | Zstd CR |
| --- | --- | --- | --- |
| JenaClimate | 7.4066 | 5.5652 | 3.2430 |
| Traffic | 6.1953 | 5.0129 | 2.1701 |
| ElectricityLD | 7.3808 | 2.7240 | 7.3635 |

The [Sprint diagnostic](results/sprint_batch_2.md) found 291 negative-gain MV edges out of 6,043 (4.82%) against the univariate oracle.

### Group holdout and granularity

| Group-LODO method | Macro CR | Pooled CR | Overall firsts | Wins vs M2S-CR |
| --- | --- | --- | --- | --- |
| OfflineTree-Balanced-GroupLODO | 4.4212 | 5.0884 | 3 | 7 |
| OfflineTree-Family-GroupLODO | 4.2519 | 4.8326 | 0 | 3 |
| OfflineTree-Standard-LODO | 4.6959 | 5.3656 | 3 | 5 |

| Rows per chunk | Macro CR | Pooled CR | Mean bpv |
| --- | --- | --- | --- |
| 1024 | 4.8144 | 5.8745 | 15.7998 |
| 2048 | 5.0516 | 6.2139 | 15.2162 |
| 256 | 3.4783 | 4.1005 | 20.5793 |
| 4096 | 5.0054 | 6.2250 | 15.3607 |
| 512 | 3.7478 | 4.4448 | 18.9077 |

| Hygiene dataset | Method | CR | Encode MB/s | MV edge % |
| --- | --- | --- | --- | --- |
| AppliancesEnergy-NoDup | M2S-CR | 3.0381 | 303.86 | 0.00 |
| ElectricityLD-Active | M2S-CR | 3.0789 | 286.06 | 0.57 |
| ElectricityLD-Active | Static-CrossColumn-ALP | 1.4025 | 224.00 | 75.34 |

| ALP method | Tier | Macro CR | Pooled CR | Pooled encode MB/s | Pooled decode MB/s |
| --- | --- | --- | --- | --- | --- |
| ALP-Independent (N=1024) | Independent-Chunk | 3.3694 | 3.5235 | 182.04 | 1721.40 |
| ALP-Stateful | Stateful-Streaming | 3.2607 | 3.4383 | 238.52 | 1793.35 |
| ALP-Native-Bulk | Native-Bulk | 3.2690 | 3.4892 | 263.41 | 1909.17 |

Stateful ALP encode reached **1.310×** the independent tier's pooled throughput. Both use the same length-prefixed native ALP chunk stream and independently decodable payloads.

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
| Q1 | 0.93–1.78 · 11.3–21.7 | 0.856–1.62 · 12.4–23.8 | 0.809–1.77 · 11.4–24.7 |
| Q2 | 0.894–3.72 · 5.37–22.6 | 0.0557–1.17 · 17.1–366 | 0.0422–1.58 · 12.7–474 |
| Q3 | 0.935–2.31 · 8.64–21.8 | 0.173–1.5 · 13.3–118 | 0.115–1.5 · 13.3–174 |
| Q4 | 0.915–2.31 · 8.63–22.3 | 0.0604–1.73 · 11.6–338 | 0.0456–1.78 · 11.3–439 |
| Q5 | 0.83–2.69 · 7.48–24.6 | 0.113–1.67 · 12–181 | 0.036–1.44 · 14–555 |
| Q6 | 0.00104–1.12 · 17.9–1.97e+04 | 9.05e-05–0.642 · 31.3–2.25e+05 | 4.89e-05–0.921 · 21.8–4.09e+05 |
| Q7 | 0.909–1.53 · 13.1–22.5 | 0.123–1.07 · 18.7–163 | 0.0408–1.1 · 18.1–475 |

Ranges cover all applicable datasets, variants and selectivities. See the [query report](results/queries_and_multicore_report.md) for per-dataset results.

Q5 skipped target-column decode on 61.1–73.1% of chunks after reading the predicate with `M2S\x04`. With `M2S\x05`, a conservative min/max Zone-Map (8 B/column per chunk) can prune whole chunks before payload reads.

| Dataset · chunks | Operation | 1T GB/s | 2T GB/s | 4T GB/s | 8T GB/s | 16T GB/s | 16T speedup |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Electricity · 64 | decode | 1.568 | 2.972 | 5.169 | 7.993 | 8.381 | 5.35× |
| Electricity · 64 | encode | 0.240 | 0.436 | 0.809 | 1.323 | 1.805 | 7.53× |
| Electricity · 64 | sum_10pct | 1.720 | 3.221 | 5.635 | 6.503 | 8.577 | 4.99× |
| Electricity · 64 | sum_all | 1.884 | 3.311 | 6.416 | 11.408 | 14.521 | 7.71× |
| JenaClimate · 872 | decode | 1.445 | 2.662 | 5.043 | 7.240 | 10.067 | 6.97× |
| JenaClimate · 872 | encode | 0.312 | 0.602 | 1.130 | 1.878 | 2.652 | 8.49× |
| JenaClimate · 872 | sum_10pct | 1.239 | 2.277 | 4.307 | 5.240 | 5.737 | 4.63× |
| JenaClimate · 872 | sum_all | 1.628 | 3.137 | 5.791 | 8.224 | 12.277 | 7.54× |
| Traffic · 32 | decode | 0.953 | 1.626 | 2.990 | 4.524 | 5.665 | 5.95× |
| Traffic · 32 | encode | 0.181 | 0.329 | 0.568 | 0.876 | 1.172 | 6.47× |
| Traffic · 32 | sum_10pct | 0.999 | 1.910 | 3.085 | 4.081 | 5.986 | 5.99× |
| Traffic · 32 | sum_all | 1.033 | 1.873 | 3.271 | 5.001 | 7.714 | 7.47× |

With uniform N=1024, Electricity encode CR went from 6.299312× at 1T to 6.297484× at 16T (-0.029%). The CSV includes summed worker ticks per value and the same quantity divided by the worker count.

On the [matched tree-depth inputs](results/tree_depth_report.md), Star retained 92.26–100.00% of MST CR. All four depths use the unified top-16 parent shortlist. Traffic selective column scan was 515.96× faster than full decode of its own stream.

### Storage and cold reads

| Dataset | Competitor | B* (MB/s) | Star faster |
| --- | --- | --- | --- |
| JenaClimate | ALP | 909.4409 | below |
| JenaClimate | Uncompressed-Columnar | 39517.1858 | below |
| Traffic | ALP | 738.3168 | below |
| Traffic | Uncompressed-Columnar | 11639.6381 | below |

| Cold Q5 format · P50/P95 ms | JenaClimate | Weather | Electricity | Traffic |
| --- | --- | --- | --- | --- |
| ALP | 6.564 / 6.621 | 90.394 / 91.765 | 13.482 / 14.007 | 4.949 / 5.683 |
| M2S-DeepBounded | 17.082 / 17.404 | 7.942 / 7.955 | 34.530 / 35.878 | 37.287 / 39.838 |
| M2S-MST | 14.177 / 14.414 | 6.967 / 7.049 | 27.692 / 29.419 | 30.769 / 32.937 |
| M2S-Star | 11.618 / 12.192 | 7.613 / 7.646 | 16.130 / 17.339 | 7.258 / 8.320 |
| M2S-Star-ZM | 6.856 / 7.026 | 5.696 / 5.819 | 10.702 / 11.342 | 7.768 / 8.235 |
| M2S-Uni | 6.402 / 6.610 | 99.391 / 100.336 | 11.374 / 11.620 | 4.883 / 4.940 |
| Uncompressed-Columnar | 134.729 / 142.788 | 91.681 / 93.684 | 6.665 / 6.936 | 2.722 / 3.178 |
| Zstd | 31.586 / 32.233 | 118.220 / 119.208 | 12.425 / 13.860 | 5.670 / 6.057 |

Zone-Map storage overhead was 0.60–0.72%. The [storage report](results/storage_query_tradeoff_report.md) documents cache residency checks and the serialized pread-byte plus decode-CPU bandwidth model. [Figure 10](results/figures/fig10_storage_query_pareto.png) shows the crossover curves, cold reads and engineering gains.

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

<!-- wave3-results:end -->

## Quickstart

Run from the project root with the `compress` Conda environment available. The pinned fetcher
checks the existing upstream checkout commits. The SDRBench fetcher verifies the published
binary64 windows in `data/raw/high_precision/` or extracts missing windows from HTTP ranges.

```bash
bash scripts/fetch_third_party.sh
conda run -n compress env PYTHONPATH=src python scripts/fetch_sdrbench.py
conda run -n compress env PYTHONPATH=src python scripts/fetch_sdrbench.py --verify-only

# Build only when the native library is missing or the native sources changed.
make -C src/m2s_compress/codecs/native
conda run -n compress pytest -q

for script in run_benchmark benchmark_sprint_batch_1 eval_univariate_sanity \
  eval_group_lodo_and_granularity eval_queries_and_multicore eval_tree_depth \
  eval_query_and_memory eval_dynamic_controlled eval_dynamic_bandwidth \
  eval_high_precision_path_b eval_precision_sensitivity eval_storage_query_tradeoff \
  generate_alignment_audit generate_figures; do
  conda run -n compress env PYTHONPATH=src python "scripts/$script.py" || break
done
conda run -n compress env PYTHONPATH=src python scripts/verify_readme_numbers.py --write
conda run -n compress env PYTHONPATH=src python scripts/verify_readme_numbers.py
```
