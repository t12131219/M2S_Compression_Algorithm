# Same-input causal ablations

Each suite uses one warm-up and 5 measured repetitions in seeded randomized order. Tables report medians. Every output was decoded and compared bitwise outside the encode timer. The Oracle takes the smallest eligible root payload from the twelve canonical native v4 codecs and constant/RLE. Both edge and root carry the same v4 directory overhead. An edge is negative when its emitted payload exceeds that root minimum.

## Shortlist

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | graph_ms | negative_gain_edges | mv_edges | negative_gain_rate | negative_gain_wasted_bytes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Top-8 | 420551 | 1024 | 1 | 7.41028 | 545.073 | 13.6062 | 1 | 3469 | 0.000288268 | 13 |
| JenaClimate | Top-16 | 420551 | 1024 | 1 | 7.41028 | 560.363 | 13.1252 | 1 | 3469 | 0.000288268 | 13 |
| JenaClimate | Top-32 | 420551 | 1024 | 1 | 7.41028 | 542.887 | 13.4162 | 1 | 3469 | 0.000288268 | 13 |
| JenaClimate | Full | 420551 | 1024 | 1 | 7.41028 | 539.557 | 13.5614 | 1 | 3469 | 0.000288268 | 13 |
| Weather | Top-8 | 52696 | 1024 | 1 | 7.29814 | 541.267 | 2.38221 | 1 | 563 | 0.0017762 | 13 |
| Weather | Top-16 | 52696 | 1024 | 1 | 7.29804 | 532.657 | 2.5265 | 1 | 563 | 0.0017762 | 13 |
| Weather | Top-32 | 52696 | 1024 | 1 | 7.29804 | 558.27 | 2.34651 | 1 | 563 | 0.0017762 | 13 |
| Weather | Full | 52696 | 1024 | 1 | 7.29804 | 538.761 | 2.30498 | 1 | 563 | 0.0017762 | 13 |
| Electricity | Top-8 | 26304 | 1024 | 1 | 6.3181 | 366.377 | 45.115 | 464 | 4944 | 0.0938511 | 34999 |
| Electricity | Top-16 | 26304 | 1024 | 1 | 6.32752 | 318.31 | 72.1938 | 504 | 5086 | 0.0990956 | 37541 |
| Electricity | Top-32 | 26304 | 1024 | 1 | 6.32062 | 261.482 | 117.737 | 555 | 5136 | 0.108061 | 43155 |
| Electricity | Full | 26304 | 1024 | 1 | 6.31475 | 129.974 | 375.859 | 593 | 5201 | 0.114017 | 43520 |
| Traffic | Top-8 | 17544 | 1024 | 1 | 5.94878 | 252.282 | 158.92 | 35 | 12048 | 0.00290505 | 3633 |
| Traffic | Top-16 | 17544 | 1024 | 1 | 5.94262 | 219.291 | 230.318 | 56 | 12681 | 0.00441606 | 6152 |
| Traffic | Top-32 | 17544 | 1024 | 1 | 5.92301 | 171.17 | 373.478 | 69 | 13023 | 0.00529832 | 8346 |
| Traffic | Full | 17544 | 1024 | 1 | 5.90529 | 41.0969 | 2607.07 | 33 | 13266 | 0.00248756 | 3198 |
| UCIHydraulic | Top-8 | 132300 | 1024 | 1 | 6.41828 | 453.053 | 4.53591 | 17 | 821 | 0.0207065 | 804 |
| UCIHydraulic | Top-16 | 132300 | 1024 | 1 | 6.41828 | 443.862 | 4.58676 | 17 | 821 | 0.0207065 | 804 |
| UCIHydraulic | Top-32 | 132300 | 1024 | 1 | 6.41828 | 458.026 | 4.31178 | 17 | 821 | 0.0207065 | 804 |
| UCIHydraulic | Full | 132300 | 1024 | 1 | 6.41828 | 456.344 | 4.37363 | 17 | 821 | 0.0207065 | 804 |

## Forest

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | graph_ms | forest_reused_chunks | forest_rebuilt_chunks | reuse_hit_pct | encode_speedup_vs_rebuild | graph_speedup_vs_rebuild |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Force-Rebuild | 420551 | 1024 | 1 | 7.41028 | 538.195 | 13.3018 | 0 | 411 | 0 | 1 | 1 |
| JenaClimate | Forest-Reuse | 420551 | 1024 | 1 | 7.40822 | 547.129 | 13.3573 | 0 | 411 | 0 | 1.0166 | 0.995846 |
| JenaClimate | Prev-Hint-Only | 420551 | 1024 | 1 | 7.40822 | 561.551 | 13.1296 | 0 | 411 | 0 | 1.0434 | 1.01312 |
| Weather | Force-Rebuild | 52696 | 1024 | 1 | 7.29804 | 526.19 | 2.52678 | 0 | 52 | 0 | 1 | 1 |
| Weather | Forest-Reuse | 52696 | 1024 | 1 | 7.28339 | 544.205 | 2.47802 | 0 | 52 | 0 | 1.03424 | 1.01968 |
| Weather | Prev-Hint-Only | 52696 | 1024 | 1 | 7.28339 | 529.561 | 2.46465 | 0 | 52 | 0 | 1.00641 | 1.02521 |
| Electricity | Force-Rebuild | 26304 | 1024 | 1 | 6.32752 | 322.201 | 72.1708 | 0 | 26 | 0 | 1 | 1 |
| Electricity | Forest-Reuse | 26304 | 1024 | 1 | 6.30572 | 324.685 | 73.251 | 0 | 26 | 0 | 1.00771 | 0.985253 |
| Electricity | Prev-Hint-Only | 26304 | 1024 | 1 | 6.30572 | 335.796 | 70.868 | 0 | 26 | 0 | 1.04219 | 1.01838 |
| Traffic | Force-Rebuild | 17544 | 1024 | 1 | 5.94262 | 223.021 | 225.802 | 0 | 18 | 0 | 1 | 1 |
| Traffic | Forest-Reuse | 17544 | 1024 | 1 | 5.92125 | 216.4 | 232.009 | 0 | 18 | 0 | 0.970312 | 0.973245 |
| Traffic | Prev-Hint-Only | 17544 | 1024 | 1 | 5.92125 | 221.177 | 225.362 | 0 | 18 | 0 | 0.991733 | 1.00195 |
| UCIHydraulic | Force-Rebuild | 132300 | 1024 | 1 | 6.41828 | 451.96 | 4.43114 | 0 | 130 | 0 | 1 | 1 |
| UCIHydraulic | Forest-Reuse | 132300 | 1024 | 1 | 6.40008 | 464.785 | 4.46073 | 0 | 130 | 0 | 1.02838 | 0.993366 |
| UCIHydraulic | Prev-Hint-Only | 132300 | 1024 | 1 | 6.40008 | 475.702 | 4.34398 | 0 | 130 | 0 | 1.05253 | 1.02006 |
| ElectricityLD | Force-Rebuild | 140256 | 1024 | 1 | 4.35643 | 248.394 | 411.924 | 0 | 137 | 0 | 1 | 1 |
| ElectricityLD | Forest-Reuse | 140256 | 1024 | 1 | 4.35785 | 289.868 | 171.882 | 84 | 53 | 61.3139 | 1.16697 | 2.39655 |
| ElectricityLD | Prev-Hint-Only | 140256 | 1024 | 1 | 4.35763 | 246.037 | 419.561 | 0 | 137 | 0 | 0.990513 | 0.981799 |

## Router

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | graph_ms | route_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Greedy | 420551 | 1024 | 1 | 7.40822 | 540.269 | 13.6401 | 0.339126 |
| JenaClimate | SlowDecay | 420551 | 1024 | 1 | 7.40822 | 539.768 | 13.5615 | 0.331691 |
| JenaClimate | ColumnCache | 420551 | 1024 | 1 | 7.40822 | 535.684 | 13.6166 | 0.346899 |
| Weather | Greedy | 52696 | 1024 | 1 | 7.27593 | 552.845 | 2.31259 | 0.071108 |
| Weather | SlowDecay | 52696 | 1024 | 1 | 7.27593 | 538.229 | 2.41465 | 0.076744 |
| Weather | ColumnCache | 52696 | 1024 | 1 | 7.28339 | 544.508 | 2.36516 | 0.076882 |
| Electricity | Greedy | 26304 | 1024 | 1 | 6.30388 | 329.904 | 72.2992 | 0.526738 |
| Electricity | SlowDecay | 26304 | 1024 | 1 | 6.30572 | 325.325 | 73.1863 | 0.546832 |
| Electricity | ColumnCache | 26304 | 1024 | 1 | 6.30572 | 335.234 | 70.9538 | 0.527131 |
| Traffic | Greedy | 17544 | 1024 | 1 | 5.8499 | 213.172 | 234.371 | 0.539508 |
| Traffic | SlowDecay | 17544 | 1024 | 1 | 5.92764 | 219.07 | 231.402 | 0.566938 |
| Traffic | ColumnCache | 17544 | 1024 | 1 | 5.92125 | 215.802 | 237.769 | 0.662834 |
| UCIHydraulic | Greedy | 132300 | 1024 | 1 | 6.2253 | 536.867 | 4.20486 | 0.205486 |
| UCIHydraulic | SlowDecay | 132300 | 1024 | 1 | 6.42114 | 503.315 | 4.24787 | 0.267169 |
| UCIHydraulic | ColumnCache | 132300 | 1024 | 1 | 6.40008 | 491.792 | 4.26567 | 0.251778 |

## Parallel

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | cr_change_vs_1T_pct | warm_vs_cold_cr_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | 256/1/Independent-Segments | 65536 | 256 | 1 | 5.65541 | 196.025 | 0 | 0 |
| JenaClimate | 256/1/Warm-Start | 65536 | 256 | 1 | 5.65541 | 188.062 | 0 | 0 |
| JenaClimate | 256/4/Independent-Segments | 65536 | 256 | 4 | 4.83095 | 716.198 | -14.5783 | -3.61619 |
| JenaClimate | 256/4/Warm-Start | 65536 | 256 | 4 | 4.65625 | 721.453 | -17.6673 | -3.61619 |
| JenaClimate | 256/16/Independent-Segments | 65536 | 256 | 16 | 3.93766 | 1522.74 | -30.3736 | -0.0158232 |
| JenaClimate | 256/16/Warm-Start | 65536 | 256 | 16 | 3.93704 | 1608.06 | -30.3846 | -0.0158232 |
| JenaClimate | 512/1/Independent-Segments | 65536 | 512 | 1 | 4.85741 | 332.927 | 0 | 0 |
| JenaClimate | 512/1/Warm-Start | 65536 | 512 | 1 | 4.85741 | 334.129 | 0 | 0 |
| JenaClimate | 512/4/Independent-Segments | 65536 | 512 | 4 | 4.6649 | 1299.96 | -3.96312 | 0.179098 |
| JenaClimate | 512/4/Warm-Start | 65536 | 512 | 4 | 4.67326 | 1225.93 | -3.79112 | 0.179098 |
| JenaClimate | 512/16/Independent-Segments | 65536 | 512 | 16 | 4.65278 | 2260.04 | -4.21265 | 0.552493 |
| JenaClimate | 512/16/Warm-Start | 65536 | 512 | 16 | 4.67849 | 2299.32 | -3.68343 | 0.552493 |
| JenaClimate | 1024/1/Independent-Segments | 65536 | 1024 | 1 | 7.44362 | 511.572 | 0 | 0 |
| JenaClimate | 1024/1/Warm-Start | 65536 | 1024 | 1 | 7.44362 | 505.913 | 0 | 0 |
| JenaClimate | 1024/4/Independent-Segments | 65536 | 1024 | 4 | 7.4504 | 1750.73 | 0.0911503 | -0.126516 |
| JenaClimate | 1024/4/Warm-Start | 65536 | 1024 | 4 | 7.44098 | 1628.37 | -0.0354813 | -0.126516 |
| JenaClimate | 1024/16/Independent-Segments | 65536 | 1024 | 16 | 7.45095 | 2879.39 | 0.0984658 | -0.270504 |
| JenaClimate | 1024/16/Warm-Start | 65536 | 1024 | 16 | 7.43079 | 2682.09 | -0.172305 | -0.270504 |
| JenaClimate | 2048/1/Independent-Segments | 65536 | 2048 | 1 | 7.45694 | 522.977 | 0 | 0 |
| JenaClimate | 2048/1/Warm-Start | 65536 | 2048 | 1 | 7.45694 | 538.667 | 0 | 0 |
| JenaClimate | 2048/4/Independent-Segments | 65536 | 2048 | 4 | 7.45694 | 1815.13 | 0 | 0 |
| JenaClimate | 2048/4/Warm-Start | 65536 | 2048 | 4 | 7.45694 | 1612.99 | 0 | 0 |
| JenaClimate | 2048/16/Independent-Segments | 65536 | 2048 | 16 | 7.45694 | 2911.49 | 0 | 0 |
| JenaClimate | 2048/16/Warm-Start | 65536 | 2048 | 16 | 7.45694 | 2577.29 | 0 | 0 |
| Electricity | 256/1/Independent-Segments | 24576 | 256 | 1 | 4.05838 | 108.647 | 0 | 0 |
| Electricity | 256/1/Warm-Start | 24576 | 256 | 1 | 4.05838 | 110.24 | 0 | 0 |
| Electricity | 256/4/Independent-Segments | 24576 | 256 | 4 | 4.03295 | 399.183 | -0.626575 | 0.457774 |
| Electricity | 256/4/Warm-Start | 24576 | 256 | 4 | 4.05141 | 381.496 | -0.17167 | 0.457774 |
| Electricity | 256/16/Independent-Segments | 24576 | 256 | 16 | 3.95377 | 1039.47 | -2.57757 | 1.83973 |
| Electricity | 256/16/Warm-Start | 24576 | 256 | 16 | 4.02651 | 909.658 | -0.785261 | 1.83973 |
| Electricity | 512/1/Independent-Segments | 24576 | 512 | 1 | 4.42459 | 177.016 | 0 | 0 |
| Electricity | 512/1/Warm-Start | 24576 | 512 | 1 | 4.42459 | 182.461 | 0 | 0 |
| Electricity | 512/4/Independent-Segments | 24576 | 512 | 4 | 4.13302 | 634.838 | -6.58975 | 3.03262 |
| Electricity | 512/4/Warm-Start | 24576 | 512 | 4 | 4.25836 | 599.078 | -3.75697 | 3.03262 |
| Electricity | 512/16/Independent-Segments | 24576 | 512 | 16 | 3.72582 | 1493.56 | -15.7928 | 4.47783 |
| Electricity | 512/16/Warm-Start | 24576 | 512 | 16 | 3.89266 | 1227.2 | -12.0221 | 4.47783 |
| Electricity | 1024/1/Independent-Segments | 24576 | 1024 | 1 | 6.3339 | 340.421 | 0 | 0 |
| Electricity | 1024/1/Warm-Start | 24576 | 1024 | 1 | 6.3339 | 325.184 | 0 | 0 |
| Electricity | 1024/4/Independent-Segments | 24576 | 1024 | 4 | 6.31985 | 1117.97 | -0.221856 | 0.0786002 |
| Electricity | 1024/4/Warm-Start | 24576 | 1024 | 4 | 6.32481 | 981.311 | -0.143431 | 0.0786002 |
| Electricity | 1024/16/Independent-Segments | 24576 | 1024 | 16 | 6.32083 | 1939.43 | -0.206327 | -0.0619869 |
| Electricity | 1024/16/Warm-Start | 24576 | 1024 | 16 | 6.31691 | 1568.48 | -0.268186 | -0.0619869 |
| Electricity | 2048/1/Independent-Segments | 24576 | 2048 | 1 | 6.43803 | 421.577 | 0 | 0 |
| Electricity | 2048/1/Warm-Start | 24576 | 2048 | 1 | 6.43803 | 411.604 | 0 | 0 |
| Electricity | 2048/4/Independent-Segments | 24576 | 2048 | 4 | 6.44494 | 1402.48 | 0.107349 | -0.252589 |
| Electricity | 2048/4/Warm-Start | 24576 | 2048 | 4 | 6.42866 | 1094.03 | -0.145511 | -0.252589 |
| Electricity | 2048/16/Independent-Segments | 24576 | 2048 | 16 | 6.45463 | 1750.95 | 0.257802 | -0.215669 |
| Electricity | 2048/16/Warm-Start | 24576 | 2048 | 16 | 6.44071 | 1675.4 | 0.0415766 | -0.215669 |
| Traffic | 256/1/Independent-Segments | 16384 | 256 | 1 | 4.37813 | 83.2099 | 0 | 0 |
| Traffic | 256/1/Warm-Start | 16384 | 256 | 1 | 4.37813 | 85.9916 | 0 | 0 |
| Traffic | 256/4/Independent-Segments | 16384 | 256 | 4 | 4.37581 | 292.495 | -0.0529277 | 0.0510211 |
| Traffic | 256/4/Warm-Start | 16384 | 256 | 4 | 4.37805 | 278.672 | -0.00193359 | 0.0510211 |
| Traffic | 256/16/Independent-Segments | 16384 | 256 | 16 | 4.3711 | 779.94 | -0.160547 | 0.1783 |
| Traffic | 256/16/Warm-Start | 16384 | 256 | 16 | 4.3789 | 679.662 | 0.0174677 | 0.1783 |
| Traffic | 512/1/Independent-Segments | 16384 | 512 | 1 | 4.49575 | 127.503 | 0 | 0 |
| Traffic | 512/1/Warm-Start | 16384 | 512 | 1 | 4.49575 | 123.366 | 0 | 0 |
| Traffic | 512/4/Independent-Segments | 16384 | 512 | 4 | 4.03651 | 427.322 | -10.215 | 11.3408 |
| Traffic | 512/4/Warm-Start | 16384 | 512 | 4 | 4.49428 | 394.369 | -0.0326537 | 11.3408 |
| Traffic | 512/16/Independent-Segments | 16384 | 512 | 16 | 3.73427 | 1112.13 | -16.9377 | 20.2424 |
| Traffic | 512/16/Warm-Start | 16384 | 512 | 16 | 4.49018 | 902.477 | -0.123879 | 20.2424 |
| Traffic | 1024/1/Independent-Segments | 16384 | 1024 | 1 | 6.03384 | 230.409 | 0 | 0 |
| Traffic | 1024/1/Warm-Start | 16384 | 1024 | 1 | 6.03384 | 220.78 | 0 | 0 |
| Traffic | 1024/4/Independent-Segments | 16384 | 1024 | 4 | 6.04126 | 812.777 | 0.122815 | -0.0828312 |
| Traffic | 1024/4/Warm-Start | 16384 | 1024 | 4 | 6.03625 | 629.27 | 0.0398823 | -0.0828312 |
| Traffic | 1024/16/Independent-Segments | 16384 | 1024 | 16 | 6.0418 | 1298.37 | 0.131869 | -0.132842 |
| Traffic | 1024/16/Warm-Start | 16384 | 1024 | 16 | 6.03378 | 1199.88 | -0.00114818 | -0.132842 |
| Traffic | 2048/1/Independent-Segments | 16384 | 2048 | 1 | 6.24756 | 345.616 | 0 | 0 |
| Traffic | 2048/1/Warm-Start | 16384 | 2048 | 1 | 6.24756 | 338.828 | 0 | 0 |
| Traffic | 2048/4/Independent-Segments | 16384 | 2048 | 4 | 6.24954 | 1178.32 | 0.0316559 | -0.0704252 |
| Traffic | 2048/4/Warm-Start | 16384 | 2048 | 4 | 6.24514 | 828.992 | -0.0387916 | -0.0704252 |
| Traffic | 2048/16/Independent-Segments | 16384 | 2048 | 16 | 6.24468 | 1165.79 | -0.0461397 | 0.103407 |
| Traffic | 2048/16/Warm-Start | 16384 | 2048 | 16 | 6.25113 | 1096.23 | 0.0572198 | 0.103407 |

Adaptive reuse is eligible on inputs with at least 32 columns. Speedups are ratios of medians against Force-Rebuild on the same dataset.

The parallel sweep uses identical contiguous worker boundaries for both start modes. Warm-start seeds workers from chunk zero. CR changes use the one-worker CR at the same chunk size. The warm-versus-cold column holds chunk size and worker count fixed.

At 16 workers, changing chunk size from 512 to 1024 changed the CR penalty versus 1T by the following percentage points.

- Electricity, Independent-Segments +15.5865 points.
- Electricity, Warm-Start +11.7539 points.
- JenaClimate, Independent-Segments +4.3111 points.
- JenaClimate, Warm-Start +3.5111 points.
- Traffic, Independent-Segments +17.0696 points.
- Traffic, Warm-Start +0.1227 points.

## Full-corpus forest reuse

Default M2S-CR at 1,024 rows. The Forest suite above provides timed comparisons.

| Dataset | Reused | Total | Hit rate |
| --- | ---: | ---: | ---: |
| ETTh1 | 0 | 18 | 0.00% |
| ETTm1 | 0 | 69 | 0.00% |
| AppliancesEnergy | 0 | 20 | 0.00% |
| AirQualityUCI | 0 | 10 | 0.00% |
| BeijingAirQuality | 0 | 35 | 0.00% |
| JenaClimate | 0 | 411 | 0.00% |
| SyntheticDrift | 0 | 16 | 0.00% |
| ETTh2 | 0 | 18 | 0.00% |
| ETTm2 | 0 | 69 | 0.00% |
| Weather | 0 | 52 | 0.00% |
| ExchangeRate | 0 | 8 | 0.00% |
| NationalIllness | 0 | 1 | 0.00% |
| Electricity | 0 | 26 | 0.00% |
| Traffic | 0 | 18 | 0.00% |
| ElectricityLD | 84 | 137 | 61.31% |
| UCIHydraulic | 0 | 130 | 0.00% |
| UCIGasDrift | 9 | 14 | 64.29% |
| UCIHARInertial | 0 | 644 | 0.00% |
