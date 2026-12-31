# Storage and query tradeoff

Inputs are full normalized real datasets in source order with 1,024 rows per chunk or row group. Each cell uses one warm-up and 5 seeded, format-randomized trials. P95 and P99 use linear interpolation. Projection and full scans were verified bit for bit. Q5 was checked against an ordered sum and match count.

Hot file trials prefault the file into the OS page cache using sequential reads. Cold trials fsync before the benchmark and require zero file pages resident immediately after POSIX_FADV_DONTNEED. Parquet uses an instrumented Python file adapter over pread, single-threaded operator execution, and row-group statistics for Q5. All Parquet variants use Zstd level 3 with statistics. Dict uses dictionaries, Plain uses plain encoding, and BSS uses byte-stream split. The granularity sweep separately measures preloaded metadata and Arrow C++ compute. Parquet timings include opening its format metadata and Python-driven predicate evaluation. Native file timings include reading the M2S stream header but exclude opening the file descriptor.

The absent-target counter subtracts decoded ancestors from post-filter zero-match chunks. Zone-map prunes are counted separately. Parquet row-group and M2S zone-map pruning can differ because Parquet stores binary64 statistics and M2S stores conservative binary32 bounds.

## Cold pread

| Dataset | Format | Query | CR | P50 ms | P95 ms | P99 ms | Bytes | Calls | Pruned | Without target request | Already decoded | Target payload avoided |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | ALP-ZM | Q1 Full | 5.5284 | 14.257 | 14.569 | 14.606 | 8473980 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star-ZM | Q1 Full | 7.3664 | 36.054 | 36.641 | 36.676 | 6348114 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-BSS-Zstd | Q1 Full | 1.7359 | 97.500 | 102.453 | 102.712 | 27199821 | 5756 | — | — | — | — |
| JenaClimate | M2S-MST | Q1 Full | 7.7144 | 39.263 | 43.798 | 44.695 | 6105717 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP | Q1 Full | 5.5584 | 14.021 | 15.278 | 15.406 | 8473980 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni-ZM | Q1 Full | 5.5284 | 14.139 | 14.413 | 14.424 | 8473980 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Uncompressed-Columnar | Q1 Full | 1.0000 | 18.462 | 18.913 | 18.955 | 47101712 | 5754 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star | Q1 Full | 7.4198 | 35.811 | 36.287 | 36.336 | 6348114 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd-Plain | Q1 Full | 3.0236 | 214.176 | 219.012 | 219.121 | 15643312 | 5756 | — | — | — | — |
| JenaClimate | Zstd | Q1 Full | 3.2075 | 56.240 | 58.304 | 58.309 | 14684718 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni | Q1 Full | 5.5584 | 14.264 | 15.142 | 15.246 | 8473980 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd-Dict | Q1 Full | 2.7399 | 208.426 | 230.262 | 234.388 | 17256484 | 5756 | — | — | — | — |
| JenaClimate | Zstd-ZM | Q1 Full | 3.1975 | 56.991 | 57.384 | 57.454 | 14684718 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-MST-ZM | Q1 Full | 7.6566 | 38.852 | 38.916 | 38.919 | 6105717 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP-ZM | Q3 Projection 25% | 5.5284 | 5.810 | 5.958 | 5.968 | 2184362 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Zstd | Q3 Projection 25% | 3.2075 | 16.490 | 16.560 | 16.571 | 3797601 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Zstd-ZM | Q3 Projection 25% | 3.1975 | 16.706 | 93.230 | 108.444 | 3797601 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star-ZM | Q3 Projection 25% | 7.3664 | 8.707 | 9.709 | 9.857 | 1518361 | 3773 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP | Q3 Projection 25% | 5.5584 | 5.546 | 5.634 | 5.643 | 2184362 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 177.504 | 200.025 | 203.775 | 13457632 | 1644 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd-Plain | Q3 Projection 25% | 3.0236 | 170.913 | 188.595 | 189.495 | 4523863 | 1646 | — | — | — | — |
| JenaClimate | M2S-Star | Q3 Projection 25% | 7.4198 | 8.584 | 8.955 | 9.007 | 1518361 | 3773 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni | Q3 Projection 25% | 5.5584 | 5.449 | 5.650 | 5.667 | 2184362 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-MST | Q3 Projection 25% | 7.7144 | 10.161 | 10.663 | 10.757 | 1613587 | 4105 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni-ZM | Q3 Projection 25% | 5.5284 | 6.027 | 6.455 | 6.528 | 2184362 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd-Dict | Q3 Projection 25% | 2.7399 | 183.689 | 188.304 | 188.436 | 4844761 | 1646 | — | — | — | — |
| JenaClimate | Parquet-BSS-Zstd | Q3 Projection 25% | 1.7359 | 242.376 | 243.535 | 243.557 | 7974230 | 1646 | — | — | — | — |
| JenaClimate | M2S-MST-ZM | Q3 Projection 25% | 7.6566 | 10.228 | 10.370 | 10.374 | 1613587 | 4105 | 0 | 0 | 0 | 0 |
| JenaClimate | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 68.809 | 72.554 | 72.564 | 4576824 | 559 | 0 | 263 | 0 | 263 |
| JenaClimate | M2S-Star | Q5 Filter-SUM | 7.4198 | 4.672 | 5.078 | 5.130 | 653336 | 1931 | 0 | 263 | 161 | 102 |
| JenaClimate | M2S-Star-ZM | Q5 Filter-SUM | 7.3664 | 7.797 | 9.973 | 10.281 | 260484 | 1430 | 262 | 1 | 0 | 1 |
| JenaClimate | M2S-MST | Q5 Filter-SUM | 7.7144 | 6.226 | 6.298 | 6.305 | 881962 | 2487 | 0 | 263 | 186 | 77 |
| JenaClimate | M2S-Uni-ZM | Q5 Filter-SUM | 5.5284 | 5.496 | 6.272 | 6.405 | 402850 | 1418 | 262 | 1 | 0 | 1 |
| JenaClimate | M2S-Uni | Q5 Filter-SUM | 5.5584 | 6.927 | 7.108 | 7.108 | 708892 | 1531 | 0 | 263 | 0 | 263 |
| JenaClimate | M2S-MST-ZM | Q5 Filter-SUM | 7.6566 | 5.392 | 5.557 | 5.581 | 311016 | 1542 | 262 | 1 | 1 | 0 |
| JenaClimate | Parquet-Zstd-Dict | Q5 Filter-SUM | 2.7399 | 50.655 | 59.040 | 60.158 | 1491199 | 298 | 263 | 0 | 0 | 0 |
| JenaClimate | Zstd | Q5 Filter-SUM | 3.2075 | 61.862 | 94.425 | 100.536 | 1243002 | 1531 | 0 | 263 | 0 | 263 |
| JenaClimate | Parquet-Zstd-Plain | Q5 Filter-SUM | 3.0236 | 52.859 | 63.161 | 65.057 | 1383859 | 298 | 263 | 0 | 0 | 0 |
| JenaClimate | Zstd-ZM | Q5 Filter-SUM | 3.1975 | 44.334 | 45.596 | 45.840 | 741651 | 1418 | 262 | 1 | 0 | 1 |
| JenaClimate | ALP | Q5 Filter-SUM | 5.5584 | 6.810 | 6.838 | 6.840 | 708892 | 1531 | 0 | 263 | 0 | 263 |
| JenaClimate | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.7359 | 62.558 | 62.892 | 62.948 | 2011656 | 298 | 263 | 0 | 0 | 0 |
| JenaClimate | ALP-ZM | Q5 Filter-SUM | 5.5284 | 5.623 | 6.288 | 6.385 | 402850 | 1418 | 262 | 1 | 0 | 1 |
| Weather | M2S-MST | Q1 Full | 7.5001 | 6.659 | 7.170 | 7.225 | 1180373 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST-ZM | Q1 Full | 7.4450 | 6.412 | 6.581 | 6.604 | 1180373 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Zstd | Q1 Full | 3.5683 | 8.790 | 9.092 | 9.114 | 2481020 | 2238 | 0 | 0 | 0 | 0 |
| Weather | ALP | Q1 Full | 5.4190 | 2.540 | 2.953 | 3.009 | 1633672 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Parquet-BSS-Zstd | Q1 Full | 2.0141 | 27.723 | 28.213 | 28.284 | 4460979 | 1094 | — | — | — | — |
| Weather | Parquet-Zstd-Dict | Q1 Full | 2.9494 | 17.744 | 19.482 | 19.728 | 3067163 | 1094 | — | — | — | — |
| Weather | Zstd-ZM | Q1 Full | 3.5557 | 8.924 | 9.087 | 9.104 | 2481020 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni-ZM | Q1 Full | 5.4854 | 2.736 | 7.291 | 8.144 | 1605184 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Uncompressed-Columnar | Q1 Full | 1.0000 | 3.619 | 3.789 | 3.793 | 8852928 | 1092 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star | Q1 Full | 7.2670 | 6.171 | 6.545 | 6.592 | 1218236 | 2238 | 0 | 0 | 0 | 0 |
| Weather | ALP-ZM | Q1 Full | 5.3902 | 2.623 | 3.150 | 3.253 | 1633672 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star-ZM | Q1 Full | 7.2153 | 6.052 | 6.280 | 6.296 | 1218236 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Parquet-Zstd-Plain | Q1 Full | 3.3375 | 17.111 | 18.000 | 18.053 | 2718123 | 1094 | — | — | — | — |
| Weather | M2S-Uni | Q1 Full | 5.5152 | 2.607 | 2.894 | 2.934 | 1605184 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST-ZM | Q3 Projection 25% | 7.4450 | 2.493 | 2.629 | 2.639 | 412357 | 934 | 0 | 0 | 0 | 0 |
| Weather | Zstd | Q3 Projection 25% | 3.5683 | 2.943 | 3.201 | 3.242 | 581378 | 678 | 0 | 0 | 0 | 0 |
| Weather | Zstd-ZM | Q3 Projection 25% | 3.5557 | 2.878 | 3.026 | 3.045 | 581378 | 678 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star-ZM | Q3 Projection 25% | 7.2153 | 2.196 | 2.260 | 2.268 | 369137 | 806 | 0 | 0 | 0 | 0 |
| Weather | ALP-ZM | Q3 Projection 25% | 5.3902 | 1.830 | 1.927 | 1.935 | 372032 | 678 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST | Q3 Projection 25% | 7.5001 | 2.513 | 2.555 | 2.562 | 412357 | 934 | 0 | 0 | 0 | 0 |
| Weather | Parquet-BSS-Zstd | Q3 Projection 25% | 2.0141 | 32.821 | 33.554 | 33.681 | 1123951 | 314 | — | — | — | — |
| Weather | M2S-Star | Q3 Projection 25% | 7.2670 | 1.967 | 2.099 | 2.124 | 369137 | 806 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni | Q3 Projection 25% | 5.5152 | 1.432 | 1.687 | 1.713 | 346192 | 678 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni-ZM | Q3 Projection 25% | 5.4854 | 1.453 | 1.661 | 1.669 | 346192 | 678 | 0 | 0 | 0 | 0 |
| Weather | Parquet-Zstd-Dict | Q3 Projection 25% | 2.9494 | 29.621 | 30.314 | 30.408 | 872688 | 314 | — | — | — | — |
| Weather | ALP | Q3 Projection 25% | 5.4190 | 2.399 | 2.616 | 2.652 | 372032 | 678 | 0 | 0 | 0 | 0 |
| Weather | Parquet-Zstd-Plain | Q3 Projection 25% | 3.3375 | 28.131 | 32.138 | 32.331 | 773504 | 314 | — | — | — | — |
| Weather | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 3.680 | 3.912 | 3.953 | 2529408 | 312 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star | Q5 Filter-SUM | 7.2670 | 2.814 | 2.852 | 2.857 | 115928 | 224 | 0 | 33 | 0 | 33 |
| Weather | Zstd | Q5 Filter-SUM | 3.5683 | 9.636 | 9.701 | 9.710 | 183101 | 196 | 0 | 33 | 0 | 33 |
| Weather | Parquet-Zstd-Plain | Q5 Filter-SUM | 3.3375 | 6.707 | 7.057 | 7.117 | 278614 | 40 | 33 | 0 | 0 | 0 |
| Weather | Parquet-Zstd-Dict | Q5 Filter-SUM | 2.9494 | 7.649 | 8.144 | 8.212 | 312378 | 40 | 33 | 0 | 0 | 0 |
| Weather | M2S-Uni-ZM | Q5 Filter-SUM | 5.4854 | 6.316 | 6.814 | 6.860 | 57792 | 182 | 33 | 0 | 0 | 0 |
| Weather | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 8.029 | 8.789 | 8.890 | 577216 | 71 | 0 | 33 | 0 | 33 |
| Weather | Parquet-BSS-Zstd | Q5 Filter-SUM | 2.0141 | 5.780 | 6.020 | 6.053 | 355808 | 40 | 33 | 0 | 0 | 0 |
| Weather | M2S-Star-ZM | Q5 Filter-SUM | 7.2153 | 1.129 | 1.206 | 1.219 | 67738 | 210 | 33 | 0 | 0 | 0 |
| Weather | M2S-MST-ZM | Q5 Filter-SUM | 7.4450 | 1.256 | 1.272 | 1.273 | 83417 | 240 | 33 | 0 | 0 | 0 |
| Weather | ALP | Q5 Filter-SUM | 5.4190 | 8.122 | 8.484 | 8.493 | 105982 | 196 | 0 | 33 | 0 | 33 |
| Weather | Zstd-ZM | Q5 Filter-SUM | 3.5557 | 7.644 | 7.849 | 7.882 | 102979 | 182 | 33 | 0 | 0 | 0 |
| Weather | ALP-ZM | Q5 Filter-SUM | 5.3902 | 6.638 | 6.813 | 6.834 | 57792 | 182 | 33 | 0 | 0 | 0 |
| Weather | M2S-Uni | Q5 Filter-SUM | 5.5152 | 7.406 | 7.626 | 7.663 | 105982 | 196 | 0 | 33 | 0 | 33 |
| Weather | M2S-MST | Q5 Filter-SUM | 7.5001 | 1.210 | 1.284 | 1.296 | 131607 | 254 | 0 | 33 | 0 | 33 |
| Electricity | M2S-MST | Q1 Full | 6.3142 | 47.360 | 47.585 | 47.617 | 10697836 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Zstd-ZM | Q1 Full | 4.2057 | 90.331 | 91.328 | 91.376 | 15994459 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Star-ZM | Q1 Full | 6.2343 | 43.749 | 45.845 | 46.102 | 10768201 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-MST-ZM | Q1 Full | 6.2751 | 46.805 | 47.357 | 47.431 | 10697836 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Zstd | Q1 Full | 4.2233 | 90.661 | 92.881 | 93.287 | 15994459 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Star | Q1 Full | 6.2730 | 43.253 | 43.928 | 44.005 | 10768201 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | ALP | Q1 Full | 5.9126 | 17.477 | 17.583 | 17.596 | 11424578 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Plain | Q1 Full | 3.8982 | 154.635 | 162.803 | 163.104 | 17393885 | 8348 | — | — | — | — |
| Electricity | Uncompressed-Columnar | Q1 Full | 1.0000 | 28.893 | 29.263 | 29.329 | 67548672 | 8346 | 0 | 0 | 0 | 0 |
| Electricity | ALP-ZM | Q1 Full | 5.8782 | 16.845 | 18.525 | 18.738 | 11424578 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Uni-ZM | Q1 Full | 5.8946 | 17.132 | 17.509 | 17.533 | 11392690 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Dict | Q1 Full | 3.8176 | 123.311 | 132.626 | 134.206 | 17759733 | 8348 | — | — | — | — |
| Electricity | M2S-Uni | Q1 Full | 5.9291 | 17.467 | 17.867 | 17.923 | 11392690 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-BSS-Zstd | Q1 Full | 5.0157 | 112.822 | 115.443 | 115.633 | 13532930 | 8348 | — | — | — | — |
| Electricity | M2S-Star-ZM | Q3 Projection 25% | 6.2343 | 13.188 | 13.600 | 13.613 | 3091876 | 4792 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-BSS-Zstd | Q3 Projection 25% | 5.0157 | 44.274 | 47.368 | 47.548 | 4116593 | 2108 | — | — | — | — |
| Electricity | Zstd | Q3 Projection 25% | 4.2233 | 23.872 | 24.843 | 25.036 | 4060514 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-MST-ZM | Q3 Projection 25% | 6.2751 | 20.141 | 20.617 | 20.689 | 4377915 | 6730 | 0 | 0 | 0 | 0 |
| Electricity | Zstd-ZM | Q3 Projection 25% | 4.2057 | 24.895 | 24.968 | 24.973 | 4060514 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Uni | Q3 Projection 25% | 5.9291 | 7.548 | 8.075 | 8.116 | 2870158 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 189.075 | 196.372 | 197.450 | 17044992 | 2106 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Dict | Q3 Projection 25% | 3.8176 | 41.704 | 44.076 | 44.266 | 5216210 | 2108 | — | — | — | — |
| Electricity | M2S-Star | Q3 Projection 25% | 6.2730 | 13.327 | 13.460 | 13.474 | 3091876 | 4792 | 0 | 0 | 0 | 0 |
| Electricity | ALP-ZM | Q3 Projection 25% | 5.8782 | 7.091 | 7.622 | 7.685 | 2890130 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-MST | Q3 Projection 25% | 6.3142 | 20.919 | 21.248 | 21.266 | 4377915 | 6730 | 0 | 0 | 0 | 0 |
| Electricity | ALP | Q3 Projection 25% | 5.9126 | 7.858 | 8.580 | 8.713 | 2890130 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Uni-ZM | Q3 Projection 25% | 5.8946 | 7.051 | 7.339 | 7.345 | 2870158 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Plain | Q3 Projection 25% | 3.8982 | 54.028 | 54.390 | 54.421 | 5095842 | 2108 | — | — | — | — |
| Electricity | Zstd | Q5 Filter-SUM | 4.2233 | 9.249 | 9.560 | 9.589 | 28553 | 94 | 0 | 19 | 0 | 19 |
| Electricity | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 5.341 | 5.782 | 5.867 | 267776 | 33 | 0 | 19 | 0 | 19 |
| Electricity | ALP-ZM | Q5 Filter-SUM | 5.8782 | 7.313 | 7.819 | 7.900 | 23014 | 82 | 19 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd-Dict | Q5 Filter-SUM | 3.8176 | 7.059 | 7.171 | 7.186 | 1048049 | 16 | 19 | 0 | 0 | 0 |
| Electricity | M2S-MST-ZM | Q5 Filter-SUM | 6.2751 | 12.305 | 12.679 | 12.727 | 94701 | 190 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Star | Q5 Filter-SUM | 6.2730 | 10.216 | 10.802 | 10.876 | 34599 | 114 | 0 | 19 | 0 | 19 |
| Electricity | ALP | Q5 Filter-SUM | 5.9126 | 8.706 | 9.161 | 9.192 | 23376 | 94 | 0 | 19 | 0 | 19 |
| Electricity | Parquet-Zstd-Plain | Q5 Filter-SUM | 3.8982 | 6.939 | 7.079 | 7.093 | 941744 | 16 | 19 | 0 | 0 | 0 |
| Electricity | Zstd-ZM | Q5 Filter-SUM | 4.2057 | 7.689 | 8.155 | 8.159 | 28096 | 82 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Star-ZM | Q5 Filter-SUM | 6.2343 | 8.826 | 9.653 | 9.672 | 34332 | 102 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Uni | Q5 Filter-SUM | 5.9291 | 8.533 | 8.774 | 8.794 | 20736 | 94 | 0 | 19 | 0 | 19 |
| Electricity | M2S-MST | Q5 Filter-SUM | 6.3142 | 13.952 | 14.608 | 14.672 | 94968 | 202 | 0 | 19 | 0 | 19 |
| Electricity | Parquet-BSS-Zstd | Q5 Filter-SUM | 5.0157 | 6.751 | 7.120 | 7.133 | 935582 | 16 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Uni-ZM | Q5 Filter-SUM | 5.8946 | 7.132 | 7.515 | 7.569 | 20469 | 82 | 19 | 0 | 0 | 0 |
| Traffic | M2S-Uni-ZM | Q1 Full | 4.8126 | 42.037 | 43.249 | 43.339 | 25014721 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-BSS-Zstd | Q1 Full | 1.1646 | 191.281 | 198.655 | 199.037 | 103946959 | 15518 | — | — | — | — |
| Traffic | Parquet-Zstd-Plain | Q1 Full | 2.0158 | 265.919 | 299.112 | 300.738 | 60082149 | 15518 | — | — | — | — |
| Traffic | ALP | Q1 Full | 4.8264 | 41.122 | 43.263 | 43.469 | 25067056 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Dict | Q1 Full | 1.8643 | 268.337 | 276.243 | 276.295 | 64959350 | 15518 | — | — | — | — |
| Traffic | M2S-Star-ZM | Q1 Full | 5.8806 | 142.750 | 163.812 | 166.975 | 20449192 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-MST-ZM | Q1 Full | 6.3847 | 168.800 | 191.113 | 195.529 | 18824841 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Uncompressed-Columnar | Q1 Full | 1.0000 | 54.059 | 56.659 | 56.963 | 120983424 | 15516 | 0 | 0 | 0 | 0 |
| Traffic | Zstd-ZM | Q1 Full | 2.0972 | 149.959 | 151.827 | 152.188 | 57565188 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star | Q1 Full | 5.9163 | 143.797 | 149.954 | 150.451 | 20449192 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Uni | Q1 Full | 4.8365 | 43.045 | 44.463 | 44.591 | 25014721 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-MST | Q1 Full | 6.4268 | 165.904 | 169.184 | 169.499 | 18824841 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | ALP-ZM | Q1 Full | 4.8026 | 42.365 | 52.416 | 54.129 | 25067056 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Zstd | Q1 Full | 2.1017 | 150.708 | 152.258 | 152.339 | 57565188 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star | Q3 Projection 25% | 5.9163 | 38.084 | 39.487 | 39.680 | 6022907 | 8922 | 0 | 0 | 0 | 0 |
| Traffic | Zstd | Q3 Projection 25% | 2.1017 | 43.816 | 45.463 | 45.544 | 14332493 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star-ZM | Q3 Projection 25% | 5.8806 | 40.318 | 43.847 | 44.470 | 6022907 | 8922 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Plain | Q3 Projection 25% | 2.0158 | 145.119 | 145.593 | 145.606 | 16211207 | 3890 | — | — | — | — |
| Traffic | M2S-Uni-ZM | Q3 Projection 25% | 4.8126 | 15.715 | 17.170 | 17.285 | 6250179 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Uni | Q3 Projection 25% | 4.8365 | 14.345 | 15.060 | 15.142 | 6250179 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | ALP | Q3 Projection 25% | 4.8264 | 15.184 | 15.658 | 15.737 | 6266000 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Dict | Q3 Projection 25% | 1.8643 | 128.236 | 135.480 | 136.540 | 17513109 | 3890 | — | — | — | — |
| Traffic | ALP-ZM | Q3 Projection 25% | 4.8026 | 16.538 | 16.792 | 16.819 | 6266000 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | M2S-MST-ZM | Q3 Projection 25% | 6.3847 | 75.056 | 76.124 | 76.306 | 9207334 | 14858 | 0 | 0 | 0 | 0 |
| Traffic | Zstd-ZM | Q3 Projection 25% | 2.0972 | 41.689 | 42.517 | 42.595 | 14332493 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-BSS-Zstd | Q3 Projection 25% | 1.1646 | 171.800 | 180.995 | 182.418 | 27287889 | 3890 | — | — | — | — |
| Traffic | M2S-MST | Q3 Projection 25% | 6.4268 | 76.088 | 85.001 | 86.464 | 9207334 | 14858 | 0 | 0 | 0 | 0 |
| Traffic | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 63.452 | 64.059 | 64.081 | 30316032 | 3888 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star-ZM | Q5 Filter-SUM | 5.8806 | 6.716 | 6.949 | 6.976 | 35568 | 86 | 11 | 0 | 0 | 0 |
| Traffic | ALP | Q5 Filter-SUM | 4.8264 | 6.882 | 7.602 | 7.695 | 36551 | 70 | 0 | 11 | 0 | 11 |
| Traffic | Zstd | Q5 Filter-SUM | 2.1017 | 7.272 | 7.899 | 7.974 | 85139 | 70 | 0 | 11 | 0 | 11 |
| Traffic | Zstd-ZM | Q5 Filter-SUM | 2.0972 | 6.495 | 6.925 | 6.961 | 51851 | 66 | 11 | 0 | 0 | 0 |
| Traffic | ALP-ZM | Q5 Filter-SUM | 4.8026 | 5.595 | 6.010 | 6.011 | 21868 | 66 | 11 | 0 | 0 | 0 |
| Traffic | M2S-Uni | Q5 Filter-SUM | 4.8365 | 6.048 | 6.916 | 7.015 | 36551 | 70 | 0 | 11 | 0 | 11 |
| Traffic | M2S-Uni-ZM | Q5 Filter-SUM | 4.8126 | 5.737 | 6.181 | 6.267 | 21868 | 66 | 11 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Dict | Q5 Filter-SUM | 1.8643 | 11.328 | 12.025 | 12.090 | 1908874 | 16 | 11 | 0 | 0 | 0 |
| Traffic | M2S-MST | Q5 Filter-SUM | 6.4268 | 22.104 | 22.795 | 22.866 | 196403 | 334 | 0 | 11 | 0 | 11 |
| Traffic | M2S-MST-ZM | Q5 Filter-SUM | 6.3847 | 13.026 | 13.384 | 13.390 | 111625 | 208 | 11 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd-Plain | Q5 Filter-SUM | 2.0158 | 10.854 | 11.262 | 11.297 | 1718003 | 16 | 11 | 0 | 0 | 0 |
| Traffic | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 3.729 | 4.478 | 4.550 | 197696 | 25 | 0 | 11 | 0 | 11 |
| Traffic | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.1646 | 11.092 | 11.574 | 11.656 | 1757645 | 16 | 11 | 0 | 0 | 0 |
| Traffic | M2S-Star | Q5 Filter-SUM | 5.9163 | 8.107 | 8.397 | 8.455 | 54506 | 98 | 0 | 11 | 0 | 11 |
| UCIHydraulic | Uncompressed-Columnar | Q1 Full | 1.0000 | 7.453 | 7.902 | 7.949 | 17992800 | 2210 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd | Q1 Full | 4.0582 | 16.765 | 17.198 | 17.210 | 4433741 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Dict | Q1 Full | 4.1469 | 29.146 | 30.815 | 31.024 | 4404389 | 2212 | — | — | — | — |
| UCIHydraulic | Parquet-BSS-Zstd | Q1 Full | 1.5909 | 35.624 | 36.665 | 36.824 | 11375182 | 2212 | — | — | — | — |
| UCIHydraulic | M2S-Uni | Q1 Full | 5.8266 | 6.853 | 6.921 | 6.922 | 3088051 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST | Q1 Full | 6.4984 | 12.903 | 12.973 | 12.978 | 2768820 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star | Q1 Full | 6.3199 | 12.300 | 13.118 | 13.253 | 2847019 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST-ZM | Q1 Full | 6.4571 | 12.826 | 16.813 | 17.505 | 2768820 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Uni-ZM | Q1 Full | 5.7934 | 6.786 | 7.021 | 7.060 | 3088051 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | ALP-ZM | Q1 Full | 5.6503 | 4.689 | 5.619 | 5.736 | 3166694 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star-ZM | Q1 Full | 6.2809 | 12.137 | 12.735 | 12.819 | 2847019 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd-ZM | Q1 Full | 4.0420 | 17.246 | 17.446 | 17.478 | 4433741 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Plain | Q1 Full | 3.7630 | 32.579 | 34.325 | 34.605 | 4847081 | 2212 | — | — | — | — |
| UCIHydraulic | ALP | Q1 Full | 5.6819 | 4.662 | 5.246 | 5.253 | 3166694 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd-ZM | Q3 Projection 25% | 4.0420 | 6.249 | 6.469 | 6.486 | 1524186 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | ALP-ZM | Q3 Projection 25% | 5.6503 | 2.435 | 3.171 | 3.248 | 1145503 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star | Q3 Projection 25% | 6.3199 | 5.675 | 5.700 | 5.704 | 1054344 | 1488 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-BSS-Zstd | Q3 Projection 25% | 1.5909 | 90.319 | 96.834 | 97.559 | 3838032 | 652 | — | — | — | — |
| UCIHydraulic | M2S-Star-ZM | Q3 Projection 25% | 6.2809 | 5.545 | 5.782 | 5.795 | 1054344 | 1488 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Dict | Q3 Projection 25% | 4.1469 | 34.509 | 37.940 | 38.445 | 1776474 | 652 | — | — | — | — |
| UCIHydraulic | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 60.383 | 61.781 | 61.932 | 5292000 | 650 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Uni-ZM | Q3 Projection 25% | 5.7934 | 3.973 | 4.079 | 4.088 | 1067134 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST | Q3 Projection 25% | 6.4984 | 7.194 | 7.327 | 7.350 | 1285934 | 1846 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd | Q3 Projection 25% | 4.0582 | 5.998 | 6.089 | 6.099 | 1524186 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Uni | Q3 Projection 25% | 5.8266 | 4.072 | 4.144 | 4.151 | 1067134 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST-ZM | Q3 Projection 25% | 6.4571 | 7.328 | 7.755 | 7.810 | 1285934 | 1846 | 0 | 0 | 0 | 0 |
| UCIHydraulic | ALP | Q3 Projection 25% | 5.6819 | 2.417 | 2.623 | 2.653 | 1145503 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Plain | Q3 Projection 25% | 3.7630 | 36.243 | 40.800 | 41.064 | 1845417 | 652 | — | — | — | — |
| UCIHydraulic | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 16.548 | 18.564 | 18.908 | 1205856 | 148 | 0 | 112 | 0 | 112 |
| UCIHydraulic | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.5909 | 9.464 | 9.706 | 9.713 | 484356 | 38 | 112 | 0 | 0 | 0 |
| UCIHydraulic | ALP-ZM | Q5 Filter-SUM | 5.6503 | 14.134 | 15.008 | 15.166 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Zstd-ZM | Q5 Filter-SUM | 4.0420 | 15.863 | 16.618 | 16.717 | 72560 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Plain | Q5 Filter-SUM | 3.7630 | 7.675 | 8.637 | 8.655 | 356923 | 38 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd-Dict | Q5 Filter-SUM | 4.1469 | 6.606 | 7.614 | 7.711 | 371047 | 38 | 112 | 0 | 0 | 0 |
| UCIHydraulic | ALP | Q5 Filter-SUM | 5.6819 | 22.327 | 23.311 | 23.354 | 208032 | 428 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-MST | Q5 Filter-SUM | 6.4984 | 7.486 | 8.322 | 8.437 | 216173 | 442 | 0 | 112 | 7 | 105 |
| UCIHydraulic | M2S-Uni-ZM | Q5 Filter-SUM | 5.7934 | 5.297 | 5.380 | 5.383 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star-ZM | Q5 Filter-SUM | 6.2809 | 4.315 | 4.398 | 4.410 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Zstd | Q5 Filter-SUM | 4.0582 | 23.619 | 25.604 | 25.905 | 264134 | 428 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-Uni | Q5 Filter-SUM | 5.8266 | 22.397 | 22.626 | 22.628 | 208032 | 428 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-Star | Q5 Filter-SUM | 6.3199 | 7.061 | 7.639 | 7.706 | 216173 | 442 | 0 | 112 | 7 | 105 |
| UCIHydraulic | M2S-MST-ZM | Q5 Filter-SUM | 6.4571 | 4.946 | 6.245 | 6.375 | 53732 | 334 | 112 | 0 | 0 | 0 |

## Random Q5

Each dataset contributes 20 seeded predicates sampled from columns with thresholds that select 5–20% of rows. The manifest fixes predicate columns, target columns and thresholds across all nine layouts and both file cache regimes.

| Dataset | Format | Cache | Pruning median | IQR [P25, P75] | P90 | Max | Median predicate P50 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | M2S-MST-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 3.967 |
| JenaClimate | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 1.004 |
| JenaClimate | M2S-Uni-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 0.717 |
| JenaClimate | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 7.049 |
| JenaClimate | ALP-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 0.710 |
| JenaClimate | M2S-Star-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 2.493 |
| JenaClimate | Zstd-ZM | Hot | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 3.382 |
| JenaClimate | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.979 |
| JenaClimate | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 4.369 |
| JenaClimate | Zstd-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 22.287 |
| JenaClimate | M2S-MST-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 6.378 |
| JenaClimate | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 5.775 |
| JenaClimate | M2S-Uni-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 4.739 |
| JenaClimate | ALP-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 4.709 |
| JenaClimate | M2S-Star-ZM | Cold pread | 53.16% | [43.43%, 64.23%] | 70.02% | 73.97% | 5.442 |
| JenaClimate | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 4.082 |
| JenaClimate | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 7.913 |
| JenaClimate | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 4.112 |
| Weather | M2S-Uni-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.102 |
| Weather | M2S-Star-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.326 |
| Weather | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.140 |
| Weather | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.932 |
| Weather | M2S-MST-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.611 |
| Weather | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.477 |
| Weather | ALP-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.094 |
| Weather | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.127 |
| Weather | Zstd-ZM | Hot | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 0.454 |
| Weather | M2S-MST-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 2.279 |
| Weather | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 7.604 |
| Weather | Zstd-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 10.188 |
| Weather | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 6.034 |
| Weather | M2S-Star-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 2.461 |
| Weather | ALP-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 6.776 |
| Weather | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 1.737 |
| Weather | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 1.748 |
| Weather | M2S-Uni-ZM | Cold pread | 47.12% | [5.29%, 52.40%] | 58.08% | 65.38% | 6.057 |
| Electricity | M2S-Uni-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.101 |
| Electricity | M2S-Star-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.237 |
| Electricity | M2S-MST-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.715 |
| Electricity | ALP-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.102 |
| Electricity | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.101 |
| Electricity | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.104 |
| Electricity | Zstd-ZM | Hot | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 0.507 |
| Electricity | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.277 |
| Electricity | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.822 |
| Electricity | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 12.631 |
| Electricity | ALP-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 10.323 |
| Electricity | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 10.234 |
| Electricity | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 19.404 |
| Electricity | M2S-Star-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 12.315 |
| Electricity | M2S-MST-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 18.167 |
| Electricity | M2S-Uni-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 10.963 |
| Electricity | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 9.846 |
| Electricity | Zstd-ZM | Cold pread | 9.62% | [0.00%, 31.73%] | 42.69% | 46.15% | 11.585 |
| Traffic | ALP-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 0.096 |
| Traffic | M2S-MST-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 2.929 |
| Traffic | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 2.873 |
| Traffic | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.089 |
| Traffic | M2S-Uni-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 0.095 |
| Traffic | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.088 |
| Traffic | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.352 |
| Traffic | M2S-Star-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 0.352 |
| Traffic | Zstd-ZM | Hot | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 0.341 |
| Traffic | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 8.588 |
| Traffic | ALP-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 10.223 |
| Traffic | M2S-Uni-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 10.047 |
| Traffic | M2S-Star-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 13.388 |
| Traffic | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 11.814 |
| Traffic | Zstd-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 11.379 |
| Traffic | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 39.016 |
| Traffic | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 8.720 |
| Traffic | M2S-MST-ZM | Cold pread | 0.00% | [0.00%, 0.00%] | 5.56% | 72.22% | 41.128 |
| UCIHydraulic | ALP-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.189 |
| UCIHydraulic | M2S-Uni-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.233 |
| UCIHydraulic | M2S-Star-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.438 |
| UCIHydraulic | M2S-Uni | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.332 |
| UCIHydraulic | M2S-MST | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.978 |
| UCIHydraulic | M2S-Star | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.771 |
| UCIHydraulic | ALP | Hot | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 0.308 |
| UCIHydraulic | M2S-MST-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.621 |
| UCIHydraulic | Zstd-ZM | Hot | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 0.703 |
| UCIHydraulic | M2S-MST-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 3.824 |
| UCIHydraulic | M2S-MST | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 2.689 |
| UCIHydraulic | ALP | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 2.024 |
| UCIHydraulic | M2S-Uni-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 5.589 |
| UCIHydraulic | M2S-Uni | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 3.655 |
| UCIHydraulic | ALP-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 4.656 |
| UCIHydraulic | M2S-Star-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 3.896 |
| UCIHydraulic | M2S-Star | Cold pread | 0.00% | [0.00%, 0.00%] | 0.00% | 0.00% | 2.582 |
| UCIHydraulic | Zstd-ZM | Cold pread | 67.31% | [14.42%, 80.19%] | 85.46% | 86.92% | 15.495 |

## Global fastest bandwidth layout

The model adds observed cold Q1 pread bytes divided by decimal bandwidth to hot in-memory full-decode CPU time with row-major materialization. Pairwise B* values for 1T and 16T and the storage/latency Pareto membership are in the summary CSV. The cgroup CPU limit is `max 100000`. Bandwidth costs assume serialized I/O and CPU work.

| Dataset | Workers | MB/s | Format | Modeled ms |
| --- | --- | ---: | --- | ---: |
| JenaClimate | 1T | 100 | ALP-ZM | 94.376 |
| JenaClimate | 1T | 250 | ALP-ZM | 43.532 |
| JenaClimate | 1T | 500 | ALP-ZM | 26.584 |
| JenaClimate | 1T | 1000 | ALP-ZM | 18.110 |
| JenaClimate | 1T | 2000 | ALP-ZM | 13.873 |
| JenaClimate | 1T | 5000 | ALP-ZM | 11.331 |
| JenaClimate | 1T | 10000 | ALP-ZM | 10.484 |
| JenaClimate | 1T | 20000 | ALP-ZM | 10.060 |
| JenaClimate | 1T | 50000 | ALP-ZM | 9.806 |
| JenaClimate | 16T | 100 | M2S-MST-ZM | 66.299 |
| JenaClimate | 16T | 250 | M2S-MST-ZM | 29.665 |
| JenaClimate | 16T | 500 | M2S-MST-ZM | 17.454 |
| JenaClimate | 16T | 1000 | ALP | 11.059 |
| JenaClimate | 16T | 2000 | ALP | 6.822 |
| JenaClimate | 16T | 5000 | ALP | 4.280 |
| JenaClimate | 16T | 10000 | ALP | 3.432 |
| JenaClimate | 16T | 20000 | ALP | 3.009 |
| JenaClimate | 16T | 50000 | ALP | 2.754 |
| Weather | 1T | 100 | M2S-Star | 17.299 |
| Weather | 1T | 250 | ALP | 7.821 |
| Weather | 1T | 500 | ALP | 4.554 |
| Weather | 1T | 1000 | ALP | 2.920 |
| Weather | 1T | 2000 | ALP | 2.103 |
| Weather | 1T | 5000 | ALP | 1.613 |
| Weather | 1T | 10000 | ALP | 1.450 |
| Weather | 1T | 20000 | ALP | 1.368 |
| Weather | 1T | 50000 | ALP | 1.319 |
| Weather | 16T | 100 | M2S-MST | 13.188 |
| Weather | 16T | 250 | M2S-MST | 6.105 |
| Weather | 16T | 500 | M2S-Star-ZM | 3.699 |
| Weather | 16T | 1000 | M2S-Uni | 2.370 |
| Weather | 16T | 2000 | M2S-Uni | 1.567 |
| Weather | 16T | 5000 | M2S-Uni | 1.086 |
| Weather | 16T | 10000 | M2S-Uni | 0.925 |
| Weather | 16T | 20000 | M2S-Uni | 0.845 |
| Weather | 16T | 50000 | M2S-Uni | 0.797 |
| Electricity | 1T | 100 | M2S-Uni-ZM | 129.057 |
| Electricity | 1T | 250 | M2S-Uni-ZM | 60.701 |
| Electricity | 1T | 500 | M2S-Uni-ZM | 37.915 |
| Electricity | 1T | 1000 | M2S-Uni-ZM | 26.523 |
| Electricity | 1T | 2000 | M2S-Uni-ZM | 20.826 |
| Electricity | 1T | 5000 | M2S-Uni-ZM | 17.409 |
| Electricity | 1T | 10000 | M2S-Uni-ZM | 16.269 |
| Electricity | 1T | 20000 | M2S-Uni-ZM | 15.700 |
| Electricity | 1T | 50000 | M2S-Uni-ZM | 15.358 |
| Electricity | 16T | 100 | M2S-MST | 115.520 |
| Electricity | 16T | 250 | M2S-MST | 51.333 |
| Electricity | 16T | 500 | M2S-Uni | 29.658 |
| Electricity | 16T | 1000 | M2S-Uni | 18.265 |
| Electricity | 16T | 2000 | M2S-Uni | 12.569 |
| Electricity | 16T | 5000 | M2S-Uni | 9.151 |
| Electricity | 16T | 10000 | M2S-Uni | 8.012 |
| Electricity | 16T | 20000 | M2S-Uni | 7.442 |
| Electricity | 16T | 50000 | M2S-Uni | 7.100 |
| Traffic | 1T | 100 | M2S-Uni | 280.341 |
| Traffic | 1T | 250 | ALP-ZM | 130.198 |
| Traffic | 1T | 500 | ALP-ZM | 80.064 |
| Traffic | 1T | 1000 | ALP-ZM | 54.997 |
| Traffic | 1T | 2000 | ALP-ZM | 42.463 |
| Traffic | 1T | 5000 | ALP-ZM | 34.943 |
| Traffic | 1T | 10000 | ALP-ZM | 32.436 |
| Traffic | 1T | 20000 | ALP-ZM | 31.183 |
| Traffic | 1T | 50000 | ALP-ZM | 30.431 |
| Traffic | 16T | 100 | M2S-MST | 213.905 |
| Traffic | 16T | 250 | M2S-MST | 100.956 |
| Traffic | 16T | 500 | M2S-MST | 63.307 |
| Traffic | 16T | 1000 | ALP | 38.862 |
| Traffic | 16T | 2000 | ALP | 26.329 |
| Traffic | 16T | 5000 | ALP | 18.809 |
| Traffic | 16T | 10000 | ALP | 16.302 |
| Traffic | 16T | 20000 | ALP | 15.048 |
| Traffic | 16T | 50000 | ALP | 14.296 |
| UCIHydraulic | 1T | 100 | ALP | 34.439 |
| UCIHydraulic | 1T | 250 | ALP | 15.439 |
| UCIHydraulic | 1T | 500 | ALP | 9.106 |
| UCIHydraulic | 1T | 1000 | ALP | 5.939 |
| UCIHydraulic | 1T | 2000 | ALP | 4.356 |
| UCIHydraulic | 1T | 5000 | ALP | 3.406 |
| UCIHydraulic | 1T | 10000 | ALP | 3.089 |
| UCIHydraulic | 1T | 20000 | ALP | 2.931 |
| UCIHydraulic | 1T | 50000 | ALP | 2.836 |
| UCIHydraulic | 16T | 100 | M2S-MST-ZM | 29.889 |
| UCIHydraulic | 16T | 250 | M2S-MST-ZM | 13.276 |
| UCIHydraulic | 16T | 500 | ALP | 7.296 |
| UCIHydraulic | 16T | 1000 | ALP | 4.129 |
| UCIHydraulic | 16T | 2000 | ALP | 2.546 |
| UCIHydraulic | 16T | 5000 | ALP | 1.596 |
| UCIHydraulic | 16T | 10000 | ALP | 1.279 |
| UCIHydraulic | 16T | 20000 | ALP | 1.121 |
| UCIHydraulic | 16T | 50000 | ALP | 1.026 |
