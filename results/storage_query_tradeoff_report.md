# Storage and query tradeoff

Inputs cycle the standard capped datasets to approximately 96 MiB of raw values with 1,024-row chunks. Each operator has one warm-up and 5 timed trials. Scans and full decodes are verified bit by bit. Filter-SUM is verified against an ordered brute-force sum and matching row count. P95 and P99 use linear interpolation.

Backing mount for /tmp: `/dev/sdd[/tmp] ext4`. Cgroup CPU limit: `max 100000`. Cold trials fsync the files before querying and request POSIX_FADV_DONTNEED before each native timer. Linux mincore immediately before timing found at most 0.0000% of file pages resident. The timings describe the available guest filesystem. Physical SSD and host-cache residency could not be verified. The 16T results describe the configured worker count under the listed CPU limit.

## Zone-map overhead and Filter-SUM

| Dataset | Star CR | Star-ZM CR | Added bytes | Added storage | Hot speedup | Cold speedup | Pruned chunks | Post-predicate skips (Star → ZM) | Decoded columns (Star → ZM) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| JenaClimate | 7.4072 | 7.3540 | 98,224 | 0.72% | 2.55× | 1.69× | 597 | 597 → 0 | 2118 → 924 |
| Weather | 7.2063 | 7.1560 | 98,280 | 0.70% | 1.24× | 1.34× | 363 | 363 → 0 | 974 → 611 |
| Electricity | 6.2861 | 6.2478 | 97,584 | 0.61% | 2.84× | 1.51× | 26 | 26 → 0 | 88 → 36 |
| Traffic | 6.1857 | 6.1486 | 96,544 | 0.60% | 1.39× | 0.93× | 6 | 6 → 0 | 44 → 32 |

## Cold pread latency

| Dataset | Format | Query | P50 ms | P95 ms | P99 ms | Bytes read | Calls |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| JenaClimate | Uncompressed-Columnar | Q1 Full | 33.882 | 36.459 | 36.874 | 100,581,376 | 12,278 |
| JenaClimate | Uncompressed-Columnar | Q3 Projection 25% | 319.220 | 345.380 | 350.238 | 28,737,536 | 3,508 |
| JenaClimate | Uncompressed-Columnar | Q5 Filter-SUM | 134.729 | 142.788 | 143.056 | 9,478,144 | 1,157 |
| JenaClimate | ALP | Q1 Full | 29.080 | 29.761 | 29.878 | 18,067,792 | 25,435 |
| JenaClimate | ALP | Q3 Projection 25% | 9.481 | 9.644 | 9.655 | 4,640,908 | 7,895 |
| JenaClimate | ALP | Q5 Filter-SUM | 6.564 | 6.621 | 6.628 | 1,915,530 | 3,193 |
| JenaClimate | Zstd | Q1 Full | 119.260 | 125.379 | 126.524 | 30,984,819 | 25,435 |
| JenaClimate | Zstd | Q3 Projection 25% | 36.051 | 36.641 | 36.658 | 8,680,931 | 7,895 |
| JenaClimate | Zstd | Q5 Filter-SUM | 31.586 | 32.233 | 32.241 | 3,057,864 | 3,193 |
| JenaClimate | M2S-Uni | Q1 Full | 29.902 | 31.343 | 31.579 | 18,109,522 | 25,435 |
| JenaClimate | M2S-Uni | Q3 Projection 25% | 8.904 | 9.199 | 9.201 | 4,640,908 | 7,895 |
| JenaClimate | M2S-Uni | Q5 Filter-SUM | 6.402 | 6.610 | 6.632 | 1,915,530 | 3,193 |
| JenaClimate | M2S-Star | Q1 Full | 75.447 | 77.361 | 77.627 | 13,578,838 | 25,435 |
| JenaClimate | M2S-Star | Q3 Projection 25% | 25.399 | 25.975 | 26.049 | 4,418,944 | 9,975 |
| JenaClimate | M2S-Star | Q5 Filter-SUM | 11.618 | 12.192 | 12.232 | 2,779,369 | 5,115 |
| JenaClimate | M2S-Star-ZM | Q1 Full | 76.333 | 77.974 | 78.129 | 13,578,838 | 25,435 |
| JenaClimate | M2S-Star-ZM | Q3 Projection 25% | 25.732 | 30.161 | 30.931 | 4,418,944 | 9,975 |
| JenaClimate | M2S-Star-ZM | Q5 Filter-SUM | 6.856 | 7.026 | 7.039 | 1,269,172 | 3,604 |
| JenaClimate | M2S-MST | Q1 Full | 79.715 | 80.784 | 80.918 | 13,234,953 | 25,435 |
| JenaClimate | M2S-MST | Q3 Projection 25% | 35.471 | 35.797 | 35.811 | 5,543,801 | 12,499 |
| JenaClimate | M2S-MST | Q5 Filter-SUM | 14.177 | 14.414 | 14.451 | 2,975,845 | 5,723 |
| JenaClimate | M2S-DeepBounded | Q1 Full | 78.106 | 79.632 | 79.701 | 13,305,020 | 25,435 |
| JenaClimate | M2S-DeepBounded | Q3 Projection 25% | 31.197 | 31.690 | 31.704 | 4,851,407 | 11,557 |
| JenaClimate | M2S-DeepBounded | Q5 Filter-SUM | 17.082 | 17.404 | 17.420 | 3,167,401 | 6,443 |
| Weather | Uncompressed-Columnar | Q1 Full | 34.615 | 36.095 | 36.233 | 100,638,720 | 12,285 |
| Weather | Uncompressed-Columnar | Q3 Projection 25% | 32.991 | 33.477 | 33.508 | 28,753,920 | 3,510 |
| Weather | Uncompressed-Columnar | Q5 Filter-SUM | 91.681 | 93.684 | 93.918 | 6,610,944 | 807 |
| Weather | ALP | Q1 Full | 29.598 | 30.796 | 30.859 | 18,595,556 | 25,157 |
| Weather | ALP | Q3 Projection 25% | 9.418 | 9.522 | 9.532 | 4,567,158 | 7,607 |
| Weather | ALP | Q5 Filter-SUM | 90.394 | 91.765 | 91.955 | 1,200,998 | 2,201 |
| Weather | Zstd | Q1 Full | 106.234 | 223.582 | 246.760 | 28,695,416 | 25,157 |
| Weather | Zstd | Q3 Projection 25% | 25.262 | 26.581 | 26.631 | 5,802,911 | 7,607 |
| Weather | Zstd | Q5 Filter-SUM | 118.220 | 119.208 | 119.400 | 2,091,304 | 2,201 |
| Weather | M2S-Uni | Q1 Full | 33.179 | 35.240 | 35.504 | 18,061,389 | 25,157 |
| Weather | M2S-Uni | Q3 Projection 25% | 11.456 | 11.724 | 11.741 | 4,199,924 | 7,607 |
| Weather | M2S-Uni | Q5 Filter-SUM | 99.391 | 100.336 | 100.453 | 1,200,998 | 2,201 |
| Weather | M2S-Star | Q1 Full | 75.182 | 76.171 | 76.356 | 13,965,323 | 25,157 |
| Weather | M2S-Star | Q3 Projection 25% | 22.258 | 22.721 | 22.778 | 5,597,412 | 10,275 |
| Weather | M2S-Star | Q5 Filter-SUM | 7.613 | 7.646 | 7.649 | 1,327,267 | 2,535 |
| Weather | M2S-Star-ZM | Q1 Full | 74.190 | 74.899 | 74.964 | 13,965,323 | 25,157 |
| Weather | M2S-Star-ZM | Q3 Projection 25% | 21.488 | 21.989 | 22.014 | 5,597,412 | 10,275 |
| Weather | M2S-Star-ZM | Q5 Filter-SUM | 5.696 | 5.819 | 5.843 | 804,961 | 2,394 |
| Weather | M2S-MST | Q1 Full | 77.882 | 82.840 | 83.454 | 13,563,771 | 25,157 |
| Weather | M2S-MST | Q3 Projection 25% | 31.178 | 31.846 | 31.969 | 6,803,837 | 12,809 |
| Weather | M2S-MST | Q5 Filter-SUM | 6.967 | 7.049 | 7.054 | 1,504,540 | 2,903 |
| Weather | M2S-DeepBounded | Q1 Full | 78.062 | 82.091 | 82.854 | 13,651,247 | 25,157 |
| Weather | M2S-DeepBounded | Q3 Projection 25% | 28.879 | 29.967 | 30.044 | 6,259,108 | 12,047 |
| Weather | M2S-DeepBounded | Q5 Filter-SUM | 7.942 | 7.955 | 7.955 | 1,509,103 | 3,019 |
| Electricity | Uncompressed-Columnar | Q1 Full | 36.603 | 38.262 | 38.548 | 99,926,016 | 12,198 |
| Electricity | Uncompressed-Columnar | Q3 Projection 25% | 31.863 | 32.514 | 32.638 | 25,214,976 | 3,078 |
| Electricity | Uncompressed-Columnar | Q5 Filter-SUM | 6.665 | 6.936 | 6.987 | 409,600 | 50 |
| Electricity | ALP | Q1 Full | 31.178 | 33.629 | 33.976 | 16,746,634 | 24,436 |
| Electricity | ALP | Q3 Projection 25% | 8.758 | 10.616 | 10.691 | 4,222,944 | 6,196 |
| Electricity | ALP | Q5 Filter-SUM | 13.482 | 14.007 | 14.098 | 94,104 | 140 |
| Electricity | Zstd | Q1 Full | 139.242 | 140.821 | 140.850 | 23,751,767 | 24,436 |
| Electricity | Zstd | Q3 Projection 25% | 35.530 | 36.371 | 36.515 | 6,012,397 | 6,196 |
| Electricity | Zstd | Q5 Filter-SUM | 12.425 | 13.860 | 14.077 | 128,787 | 140 |
| Electricity | M2S-Uni | Q1 Full | 30.373 | 32.453 | 32.803 | 16,710,819 | 24,436 |
| Electricity | M2S-Uni | Q3 Projection 25% | 10.533 | 10.858 | 10.884 | 4,208,052 | 6,196 |
| Electricity | M2S-Uni | Q5 Filter-SUM | 11.374 | 11.620 | 11.662 | 94,104 | 140 |
| Electricity | M2S-Star | Q1 Full | 71.119 | 73.758 | 74.100 | 15,896,311 | 24,436 |
| Electricity | M2S-Star | Q3 Projection 25% | 18.424 | 18.840 | 18.907 | 4,508,662 | 6,926 |
| Electricity | M2S-Star | Q5 Filter-SUM | 16.130 | 17.339 | 17.484 | 147,474 | 216 |
| Electricity | M2S-Star-ZM | Q1 Full | 72.277 | 74.130 | 74.280 | 15,896,311 | 24,436 |
| Electricity | M2S-Star-ZM | Q3 Projection 25% | 18.932 | 23.670 | 24.588 | 4,508,662 | 6,926 |
| Electricity | M2S-Star-ZM | Q5 Filter-SUM | 10.702 | 11.342 | 11.399 | 61,358 | 150 |
| Electricity | M2S-MST | Q1 Full | 74.997 | 78.686 | 79.258 | 15,806,397 | 24,436 |
| Electricity | M2S-MST | Q3 Projection 25% | 29.073 | 29.750 | 29.839 | 6,261,873 | 9,608 |
| Electricity | M2S-MST | Q5 Filter-SUM | 27.692 | 29.419 | 29.499 | 340,047 | 490 |
| Electricity | M2S-DeepBounded | Q1 Full | 76.761 | 79.916 | 80.351 | 15,796,370 | 24,436 |
| Electricity | M2S-DeepBounded | Q3 Projection 25% | 31.326 | 31.917 | 31.964 | 5,993,962 | 9,264 |
| Electricity | M2S-DeepBounded | Q5 Filter-SUM | 34.530 | 35.878 | 36.068 | 465,473 | 676 |
| Traffic | Uncompressed-Columnar | Q1 Full | 34.732 | 36.994 | 37.260 | 98,861,056 | 12,068 |
| Traffic | Uncompressed-Columnar | Q3 Projection 25% | 46.309 | 47.171 | 47.196 | 24,772,608 | 3,024 |
| Traffic | Uncompressed-Columnar | Q5 Filter-SUM | 2.722 | 3.178 | 3.188 | 180,224 | 22 |
| Traffic | ALP | Q1 Full | 33.018 | 33.876 | 33.955 | 19,698,292 | 24,152 |
| Traffic | ALP | Q3 Projection 25% | 9.605 | 9.817 | 9.852 | 4,906,936 | 6,064 |
| Traffic | ALP | Q5 Filter-SUM | 4.949 | 5.683 | 5.690 | 37,648 | 60 |
| Traffic | Zstd | Q1 Full | 121.772 | 122.186 | 122.248 | 45,432,518 | 24,152 |
| Traffic | Zstd | Q3 Projection 25% | 34.314 | 34.620 | 34.662 | 11,424,007 | 6,064 |
| Traffic | Zstd | Q5 Filter-SUM | 5.670 | 6.057 | 6.098 | 90,041 | 60 |
| Traffic | M2S-Uni | Q1 Full | 31.121 | 32.193 | 32.334 | 19,698,292 | 24,152 |
| Traffic | M2S-Uni | Q3 Projection 25% | 9.461 | 10.154 | 10.273 | 4,906,936 | 6,064 |
| Traffic | M2S-Uni | Q5 Filter-SUM | 4.883 | 4.940 | 4.948 | 37,648 | 60 |
| Traffic | M2S-Star | Q1 Full | 118.043 | 118.677 | 118.704 | 15,982,072 | 24,152 |
| Traffic | M2S-Star | Q3 Projection 25% | 30.844 | 31.240 | 31.246 | 4,752,118 | 6,948 |
| Traffic | M2S-Star | Q5 Filter-SUM | 7.258 | 8.320 | 8.478 | 71,729 | 104 |
| Traffic | M2S-Star-ZM | Q1 Full | 118.471 | 121.676 | 122.000 | 15,982,072 | 24,152 |
| Traffic | M2S-Star-ZM | Q3 Projection 25% | 31.602 | 31.723 | 31.746 | 4,752,118 | 6,948 |
| Traffic | M2S-Star-ZM | Q5 Filter-SUM | 7.768 | 8.235 | 8.280 | 48,857 | 94 |
| Traffic | M2S-MST | Q1 Full | 136.999 | 149.155 | 149.793 | 14,712,024 | 24,152 |
| Traffic | M2S-MST | Q3 Projection 25% | 67.534 | 68.345 | 68.416 | 7,650,121 | 12,364 |
| Traffic | M2S-MST | Q5 Filter-SUM | 30.769 | 32.937 | 33.366 | 302,552 | 532 |
| Traffic | M2S-DeepBounded | Q1 Full | 135.707 | 137.654 | 137.759 | 14,724,339 | 24,152 |
| Traffic | M2S-DeepBounded | Q3 Projection 25% | 69.923 | 70.409 | 70.493 | 7,520,639 | 12,180 |
| Traffic | M2S-DeepBounded | Q5 Filter-SUM | 37.287 | 39.838 | 40.190 | 389,451 | 648 |

## Full-scan storage bandwidth crossover

The model adds exact Q1 pread bytes divided by storage bandwidth to median hot parallel full-decode wall time. Compressed decode materializes a row-major matrix. The raw baseline returns a transposed view of a column-major scan. The model assumes serialized I/O and CPU work. Crossover solves the equality algebraically using unrounded medians. MB/s uses decimal units. The CSV includes all seven modeled bandwidths.

| Dataset | Threads | Format | Competitor | B* MB/s | Star is faster |
| --- | ---: | --- | --- | ---: | --- |
| JenaClimate | 1 | M2S-Star | ALP | 94.92293887 | below |
| JenaClimate | 1 | M2S-Star | Uncompressed-Columnar | 1634.679238 | below |
| JenaClimate | 1 | M2S-Star | M2S-MST | 87.33906713 | above |
| JenaClimate | 16 | M2S-Star | ALP | 909.4409201 | below |
| JenaClimate | 16 | M2S-Star | Uncompressed-Columnar | 39517.18584 | below |
| JenaClimate | 16 | M2S-Star | M2S-MST | 4168.909417 | above |
| JenaClimate | 1 | M2S-Star-ZM | ALP | 96.98310113 | below |
| JenaClimate | 1 | M2S-Star-ZM | Uncompressed-Columnar | 1666.126876 | below |
| JenaClimate | 1 | M2S-Star-ZM | M2S-MST | 69.58524656 | above |
| JenaClimate | 16 | M2S-Star-ZM | ALP | 941.6397621 | below |
| JenaClimate | 16 | M2S-Star-ZM | Uncompressed-Columnar | 42798.18049 | below |
| JenaClimate | 16 | M2S-Star-ZM | M2S-MST | 1368.587575 | above |
| Weather | 1 | M2S-Star | ALP | 107.3152872 | below |
| Weather | 1 | M2S-Star | Uncompressed-Columnar | 1716.381975 | below |
| Weather | 1 | M2S-Star | M2S-MST | 84.82294684 | above |
| Weather | 16 | M2S-Star | ALP | 1067.143946 | below |
| Weather | 16 | M2S-Star | Uncompressed-Columnar | 59195.94271 | below |
| Weather | 16 | M2S-Star | M2S-MST | 3019.32418 | above |
| Weather | 1 | M2S-Star-ZM | ALP | 106.3645774 | below |
| Weather | 1 | M2S-Star-ZM | Uncompressed-Columnar | 1703.373386 | below |
| Weather | 1 | M2S-Star-ZM | M2S-MST | 92.34576862 | above |
| Weather | 16 | M2S-Star-ZM | ALP | 1223.10797 | below |
| Weather | 16 | M2S-Star-ZM | Uncompressed-Columnar | 95150.86315 | below |
| Weather | 16 | M2S-Star-ZM | M2S-MST | 585.1250315 | above |
| Electricity | 1 | M2S-Star | ALP | 23.57972271 | below |
| Electricity | 1 | M2S-Star | Uncompressed-Columnar | 1870.378571 | below |
| Electricity | 1 | M2S-Star | M2S-MST | 20.78085963 | above |
| Electricity | 16 | M2S-Star | ALP | 263.7165002 | below |
| Electricity | 16 | M2S-Star | Uncompressed-Columnar | 42670.02947 | below |
| Electricity | 16 | M2S-Star | M2S-MST | 270.8652783 | above |
| Electricity | 1 | M2S-Star-ZM | ALP | 22.56698315 | below |
| Electricity | 1 | M2S-Star-ZM | Uncompressed-Columnar | 1805.346621 | below |
| Electricity | 1 | M2S-Star-ZM | M2S-MST | 33.19781822 | above |
| Electricity | 16 | M2S-Star-ZM | ALP | 396.1967446 | below |
| Electricity | 16 | M2S-Star-ZM | Uncompressed-Columnar | 94296.52169 | below |
| Electricity | 16 | M2S-Star-ZM | M2S-MST | 63.76336766 | above |
| Traffic | 1 | M2S-Star | ALP | 48.26860716 | below |
| Traffic | 1 | M2S-Star | Uncompressed-Columnar | 948.4347728 | below |
| Traffic | 1 | M2S-Star | M2S-MST | 80.05678144 | above |
| Traffic | 16 | M2S-Star | ALP | 738.3167692 | below |
| Traffic | 16 | M2S-Star | Uncompressed-Columnar | 11639.63812 | below |
| Traffic | 16 | M2S-Star | M2S-MST | 879.0305836 | above |
| Traffic | 1 | M2S-Star-ZM | ALP | 46.85114992 | below |
| Traffic | 1 | M2S-Star-ZM | Uncompressed-Columnar | 923.8100091 | below |
| Traffic | 1 | M2S-Star-ZM | M2S-MST | 93.83411273 | above |
| Traffic | 16 | M2S-Star-ZM | ALP | 657.3495769 | below |
| Traffic | 16 | M2S-Star-ZM | Uncompressed-Columnar | 10707.35339 | below |
| Traffic | 16 | M2S-Star-ZM | M2S-MST | 1539.719006 | above |
