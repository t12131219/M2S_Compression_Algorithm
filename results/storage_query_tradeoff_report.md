# Storage and query tradeoff

Inputs are full normalized real datasets in source order with 1,024 rows per chunk or row group. Each cell uses one warm-up and 5 seeded, format-randomized trials. P95 and P99 use linear interpolation. Projection and full scans were verified bit for bit. Q5 was checked against an ordered sum and match count.

Hot file trials prefault the file into the OS page cache using sequential reads. Cold trials fsync before the benchmark and require zero file pages resident immediately after POSIX_FADV_DONTNEED. Parquet uses an instrumented Python file adapter over pread, single-threaded operator execution, and row-group statistics for Q5. All Parquet variants use Zstd level 3 with statistics. Dict uses dictionaries, Plain uses plain encoding, and BSS uses byte-stream split. The granularity sweep separately measures preloaded metadata and Arrow C++ compute. Parquet timings include opening its format metadata and Python-driven predicate evaluation. Native file timings include reading the M2S stream header but exclude opening the file descriptor.

The absent-target counter subtracts decoded ancestors from post-filter zero-match chunks. Zone-map prunes are counted separately. Parquet row-group and M2S zone-map pruning can differ because Parquet stores binary64 statistics and M2S stores conservative binary32 bounds.

## Cold pread

| Dataset | Format | Query | CR | P50 ms | P95 ms | P99 ms | Bytes | Calls | Pruned | Without target request | Already decoded | Target payload avoided |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | ALP-ZM | Q1 Full | 5.5361 | 13.545 | 13.875 | 13.879 | 8462044 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star-ZM | Q1 Full | 7.3550 | 18.336 | 18.876 | 18.939 | 6358030 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-BSS-Zstd | Q1 Full | 1.7359 | 96.364 | 97.853 | 97.932 | 27199821 | 5756 | — | — | — | — |
| JenaClimate | M2S-MST | Q1 Full | 7.6962 | 19.357 | 20.052 | 20.179 | 6120091 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP | Q1 Full | 5.5662 | 13.173 | 13.778 | 13.787 | 8462044 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni-ZM | Q1 Full | 5.5361 | 12.930 | 13.722 | 13.819 | 8462044 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Uncompressed-Columnar | Q1 Full | 1.0000 | 19.663 | 20.600 | 20.610 | 47101712 | 5754 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star | Q1 Full | 7.4082 | 18.010 | 19.132 | 19.332 | 6358030 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd-Plain | Q1 Full | 3.0236 | 199.178 | 206.670 | 207.627 | 15643312 | 5756 | — | — | — | — |
| JenaClimate | Zstd | Q1 Full | 3.2075 | 53.863 | 55.453 | 55.494 | 14684718 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni | Q1 Full | 5.5662 | 13.514 | 14.143 | 14.236 | 8462044 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd-Dict | Q1 Full | 2.7399 | 191.310 | 219.624 | 224.271 | 17256484 | 5756 | — | — | — | — |
| JenaClimate | Zstd-ZM | Q1 Full | 3.1975 | 54.871 | 57.240 | 57.591 | 14684718 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-MST-ZM | Q1 Full | 7.6388 | 20.112 | 20.834 | 20.836 | 6120091 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP-ZM | Q3 Projection 25% | 5.5361 | 6.067 | 7.221 | 7.357 | 2170892 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Zstd | Q3 Projection 25% | 3.2075 | 16.194 | 16.732 | 16.836 | 3797601 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Zstd-ZM | Q3 Projection 25% | 3.1975 | 15.943 | 16.734 | 16.823 | 3797601 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star-ZM | Q3 Projection 25% | 7.3550 | 5.215 | 5.616 | 5.620 | 1511851 | 3773 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP | Q3 Projection 25% | 5.5662 | 5.807 | 7.328 | 7.436 | 2170892 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 177.482 | 182.174 | 182.581 | 13457632 | 1644 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd-Plain | Q3 Projection 25% | 3.0236 | 168.411 | 172.638 | 173.109 | 4523863 | 1646 | — | — | — | — |
| JenaClimate | M2S-Star | Q3 Projection 25% | 7.4082 | 5.078 | 6.026 | 6.037 | 1511851 | 3773 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni | Q3 Projection 25% | 5.5662 | 5.966 | 7.183 | 7.291 | 2170892 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-MST | Q3 Projection 25% | 7.6962 | 5.492 | 5.802 | 5.803 | 1610537 | 4105 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni-ZM | Q3 Projection 25% | 5.5361 | 6.637 | 6.695 | 6.705 | 2170892 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd-Dict | Q3 Projection 25% | 2.7399 | 179.219 | 195.838 | 198.654 | 4844761 | 1646 | — | — | — | — |
| JenaClimate | Parquet-BSS-Zstd | Q3 Projection 25% | 1.7359 | 236.350 | 241.679 | 241.681 | 7974230 | 1646 | — | — | — | — |
| JenaClimate | M2S-MST-ZM | Q3 Projection 25% | 7.6388 | 5.670 | 6.157 | 6.250 | 1610537 | 4105 | 0 | 0 | 0 | 0 |
| JenaClimate | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 61.447 | 62.016 | 62.084 | 4576824 | 559 | 0 | 263 | 0 | 263 |
| JenaClimate | M2S-Star | Q5 Filter-SUM | 7.4082 | 3.727 | 3.923 | 3.936 | 646826 | 1931 | 0 | 263 | 161 | 102 |
| JenaClimate | M2S-Star-ZM | Q5 Filter-SUM | 7.3550 | 5.483 | 5.604 | 5.620 | 257644 | 1430 | 262 | 1 | 0 | 1 |
| JenaClimate | M2S-MST | Q5 Filter-SUM | 7.6962 | 4.272 | 4.651 | 4.651 | 878912 | 2487 | 0 | 263 | 186 | 77 |
| JenaClimate | M2S-Uni-ZM | Q5 Filter-SUM | 5.5361 | 5.285 | 82.585 | 97.888 | 400010 | 1418 | 262 | 1 | 0 | 1 |
| JenaClimate | M2S-Uni | Q5 Filter-SUM | 5.5662 | 7.116 | 7.408 | 7.415 | 703462 | 1531 | 0 | 263 | 0 | 263 |
| JenaClimate | M2S-MST-ZM | Q5 Filter-SUM | 7.6388 | 5.002 | 5.376 | 5.430 | 309526 | 1542 | 262 | 1 | 1 | 0 |
| JenaClimate | Parquet-Zstd-Dict | Q5 Filter-SUM | 2.7399 | 48.389 | 52.563 | 52.770 | 1491199 | 298 | 263 | 0 | 0 | 0 |
| JenaClimate | Zstd | Q5 Filter-SUM | 3.2075 | 59.353 | 62.284 | 62.761 | 1243002 | 1531 | 0 | 263 | 0 | 263 |
| JenaClimate | Parquet-Zstd-Plain | Q5 Filter-SUM | 3.0236 | 51.194 | 52.412 | 52.457 | 1383859 | 298 | 263 | 0 | 0 | 0 |
| JenaClimate | Zstd-ZM | Q5 Filter-SUM | 3.1975 | 43.698 | 44.613 | 44.737 | 741651 | 1418 | 262 | 1 | 0 | 1 |
| JenaClimate | ALP | Q5 Filter-SUM | 5.5662 | 7.127 | 7.434 | 7.444 | 703462 | 1531 | 0 | 263 | 0 | 263 |
| JenaClimate | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.7359 | 61.100 | 61.883 | 62.031 | 2011656 | 298 | 263 | 0 | 0 | 0 |
| JenaClimate | ALP-ZM | Q5 Filter-SUM | 5.5361 | 5.303 | 5.734 | 5.783 | 400010 | 1418 | 262 | 1 | 0 | 1 |
| Weather | M2S-MST | Q1 Full | 7.5176 | 3.437 | 3.564 | 3.566 | 1177629 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST-ZM | Q1 Full | 7.4622 | 4.007 | 4.229 | 4.237 | 1177629 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Zstd | Q1 Full | 3.5683 | 8.690 | 8.747 | 8.755 | 2481020 | 2238 | 0 | 0 | 0 | 0 |
| Weather | ALP | Q1 Full | 5.3378 | 2.434 | 2.704 | 2.712 | 1658536 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Parquet-BSS-Zstd | Q1 Full | 2.0141 | 28.639 | 38.923 | 40.580 | 4460979 | 1094 | — | — | — | — |
| Weather | Parquet-Zstd-Dict | Q1 Full | 2.9494 | 16.965 | 19.213 | 19.659 | 3067163 | 1094 | — | — | — | — |
| Weather | Zstd-ZM | Q1 Full | 3.5557 | 8.885 | 9.218 | 9.263 | 2481020 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni-ZM | Q1 Full | 5.5131 | 2.531 | 2.740 | 2.747 | 1597066 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Uncompressed-Columnar | Q1 Full | 1.0000 | 3.431 | 3.552 | 3.559 | 8852928 | 1092 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star | Q1 Full | 7.2834 | 3.135 | 3.192 | 3.203 | 1215496 | 2238 | 0 | 0 | 0 | 0 |
| Weather | ALP-ZM | Q1 Full | 5.3098 | 2.373 | 2.633 | 2.641 | 1658536 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star-ZM | Q1 Full | 7.2314 | 3.273 | 3.398 | 3.407 | 1215496 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Parquet-Zstd-Plain | Q1 Full | 3.3375 | 16.990 | 18.156 | 18.193 | 2718123 | 1094 | — | — | — | — |
| Weather | M2S-Uni | Q1 Full | 5.5432 | 2.400 | 2.584 | 2.609 | 1597066 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST-ZM | Q3 Projection 25% | 7.4622 | 1.723 | 1.851 | 1.874 | 416477 | 934 | 0 | 0 | 0 | 0 |
| Weather | Zstd | Q3 Projection 25% | 3.5683 | 2.974 | 3.306 | 3.352 | 581378 | 678 | 0 | 0 | 0 | 0 |
| Weather | Zstd-ZM | Q3 Projection 25% | 3.5557 | 2.893 | 3.018 | 3.023 | 581378 | 678 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star-ZM | Q3 Projection 25% | 7.2314 | 1.698 | 1.759 | 1.762 | 371867 | 806 | 0 | 0 | 0 | 0 |
| Weather | ALP-ZM | Q3 Projection 25% | 5.3098 | 1.831 | 1.894 | 1.903 | 406418 | 678 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST | Q3 Projection 25% | 7.5176 | 1.889 | 2.082 | 2.093 | 416477 | 934 | 0 | 0 | 0 | 0 |
| Weather | Parquet-BSS-Zstd | Q3 Projection 25% | 2.0141 | 31.623 | 33.375 | 33.547 | 1123951 | 314 | — | — | — | — |
| Weather | M2S-Star | Q3 Projection 25% | 7.2834 | 1.480 | 1.598 | 1.612 | 371867 | 806 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni | Q3 Projection 25% | 5.5432 | 1.410 | 1.478 | 1.488 | 348922 | 678 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni-ZM | Q3 Projection 25% | 5.5131 | 1.493 | 1.553 | 1.553 | 348922 | 678 | 0 | 0 | 0 | 0 |
| Weather | Parquet-Zstd-Dict | Q3 Projection 25% | 2.9494 | 28.452 | 30.700 | 31.014 | 872688 | 314 | — | — | — | — |
| Weather | ALP | Q3 Projection 25% | 5.3378 | 2.396 | 2.490 | 2.503 | 406418 | 678 | 0 | 0 | 0 | 0 |
| Weather | Parquet-Zstd-Plain | Q3 Projection 25% | 3.3375 | 28.003 | 31.550 | 31.855 | 773504 | 314 | — | — | — | — |
| Weather | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 3.408 | 3.609 | 3.615 | 2529408 | 312 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star | Q5 Filter-SUM | 7.2834 | 7.256 | 8.405 | 8.571 | 115928 | 224 | 0 | 33 | 0 | 33 |
| Weather | Zstd | Q5 Filter-SUM | 3.5683 | 10.076 | 10.612 | 10.616 | 183101 | 196 | 0 | 33 | 0 | 33 |
| Weather | Parquet-Zstd-Plain | Q5 Filter-SUM | 3.3375 | 6.587 | 8.258 | 8.480 | 278614 | 40 | 33 | 0 | 0 | 0 |
| Weather | Parquet-Zstd-Dict | Q5 Filter-SUM | 2.9494 | 7.529 | 8.952 | 9.035 | 312378 | 40 | 33 | 0 | 0 | 0 |
| Weather | M2S-Uni-ZM | Q5 Filter-SUM | 5.5131 | 6.880 | 7.401 | 7.415 | 57792 | 182 | 33 | 0 | 0 | 0 |
| Weather | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 9.226 | 9.565 | 9.572 | 577216 | 71 | 0 | 33 | 0 | 33 |
| Weather | Parquet-BSS-Zstd | Q5 Filter-SUM | 2.0141 | 6.459 | 6.861 | 6.908 | 355808 | 40 | 33 | 0 | 0 | 0 |
| Weather | M2S-Star-ZM | Q5 Filter-SUM | 7.2314 | 1.133 | 1.259 | 1.273 | 67738 | 210 | 33 | 0 | 0 | 0 |
| Weather | M2S-MST-ZM | Q5 Filter-SUM | 7.4622 | 1.247 | 1.326 | 1.334 | 83417 | 240 | 33 | 0 | 0 | 0 |
| Weather | ALP | Q5 Filter-SUM | 5.3378 | 8.995 | 11.243 | 11.658 | 105982 | 196 | 0 | 33 | 0 | 33 |
| Weather | Zstd-ZM | Q5 Filter-SUM | 3.5557 | 8.314 | 9.829 | 10.065 | 102979 | 182 | 33 | 0 | 0 | 0 |
| Weather | ALP-ZM | Q5 Filter-SUM | 5.3098 | 7.027 | 9.480 | 9.764 | 57792 | 182 | 33 | 0 | 0 | 0 |
| Weather | M2S-Uni | Q5 Filter-SUM | 5.5432 | 8.764 | 9.194 | 9.221 | 105982 | 196 | 0 | 33 | 0 | 33 |
| Weather | M2S-MST | Q5 Filter-SUM | 7.5176 | 1.175 | 1.642 | 1.719 | 131607 | 254 | 0 | 33 | 0 | 33 |
| Electricity | M2S-MST | Q1 Full | 6.3434 | 29.269 | 35.768 | 36.896 | 10648680 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Zstd-ZM | Q1 Full | 4.2057 | 90.786 | 91.887 | 92.028 | 15994459 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Star-ZM | Q1 Full | 6.2667 | 26.593 | 26.944 | 26.961 | 10712283 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-MST-ZM | Q1 Full | 6.3039 | 29.335 | 29.726 | 29.756 | 10648680 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Zstd | Q1 Full | 4.2233 | 94.116 | 95.778 | 96.009 | 15994459 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Star | Q1 Full | 6.3057 | 26.905 | 27.753 | 27.835 | 10712283 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | ALP | Q1 Full | 5.9784 | 20.413 | 21.320 | 21.332 | 11298772 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Plain | Q1 Full | 3.8982 | 158.980 | 175.675 | 177.271 | 17393885 | 8348 | — | — | — | — |
| Electricity | Uncompressed-Columnar | Q1 Full | 1.0000 | 31.962 | 32.706 | 32.765 | 67548672 | 8346 | 0 | 0 | 0 | 0 |
| Electricity | ALP-ZM | Q1 Full | 5.9433 | 19.786 | 21.317 | 21.524 | 11298772 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Uni-ZM | Q1 Full | 5.9536 | 20.689 | 22.347 | 22.634 | 11279058 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Dict | Q1 Full | 3.8176 | 127.908 | 129.685 | 129.719 | 17759733 | 8348 | — | — | — | — |
| Electricity | M2S-Uni | Q1 Full | 5.9889 | 20.320 | 21.103 | 21.113 | 11279058 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-BSS-Zstd | Q1 Full | 5.0157 | 112.670 | 119.333 | 119.700 | 13532930 | 8348 | — | — | — | — |
| Electricity | M2S-Star-ZM | Q3 Projection 25% | 6.2667 | 8.577 | 8.894 | 8.913 | 3083138 | 4792 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-BSS-Zstd | Q3 Projection 25% | 5.0157 | 43.759 | 45.138 | 45.324 | 4116593 | 2108 | — | — | — | — |
| Electricity | Zstd | Q3 Projection 25% | 4.2233 | 23.743 | 24.669 | 24.736 | 4060514 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-MST-ZM | Q3 Projection 25% | 6.3039 | 11.322 | 12.716 | 12.781 | 4364999 | 6730 | 0 | 0 | 0 | 0 |
| Electricity | Zstd-ZM | Q3 Projection 25% | 4.2057 | 23.380 | 24.821 | 24.941 | 4060514 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Uni | Q3 Projection 25% | 5.9889 | 7.090 | 7.752 | 7.823 | 2840492 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 176.468 | 178.751 | 178.866 | 17044992 | 2106 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Dict | Q3 Projection 25% | 3.8176 | 41.296 | 43.162 | 43.444 | 5216210 | 2108 | — | — | — | — |
| Electricity | M2S-Star | Q3 Projection 25% | 6.3057 | 8.924 | 9.221 | 9.264 | 3083138 | 4792 | 0 | 0 | 0 | 0 |
| Electricity | ALP-ZM | Q3 Projection 25% | 5.9433 | 6.781 | 6.995 | 7.037 | 2848106 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-MST | Q3 Projection 25% | 6.3434 | 11.960 | 12.603 | 12.722 | 4364999 | 6730 | 0 | 0 | 0 | 0 |
| Electricity | ALP | Q3 Projection 25% | 5.9784 | 7.411 | 7.702 | 7.757 | 2848106 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Uni-ZM | Q3 Projection 25% | 5.9536 | 6.428 | 7.288 | 7.322 | 2840492 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Plain | Q3 Projection 25% | 3.8982 | 54.410 | 56.584 | 56.981 | 5095842 | 2108 | — | — | — | — |
| Electricity | Zstd | Q5 Filter-SUM | 4.2233 | 8.365 | 8.631 | 8.643 | 28553 | 94 | 0 | 19 | 0 | 19 |
| Electricity | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 4.994 | 5.039 | 5.045 | 267776 | 33 | 0 | 19 | 0 | 19 |
| Electricity | ALP-ZM | Q5 Filter-SUM | 5.9433 | 6.716 | 6.795 | 6.795 | 23014 | 82 | 19 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Dict | Q5 Filter-SUM | 3.8176 | 7.211 | 8.242 | 8.392 | 1048049 | 16 | 19 | 0 | 0 | 0 |
| Electricity | M2S-MST-ZM | Q5 Filter-SUM | 6.3039 | 11.453 | 11.563 | 11.581 | 94721 | 190 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Star | Q5 Filter-SUM | 6.3057 | 9.582 | 9.704 | 9.727 | 34599 | 114 | 0 | 19 | 0 | 19 |
| Electricity | ALP | Q5 Filter-SUM | 5.9784 | 7.893 | 7.957 | 7.965 | 23376 | 94 | 0 | 19 | 0 | 19 |
| Electricity | Parquet-Zstd-Plain | Q5 Filter-SUM | 3.8982 | 7.146 | 7.388 | 7.412 | 941744 | 16 | 19 | 0 | 0 | 0 |
| Electricity | Zstd-ZM | Q5 Filter-SUM | 4.2057 | 6.895 | 7.168 | 7.217 | 28096 | 82 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Star-ZM | Q5 Filter-SUM | 6.2667 | 8.053 | 8.077 | 8.077 | 34332 | 102 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Uni | Q5 Filter-SUM | 5.9889 | 8.038 | 8.217 | 8.230 | 20736 | 94 | 0 | 19 | 0 | 19 |
| Electricity | M2S-MST | Q5 Filter-SUM | 6.3434 | 12.315 | 12.576 | 12.624 | 94988 | 202 | 0 | 19 | 0 | 19 |
| Electricity | Parquet-BSS-Zstd | Q5 Filter-SUM | 5.0157 | 6.879 | 7.391 | 7.455 | 935582 | 16 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Uni-ZM | Q5 Filter-SUM | 5.9536 | 6.714 | 6.791 | 6.796 | 20469 | 82 | 19 | 0 | 0 | 0 |
| Traffic | M2S-Uni-ZM | Q1 Full | 4.8508 | 38.833 | 41.026 | 41.267 | 24816877 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-BSS-Zstd | Q1 Full | 1.1646 | 190.817 | 194.629 | 195.391 | 103946959 | 15518 | — | — | — | — |
| Traffic | Parquet-Zstd-Plain | Q1 Full | 2.0158 | 257.140 | 276.269 | 278.392 | 60082149 | 15518 | — | — | — | — |
| Traffic | ALP | Q1 Full | 4.8648 | 38.634 | 40.406 | 40.606 | 24869212 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Dict | Q1 Full | 1.8643 | 257.875 | 271.032 | 271.651 | 64959350 | 15518 | — | — | — | — |
| Traffic | M2S-Star-ZM | Q1 Full | 5.8855 | 67.190 | 90.886 | 93.430 | 20432091 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-MST-ZM | Q1 Full | 6.3867 | 82.348 | 85.501 | 85.801 | 18819019 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Uncompressed-Columnar | Q1 Full | 1.0000 | 55.087 | 55.750 | 55.784 | 120983424 | 15516 | 0 | 0 | 0 | 0 |
| Traffic | Zstd-ZM | Q1 Full | 2.0972 | 145.469 | 148.060 | 148.098 | 57565188 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star | Q1 Full | 5.9212 | 68.030 | 70.973 | 71.289 | 20432091 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Uni | Q1 Full | 4.8750 | 39.059 | 40.449 | 40.681 | 24816877 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-MST | Q1 Full | 6.4288 | 83.172 | 88.788 | 89.582 | 18819019 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | ALP-ZM | Q1 Full | 4.8406 | 39.059 | 54.433 | 57.361 | 24869212 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Zstd | Q1 Full | 2.1017 | 145.905 | 148.608 | 148.894 | 57565188 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star | Q3 Projection 25% | 5.9212 | 20.262 | 21.550 | 21.742 | 6012648 | 8922 | 0 | 0 | 0 | 0 |
| Traffic | Zstd | Q3 Projection 25% | 2.1017 | 44.779 | 46.743 | 46.836 | 14332493 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star-ZM | Q3 Projection 25% | 5.8855 | 21.039 | 21.945 | 22.007 | 6012648 | 8922 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Plain | Q3 Projection 25% | 2.0158 | 153.745 | 155.722 | 155.749 | 16211207 | 3890 | — | — | — | — |
| Traffic | M2S-Uni-ZM | Q3 Projection 25% | 4.8508 | 16.072 | 16.281 | 16.314 | 6201687 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Uni | Q3 Projection 25% | 4.8750 | 14.362 | 14.942 | 14.978 | 6201687 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | ALP | Q3 Projection 25% | 4.8648 | 13.301 | 14.944 | 15.260 | 6217508 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Dict | Q3 Projection 25% | 1.8643 | 128.796 | 135.104 | 135.489 | 17513109 | 3890 | — | — | — | — |
| Traffic | ALP-ZM | Q3 Projection 25% | 4.8406 | 15.974 | 16.728 | 16.870 | 6217508 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | M2S-MST-ZM | Q3 Projection 25% | 6.3867 | 36.841 | 39.639 | 39.722 | 9204084 | 14858 | 0 | 0 | 0 | 0 |
| Traffic | Zstd-ZM | Q3 Projection 25% | 2.0972 | 42.732 | 46.796 | 47.585 | 14332493 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-BSS-Zstd | Q3 Projection 25% | 1.1646 | 170.036 | 187.852 | 189.700 | 27287889 | 3890 | — | — | — | — |
| Traffic | M2S-MST | Q3 Projection 25% | 6.4288 | 36.545 | 38.874 | 39.180 | 9204084 | 14858 | 0 | 0 | 0 | 0 |
| Traffic | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 60.591 | 65.106 | 65.127 | 30316032 | 3888 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star-ZM | Q5 Filter-SUM | 5.8855 | 6.675 | 7.310 | 7.402 | 35568 | 86 | 11 | 0 | 0 | 0 |
| Traffic | ALP | Q5 Filter-SUM | 4.8648 | 5.654 | 6.315 | 6.321 | 36551 | 70 | 0 | 11 | 0 | 11 |
| Traffic | Zstd | Q5 Filter-SUM | 2.1017 | 7.844 | 8.114 | 8.166 | 85139 | 70 | 0 | 11 | 0 | 11 |
| Traffic | Zstd-ZM | Q5 Filter-SUM | 2.0972 | 6.931 | 8.010 | 8.218 | 51851 | 66 | 11 | 0 | 0 | 0 |
| Traffic | ALP-ZM | Q5 Filter-SUM | 4.8406 | 5.492 | 5.772 | 5.828 | 21868 | 66 | 11 | 0 | 0 | 0 |
| Traffic | M2S-Uni | Q5 Filter-SUM | 4.8750 | 5.755 | 6.146 | 6.193 | 36551 | 70 | 0 | 11 | 0 | 11 |
| Traffic | M2S-Uni-ZM | Q5 Filter-SUM | 4.8508 | 6.083 | 6.302 | 6.344 | 21868 | 66 | 11 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Dict | Q5 Filter-SUM | 1.8643 | 11.491 | 12.283 | 12.349 | 1908874 | 16 | 11 | 0 | 0 | 0 |
| Traffic | M2S-MST | Q5 Filter-SUM | 6.4288 | 21.372 | 21.440 | 21.444 | 196403 | 334 | 0 | 11 | 0 | 11 |
| Traffic | M2S-MST-ZM | Q5 Filter-SUM | 6.3867 | 12.889 | 14.456 | 14.464 | 111625 | 208 | 11 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Plain | Q5 Filter-SUM | 2.0158 | 10.521 | 10.836 | 10.855 | 1718003 | 16 | 11 | 0 | 0 | 0 |
| Traffic | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 3.467 | 4.382 | 4.484 | 197696 | 25 | 0 | 11 | 0 | 11 |
| Traffic | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.1646 | 11.022 | 11.358 | 11.400 | 1757645 | 16 | 11 | 0 | 0 | 0 |
| Traffic | M2S-Star | Q5 Filter-SUM | 5.9212 | 8.159 | 9.455 | 9.691 | 54506 | 98 | 0 | 11 | 0 | 11 |
| UCIHydraulic | Uncompressed-Columnar | Q1 Full | 1.0000 | 6.711 | 7.069 | 7.095 | 17992800 | 2210 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd | Q1 Full | 4.0582 | 15.806 | 17.808 | 17.914 | 4433741 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Dict | Q1 Full | 4.1469 | 30.712 | 33.290 | 33.723 | 4404389 | 2212 | — | — | — | — |
| UCIHydraulic | Parquet-BSS-Zstd | Q1 Full | 1.5909 | 38.474 | 39.705 | 39.853 | 11375182 | 2212 | — | — | — | — |
| UCIHydraulic | M2S-Uni | Q1 Full | 5.9334 | 5.416 | 5.689 | 5.725 | 3032446 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST | Q1 Full | 6.5686 | 8.296 | 8.777 | 8.858 | 2739217 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star | Q1 Full | 6.4001 | 9.290 | 10.114 | 10.165 | 2811339 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST-ZM | Q1 Full | 6.5265 | 7.782 | 8.640 | 8.646 | 2739217 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Uni-ZM | Q1 Full | 5.8990 | 5.236 | 5.358 | 5.364 | 3032446 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | ALP-ZM | Q1 Full | 5.7601 | 4.345 | 4.732 | 4.761 | 3105999 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star-ZM | Q1 Full | 6.3601 | 8.852 | 9.512 | 9.593 | 2811339 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd-ZM | Q1 Full | 4.0420 | 16.668 | 18.055 | 18.063 | 4433741 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Plain | Q1 Full | 3.7630 | 31.369 | 34.107 | 34.140 | 4847081 | 2212 | — | — | — | — |
| UCIHydraulic | ALP | Q1 Full | 5.7929 | 4.197 | 4.466 | 4.505 | 3105999 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd-ZM | Q3 Projection 25% | 4.0420 | 5.851 | 6.104 | 6.134 | 1524186 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | ALP-ZM | Q3 Projection 25% | 5.7601 | 2.246 | 2.408 | 2.426 | 1126463 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star | Q3 Projection 25% | 6.4001 | 3.919 | 4.242 | 4.247 | 1045239 | 1488 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-BSS-Zstd | Q3 Projection 25% | 1.5909 | 93.761 | 96.903 | 97.481 | 3838032 | 652 | — | — | — | — |
| UCIHydraulic | M2S-Star-ZM | Q3 Projection 25% | 6.3601 | 4.113 | 4.535 | 4.585 | 1045239 | 1488 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Dict | Q3 Projection 25% | 4.1469 | 36.671 | 37.926 | 38.151 | 1776474 | 652 | — | — | — | — |
| UCIHydraulic | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 61.352 | 69.387 | 70.292 | 5292000 | 650 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Uni-ZM | Q3 Projection 25% | 5.8990 | 3.019 | 3.109 | 3.123 | 1053184 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST | Q3 Projection 25% | 6.5686 | 4.904 | 5.315 | 5.390 | 1279714 | 1846 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd | Q3 Projection 25% | 4.0582 | 5.809 | 6.032 | 6.074 | 1524186 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Uni | Q3 Projection 25% | 5.9334 | 2.991 | 3.349 | 3.392 | 1053184 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST-ZM | Q3 Projection 25% | 6.5265 | 4.738 | 4.799 | 4.805 | 1279714 | 1846 | 0 | 0 | 0 | 0 |
| UCIHydraulic | ALP | Q3 Projection 25% | 5.7929 | 2.321 | 2.486 | 2.515 | 1126463 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Plain | Q3 Projection 25% | 3.7630 | 37.441 | 38.284 | 38.329 | 1845417 | 652 | — | — | — | — |
| UCIHydraulic | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 15.047 | 15.664 | 15.676 | 1205856 | 148 | 0 | 112 | 0 | 112 |
| UCIHydraulic | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.5909 | 8.599 | 9.525 | 9.636 | 484356 | 38 | 112 | 0 | 0 | 0 |
| UCIHydraulic | ALP-ZM | Q5 Filter-SUM | 5.7601 | 13.535 | 14.375 | 14.434 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Zstd-ZM | Q5 Filter-SUM | 4.0420 | 14.571 | 14.829 | 14.865 | 72560 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Plain | Q5 Filter-SUM | 3.7630 | 7.200 | 7.377 | 7.392 | 356923 | 38 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Dict | Q5 Filter-SUM | 4.1469 | 6.266 | 6.721 | 6.726 | 371047 | 38 | 112 | 0 | 0 | 0 |
| UCIHydraulic | ALP | Q5 Filter-SUM | 5.7929 | 13.729 | 15.365 | 15.582 | 203892 | 428 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-MST | Q5 Filter-SUM | 6.5686 | 17.780 | 19.298 | 19.492 | 212033 | 442 | 0 | 112 | 7 | 105 |
| UCIHydraulic | M2S-Uni-ZM | Q5 Filter-SUM | 5.8990 | 4.147 | 4.648 | 4.705 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star-ZM | Q5 Filter-SUM | 6.3601 | 4.069 | 4.128 | 4.133 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Zstd | Q5 Filter-SUM | 4.0582 | 21.956 | 23.294 | 23.462 | 264134 | 428 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-Uni | Q5 Filter-SUM | 5.9334 | 5.963 | 6.676 | 6.788 | 203892 | 428 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-Star | Q5 Filter-SUM | 6.4001 | 5.399 | 5.537 | 5.552 | 212033 | 442 | 0 | 112 | 7 | 105 |
| UCIHydraulic | M2S-MST-ZM | Q5 Filter-SUM | 6.5265 | 4.260 | 5.288 | 5.471 | 53732 | 334 | 112 | 0 | 0 | 0 |

## Random Q5

Each dataset contributes 20 seeded predicates sampled from columns with thresholds that select 5–20% of rows. The manifest fixes predicate columns, target columns and thresholds across all nine layouts and both file cache regimes.

| Dataset | Format | Cache | Pruning median | IQR [P25, P75] | P90 | Max | Median predicate P50 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | M2S-MST-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 1.759 |
| JenaClimate | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.863 |
| JenaClimate | M2S-Uni-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 0.683 |
| JenaClimate | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 3.015 |
| JenaClimate | ALP-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 0.660 |
| JenaClimate | M2S-Star-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 1.345 |
| JenaClimate | Zstd-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 3.316 |
| JenaClimate | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.867 |
| JenaClimate | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 2.022 |
| JenaClimate | Zstd-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 21.880 |
| JenaClimate | M2S-MST-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 5.711 |
| JenaClimate | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 4.190 |
| JenaClimate | M2S-Uni-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 5.693 |
| JenaClimate | ALP-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 5.758 |
| JenaClimate | M2S-Star-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 4.742 |
| JenaClimate | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 4.342 |
| JenaClimate | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 4.913 |
| JenaClimate | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 4.311 |
| Weather | M2S-Uni-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.094 |
| Weather | M2S-Star-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.198 |
| Weather | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.119 |
| Weather | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.424 |
| Weather | M2S-MST-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.282 |
| Weather | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.251 |
| Weather | ALP-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.091 |
| Weather | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.118 |
| Weather | Zstd-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.456 |
| Weather | M2S-MST-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 2.097 |
| Weather | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 8.145 |
| Weather | Zstd-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 11.185 |
| Weather | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 7.802 |
| Weather | M2S-Star-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 2.630 |
| Weather | ALP-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 7.279 |
| Weather | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 1.365 |
| Weather | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 1.554 |
| Weather | M2S-Uni-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 6.594 |
| Electricity | M2S-Uni-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.096 |
| Electricity | M2S-Star-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.165 |
| Electricity | M2S-MST-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.390 |
| Electricity | ALP-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.093 |
| Electricity | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.091 |
| Electricity | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.097 |
| Electricity | Zstd-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.490 |
| Electricity | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.178 |
| Electricity | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.467 |
| Electricity | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 12.698 |
| Electricity | ALP-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 10.616 |
| Electricity | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 10.092 |
| Electricity | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 19.066 |
| Electricity | M2S-Star-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 12.939 |
| Electricity | M2S-MST-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 17.754 |
| Electricity | M2S-Uni-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 10.847 |
| Electricity | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 10.455 |
| Electricity | Zstd-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 11.642 |
| Traffic | ALP-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 0.086 |
| Traffic | M2S-MST-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 1.468 |
| Traffic | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 1.450 |
| Traffic | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.081 |
| Traffic | M2S-Uni-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 0.089 |
| Traffic | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.078 |
| Traffic | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.224 |
| Traffic | M2S-Star-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 0.233 |
| Traffic | Zstd-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 0.341 |
| Traffic | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 9.012 |
| Traffic | ALP-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 10.314 |
| Traffic | M2S-Uni-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 10.469 |
| Traffic | M2S-Star-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 13.620 |
| Traffic | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 12.323 |
| Traffic | Zstd-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 11.532 |
| Traffic | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 39.440 |
| Traffic | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 8.924 |
| Traffic | M2S-MST-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 39.002 |
| UCIHydraulic | ALP-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.195 |
| UCIHydraulic | M2S-Uni-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.219 |
| UCIHydraulic | M2S-Star-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.366 |
| UCIHydraulic | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.312 |
| UCIHydraulic | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.624 |
| UCIHydraulic | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.536 |
| UCIHydraulic | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.280 |
| UCIHydraulic | M2S-MST-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.421 |
| UCIHydraulic | Zstd-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.717 |
| UCIHydraulic | M2S-MST-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 3.462 |
| UCIHydraulic | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 2.720 |
| UCIHydraulic | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 2.323 |
| UCIHydraulic | M2S-Uni-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 4.733 |
| UCIHydraulic | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 2.491 |
| UCIHydraulic | ALP-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 7.715 |
| UCIHydraulic | M2S-Star-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 3.832 |
| UCIHydraulic | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 2.529 |
| UCIHydraulic | Zstd-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 15.638 |

## Global fastest bandwidth layout

The model adds observed cold Q1 pread bytes divided by decimal bandwidth to hot in-memory full-decode CPU time with row-major materialization. Pairwise B* values for 1T and 16T and the storage/latency Pareto membership are in the summary CSV. The cgroup CPU limit is `max 100000`. Bandwidth costs assume serialized I/O and CPU work.

| Dataset | Workers | MB/s | Format | Modeled ms |
| --- | --- | ---: | --- | ---: |
| JenaClimate | 1T | 100 | M2S-MST-ZM | 76.389 |
| JenaClimate | 1T | 250 | M2S-Star-ZM | 39.026 |
| JenaClimate | 1T | 500 | ALP | 25.701 |
| JenaClimate | 1T | 1000 | ALP | 17.239 |
| JenaClimate | 1T | 2000 | ALP | 13.008 |
| JenaClimate | 1T | 5000 | ALP | 10.469 |
| JenaClimate | 1T | 10000 | ALP | 9.623 |
| JenaClimate | 1T | 20000 | ALP | 9.200 |
| JenaClimate | 1T | 50000 | ALP | 8.946 |
| JenaClimate | 16T | 100 | M2S-MST-ZM | 65.544 |
| JenaClimate | 16T | 250 | M2S-MST-ZM | 28.824 |
| JenaClimate | 16T | 500 | M2S-MST-ZM | 16.584 |
| JenaClimate | 16T | 1000 | M2S-MST-ZM | 10.464 |
| JenaClimate | 16T | 2000 | M2S-MST-ZM | 7.404 |
| JenaClimate | 16T | 5000 | M2S-MST-ZM | 5.567 |
| JenaClimate | 16T | 10000 | ALP-ZM | 4.932 |
| JenaClimate | 16T | 20000 | ALP-ZM | 4.509 |
| JenaClimate | 16T | 50000 | ALP-ZM | 4.255 |
| Weather | 1T | 100 | M2S-Star | 14.179 |
| Weather | 1T | 250 | M2S-Star | 6.886 |
| Weather | 1T | 500 | M2S-Uni | 4.354 |
| Weather | 1T | 1000 | M2S-Uni | 2.757 |
| Weather | 1T | 2000 | M2S-Uni | 1.959 |
| Weather | 1T | 5000 | M2S-Uni | 1.480 |
| Weather | 1T | 10000 | M2S-Uni | 1.320 |
| Weather | 1T | 20000 | M2S-Uni | 1.240 |
| Weather | 1T | 50000 | M2S-Uni | 1.192 |
| Weather | 16T | 100 | M2S-MST | 12.313 |
| Weather | 16T | 250 | M2S-MST | 5.247 |
| Weather | 16T | 500 | M2S-MST | 2.892 |
| Weather | 16T | 1000 | M2S-MST | 1.714 |
| Weather | 16T | 2000 | M2S-MST | 1.125 |
| Weather | 16T | 5000 | M2S-Uni | 0.701 |
| Weather | 16T | 10000 | M2S-Uni | 0.542 |
| Weather | 16T | 20000 | M2S-Uni | 0.462 |
| Weather | 16T | 50000 | M2S-Uni | 0.414 |
| Electricity | 1T | 100 | M2S-Uni | 127.920 |
| Electricity | 1T | 250 | M2S-Uni | 60.246 |
| Electricity | 1T | 500 | M2S-Uni | 37.688 |
| Electricity | 1T | 1000 | M2S-Uni | 26.409 |
| Electricity | 1T | 2000 | ALP-ZM | 20.766 |
| Electricity | 1T | 5000 | ALP-ZM | 17.376 |
| Electricity | 1T | 10000 | ALP-ZM | 16.246 |
| Electricity | 1T | 20000 | ALP-ZM | 15.681 |
| Electricity | 1T | 50000 | ALP-ZM | 15.343 |
| Electricity | 16T | 100 | M2S-Star-ZM | 113.610 |
| Electricity | 16T | 250 | M2S-Star-ZM | 49.337 |
| Electricity | 16T | 500 | M2S-Star-ZM | 27.912 |
| Electricity | 16T | 1000 | M2S-Star-ZM | 17.200 |
| Electricity | 16T | 2000 | M2S-Star-ZM | 11.844 |
| Electricity | 16T | 5000 | M2S-Star-ZM | 8.630 |
| Electricity | 16T | 10000 | M2S-Uni-ZM | 7.526 |
| Electricity | 16T | 20000 | M2S-Uni-ZM | 6.962 |
| Electricity | 16T | 50000 | M2S-Uni-ZM | 6.624 |
| Traffic | 1T | 100 | M2S-MST-ZM | 250.607 |
| Traffic | 1T | 250 | ALP-ZM | 125.829 |
| Traffic | 1T | 500 | ALP-ZM | 76.091 |
| Traffic | 1T | 1000 | ALP-ZM | 51.221 |
| Traffic | 1T | 2000 | ALP-ZM | 38.787 |
| Traffic | 1T | 5000 | ALP-ZM | 31.326 |
| Traffic | 1T | 10000 | ALP-ZM | 28.839 |
| Traffic | 1T | 20000 | ALP-ZM | 27.596 |
| Traffic | 1T | 50000 | ALP-ZM | 26.850 |
| Traffic | 16T | 100 | M2S-MST | 203.882 |
| Traffic | 16T | 250 | M2S-MST | 90.968 |
| Traffic | 16T | 500 | M2S-MST | 53.330 |
| Traffic | 16T | 1000 | M2S-Star-ZM | 33.634 |
| Traffic | 16T | 2000 | M2S-Star-ZM | 23.418 |
| Traffic | 16T | 5000 | M2S-Star-ZM | 17.289 |
| Traffic | 16T | 10000 | ALP | 14.971 |
| Traffic | 16T | 20000 | ALP | 13.727 |
| Traffic | 16T | 50000 | ALP | 12.981 |
| UCIHydraulic | 1T | 100 | ALP | 33.860 |
| UCIHydraulic | 1T | 250 | ALP | 15.224 |
| UCIHydraulic | 1T | 500 | ALP | 9.012 |
| UCIHydraulic | 1T | 1000 | ALP | 5.906 |
| UCIHydraulic | 1T | 2000 | ALP | 4.353 |
| UCIHydraulic | 1T | 5000 | ALP | 3.421 |
| UCIHydraulic | 1T | 10000 | ALP | 3.110 |
| UCIHydraulic | 1T | 20000 | ALP | 2.955 |
| UCIHydraulic | 1T | 50000 | ALP | 2.862 |
| UCIHydraulic | 16T | 100 | M2S-MST-ZM | 28.424 |
| UCIHydraulic | 16T | 250 | M2S-MST-ZM | 11.989 |
| UCIHydraulic | 16T | 500 | M2S-MST-ZM | 6.510 |
| UCIHydraulic | 16T | 1000 | ALP | 3.695 |
| UCIHydraulic | 16T | 2000 | ALP | 2.142 |
| UCIHydraulic | 16T | 5000 | ALP | 1.210 |
| UCIHydraulic | 16T | 10000 | ALP | 0.900 |
| UCIHydraulic | 16T | 20000 | ALP | 0.744 |
| UCIHydraulic | 16T | 50000 | ALP | 0.651 |
