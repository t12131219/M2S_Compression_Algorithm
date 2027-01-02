# Full-corpus granularity tradeoff

One warm-up and three timed trials per configuration, with seeded format order. All capacity trials verify binary64 bits. Pooled time sums per-dataset medians. Pooled CR divides total input bytes by total compressed bytes. Macro CR weights datasets equally.

Parquet uses Zstd level 3 with row-group statistics. Dict enables dictionaries, Plain disables dictionaries, and BSS uses byte-stream split. Q3 projects ceil(1% of columns) using a fixed dataset seed. Q5 uses the same high-pruning predicate at each granularity.

M2S uses native C++ over pread or an in-memory stream. Parquet uses a PyArrow ParquetFile with preloaded metadata, single-threaded reads and Arrow C++ greater/filter/sum kernels. The M2S file timer includes stream-header reads. The Parquet timer includes Python dispatch and scan materialization. Both scan paths verify projections bitwise outside the timer. Q5 verifies sum within tolerance and exact match count. Warm trials prefault the file. Cold trials require zero guest file pages resident after fadvise, as reported by mincore. Host and device cache residency are outside this protocol.

## Capacity and throughput

| Rows | Format | Bytes | Macro CR | Pooled CR | Encode MB/s | Decode MB/s |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1,024 | M2S-CR | 170,671,491 | 4.4523 | 4.4542 | 292.34 | 1508.67 |
| 1,024 | M2S-Star-ZM | 171,422,019 | 4.4292 | 4.4347 | 283.09 | 1489.25 |
| 1,024 | M2S-Uni | 180,810,183 | 4.0442 | 4.2045 | 398.18 | 1792.28 |
| 1,024 | Parquet-BSS-Zstd | 478,893,742 | 2.2356 | 1.5874 | 264.76 | 598.76 |
| 1,024 | Parquet-Zstd-Dict | 275,817,873 | 2.9732 | 2.7562 | 173.31 | 560.20 |
| 1,024 | Parquet-Zstd-Plain | 269,798,909 | 2.8886 | 2.8177 | 225.58 | 530.57 |
| 2,048 | M2S-CR | 154,374,529 | 4.6119 | 4.9245 | 379.42 | 1332.72 |
| 2,048 | M2S-Star-ZM | 154,751,457 | 4.5993 | 4.9125 | 374.33 | 1414.27 |
| 2,048 | M2S-Uni | 166,306,422 | 4.1346 | 4.5711 | 431.44 | 1553.90 |
| 2,048 | Parquet-BSS-Zstd | 464,001,151 | 2.3599 | 1.6384 | 321.46 | 736.57 |
| 2,048 | Parquet-Zstd-Dict | 230,472,868 | 3.5429 | 3.2985 | 232.36 | 748.61 |
| 2,048 | Parquet-Zstd-Plain | 234,734,234 | 3.2166 | 3.2386 | 282.37 | 669.40 |
| 4,096 | M2S-CR | 146,911,310 | 4.5403 | 5.1746 | 446.73 | 1383.06 |
| 4,096 | M2S-Star-ZM | 147,106,758 | 4.5338 | 5.1677 | 428.88 | 1560.94 |
| 4,096 | M2S-Uni | 158,023,419 | 4.0993 | 4.8107 | 471.65 | 1523.30 |
| 4,096 | Parquet-BSS-Zstd | 462,281,384 | 2.3888 | 1.6445 | 410.39 | 817.79 |
| 4,096 | Parquet-Zstd-Dict | 202,725,729 | 4.0235 | 3.7499 | 305.85 | 997.84 |
| 4,096 | Parquet-Zstd-Plain | 213,721,748 | 3.4489 | 3.5570 | 317.34 | 732.37 |
| 16,384 | M2S-CR | 142,433,820 | 4.4278 | 5.3373 | 527.98 | 1491.98 |
| 16,384 | M2S-Star-ZM | 142,490,020 | 4.4256 | 5.3352 | 500.16 | 1504.63 |
| 16,384 | M2S-Uni | 150,688,039 | 4.0598 | 5.0449 | 571.39 | 1609.98 |
| 16,384 | Parquet-BSS-Zstd | 456,116,333 | 2.4508 | 1.6667 | 474.40 | 887.10 |
| 16,384 | Parquet-Zstd-Dict | 176,999,047 | 4.6430 | 4.2950 | 390.77 | 1110.61 |
| 16,384 | Parquet-Zstd-Plain | 193,176,933 | 3.7245 | 3.9353 | 379.54 | 875.41 |
| 65,536 | M2S-CR | 137,241,670 | 4.2963 | 5.5392 | 533.78 | 1383.86 |
| 65,536 | M2S-Star-ZM | 137,264,190 | 4.2951 | 5.5383 | 510.16 | 1545.13 |
| 65,536 | M2S-Uni | 145,641,353 | 3.9319 | 5.2197 | 570.72 | 1417.25 |
| 65,536 | Parquet-BSS-Zstd | 444,386,024 | 2.5158 | 1.7107 | 392.20 | 878.87 |
| 65,536 | Parquet-Zstd-Dict | 170,236,947 | 4.8590 | 4.4656 | 423.38 | 1275.35 |
| 65,536 | Parquet-Zstd-Plain | 191,264,447 | 3.7684 | 3.9747 | 374.34 | 855.58 |

M2S-CR at 65,536 rows used the fewest pooled bytes (137,241,670 B, 5.5392×). Parquet-Zstd-Dict at 65,536 rows had the highest equal-weight dataset CR (4.8590×).

## ElectricityLD sparse mini-block estimator

The 64-point sketch leaves at most two samples per 128-row mini-block at 4,096 rows or larger. A singleton produced identical bounds and a near-constant estimate of about 0.56 bits/value. This made unrelated step regimes look like cheap residual edges. The Round 4 review measured 205,821,847 B at 16,384 rows and 206,203,089 B at 65,536 rows before the fix. [Reviewer results](../docs/astra_round4_review_report.md)

Larger chunks now combine whole-chunk residual and adjacent-delta bounds with block estimates supported by at least four samples. Chunks up to 1,024 rows retain their published estimator for exact byte reproducibility.

| Rows | Format | Bytes | CR | MV-A column payloads |
| ---: | --- | ---: | ---: | ---: |
| 1,024 | M2S-CR | 95,266,578 | 4.3579 | 0.42% |
| 1,024 | M2S-Star-ZM | 95,672,098 | 4.3394 | 0.42% |
| 1,024 | M2S-Uni | 95,066,963 | 4.3670 | 0.00% |
| 1,024 | Parquet-BSS-Zstd | 254,155,653 | 1.6335 | — |
| 1,024 | Parquet-Zstd-Dict | 92,475,996 | 4.4894 | — |
| 1,024 | Parquet-Zstd-Plain | 103,035,743 | 4.0293 | — |
| 2,048 | M2S-CR | 80,005,740 | 5.1891 | 0.62% |
| 2,048 | M2S-Star-ZM | 80,209,980 | 5.1759 | 0.62% |
| 2,048 | M2S-Uni | 79,701,936 | 5.2089 | 0.00% |
| 2,048 | Parquet-BSS-Zstd | 245,596,930 | 1.6904 | — |
| 2,048 | Parquet-Zstd-Dict | 68,911,709 | 6.0245 | — |
| 2,048 | Parquet-Zstd-Plain | 83,663,681 | 4.9622 | — |
| 4,096 | M2S-CR | 70,590,899 | 5.8812 | 0.25% |
| 4,096 | M2S-Star-ZM | 70,694,499 | 5.8726 | 0.25% |
| 4,096 | M2S-Uni | 70,403,884 | 5.8968 | 0.00% |
| 4,096 | Parquet-BSS-Zstd | 245,684,539 | 1.6898 | — |
| 4,096 | Parquet-Zstd-Dict | 55,222,654 | 7.5179 | — |
| 4,096 | Parquet-Zstd-Plain | 72,365,579 | 5.7370 | — |
| 16,384 | M2S-CR | 64,534,124 | 6.4332 | 0.27% |
| 16,384 | M2S-Star-ZM | 64,560,764 | 6.4305 | 0.27% |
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
| 1,024 | M2S-Star-ZM | Cold file | 17.917 | 3.468 | 5.767 |
| 1,024 | M2S-Star-ZM | In memory | 13.582 | 0.218 | 0.058 |
| 1,024 | M2S-Star-ZM | Warm file | 16.386 | 0.286 | 0.098 |
| 1,024 | Parquet-Zstd-Dict | Cold file | 112.049 | 14.791 | 4.776 |
| 1,024 | Parquet-Zstd-Dict | In memory | 62.441 | 1.419 | 1.204 |
| 1,024 | Parquet-Zstd-Dict | Warm file | 64.664 | 1.468 | 1.201 |
| 1,024 | Parquet-Zstd-Plain | Cold file | 134.507 | 13.472 | 5.584 |
| 1,024 | Parquet-Zstd-Plain | In memory | 68.729 | 1.370 | 1.146 |
| 1,024 | Parquet-Zstd-Plain | Warm file | 70.589 | 1.536 | 1.216 |
| 2,048 | M2S-Star-ZM | Cold file | 16.974 | 11.943 | 4.368 |
| 2,048 | M2S-Star-ZM | In memory | 14.814 | 0.262 | 0.085 |
| 2,048 | M2S-Star-ZM | Warm file | 15.798 | 0.347 | 0.113 |
| 2,048 | Parquet-Zstd-Dict | Cold file | 46.982 | 8.814 | 3.479 |
| 2,048 | Parquet-Zstd-Dict | In memory | 43.332 | 0.831 | 0.653 |
| 2,048 | Parquet-Zstd-Dict | Warm file | 43.961 | 0.918 | 0.816 |
| 2,048 | Parquet-Zstd-Plain | Cold file | 58.683 | 10.314 | 4.193 |
| 2,048 | Parquet-Zstd-Plain | In memory | 55.638 | 1.234 | 0.740 |
| 2,048 | Parquet-Zstd-Plain | Warm file | 57.511 | 1.283 | 0.809 |
| 4,096 | M2S-Star-ZM | Cold file | 16.299 | 7.118 | 2.391 |
| 4,096 | M2S-Star-ZM | In memory | 12.975 | 0.246 | 0.065 |
| 4,096 | M2S-Star-ZM | Warm file | 14.656 | 0.276 | 0.089 |
| 4,096 | Parquet-Zstd-Dict | Cold file | 34.962 | 4.681 | 2.686 |
| 4,096 | Parquet-Zstd-Dict | In memory | 30.808 | 0.585 | 0.410 |
| 4,096 | Parquet-Zstd-Dict | Warm file | 30.997 | 0.655 | 0.536 |
| 4,096 | Parquet-Zstd-Plain | Cold file | 50.153 | 5.610 | 2.685 |
| 4,096 | Parquet-Zstd-Plain | In memory | 46.877 | 1.048 | 0.624 |
| 4,096 | Parquet-Zstd-Plain | Warm file | 47.055 | 1.146 | 0.625 |
| 16,384 | M2S-Star-ZM | Cold file | 15.629 | 2.503 | 1.422 |
| 16,384 | M2S-Star-ZM | In memory | 13.643 | 0.152 | 0.093 |
| 16,384 | M2S-Star-ZM | Warm file | 14.092 | 0.178 | 0.134 |
| 16,384 | Parquet-Zstd-Dict | Cold file | 27.361 | 2.007 | 1.117 |
| 16,384 | Parquet-Zstd-Dict | In memory | 19.892 | 0.439 | 0.252 |
| 16,384 | Parquet-Zstd-Dict | Warm file | 20.403 | 0.419 | 0.319 |
| 16,384 | Parquet-Zstd-Plain | Cold file | 47.153 | 2.498 | 1.464 |
| 16,384 | Parquet-Zstd-Plain | In memory | 38.208 | 0.971 | 0.532 |
| 16,384 | Parquet-Zstd-Plain | Warm file | 38.934 | 0.963 | 0.544 |
| 65,536 | M2S-Star-ZM | Cold file | 16.847 | 1.156 | 1.169 |
| 65,536 | M2S-Star-ZM | In memory | 14.911 | 0.189 | 0.235 |
| 65,536 | M2S-Star-ZM | Warm file | 16.019 | 0.215 | 0.282 |
| 65,536 | Parquet-Zstd-Dict | Cold file | 20.757 | 1.271 | 0.974 |
| 65,536 | Parquet-Zstd-Dict | In memory | 19.087 | 0.480 | 0.282 |
| 65,536 | Parquet-Zstd-Dict | Warm file | 16.242 | 0.437 | 0.331 |
| 65,536 | Parquet-Zstd-Plain | Cold file | 45.342 | 1.752 | 1.311 |
| 65,536 | Parquet-Zstd-Plain | In memory | 39.669 | 0.861 | 0.656 |
| 65,536 | Parquet-Zstd-Plain | Warm file | 41.226 | 0.926 | 0.740 |
