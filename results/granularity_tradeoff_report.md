# Full-corpus granularity tradeoff

One warm-up and three timed trials per configuration, with seeded format order. All capacity trials verify binary64 bits. Pooled time sums per-dataset medians. Pooled CR divides total input bytes by total compressed bytes. Macro CR weights datasets equally.

Parquet uses Zstd level 3 with row-group statistics. Dict enables dictionaries, Plain disables dictionaries, and BSS uses byte-stream split. Q3 projects ceil(1% of columns) using a fixed dataset seed. Q5 uses the same high-pruning predicate at each granularity.

M2S uses native C++ over pread or an in-memory stream. Parquet uses a PyArrow ParquetFile with preloaded metadata, single-threaded reads and Arrow C++ greater/filter/sum kernels. The M2S file timer includes stream-header reads. The Parquet timer includes Python dispatch and scan materialization. Both scan paths verify projections bitwise outside the timer. Q5 verifies sum within tolerance and exact match count. Warm trials prefault the file. Cold trials require zero guest file pages resident after fadvise, as reported by mincore. Host and device cache residency are outside this protocol.

## Capacity and throughput

| Rows | Format | Bytes | Macro CR | Pooled CR | Encode MB/s | Decode MB/s |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1,024 | M2S-CR | 170,619,382 | 4.4460 | 4.4556 | 216.17 | 812.48 |
| 1,024 | M2S-Star-ZM | 171,369,910 | 4.4231 | 4.4361 | 211.08 | 799.10 |
| 1,024 | M2S-Uni | 180,869,771 | 4.0300 | 4.2031 | 300.81 | 1005.23 |
| 1,024 | Parquet-BSS-Zstd | 478,893,742 | 2.2356 | 1.5874 | 248.25 | 601.44 |
| 1,024 | Parquet-Zstd-Dict | 275,817,873 | 2.9732 | 2.7562 | 167.23 | 577.93 |
| 1,024 | Parquet-Zstd-Plain | 269,798,909 | 2.8886 | 2.8177 | 210.57 | 546.80 |
| 2,048 | M2S-CR | 154,447,265 | 4.6120 | 4.9221 | 306.77 | 839.52 |
| 2,048 | M2S-Star-ZM | 154,824,193 | 4.5995 | 4.9102 | 295.22 | 830.24 |
| 2,048 | M2S-Uni | 166,306,422 | 4.1346 | 4.5711 | 394.58 | 961.23 |
| 2,048 | Parquet-BSS-Zstd | 464,001,151 | 2.3599 | 1.6384 | 302.93 | 728.90 |
| 2,048 | Parquet-Zstd-Dict | 230,472,868 | 3.5429 | 3.2985 | 219.60 | 777.42 |
| 2,048 | Parquet-Zstd-Plain | 234,734,234 | 3.2166 | 3.2386 | 262.28 | 661.01 |
| 4,096 | M2S-CR | 146,768,320 | 4.5444 | 5.1797 | 367.45 | 761.48 |
| 4,096 | M2S-Star-ZM | 146,963,768 | 4.5379 | 5.1728 | 362.46 | 734.45 |
| 4,096 | M2S-Uni | 158,023,419 | 4.0993 | 4.8107 | 417.52 | 802.74 |
| 4,096 | Parquet-BSS-Zstd | 462,281,384 | 2.3888 | 1.6445 | 387.59 | 846.98 |
| 4,096 | Parquet-Zstd-Dict | 202,725,729 | 4.0235 | 3.7499 | 277.86 | 931.23 |
| 4,096 | Parquet-Zstd-Plain | 213,721,748 | 3.4489 | 3.5570 | 305.31 | 724.01 |
| 16,384 | M2S-CR | 142,431,477 | 4.4278 | 5.3374 | 483.73 | 797.68 |
| 16,384 | M2S-Star-ZM | 142,487,677 | 4.4256 | 5.3353 | 457.08 | 805.73 |
| 16,384 | M2S-Uni | 150,688,039 | 4.0598 | 5.0449 | 542.39 | 936.93 |
| 16,384 | Parquet-BSS-Zstd | 456,116,333 | 2.4508 | 1.6667 | 449.16 | 921.48 |
| 16,384 | Parquet-Zstd-Dict | 176,999,047 | 4.6430 | 4.2950 | 365.52 | 1165.10 |
| 16,384 | Parquet-Zstd-Plain | 193,176,933 | 3.7245 | 3.9353 | 354.12 | 815.61 |
| 65,536 | M2S-CR | 137,241,670 | 4.2963 | 5.5392 | 478.87 | 797.41 |
| 65,536 | M2S-Star-ZM | 137,264,190 | 4.2951 | 5.5383 | 442.60 | 785.21 |
| 65,536 | M2S-Uni | 145,641,353 | 3.9319 | 5.2197 | 524.76 | 945.86 |
| 65,536 | Parquet-BSS-Zstd | 444,386,024 | 2.5158 | 1.7107 | 344.90 | 927.87 |
| 65,536 | Parquet-Zstd-Dict | 170,236,947 | 4.8590 | 4.4656 | 385.51 | 1279.63 |
| 65,536 | Parquet-Zstd-Plain | 191,264,447 | 3.7684 | 3.9747 | 350.16 | 833.14 |

M2S-CR at 65,536 rows used the fewest pooled bytes (137,241,670 B, 5.5392×). Parquet-Zstd-Dict at 65,536 rows had the highest equal-weight dataset CR (4.8590×).

## ElectricityLD sparse mini-block estimator

The 64-point sketch leaves at most two samples per 128-row mini-block at 4,096 rows or larger. A singleton produced identical bounds and a near-constant estimate of about 0.56 bits/value. This made unrelated step regimes look like cheap residual edges. The Round 4 review measured 205,821,847 B at 16,384 rows and 206,203,089 B at 65,536 rows before the fix. [Reviewer results](../docs/astra_round4_review_report.md)

Larger chunks now combine whole-chunk residual and adjacent-delta bounds with block estimates supported by at least four samples. Chunks up to 1,024 rows retain their published estimator for exact byte reproducibility.

| Rows | Format | Bytes | CR | MV-A column payloads |
| ---: | --- | ---: | ---: | ---: |
| 1,024 | M2S-CR | 95,267,384 | 4.3578 | 0.48% |
| 1,024 | M2S-Star-ZM | 95,672,904 | 4.3393 | 0.48% |
| 1,024 | M2S-Uni | 95,066,963 | 4.3670 | 0.00% |
| 1,024 | Parquet-BSS-Zstd | 254,155,653 | 1.6335 | — |
| 1,024 | Parquet-Zstd-Dict | 92,475,996 | 4.4894 | — |
| 1,024 | Parquet-Zstd-Plain | 103,035,743 | 4.0293 | — |
| 2,048 | M2S-CR | 80,094,840 | 5.1833 | 0.79% |
| 2,048 | M2S-Star-ZM | 80,299,080 | 5.1701 | 0.79% |
| 2,048 | M2S-Uni | 79,701,936 | 5.2089 | 0.00% |
| 2,048 | Parquet-BSS-Zstd | 245,596,930 | 1.6904 | — |
| 2,048 | Parquet-Zstd-Dict | 68,911,709 | 6.0245 | — |
| 2,048 | Parquet-Zstd-Plain | 83,663,681 | 4.9622 | — |
| 4,096 | M2S-CR | 70,580,368 | 5.8821 | 0.31% |
| 4,096 | M2S-Star-ZM | 70,683,968 | 5.8734 | 0.31% |
| 4,096 | M2S-Uni | 70,403,884 | 5.8968 | 0.00% |
| 4,096 | Parquet-BSS-Zstd | 245,684,539 | 1.6898 | — |
| 4,096 | Parquet-Zstd-Dict | 55,222,654 | 7.5179 | — |
| 4,096 | Parquet-Zstd-Plain | 72,365,579 | 5.7370 | — |
| 16,384 | M2S-CR | 64,531,781 | 6.4334 | 0.30% |
| 16,384 | M2S-Star-ZM | 64,558,421 | 6.4307 | 0.30% |
| 16,384 | M2S-Uni | 64,360,398 | 6.4505 | 0.00% |
| 16,384 | Parquet-BSS-Zstd | 241,966,301 | 1.7158 | — |
| 16,384 | Parquet-Zstd-Dict | 43,981,349 | 9.4394 | — |
| 16,384 | Parquet-Zstd-Plain | 62,398,647 | 6.6533 | — |
| 65,536 | M2S-CR | 59,521,066 | 6.9750 | 0.36% |
| 65,536 | M2S-Star-ZM | 59,529,946 | 6.9739 | 0.36% |
| 65,536 | M2S-Uni | 59,494,448 | 6.9781 | 0.00% |
| 65,536 | Parquet-BSS-Zstd | 233,678,520 | 1.7766 | — |
| 65,536 | Parquet-Zstd-Dict | 42,024,373 | 9.8790 | — |
| 65,536 | Parquet-Zstd-Plain | 62,434,235 | 6.6495 | — |

## Selective queries

The summary CSV lists all dataset-level medians and Pareto membership over the 15 format and size combinations per dataset, query and cache regime. The table pools across representative datasets by taking the median of their P50 latencies.

| Rows | Format | Regime | Q1 ms | Q3 ms | Q5 ms |
| ---: | --- | --- | ---: | ---: | ---: |
| 1,024 | M2S-Star-ZM | Cold file | 37.656 | 4.679 | 8.127 |
| 1,024 | M2S-Star-ZM | In memory | 33.548 | 0.403 | 0.126 |
| 1,024 | M2S-Star-ZM | Warm file | 34.906 | 0.510 | 0.180 |
| 1,024 | Parquet-Zstd-Dict | Cold file | 115.256 | 15.546 | 5.465 |
| 1,024 | Parquet-Zstd-Dict | In memory | 70.307 | 1.472 | 1.192 |
| 1,024 | Parquet-Zstd-Dict | Warm file | 69.409 | 1.515 | 1.277 |
| 1,024 | Parquet-Zstd-Plain | Cold file | 147.769 | 15.381 | 6.448 |
| 1,024 | Parquet-Zstd-Plain | In memory | 74.062 | 1.653 | 1.231 |
| 1,024 | Parquet-Zstd-Plain | Warm file | 78.858 | 1.771 | 1.285 |
| 2,048 | M2S-Star-ZM | Cold file | 36.335 | 13.010 | 4.628 |
| 2,048 | M2S-Star-ZM | In memory | 33.685 | 0.560 | 0.191 |
| 2,048 | M2S-Star-ZM | Warm file | 34.455 | 0.692 | 0.223 |
| 2,048 | Parquet-Zstd-Dict | Cold file | 50.354 | 11.376 | 3.293 |
| 2,048 | Parquet-Zstd-Dict | In memory | 44.334 | 0.958 | 0.923 |
| 2,048 | Parquet-Zstd-Dict | Warm file | 45.585 | 1.024 | 0.969 |
| 2,048 | Parquet-Zstd-Plain | Cold file | 61.516 | 12.358 | 4.241 |
| 2,048 | Parquet-Zstd-Plain | In memory | 58.946 | 1.355 | 0.796 |
| 2,048 | Parquet-Zstd-Plain | Warm file | 57.282 | 1.392 | 1.045 |
| 4,096 | M2S-Star-ZM | Cold file | 34.824 | 8.377 | 2.668 |
| 4,096 | M2S-Star-ZM | In memory | 31.142 | 0.494 | 0.098 |
| 4,096 | M2S-Star-ZM | Warm file | 31.374 | 0.452 | 0.126 |
| 4,096 | Parquet-Zstd-Dict | Cold file | 36.581 | 5.703 | 3.361 |
| 4,096 | Parquet-Zstd-Dict | In memory | 35.995 | 0.675 | 0.480 |
| 4,096 | Parquet-Zstd-Dict | Warm file | 31.257 | 0.795 | 0.634 |
| 4,096 | Parquet-Zstd-Plain | Cold file | 52.697 | 6.472 | 3.311 |
| 4,096 | Parquet-Zstd-Plain | In memory | 46.580 | 1.193 | 0.692 |
| 4,096 | Parquet-Zstd-Plain | Warm file | 49.643 | 1.217 | 0.708 |
| 16,384 | M2S-Star-ZM | Cold file | 31.732 | 3.411 | 1.492 |
| 16,384 | M2S-Star-ZM | In memory | 29.990 | 0.295 | 0.176 |
| 16,384 | M2S-Star-ZM | Warm file | 29.957 | 0.291 | 0.201 |
| 16,384 | Parquet-Zstd-Dict | Cold file | 30.731 | 2.391 | 1.360 |
| 16,384 | Parquet-Zstd-Dict | In memory | 20.368 | 0.610 | 0.333 |
| 16,384 | Parquet-Zstd-Dict | Warm file | 20.654 | 0.511 | 0.454 |
| 16,384 | Parquet-Zstd-Plain | Cold file | 50.698 | 2.825 | 1.942 |
| 16,384 | Parquet-Zstd-Plain | In memory | 40.056 | 1.031 | 0.606 |
| 16,384 | Parquet-Zstd-Plain | Warm file | 39.446 | 1.004 | 0.657 |
| 65,536 | M2S-Star-ZM | Cold file | 32.443 | 2.278 | 1.233 |
| 65,536 | M2S-Star-ZM | In memory | 29.627 | 0.526 | 0.466 |
| 65,536 | M2S-Star-ZM | Warm file | 31.094 | 0.560 | 0.528 |
| 65,536 | Parquet-Zstd-Dict | Cold file | 22.249 | 1.947 | 1.079 |
| 65,536 | Parquet-Zstd-Dict | In memory | 16.239 | 0.522 | 0.344 |
| 65,536 | Parquet-Zstd-Dict | Warm file | 16.880 | 0.665 | 0.391 |
| 65,536 | Parquet-Zstd-Plain | Cold file | 46.619 | 2.096 | 1.378 |
| 65,536 | Parquet-Zstd-Plain | In memory | 38.923 | 0.992 | 0.738 |
| 65,536 | Parquet-Zstd-Plain | Warm file | 40.869 | 1.147 | 0.816 |
