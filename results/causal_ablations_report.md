# Same-input causal ablations

Each suite uses one warm-up and 5 measured repetitions in seeded randomized order. Tables report medians. Every output was decoded and compared bitwise outside the encode timer. The Oracle takes the smallest eligible root payload from the twelve canonical native v4 codecs and constant/RLE. Both edge and root carry the same v4 directory overhead. An edge is negative when its emitted payload exceeds that root minimum.

## Shortlist

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | graph_ms | negative_gain_edges | mv_edges | negative_gain_rate | negative_gain_wasted_bytes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Top-8 | 420551 | 1024 | 1 | 7.42178 | 272.789 | 27.0696 | 0 | 3469 | 0 | 0 |
| JenaClimate | Top-16 | 420551 | 1024 | 1 | 7.42178 | 268.126 | 26.8648 | 0 | 3469 | 0 | 0 |
| JenaClimate | Top-32 | 420551 | 1024 | 1 | 7.42178 | 283.022 | 25.5706 | 0 | 3469 | 0 | 0 |
| JenaClimate | Full | 420551 | 1024 | 1 | 7.42178 | 279.557 | 25.6543 | 0 | 3469 | 0 | 0 |
| Weather | Top-8 | 52696 | 1024 | 1 | 7.29318 | 262.508 | 5.22075 | 1 | 563 | 0.0017762 | 13 |
| Weather | Top-16 | 52696 | 1024 | 1 | 7.29308 | 260.071 | 5.40336 | 1 | 563 | 0.0017762 | 13 |
| Weather | Top-32 | 52696 | 1024 | 1 | 7.29308 | 237.924 | 5.38863 | 1 | 563 | 0.0017762 | 13 |
| Weather | Full | 52696 | 1024 | 1 | 7.29308 | 230.761 | 5.8245 | 1 | 563 | 0.0017762 | 13 |
| Electricity | Top-8 | 26304 | 1024 | 1 | 6.28839 | 227.822 | 63.4137 | 448 | 4944 | 0.0906149 | 34589 |
| Electricity | Top-16 | 26304 | 1024 | 1 | 6.30006 | 208.22 | 93.6451 | 485 | 5086 | 0.0953598 | 37037 |
| Electricity | Top-32 | 26304 | 1024 | 1 | 6.29454 | 177.149 | 147.024 | 534 | 5136 | 0.103972 | 42617 |
| Electricity | Full | 26304 | 1024 | 1 | 6.28821 | 100.001 | 449.902 | 577 | 5201 | 0.11094 | 43162 |
| Traffic | Top-8 | 17544 | 1024 | 1 | 5.94203 | 166.564 | 253.996 | 35 | 12048 | 0.00290505 | 3633 |
| Traffic | Top-16 | 17544 | 1024 | 1 | 5.9371 | 150.144 | 335.107 | 56 | 12681 | 0.00441606 | 6152 |
| Traffic | Top-32 | 17544 | 1024 | 1 | 5.91897 | 128.967 | 481.24 | 68 | 13023 | 0.00522153 | 8337 |
| Traffic | Full | 17544 | 1024 | 1 | 5.90306 | 35.0195 | 2991.43 | 33 | 13266 | 0.00248756 | 3198 |
| UCIHydraulic | Top-8 | 132300 | 1024 | 1 | 6.33603 | 243.654 | 9.2351 | 13 | 821 | 0.0158343 | 604 |
| UCIHydraulic | Top-16 | 132300 | 1024 | 1 | 6.33603 | 224.808 | 9.85236 | 13 | 821 | 0.0158343 | 604 |
| UCIHydraulic | Top-32 | 132300 | 1024 | 1 | 6.33603 | 230.813 | 9.40122 | 13 | 821 | 0.0158343 | 604 |
| UCIHydraulic | Full | 132300 | 1024 | 1 | 6.33603 | 224.032 | 9.59191 | 13 | 821 | 0.0158343 | 604 |

## Forest

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | graph_ms | forest_reused_chunks | forest_rebuilt_chunks | reuse_hit_pct | encode_speedup_vs_rebuild | graph_speedup_vs_rebuild |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Force-Rebuild | 420551 | 1024 | 1 | 7.42178 | 271.612 | 26.4371 | 0 | 411 | 0 | 1 | 1 |
| JenaClimate | Forest-Reuse | 420551 | 1024 | 1 | 7.4198 | 262.21 | 27.4878 | 0 | 411 | 0 | 0.965386 | 0.961776 |
| JenaClimate | Prev-Hint-Only | 420551 | 1024 | 1 | 7.4198 | 272.775 | 26.2006 | 0 | 411 | 0 | 1.00428 | 1.00902 |
| Weather | Force-Rebuild | 52696 | 1024 | 1 | 7.29308 | 225.917 | 6.07091 | 0 | 52 | 0 | 1 | 1 |
| Weather | Forest-Reuse | 52696 | 1024 | 1 | 7.26701 | 222.497 | 6.25262 | 0 | 52 | 0 | 0.98486 | 0.970938 |
| Weather | Prev-Hint-Only | 52696 | 1024 | 1 | 7.26701 | 189.702 | 7.17953 | 0 | 52 | 0 | 0.839697 | 0.845587 |
| Electricity | Force-Rebuild | 26304 | 1024 | 1 | 6.30006 | 204.094 | 91.7519 | 0 | 26 | 0 | 1 | 1 |
| Electricity | Forest-Reuse | 26304 | 1024 | 1 | 6.27298 | 197.138 | 99.8699 | 0 | 26 | 0 | 0.965919 | 0.918714 |
| Electricity | Prev-Hint-Only | 26304 | 1024 | 1 | 6.27298 | 208.792 | 91.2631 | 0 | 26 | 0 | 1.02302 | 1.00536 |
| Traffic | Force-Rebuild | 17544 | 1024 | 1 | 5.9371 | 142.543 | 346.128 | 0 | 18 | 0 | 1 | 1 |
| Traffic | Forest-Reuse | 17544 | 1024 | 1 | 5.91629 | 156.207 | 328.002 | 0 | 18 | 0 | 1.09586 | 1.05526 |
| Traffic | Prev-Hint-Only | 17544 | 1024 | 1 | 5.91629 | 151.1 | 348.131 | 0 | 18 | 0 | 1.06004 | 0.994247 |
| UCIHydraulic | Force-Rebuild | 132300 | 1024 | 1 | 6.33603 | 235.496 | 9.26927 | 0 | 130 | 0 | 1 | 1 |
| UCIHydraulic | Forest-Reuse | 132300 | 1024 | 1 | 6.31987 | 249.07 | 8.75336 | 0 | 130 | 0 | 1.05764 | 1.05894 |
| UCIHydraulic | Prev-Hint-Only | 132300 | 1024 | 1 | 6.31987 | 233.726 | 9.26709 | 0 | 130 | 0 | 0.992487 | 1.00024 |

## Router

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | graph_ms | route_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Greedy | 420551 | 1024 | 1 | 7.4198 | 260.952 | 27.4619 | 0.708566 |
| JenaClimate | SlowDecay | 420551 | 1024 | 1 | 7.4198 | 259.96 | 27.144 | 0.740662 |
| JenaClimate | ColumnCache | 420551 | 1024 | 1 | 7.4198 | 266.296 | 27.1016 | 0.605411 |
| Weather | Greedy | 52696 | 1024 | 1 | 7.26179 | 238.405 | 5.61427 | 0.178449 |
| Weather | SlowDecay | 52696 | 1024 | 1 | 7.26701 | 245.502 | 5.65169 | 0.183657 |
| Weather | ColumnCache | 52696 | 1024 | 1 | 7.26701 | 238.417 | 5.63859 | 0.182567 |
| Electricity | Greedy | 26304 | 1024 | 1 | 6.27045 | 197.704 | 98.3974 | 0.941311 |
| Electricity | SlowDecay | 26304 | 1024 | 1 | 6.27206 | 201.165 | 100.07 | 1.0064 |
| Electricity | ColumnCache | 26304 | 1024 | 1 | 6.27298 | 196.679 | 99.0774 | 1.01321 |
| Traffic | Greedy | 17544 | 1024 | 1 | 5.88788 | 149.936 | 326.66 | 0.886533 |
| Traffic | SlowDecay | 17544 | 1024 | 1 | 5.92336 | 147.467 | 354.9 | 0.960444 |
| Traffic | ColumnCache | 17544 | 1024 | 1 | 5.91629 | 138.469 | 359.44 | 1.20209 |
| UCIHydraulic | Greedy | 132300 | 1024 | 1 | 6.13466 | 235.461 | 9.2327 | 0.561074 |
| UCIHydraulic | SlowDecay | 132300 | 1024 | 1 | 6.33501 | 231.684 | 9.34992 | 0.598289 |
| UCIHydraulic | ColumnCache | 132300 | 1024 | 1 | 6.31987 | 235.262 | 9.47802 | 0.587261 |

## Parallel

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | cr_change_vs_1T_pct | warm_vs_cold_cr_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | 256/1/Independent-Segments | 65536 | 256 | 1 | 5.65541 | 134.947 | 0 | 0 |
| JenaClimate | 256/1/Warm-Start | 65536 | 256 | 1 | 5.65541 | 129.407 | 0 | 0 |
| JenaClimate | 256/4/Independent-Segments | 65536 | 256 | 4 | 4.83095 | 408.932 | -14.5783 | -3.61619 |
| JenaClimate | 256/4/Warm-Start | 65536 | 256 | 4 | 4.65625 | 438.148 | -17.6673 | -3.61619 |
| JenaClimate | 256/16/Independent-Segments | 65536 | 256 | 16 | 3.93766 | 1148.41 | -30.3736 | -0.0158232 |
| JenaClimate | 256/16/Warm-Start | 65536 | 256 | 16 | 3.93704 | 1177.59 | -30.3846 | -0.0158232 |
| JenaClimate | 512/1/Independent-Segments | 65536 | 512 | 1 | 4.68288 | 247.742 | 0 | 0 |
| JenaClimate | 512/1/Warm-Start | 65536 | 512 | 1 | 4.68288 | 264.142 | 0 | 0 |
| JenaClimate | 512/4/Independent-Segments | 65536 | 512 | 4 | 4.67579 | 822.715 | -0.151357 | 0.204073 |
| JenaClimate | 512/4/Warm-Start | 65536 | 512 | 4 | 4.68533 | 749.369 | 0.0524066 | 0.204073 |
| JenaClimate | 512/16/Independent-Segments | 65536 | 512 | 16 | 4.65637 | 1593.92 | -0.56612 | 0.733353 |
| JenaClimate | 512/16/Warm-Start | 65536 | 512 | 16 | 4.69051 | 1625.33 | 0.163081 | 0.733353 |
| JenaClimate | 1024/1/Independent-Segments | 65536 | 1024 | 1 | 7.45905 | 284.114 | 0 | 0 |
| JenaClimate | 1024/1/Warm-Start | 65536 | 1024 | 1 | 7.45905 | 311.542 | 0 | 0 |
| JenaClimate | 1024/4/Independent-Segments | 65536 | 1024 | 4 | 7.45905 | 782.988 | 0 | 0.00487807 |
| JenaClimate | 1024/4/Warm-Start | 65536 | 1024 | 4 | 7.45941 | 908.133 | 0.00487807 | 0.00487807 |
| JenaClimate | 1024/16/Independent-Segments | 65536 | 1024 | 16 | 7.45893 | 1908.8 | -0.00162592 | 0.00650409 |
| JenaClimate | 1024/16/Warm-Start | 65536 | 1024 | 16 | 7.45941 | 1838.75 | 0.00487807 | 0.00650409 |
| JenaClimate | 2048/1/Independent-Segments | 65536 | 2048 | 1 | 7.45743 | 398.209 | 0 | 0 |
| JenaClimate | 2048/1/Warm-Start | 65536 | 2048 | 1 | 7.45743 | 439.907 | 0 | 0 |
| JenaClimate | 2048/4/Independent-Segments | 65536 | 2048 | 4 | 7.45743 | 1121.25 | 0 | 0 |
| JenaClimate | 2048/4/Warm-Start | 65536 | 2048 | 4 | 7.45743 | 1043.4 | 0 | 0 |
| JenaClimate | 2048/16/Independent-Segments | 65536 | 2048 | 16 | 7.45743 | 2281.28 | 0 | 0 |
| JenaClimate | 2048/16/Warm-Start | 65536 | 2048 | 16 | 7.45743 | 1773.24 | 0 | 0 |
| Electricity | 256/1/Independent-Segments | 24576 | 256 | 1 | 4.05838 | 85.1456 | 0 | 0 |
| Electricity | 256/1/Warm-Start | 24576 | 256 | 1 | 4.05838 | 86.0909 | 0 | 0 |
| Electricity | 256/4/Independent-Segments | 24576 | 256 | 4 | 4.03295 | 269.477 | -0.626575 | 0.457774 |
| Electricity | 256/4/Warm-Start | 24576 | 256 | 4 | 4.05141 | 285.422 | -0.17167 | 0.457774 |
| Electricity | 256/16/Independent-Segments | 24576 | 256 | 16 | 3.95336 | 765.132 | -2.58782 | 1.85045 |
| Electricity | 256/16/Warm-Start | 24576 | 256 | 16 | 4.02651 | 657.592 | -0.785261 | 1.85045 |
| Electricity | 512/1/Independent-Segments | 24576 | 512 | 1 | 4.42344 | 140.153 | 0 | 0 |
| Electricity | 512/1/Warm-Start | 24576 | 512 | 1 | 4.42344 | 132.545 | 0 | 0 |
| Electricity | 512/4/Independent-Segments | 24576 | 512 | 4 | 4.12704 | 426.223 | -6.70071 | 3.27764 |
| Electricity | 512/4/Warm-Start | 24576 | 512 | 4 | 4.26231 | 417.355 | -3.64269 | 3.27764 |
| Electricity | 512/16/Independent-Segments | 24576 | 512 | 16 | 3.71846 | 1025.47 | -15.9375 | 4.50447 |
| Electricity | 512/16/Warm-Start | 24576 | 512 | 16 | 3.88595 | 891.207 | -12.151 | 4.50447 |
| Electricity | 1024/1/Independent-Segments | 24576 | 1024 | 1 | 6.30103 | 212.136 | 0 | 0 |
| Electricity | 1024/1/Warm-Start | 24576 | 1024 | 1 | 6.30103 | 194.519 | 0 | 0 |
| Electricity | 1024/4/Independent-Segments | 24576 | 1024 | 4 | 6.30235 | 645.252 | 0.0209608 | -0.0729751 |
| Electricity | 1024/4/Warm-Start | 24576 | 1024 | 4 | 6.29775 | 639.796 | -0.0520296 | -0.0729751 |
| Electricity | 1024/16/Independent-Segments | 24576 | 1024 | 16 | 6.31594 | 1274.41 | 0.236631 | -0.268413 |
| Electricity | 1024/16/Warm-Start | 24576 | 1024 | 16 | 6.29899 | 1115.16 | -0.0324176 | -0.268413 |
| Electricity | 2048/1/Independent-Segments | 24576 | 2048 | 1 | 6.43622 | 298.507 | 0 | 0 |
| Electricity | 2048/1/Warm-Start | 24576 | 2048 | 1 | 6.43622 | 303.365 | 0 | 0 |
| Electricity | 2048/4/Independent-Segments | 24576 | 2048 | 4 | 6.44348 | 980.261 | 0.11292 | -0.252531 |
| Electricity | 2048/4/Warm-Start | 24576 | 2048 | 4 | 6.42721 | 799.412 | -0.139897 | -0.252531 |
| Electricity | 2048/16/Independent-Segments | 24576 | 2048 | 16 | 6.45463 | 1182.21 | 0.286101 | -0.248887 |
| Electricity | 2048/16/Warm-Start | 24576 | 2048 | 16 | 6.43856 | 1242.28 | 0.0365025 | -0.248887 |
| Traffic | 256/1/Independent-Segments | 16384 | 256 | 1 | 4.37813 | 52.7723 | 0 | 0 |
| Traffic | 256/1/Warm-Start | 16384 | 256 | 1 | 4.37813 | 55.0447 | 0 | 0 |
| Traffic | 256/4/Independent-Segments | 16384 | 256 | 4 | 4.37581 | 194.365 | -0.0529277 | 0.0510211 |
| Traffic | 256/4/Warm-Start | 16384 | 256 | 4 | 4.37805 | 165.164 | -0.00193359 | 0.0510211 |
| Traffic | 256/16/Independent-Segments | 16384 | 256 | 16 | 4.3711 | 497.828 | -0.160547 | 0.1783 |
| Traffic | 256/16/Warm-Start | 16384 | 256 | 16 | 4.3789 | 428.022 | 0.0174677 | 0.1783 |
| Traffic | 512/1/Independent-Segments | 16384 | 512 | 1 | 4.49521 | 87.0393 | 0 | 0 |
| Traffic | 512/1/Warm-Start | 16384 | 512 | 1 | 4.49521 | 83.9499 | 0 | 0 |
| Traffic | 512/4/Independent-Segments | 16384 | 512 | 4 | 3.99782 | 295.65 | -11.065 | 12.4017 |
| Traffic | 512/4/Warm-Start | 16384 | 512 | 4 | 4.49361 | 263.675 | -0.0356318 | 12.4017 |
| Traffic | 512/16/Independent-Segments | 16384 | 512 | 16 | 3.71702 | 781.544 | -17.3117 | 20.7761 |
| Traffic | 512/16/Warm-Start | 16384 | 512 | 16 | 4.48927 | 602.839 | -0.132277 | 20.7761 |
| Traffic | 1024/1/Independent-Segments | 16384 | 1024 | 1 | 6.02897 | 144.88 | 0 | 0 |
| Traffic | 1024/1/Warm-Start | 16384 | 1024 | 1 | 6.02897 | 151.784 | 0 | 0 |
| Traffic | 1024/4/Independent-Segments | 16384 | 1024 | 4 | 6.03904 | 538.73 | 0.167081 | -0.0862159 |
| Traffic | 1024/4/Warm-Start | 16384 | 1024 | 4 | 6.03383 | 404.68 | 0.0807206 | -0.0862159 |
| Traffic | 1024/16/Independent-Segments | 16384 | 1024 | 16 | 6.0418 | 754.851 | 0.212883 | -0.164671 |
| Traffic | 1024/16/Warm-Start | 16384 | 1024 | 16 | 6.03185 | 836.237 | 0.0478612 | -0.164671 |
| Traffic | 2048/1/Independent-Segments | 16384 | 2048 | 1 | 6.24756 | 239.322 | 0 | 0 |
| Traffic | 2048/1/Warm-Start | 16384 | 2048 | 1 | 6.24756 | 225.972 | 0 | 0 |
| Traffic | 2048/4/Independent-Segments | 16384 | 2048 | 4 | 6.24954 | 725.528 | 0.0316559 | -0.0669176 |
| Traffic | 2048/4/Warm-Start | 16384 | 2048 | 4 | 6.24536 | 565.137 | -0.0352829 | -0.0669176 |
| Traffic | 2048/16/Independent-Segments | 16384 | 2048 | 16 | 6.24468 | 825.288 | -0.0461397 | 0.0704641 |
| Traffic | 2048/16/Warm-Start | 16384 | 2048 | 16 | 6.24908 | 754.755 | 0.0242919 | 0.0704641 |

Adaptive reuse is eligible on inputs with at least 32 columns. Speedups are ratios of medians against Force-Rebuild on the same dataset.

The parallel sweep uses identical contiguous worker boundaries for both start modes. Warm-start seeds workers from chunk zero. CR changes use the one-worker CR at the same chunk size. The warm-versus-cold column holds chunk size and worker count fixed.

At 16 workers, changing chunk size from 512 to 1024 changed the CR penalty versus 1T by the following percentage points.

- Electricity, Independent-Segments +16.1742 points.
- Electricity, Warm-Start +12.1185 points.
- JenaClimate, Independent-Segments +0.5645 points.
- JenaClimate, Warm-Start -0.1582 points.
- Traffic, Independent-Segments +17.5246 points.
- Traffic, Warm-Start +0.1801 points.
