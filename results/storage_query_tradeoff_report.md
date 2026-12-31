# Storage and query tradeoff

Inputs are full normalized real datasets in source order with 1,024 rows per chunk or row group. Each cell uses one warm-up and 5 seeded, format-randomized trials. P95 and P99 use linear interpolation. Projection and full scans were verified bit for bit. Q5 was checked against an ordered sum and match count.

Hot file trials prefault the file into the OS page cache using sequential reads. Cold trials fsync before the benchmark and require zero file pages resident immediately after POSIX_FADV_DONTNEED. Parquet uses an instrumented Python file adapter over pread, single-threaded operator execution, and row-group statistics for Q5. Both Parquet files disable dictionary encoding. Parquet timings include opening its format metadata and Python-driven predicate evaluation. Native file timings include reading the M2S stream header but exclude opening the file descriptor.

The absent-target counter subtracts decoded ancestors from post-filter zero-match chunks. Zone-map prunes are counted separately. Parquet row-group and M2S zone-map pruning can differ because Parquet stores binary64 statistics and M2S stores conservative binary32 bounds.

## Cold pread

| Dataset | Format | Query | CR | P50 ms | P95 ms | P99 ms | Bytes | Calls | Pruned | Without target request | Already decoded | Target payload avoided |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Parquet-BSS-Zstd | Q1 Full | 1.7140 | 97.362 | 104.044 | 104.865 | 27546437 | 5756 | — | — | — | — |
| JenaClimate | M2S-Uni | Q1 Full | 5.5584 | 14.003 | 14.758 | 14.796 | 8473980 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Zstd-ZM | Q1 Full | 3.1975 | 55.000 | 56.476 | 56.515 | 14684718 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-MST | Q1 Full | 7.7144 | 38.415 | 39.387 | 39.560 | 6105717 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star-ZM | Q1 Full | 7.3664 | 36.719 | 38.444 | 38.717 | 6348114 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Uncompressed-Columnar | Q1 Full | 1.0000 | 21.344 | 22.439 | 22.531 | 47101712 | 5754 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni-ZM | Q1 Full | 5.5284 | 14.498 | 14.750 | 14.795 | 8473980 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP | Q1 Full | 5.5584 | 13.992 | 14.745 | 14.766 | 8473980 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Zstd | Q1 Full | 3.2075 | 55.915 | 58.442 | 58.769 | 14684718 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star | Q1 Full | 7.4198 | 36.964 | 38.097 | 38.295 | 6348114 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-MST-ZM | Q1 Full | 7.6566 | 37.518 | 39.222 | 39.387 | 6105717 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP-ZM | Q1 Full | 5.5284 | 14.481 | 15.205 | 15.311 | 8473980 | 11921 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd | Q1 Full | 2.9874 | 225.145 | 250.383 | 255.046 | 15832456 | 5756 | — | — | — | — |
| JenaClimate | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 204.120 | 214.367 | 216.126 | 13457632 | 1644 | 0 | 0 | 0 | 0 |
| JenaClimate | Zstd-ZM | Q3 Projection 25% | 3.1975 | 17.072 | 18.186 | 18.389 | 3797601 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Uni | Q3 Projection 25% | 5.5584 | 6.807 | 7.008 | 7.010 | 2184362 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-MST-ZM | Q3 Projection 25% | 7.6566 | 10.448 | 11.449 | 11.590 | 1613587 | 4105 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-Zstd | Q3 Projection 25% | 2.9874 | 209.406 | 217.740 | 218.969 | 4601634 | 1646 | — | — | — | — |
| JenaClimate | M2S-Uni-ZM | Q3 Projection 25% | 5.5284 | 6.963 | 7.601 | 7.657 | 2184362 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Zstd | Q3 Projection 25% | 3.2075 | 17.202 | 18.461 | 18.629 | 3797601 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star-ZM | Q3 Projection 25% | 7.3664 | 9.051 | 9.473 | 9.529 | 1518361 | 3773 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-MST | Q3 Projection 25% | 7.7144 | 10.888 | 10.903 | 10.904 | 1613587 | 4105 | 0 | 0 | 0 | 0 |
| JenaClimate | M2S-Star | Q3 Projection 25% | 7.4198 | 9.251 | 9.274 | 9.275 | 1518361 | 3773 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP-ZM | Q3 Projection 25% | 5.5284 | 7.202 | 7.440 | 7.471 | 2184362 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | ALP | Q3 Projection 25% | 5.5584 | 6.529 | 6.589 | 6.590 | 2184362 | 3701 | 0 | 0 | 0 | 0 |
| JenaClimate | Parquet-BSS-Zstd | Q3 Projection 25% | 1.7140 | 38.447 | 40.710 | 41.054 | 8083629 | 1646 | — | — | — | — |
| JenaClimate | Zstd-ZM | Q5 Filter-SUM | 3.1975 | 47.928 | 50.919 | 51.177 | 741651 | 1418 | 262 | 1 | 0 | 1 |
| JenaClimate | M2S-Uni-ZM | Q5 Filter-SUM | 5.5284 | 6.710 | 7.225 | 7.312 | 402850 | 1418 | 262 | 1 | 0 | 1 |
| JenaClimate | Parquet-Zstd | Q5 Filter-SUM | 2.9874 | 53.235 | 55.521 | 55.901 | 1399846 | 298 | 263 | 0 | 0 | 0 |
| JenaClimate | M2S-Star | Q5 Filter-SUM | 7.4198 | 5.141 | 5.496 | 5.541 | 653336 | 1931 | 0 | 263 | 161 | 102 |
| JenaClimate | Zstd | Q5 Filter-SUM | 3.2075 | 72.524 | 79.675 | 80.815 | 1243002 | 1531 | 0 | 263 | 0 | 263 |
| JenaClimate | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 71.955 | 76.384 | 76.886 | 4576824 | 559 | 0 | 263 | 0 | 263 |
| JenaClimate | ALP-ZM | Q5 Filter-SUM | 5.5284 | 6.735 | 7.240 | 7.243 | 402850 | 1418 | 262 | 1 | 0 | 1 |
| JenaClimate | M2S-Uni | Q5 Filter-SUM | 5.5584 | 7.958 | 8.290 | 8.314 | 708892 | 1531 | 0 | 263 | 0 | 263 |
| JenaClimate | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.7140 | 61.028 | 63.858 | 64.196 | 2024558 | 298 | 263 | 0 | 0 | 0 |
| JenaClimate | M2S-MST-ZM | Q5 Filter-SUM | 7.6566 | 5.619 | 6.325 | 6.462 | 311016 | 1542 | 262 | 1 | 1 | 0 |
| JenaClimate | ALP | Q5 Filter-SUM | 5.5584 | 7.937 | 8.377 | 8.395 | 708892 | 1531 | 0 | 263 | 0 | 263 |
| JenaClimate | M2S-Star-ZM | Q5 Filter-SUM | 7.3664 | 8.404 | 8.930 | 8.992 | 260484 | 1430 | 262 | 1 | 0 | 1 |
| JenaClimate | M2S-MST | Q5 Filter-SUM | 7.7144 | 6.773 | 7.428 | 7.509 | 881962 | 2487 | 0 | 263 | 186 | 77 |
| Weather | M2S-Star-ZM | Q1 Full | 7.2153 | 6.092 | 6.423 | 6.472 | 1218236 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni-ZM | Q1 Full | 5.4854 | 2.682 | 2.884 | 2.898 | 1605184 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni | Q1 Full | 5.5152 | 2.810 | 3.113 | 3.161 | 1605184 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Parquet-BSS-Zstd | Q1 Full | 1.9937 | 28.248 | 30.010 | 30.295 | 4505895 | 1094 | — | — | — | — |
| Weather | Parquet-Zstd | Q1 Full | 3.3233 | 17.371 | 19.137 | 19.365 | 2729387 | 1094 | — | — | — | — |
| Weather | Zstd-ZM | Q1 Full | 3.5557 | 8.976 | 9.382 | 9.438 | 2481020 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Uncompressed-Columnar | Q1 Full | 1.0000 | 3.799 | 3.967 | 3.978 | 8852928 | 1092 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star | Q1 Full | 7.2670 | 6.049 | 6.175 | 6.188 | 1218236 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST | Q1 Full | 7.5001 | 6.430 | 6.751 | 6.758 | 1180373 | 2238 | 0 | 0 | 0 | 0 |
| Weather | ALP | Q1 Full | 5.4190 | 2.734 | 2.961 | 2.997 | 1633672 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST-ZM | Q1 Full | 7.4450 | 6.772 | 6.913 | 6.933 | 1180373 | 2238 | 0 | 0 | 0 | 0 |
| Weather | Zstd | Q1 Full | 3.5683 | 8.919 | 9.099 | 9.134 | 2481020 | 2238 | 0 | 0 | 0 | 0 |
| Weather | ALP-ZM | Q1 Full | 5.3902 | 2.528 | 2.730 | 2.735 | 1633672 | 2238 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST-ZM | Q3 Projection 25% | 7.4450 | 2.480 | 2.836 | 2.891 | 517191 | 916 | 0 | 0 | 0 | 0 |
| Weather | ALP-ZM | Q3 Projection 25% | 5.3902 | 1.468 | 1.562 | 1.578 | 435850 | 678 | 0 | 0 | 0 | 0 |
| Weather | ALP | Q3 Projection 25% | 5.4190 | 1.598 | 1.664 | 1.672 | 435850 | 678 | 0 | 0 | 0 | 0 |
| Weather | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 30.788 | 31.611 | 31.724 | 2529408 | 312 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star-ZM | Q3 Projection 25% | 7.2153 | 2.532 | 5.074 | 5.551 | 467865 | 810 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni | Q3 Projection 25% | 5.5152 | 1.461 | 1.673 | 1.703 | 425421 | 678 | 0 | 0 | 0 | 0 |
| Weather | M2S-MST | Q3 Projection 25% | 7.5001 | 2.477 | 2.684 | 2.721 | 517191 | 916 | 0 | 0 | 0 | 0 |
| Weather | M2S-Star | Q3 Projection 25% | 7.2670 | 2.537 | 2.572 | 2.578 | 467865 | 810 | 0 | 0 | 0 | 0 |
| Weather | M2S-Uni-ZM | Q3 Projection 25% | 5.4854 | 1.476 | 1.692 | 1.720 | 425421 | 678 | 0 | 0 | 0 | 0 |
| Weather | Zstd | Q3 Projection 25% | 3.5683 | 3.328 | 3.632 | 3.663 | 627769 | 678 | 0 | 0 | 0 | 0 |
| Weather | Parquet-Zstd | Q3 Projection 25% | 3.3233 | 20.299 | 21.103 | 21.262 | 827814 | 314 | — | — | — | — |
| Weather | Zstd-ZM | Q3 Projection 25% | 3.5557 | 3.535 | 3.679 | 3.681 | 627769 | 678 | 0 | 0 | 0 | 0 |
| Weather | Parquet-BSS-Zstd | Q3 Projection 25% | 1.9937 | 13.333 | 14.746 | 14.830 | 1386124 | 314 | — | — | — | — |
| Weather | ALP | Q5 Filter-SUM | 5.4190 | 8.641 | 9.012 | 9.078 | 105982 | 196 | 0 | 33 | 0 | 33 |
| Weather | M2S-Uni-ZM | Q5 Filter-SUM | 5.4854 | 6.794 | 7.320 | 7.416 | 57792 | 182 | 33 | 0 | 0 | 0 |
| Weather | M2S-Star-ZM | Q5 Filter-SUM | 7.2153 | 1.182 | 1.283 | 1.288 | 67738 | 210 | 33 | 0 | 0 | 0 |
| Weather | M2S-MST-ZM | Q5 Filter-SUM | 7.4450 | 1.247 | 1.299 | 1.302 | 83417 | 240 | 33 | 0 | 0 | 0 |
| Weather | M2S-Star | Q5 Filter-SUM | 7.2670 | 3.052 | 3.246 | 3.280 | 115928 | 224 | 0 | 33 | 0 | 33 |
| Weather | Zstd | Q5 Filter-SUM | 3.5683 | 9.659 | 10.240 | 10.247 | 183101 | 196 | 0 | 33 | 0 | 33 |
| Weather | ALP-ZM | Q5 Filter-SUM | 5.3902 | 6.951 | 7.215 | 7.243 | 57792 | 182 | 33 | 0 | 0 | 0 |
| Weather | M2S-Uni | Q5 Filter-SUM | 5.5152 | 8.074 | 9.133 | 9.332 | 105982 | 196 | 0 | 33 | 0 | 33 |
| Weather | M2S-MST | Q5 Filter-SUM | 7.5001 | 1.328 | 1.615 | 1.652 | 131607 | 254 | 0 | 33 | 0 | 33 |
| Weather | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.9937 | 8.609 | 9.227 | 9.294 | 357503 | 40 | 33 | 0 | 0 | 0 |
| Weather | Parquet-Zstd | Q5 Filter-SUM | 3.3233 | 7.027 | 8.135 | 8.341 | 276048 | 40 | 33 | 0 | 0 | 0 |
| Weather | Zstd-ZM | Q5 Filter-SUM | 3.5557 | 7.803 | 8.688 | 8.815 | 102979 | 182 | 33 | 0 | 0 | 0 |
| Weather | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 8.129 | 9.299 | 9.357 | 577216 | 71 | 0 | 33 | 0 | 33 |
| Electricity | Zstd-ZM | Q1 Full | 4.2057 | 95.504 | 98.419 | 98.961 | 15994459 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Zstd | Q1 Full | 4.2233 | 95.386 | 99.788 | 100.667 | 15994459 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Star-ZM | Q1 Full | 6.2343 | 46.530 | 47.318 | 47.363 | 10768201 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Uncompressed-Columnar | Q1 Full | 1.0000 | 23.203 | 23.381 | 23.386 | 67548672 | 8346 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd | Q1 Full | 4.5857 | 169.928 | 174.336 | 174.811 | 14795932 | 8348 | — | — | — | — |
| Electricity | M2S-Star | Q1 Full | 6.2730 | 46.058 | 46.987 | 47.143 | 10768201 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-BSS-Zstd | Q1 Full | 4.9329 | 115.765 | 119.224 | 119.692 | 13759128 | 8348 | — | — | — | — |
| Electricity | M2S-MST | Q1 Full | 6.3142 | 49.717 | 51.456 | 51.597 | 10697836 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | ALP | Q1 Full | 5.9126 | 17.247 | 19.272 | 19.411 | 11424578 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | ALP-ZM | Q1 Full | 5.8782 | 17.072 | 17.592 | 17.596 | 11424578 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-MST-ZM | Q1 Full | 6.2751 | 48.895 | 55.465 | 55.624 | 10697836 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Uni | Q1 Full | 5.9291 | 17.308 | 17.708 | 17.748 | 11392690 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Uni-ZM | Q1 Full | 5.8946 | 17.584 | 18.475 | 18.507 | 11392690 | 16720 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd | Q3 Projection 25% | 4.5857 | 62.520 | 63.997 | 64.161 | 4389849 | 2108 | — | — | — | — |
| Electricity | Zstd | Q3 Projection 25% | 4.2233 | 24.918 | 25.594 | 25.638 | 4018788 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Star | Q3 Projection 25% | 6.2730 | 13.170 | 14.117 | 14.201 | 3133154 | 4850 | 0 | 0 | 0 | 0 |
| Electricity | M2S-MST-ZM | Q3 Projection 25% | 6.2751 | 19.880 | 21.149 | 21.290 | 4291927 | 6650 | 0 | 0 | 0 | 0 |
| Electricity | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 25.964 | 26.371 | 26.409 | 17044992 | 2106 | 0 | 0 | 0 | 0 |
| Electricity | Parquet-BSS-Zstd | Q3 Projection 25% | 4.9329 | 33.962 | 35.059 | 35.198 | 4127947 | 2108 | — | — | — | — |
| Electricity | M2S-Uni-ZM | Q3 Projection 25% | 5.8946 | 7.591 | 7.778 | 7.779 | 2849915 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Star-ZM | Q3 Projection 25% | 6.2343 | 12.451 | 13.176 | 13.209 | 3133154 | 4850 | 0 | 0 | 0 | 0 |
| Electricity | ALP | Q3 Projection 25% | 5.9126 | 6.380 | 7.142 | 7.204 | 2856408 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | Zstd-ZM | Q3 Projection 25% | 4.2057 | 25.114 | 25.649 | 25.652 | 4018788 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | ALP-ZM | Q3 Projection 25% | 5.8782 | 7.256 | 7.758 | 7.795 | 2856408 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-Uni | Q3 Projection 25% | 5.9291 | 6.272 | 6.640 | 6.671 | 2849915 | 4240 | 0 | 0 | 0 | 0 |
| Electricity | M2S-MST | Q3 Projection 25% | 6.3142 | 25.944 | 26.901 | 26.991 | 4291927 | 6650 | 0 | 0 | 0 | 0 |
| Electricity | Zstd | Q5 Filter-SUM | 4.2233 | 8.431 | 10.565 | 10.941 | 28553 | 94 | 0 | 19 | 0 | 19 |
| Electricity | Parquet-BSS-Zstd | Q5 Filter-SUM | 4.9329 | 6.714 | 7.046 | 7.091 | 926268 | 16 | 19 | 0 | 0 | 0 |
| Electricity | M2S-MST-ZM | Q5 Filter-SUM | 6.2751 | 11.302 | 11.685 | 11.713 | 94701 | 190 | 19 | 0 | 0 | 0 |
| Electricity | M2S-MST | Q5 Filter-SUM | 6.3142 | 13.661 | 14.646 | 14.676 | 94968 | 202 | 0 | 19 | 0 | 19 |
| Electricity | ALP | Q5 Filter-SUM | 5.9126 | 8.835 | 9.232 | 9.306 | 23376 | 94 | 0 | 19 | 0 | 19 |
| Electricity | ALP-ZM | Q5 Filter-SUM | 5.8782 | 6.953 | 7.302 | 7.333 | 23014 | 82 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Star | Q5 Filter-SUM | 6.2730 | 10.188 | 11.159 | 11.344 | 34599 | 114 | 0 | 19 | 0 | 19 |
| Electricity | Zstd-ZM | Q5 Filter-SUM | 4.2057 | 7.413 | 7.757 | 7.798 | 28096 | 82 | 19 | 0 | 0 | 0 |
| Electricity | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 4.293 | 4.538 | 4.559 | 267776 | 33 | 0 | 19 | 0 | 19 |
| Electricity | M2S-Uni-ZM | Q5 Filter-SUM | 5.8946 | 7.058 | 7.408 | 7.476 | 20469 | 82 | 19 | 0 | 0 | 0 |
| Electricity | Parquet-Zstd | Q5 Filter-SUM | 4.5857 | 6.477 | 6.790 | 6.800 | 927977 | 16 | 19 | 0 | 0 | 0 |
| Electricity | M2S-Uni | Q5 Filter-SUM | 5.9291 | 8.212 | 8.503 | 8.539 | 20736 | 94 | 0 | 19 | 0 | 19 |
| Electricity | M2S-Star-ZM | Q5 Filter-SUM | 6.2343 | 8.396 | 8.636 | 8.660 | 34332 | 102 | 19 | 0 | 0 | 0 |
| Traffic | Zstd | Q1 Full | 2.1017 | 153.467 | 180.852 | 185.410 | 57565188 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-BSS-Zstd | Q1 Full | 1.1634 | 217.467 | 245.759 | 246.690 | 104058195 | 15518 | — | — | — | — |
| Traffic | M2S-MST-ZM | Q1 Full | 6.3847 | 171.034 | 191.115 | 193.757 | 18824841 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | ALP | Q1 Full | 4.8264 | 41.740 | 65.365 | 69.176 | 25067056 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd | Q1 Full | 1.8958 | 278.855 | 287.375 | 287.895 | 63881760 | 15518 | — | — | — | — |
| Traffic | M2S-Uni | Q1 Full | 4.8365 | 44.590 | 64.363 | 68.208 | 25014721 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Zstd-ZM | Q1 Full | 2.0972 | 156.395 | 166.588 | 168.057 | 57565188 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star-ZM | Q1 Full | 5.8806 | 159.101 | 164.441 | 164.717 | 20449192 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star | Q1 Full | 5.9163 | 155.941 | 171.166 | 172.009 | 20449192 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-MST | Q1 Full | 6.4268 | 173.603 | 181.700 | 182.050 | 18824841 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | ALP-ZM | Q1 Full | 4.8026 | 47.518 | 52.614 | 53.098 | 25067056 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Uni-ZM | Q1 Full | 4.8126 | 44.603 | 48.111 | 48.448 | 25014721 | 31052 | 0 | 0 | 0 | 0 |
| Traffic | Uncompressed-Columnar | Q1 Full | 1.0000 | 54.617 | 59.509 | 60.253 | 120983424 | 15516 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Uni-ZM | Q3 Projection 25% | 4.8126 | 14.969 | 15.578 | 15.675 | 6252305 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | ALP-ZM | Q3 Projection 25% | 4.8026 | 14.923 | 15.513 | 15.593 | 6266905 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | Zstd-ZM | Q3 Projection 25% | 2.0972 | 47.459 | 49.761 | 50.207 | 14423967 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 53.818 | 55.621 | 55.951 | 30316032 | 3888 | 0 | 0 | 0 | 0 |
| Traffic | M2S-MST-ZM | Q3 Projection 25% | 6.3847 | 83.798 | 84.234 | 84.235 | 9513290 | 15312 | 0 | 0 | 0 | 0 |
| Traffic | ALP | Q3 Projection 25% | 4.8264 | 13.502 | 13.686 | 13.689 | 6266905 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd | Q3 Projection 25% | 1.8958 | 147.120 | 155.479 | 155.912 | 17245163 | 3890 | — | — | — | — |
| Traffic | M2S-MST | Q3 Projection 25% | 6.4268 | 82.527 | 83.944 | 84.066 | 9513290 | 15312 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star-ZM | Q3 Projection 25% | 5.8806 | 39.262 | 39.891 | 39.927 | 6079914 | 8962 | 0 | 0 | 0 | 0 |
| Traffic | Parquet-BSS-Zstd | Q3 Projection 25% | 1.1634 | 190.627 | 204.984 | 205.237 | 27455984 | 3890 | — | — | — | — |
| Traffic | M2S-Uni | Q3 Projection 25% | 4.8365 | 13.982 | 14.399 | 14.401 | 6252305 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Star | Q3 Projection 25% | 5.9163 | 38.974 | 40.014 | 40.211 | 6079914 | 8962 | 0 | 0 | 0 | 0 |
| Traffic | Zstd | Q3 Projection 25% | 2.1017 | 41.309 | 41.673 | 41.694 | 14423967 | 7796 | 0 | 0 | 0 | 0 |
| Traffic | M2S-Uni-ZM | Q5 Filter-SUM | 4.8126 | 6.216 | 6.742 | 6.781 | 21868 | 66 | 11 | 0 | 0 | 0 |
| Traffic | Parquet-Zstd | Q5 Filter-SUM | 1.8958 | 11.152 | 11.571 | 11.615 | 1700842 | 16 | 11 | 0 | 0 | 0 |
| Traffic | M2S-Star-ZM | Q5 Filter-SUM | 5.8806 | 7.917 | 8.367 | 8.420 | 35568 | 86 | 11 | 0 | 0 | 0 |
| Traffic | ALP | Q5 Filter-SUM | 4.8264 | 6.553 | 7.314 | 7.378 | 36551 | 70 | 0 | 11 | 0 | 11 |
| Traffic | M2S-Star | Q5 Filter-SUM | 5.9163 | 9.052 | 9.273 | 9.287 | 54506 | 98 | 0 | 11 | 0 | 11 |
| Traffic | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 3.998 | 4.189 | 4.222 | 197696 | 25 | 0 | 11 | 0 | 11 |
| Traffic | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.1634 | 11.511 | 12.463 | 12.537 | 1737448 | 16 | 11 | 0 | 0 | 0 |
| Traffic | M2S-MST | Q5 Filter-SUM | 6.4268 | 23.754 | 25.145 | 25.337 | 196403 | 334 | 0 | 11 | 0 | 11 |
| Traffic | Zstd-ZM | Q5 Filter-SUM | 2.0972 | 7.211 | 7.550 | 7.555 | 51851 | 66 | 11 | 0 | 0 | 0 |
| Traffic | Zstd | Q5 Filter-SUM | 2.1017 | 8.422 | 9.202 | 9.289 | 85139 | 70 | 0 | 11 | 0 | 11 |
| Traffic | M2S-MST-ZM | Q5 Filter-SUM | 6.3847 | 15.453 | 16.030 | 16.084 | 111625 | 208 | 11 | 0 | 0 | 0 |
| Traffic | M2S-Uni | Q5 Filter-SUM | 4.8365 | 6.565 | 6.819 | 6.854 | 36551 | 70 | 0 | 11 | 0 | 11 |
| Traffic | ALP-ZM | Q5 Filter-SUM | 4.8026 | 6.460 | 6.719 | 6.740 | 21868 | 66 | 11 | 0 | 0 | 0 |
| UCIHydraulic | ALP-ZM | Q1 Full | 5.6503 | 4.677 | 4.980 | 4.990 | 3166694 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd-ZM | Q1 Full | 4.0420 | 17.389 | 18.648 | 18.798 | 4433741 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd | Q1 Full | 4.0582 | 17.636 | 18.040 | 18.095 | 4433741 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd | Q1 Full | 3.4655 | 34.572 | 36.354 | 36.662 | 5257575 | 2212 | — | — | — | — |
| UCIHydraulic | M2S-Uni | Q1 Full | 5.8266 | 7.004 | 7.231 | 7.239 | 3088051 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star | Q1 Full | 6.3199 | 12.304 | 12.864 | 12.929 | 2847019 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star-ZM | Q1 Full | 6.2809 | 12.338 | 12.666 | 12.674 | 2847019 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Uni-ZM | Q1 Full | 5.7934 | 7.099 | 8.559 | 8.757 | 3088051 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Uncompressed-Columnar | Q1 Full | 1.0000 | 6.971 | 7.185 | 7.225 | 17992800 | 2210 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST-ZM | Q1 Full | 6.4571 | 13.200 | 13.236 | 13.238 | 2768820 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST | Q1 Full | 6.4984 | 13.162 | 13.679 | 13.712 | 2768820 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | ALP | Q1 Full | 5.6819 | 4.941 | 5.389 | 5.416 | 3166694 | 4552 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-BSS-Zstd | Q1 Full | 1.5676 | 36.756 | 37.296 | 37.336 | 11543499 | 2212 | — | — | — | — |
| UCIHydraulic | Parquet-BSS-Zstd | Q3 Projection 25% | 1.5676 | 83.485 | 84.678 | 84.691 | 3892110 | 652 | — | — | — | — |
| UCIHydraulic | M2S-Uni | Q3 Projection 25% | 5.8266 | 2.525 | 2.585 | 2.590 | 1027312 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST-ZM | Q3 Projection 25% | 6.4571 | 6.177 | 6.192 | 6.195 | 1373323 | 2016 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Uncompressed-Columnar | Q3 Projection 25% | 1.0000 | 61.799 | 66.081 | 66.493 | 5292000 | 650 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd-ZM | Q3 Projection 25% | 4.0420 | 6.318 | 6.947 | 6.987 | 1503250 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-Zstd | Q3 Projection 25% | 3.4655 | 59.157 | 66.135 | 67.454 | 1983901 | 652 | — | — | — | — |
| UCIHydraulic | ALP-ZM | Q3 Projection 25% | 5.6503 | 2.554 | 2.706 | 2.735 | 1027312 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | ALP | Q3 Projection 25% | 5.6819 | 2.569 | 2.821 | 2.851 | 1027312 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Uni-ZM | Q3 Projection 25% | 5.7934 | 2.418 | 2.652 | 2.657 | 1027312 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star-ZM | Q3 Projection 25% | 6.2809 | 5.192 | 6.153 | 6.343 | 1237397 | 1828 | 0 | 0 | 0 | 0 |
| UCIHydraulic | Zstd | Q3 Projection 25% | 4.0582 | 6.554 | 7.247 | 7.304 | 1503250 | 1432 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-MST | Q3 Projection 25% | 6.4984 | 6.063 | 6.465 | 6.523 | 1373323 | 2016 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star | Q3 Projection 25% | 6.3199 | 5.109 | 5.205 | 5.217 | 1237397 | 1828 | 0 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Star-ZM | Q5 Filter-SUM | 6.2809 | 4.392 | 4.839 | 4.848 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Zstd | Q5 Filter-SUM | 4.0582 | 25.133 | 26.210 | 26.226 | 264134 | 428 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-Uni-ZM | Q5 Filter-SUM | 5.7934 | 5.445 | 6.219 | 6.235 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | ALP | Q5 Filter-SUM | 5.6819 | 22.455 | 23.757 | 23.984 | 208032 | 428 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-Star | Q5 Filter-SUM | 6.3199 | 7.077 | 7.478 | 7.482 | 216173 | 442 | 0 | 112 | 7 | 105 |
| UCIHydraulic | Zstd-ZM | Q5 Filter-SUM | 4.0420 | 16.349 | 21.555 | 22.463 | 72560 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | M2S-Uni | Q5 Filter-SUM | 5.8266 | 22.650 | 24.073 | 24.220 | 208032 | 428 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-MST-ZM | Q5 Filter-SUM | 6.4571 | 5.083 | 6.006 | 6.136 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Uncompressed-Columnar | Q5 Filter-SUM | 1.0000 | 16.409 | 19.246 | 19.353 | 1205856 | 148 | 0 | 112 | 0 | 112 |
| UCIHydraulic | M2S-MST | Q5 Filter-SUM | 6.4984 | 8.209 | 8.591 | 8.607 | 216173 | 442 | 0 | 112 | 7 | 105 |
| UCIHydraulic | Parquet-Zstd | Q5 Filter-SUM | 3.4655 | 8.391 | 9.177 | 9.281 | 367327 | 38 | 112 | 0 | 0 | 0 |
| UCIHydraulic | ALP-ZM | Q5 Filter-SUM | 5.6503 | 15.169 | 16.674 | 16.888 | 53732 | 334 | 112 | 0 | 0 | 0 |
| UCIHydraulic | Parquet-BSS-Zstd | Q5 Filter-SUM | 1.5676 | 9.567 | 10.933 | 11.045 | 483827 | 38 | 112 | 0 | 0 | 0 |

## Random Q5

| Dataset | Format | Cache | Pruning median | IQR [P25, P75] | P90 | Max | Median predicate P50 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | M2S-MST-ZM | Hot | 51.82% | [41.36%, 56.08%] | 61.34% | 62.53% | 4.303 |
| JenaClimate | M2S-Uni-ZM | Hot | 51.82% | [41.36%, 56.08%] | 61.34% | 62.53% | 0.729 |
| JenaClimate | M2S-Star-ZM | Hot | 51.82% | [41.36%, 56.08%] | 61.34% | 62.53% | 2.638 |
| JenaClimate | ALP-ZM | Hot | 51.82% | [41.36%, 56.08%] | 61.34% | 62.53% | 0.711 |
| JenaClimate | M2S-MST-ZM | Cold pread | 51.82% | [41.36%, 56.08%] | 61.34% | 62.53% | 6.758 |
| JenaClimate | M2S-Star-ZM | Cold pread | 51.82% | [41.36%, 56.08%] | 61.34% | 62.53% | 6.059 |
| JenaClimate | M2S-Uni-ZM | Cold pread | 51.82% | [41.36%, 56.08%] | 61.34% | 62.53% | 5.682 |
| JenaClimate | ALP-ZM | Cold pread | 51.82% | [41.36%, 56.08%] | 61.34% | 62.53% | 5.737 |
| Weather | M2S-MST-ZM | Hot | 45.19% | [17.31%, 54.81%] | 61.54% | 63.46% | 0.510 |
| Weather | ALP-ZM | Hot | 45.19% | [17.31%, 54.81%] | 61.54% | 63.46% | 0.098 |
| Weather | M2S-Star-ZM | Hot | 45.19% | [17.31%, 54.81%] | 61.54% | 63.46% | 0.334 |
| Weather | M2S-Uni-ZM | Hot | 45.19% | [17.31%, 54.81%] | 61.54% | 63.46% | 0.102 |
| Weather | M2S-Star-ZM | Cold pread | 45.19% | [17.31%, 54.81%] | 61.54% | 63.46% | 3.031 |
| Weather | M2S-MST-ZM | Cold pread | 45.19% | [17.31%, 54.81%] | 61.54% | 63.46% | 2.489 |
| Weather | M2S-Uni-ZM | Cold pread | 45.19% | [17.31%, 54.81%] | 61.54% | 63.46% | 5.891 |
| Weather | ALP-ZM | Cold pread | 45.19% | [17.31%, 54.81%] | 61.54% | 63.46% | 6.921 |
| Electricity | ALP-ZM | Hot | 15.38% | [0.00%, 39.42%] | 46.54% | 53.85% | 0.099 |
| Electricity | M2S-MST-ZM | Hot | 15.38% | [0.00%, 39.42%] | 46.54% | 53.85% | 0.746 |
| Electricity | M2S-Uni-ZM | Hot | 15.38% | [0.00%, 39.42%] | 46.54% | 53.85% | 0.095 |
| Electricity | M2S-Star-ZM | Hot | 15.38% | [0.00%, 39.42%] | 46.54% | 53.85% | 0.264 |
| Electricity | M2S-MST-ZM | Cold pread | 15.38% | [0.00%, 39.42%] | 46.54% | 53.85% | 20.109 |
| Electricity | ALP-ZM | Cold pread | 15.38% | [0.00%, 39.42%] | 46.54% | 53.85% | 10.945 |
| Electricity | M2S-Uni-ZM | Cold pread | 15.38% | [0.00%, 39.42%] | 46.54% | 53.85% | 10.775 |
| Electricity | M2S-Star-ZM | Cold pread | 15.38% | [0.00%, 39.42%] | 46.54% | 53.85% | 12.935 |
| Traffic | M2S-Uni-ZM | Hot | 0.00% | [0.00%, 5.56%] | 22.78% | 27.78% | 0.103 |
| Traffic | M2S-MST-ZM | Hot | 0.00% | [0.00%, 5.56%] | 22.78% | 27.78% | 2.801 |
| Traffic | M2S-Star-ZM | Hot | 0.00% | [0.00%, 5.56%] | 22.78% | 27.78% | 0.379 |
| Traffic | ALP-ZM | Hot | 0.00% | [0.00%, 5.56%] | 22.78% | 27.78% | 0.100 |
| Traffic | M2S-MST-ZM | Cold pread | 0.00% | [0.00%, 5.56%] | 22.78% | 27.78% | 39.128 |
| Traffic | M2S-Uni-ZM | Cold pread | 0.00% | [0.00%, 5.56%] | 22.78% | 27.78% | 9.325 |
| Traffic | M2S-Star-ZM | Cold pread | 0.00% | [0.00%, 5.56%] | 22.78% | 27.78% | 13.964 |
| Traffic | ALP-ZM | Cold pread | 0.00% | [0.00%, 5.56%] | 22.78% | 27.78% | 9.720 |
| UCIHydraulic | M2S-Star-ZM | Hot | 65.77% | [58.85%, 72.31%] | 80.15% | 86.15% | 0.502 |
| UCIHydraulic | M2S-Uni-ZM | Hot | 65.77% | [58.85%, 72.31%] | 80.15% | 86.15% | 0.211 |
| UCIHydraulic | ALP-ZM | Hot | 65.77% | [58.85%, 72.31%] | 80.15% | 86.15% | 0.203 |
| UCIHydraulic | M2S-MST-ZM | Hot | 65.77% | [58.85%, 72.31%] | 80.15% | 86.15% | 0.744 |
| UCIHydraulic | M2S-Uni-ZM | Cold pread | 65.77% | [58.85%, 72.31%] | 80.15% | 86.15% | 8.435 |
| UCIHydraulic | ALP-ZM | Cold pread | 65.77% | [58.85%, 72.31%] | 80.15% | 86.15% | 8.754 |
| UCIHydraulic | M2S-Star-ZM | Cold pread | 65.77% | [58.85%, 72.31%] | 80.15% | 86.15% | 3.497 |
| UCIHydraulic | M2S-MST-ZM | Cold pread | 65.77% | [58.85%, 72.31%] | 80.15% | 86.15% | 4.026 |

## Global fastest bandwidth layout

The model adds observed cold Q1 pread bytes divided by decimal bandwidth to hot in-memory full-decode CPU time with row-major materialization. Pairwise B* values for 1T and 16T and the storage/latency Pareto membership are in the summary CSV. The cgroup CPU limit is `max 100000`. Bandwidth costs assume serialized I/O and CPU work.

| Dataset | Workers | MB/s | Format | Modeled ms |
| --- | --- | ---: | --- | ---: |
| JenaClimate | 1T | 100 | M2S-Uni | 94.759 |
| JenaClimate | 1T | 250 | M2S-Uni | 43.915 |
| JenaClimate | 1T | 500 | M2S-Uni | 26.967 |
| JenaClimate | 1T | 1000 | M2S-Uni | 18.493 |
| JenaClimate | 1T | 2000 | M2S-Uni | 14.256 |
| JenaClimate | 1T | 5000 | M2S-Uni | 11.714 |
| JenaClimate | 1T | 10000 | M2S-Uni | 10.866 |
| JenaClimate | 1T | 20000 | M2S-Uni | 10.443 |
| JenaClimate | 1T | 50000 | M2S-Uni | 10.188 |
| JenaClimate | 16T | 100 | M2S-MST | 66.056 |
| JenaClimate | 16T | 250 | M2S-MST | 29.422 |
| JenaClimate | 16T | 500 | M2S-MST | 17.210 |
| JenaClimate | 16T | 1000 | ALP-ZM | 11.019 |
| JenaClimate | 16T | 2000 | ALP-ZM | 6.782 |
| JenaClimate | 16T | 5000 | ALP-ZM | 4.240 |
| JenaClimate | 16T | 10000 | ALP-ZM | 3.393 |
| JenaClimate | 16T | 20000 | ALP-ZM | 2.969 |
| JenaClimate | 16T | 50000 | ALP-ZM | 2.715 |
| Weather | 1T | 100 | M2S-MST | 17.468 |
| Weather | 1T | 250 | ALP-ZM | 8.121 |
| Weather | 1T | 500 | ALP-ZM | 4.853 |
| Weather | 1T | 1000 | ALP-ZM | 3.220 |
| Weather | 1T | 2000 | ALP-ZM | 2.403 |
| Weather | 1T | 5000 | ALP-ZM | 1.913 |
| Weather | 1T | 10000 | ALP-ZM | 1.749 |
| Weather | 1T | 20000 | ALP-ZM | 1.668 |
| Weather | 1T | 50000 | Uncompressed-Columnar | 1.508 |
| Weather | 16T | 100 | M2S-MST-ZM | 13.218 |
| Weather | 16T | 250 | M2S-MST-ZM | 6.135 |
| Weather | 16T | 500 | M2S-Star-ZM | 3.771 |
| Weather | 16T | 1000 | ALP-ZM | 2.450 |
| Weather | 16T | 2000 | ALP-ZM | 1.633 |
| Weather | 16T | 5000 | ALP-ZM | 1.143 |
| Weather | 16T | 10000 | ALP-ZM | 0.979 |
| Weather | 16T | 20000 | ALP-ZM | 0.898 |
| Weather | 16T | 50000 | ALP-ZM | 0.849 |
| Electricity | 1T | 100 | M2S-Uni-ZM | 129.854 |
| Electricity | 1T | 250 | M2S-Uni-ZM | 61.498 |
| Electricity | 1T | 500 | M2S-Uni-ZM | 38.713 |
| Electricity | 1T | 1000 | M2S-Uni-ZM | 27.320 |
| Electricity | 1T | 2000 | M2S-Uni-ZM | 21.624 |
| Electricity | 1T | 5000 | M2S-Uni-ZM | 18.206 |
| Electricity | 1T | 10000 | M2S-Uni-ZM | 17.067 |
| Electricity | 1T | 20000 | M2S-Uni-ZM | 16.497 |
| Electricity | 1T | 50000 | M2S-Uni-ZM | 16.155 |
| Electricity | 16T | 100 | M2S-MST-ZM | 116.115 |
| Electricity | 16T | 250 | M2S-MST-ZM | 51.928 |
| Electricity | 16T | 500 | ALP | 30.131 |
| Electricity | 16T | 1000 | ALP | 18.706 |
| Electricity | 16T | 2000 | ALP | 12.994 |
| Electricity | 16T | 5000 | ALP | 9.567 |
| Electricity | 16T | 10000 | ALP | 8.424 |
| Electricity | 16T | 20000 | ALP | 7.853 |
| Electricity | 16T | 50000 | ALP | 7.510 |
| Traffic | 1T | 100 | M2S-Uni | 281.257 |
| Traffic | 1T | 250 | ALP | 131.071 |
| Traffic | 1T | 500 | ALP | 80.937 |
| Traffic | 1T | 1000 | ALP | 55.870 |
| Traffic | 1T | 2000 | ALP | 43.337 |
| Traffic | 1T | 5000 | ALP | 35.817 |
| Traffic | 1T | 10000 | ALP | 33.310 |
| Traffic | 1T | 20000 | ALP | 32.057 |
| Traffic | 1T | 50000 | ALP | 31.305 |
| Traffic | 16T | 100 | M2S-MST | 214.834 |
| Traffic | 16T | 250 | M2S-MST | 101.885 |
| Traffic | 16T | 500 | M2S-Star | 63.905 |
| Traffic | 16T | 1000 | M2S-Uni | 39.812 |
| Traffic | 16T | 2000 | M2S-Uni | 27.304 |
| Traffic | 16T | 5000 | M2S-Uni | 19.800 |
| Traffic | 16T | 10000 | M2S-Uni | 17.298 |
| Traffic | 16T | 20000 | M2S-Uni | 16.048 |
| Traffic | 16T | 50000 | M2S-Uni | 15.297 |
| UCIHydraulic | 1T | 100 | ALP | 36.002 |
| UCIHydraulic | 1T | 250 | ALP | 17.002 |
| UCIHydraulic | 1T | 500 | ALP | 10.668 |
| UCIHydraulic | 1T | 1000 | ALP | 7.502 |
| UCIHydraulic | 1T | 2000 | ALP | 5.918 |
| UCIHydraulic | 1T | 5000 | ALP | 4.968 |
| UCIHydraulic | 1T | 10000 | ALP | 4.652 |
| UCIHydraulic | 1T | 20000 | ALP | 4.493 |
| UCIHydraulic | 1T | 50000 | ALP | 4.398 |
| UCIHydraulic | 16T | 100 | M2S-MST-ZM | 30.237 |
| UCIHydraulic | 16T | 250 | M2S-MST-ZM | 13.624 |
| UCIHydraulic | 16T | 500 | ALP-ZM | 8.066 |
| UCIHydraulic | 16T | 1000 | ALP-ZM | 4.899 |
| UCIHydraulic | 16T | 2000 | ALP-ZM | 3.316 |
| UCIHydraulic | 16T | 5000 | ALP-ZM | 2.366 |
| UCIHydraulic | 16T | 10000 | ALP-ZM | 2.049 |
| UCIHydraulic | 16T | 20000 | ALP-ZM | 1.891 |
| UCIHydraulic | 16T | 50000 | ALP-ZM | 1.796 |
