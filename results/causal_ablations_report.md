# Same-input causal ablations

Each suite uses one warm-up and 5 measured repetitions in seeded randomized order. Tables report medians. Every output was decoded and compared bitwise outside the encode timer. The Oracle takes the smallest eligible root payload from the twelve canonical native v4 codecs and constant/RLE. Both edge and root carry the same v4 directory overhead. An edge is negative when its emitted payload exceeds that root minimum.

## Shortlist

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | graph_ms | negative_gain_edges | mv_edges | negative_gain_rate | negative_gain_wasted_bytes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Top-8 | 420551 | 1024 | 1 | 7.42178 | 307.695 | 24.2189 | 0 | 3469 | 0 | 0 |
| JenaClimate | Top-16 | 420551 | 1024 | 1 | 7.42178 | 309.902 | 23.5163 | 0 | 3469 | 0 | 0 |
| JenaClimate | Top-32 | 420551 | 1024 | 1 | 7.42178 | 311.007 | 23.9403 | 0 | 3469 | 0 | 0 |
| JenaClimate | Full | 420551 | 1024 | 1 | 7.42178 | 304.716 | 24.1338 | 0 | 3469 | 0 | 0 |
| Weather | Top-8 | 52696 | 1024 | 1 | 7.29318 | 313.384 | 4.30348 | 1 | 563 | 0.0017762 | 13 |
| Weather | Top-16 | 52696 | 1024 | 1 | 7.29308 | 328.305 | 4.24142 | 1 | 563 | 0.0017762 | 13 |
| Weather | Top-32 | 52696 | 1024 | 1 | 7.29308 | 316.751 | 4.17351 | 1 | 563 | 0.0017762 | 13 |
| Weather | Full | 52696 | 1024 | 1 | 7.29308 | 328.403 | 4.07328 | 1 | 563 | 0.0017762 | 13 |
| Electricity | Top-8 | 26304 | 1024 | 1 | 6.28839 | 267.088 | 57.5387 | 448 | 4944 | 0.0906149 | 34589 |
| Electricity | Top-16 | 26304 | 1024 | 1 | 6.30006 | 236.042 | 86.306 | 485 | 5086 | 0.0953598 | 37037 |
| Electricity | Top-32 | 26304 | 1024 | 1 | 6.29454 | 201.497 | 132.506 | 534 | 5136 | 0.103972 | 42617 |
| Electricity | Full | 26304 | 1024 | 1 | 6.28821 | 110.199 | 409.095 | 577 | 5201 | 0.11094 | 43162 |
| Traffic | Top-8 | 17544 | 1024 | 1 | 5.94203 | 194.102 | 222.75 | 35 | 12048 | 0.00290505 | 3633 |
| Traffic | Top-16 | 17544 | 1024 | 1 | 5.9371 | 174.386 | 295.875 | 56 | 12681 | 0.00441606 | 6152 |
| Traffic | Top-32 | 17544 | 1024 | 1 | 5.91897 | 142.354 | 446.305 | 68 | 13023 | 0.00522153 | 8337 |
| Traffic | Full | 17544 | 1024 | 1 | 5.90306 | 37.7414 | 2796.64 | 33 | 13266 | 0.00248756 | 3198 |
| UCIHydraulic | Top-8 | 132300 | 1024 | 1 | 6.33603 | 265.146 | 8.3509 | 13 | 821 | 0.0158343 | 604 |
| UCIHydraulic | Top-16 | 132300 | 1024 | 1 | 6.33603 | 269.941 | 8.30005 | 13 | 821 | 0.0158343 | 604 |
| UCIHydraulic | Top-32 | 132300 | 1024 | 1 | 6.33603 | 270.593 | 7.91889 | 13 | 821 | 0.0158343 | 604 |
| UCIHydraulic | Full | 132300 | 1024 | 1 | 6.33603 | 271.606 | 8.07625 | 13 | 821 | 0.0158343 | 604 |

## Forest

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | graph_ms | forest_reused_chunks | forest_rebuilt_chunks | reuse_hit_pct | encode_speedup_vs_rebuild | graph_speedup_vs_rebuild |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Force-Rebuild | 420551 | 1024 | 1 | 7.42178 | 311.323 | 23.7467 | 0 | 411 | 0 | 1 | 1 |
| JenaClimate | Forest-Reuse | 420551 | 1024 | 1 | 7.4198 | 310.966 | 23.9347 | 0 | 411 | 0 | 0.998851 | 0.992143 |
| JenaClimate | Prev-Hint-Only | 420551 | 1024 | 1 | 7.4198 | 306.416 | 24.1274 | 0 | 411 | 0 | 0.984238 | 0.984219 |
| Weather | Force-Rebuild | 52696 | 1024 | 1 | 7.29308 | 315.857 | 4.35569 | 0 | 52 | 0 | 1 | 1 |
| Weather | Forest-Reuse | 52696 | 1024 | 1 | 7.26701 | 326.541 | 4.17181 | 0 | 52 | 0 | 1.03382 | 1.04408 |
| Weather | Prev-Hint-Only | 52696 | 1024 | 1 | 7.26701 | 318.836 | 4.3101 | 0 | 52 | 0 | 1.00943 | 1.01058 |
| Electricity | Force-Rebuild | 26304 | 1024 | 1 | 6.30006 | 239.195 | 84.8054 | 0 | 26 | 0 | 1 | 1 |
| Electricity | Forest-Reuse | 26304 | 1024 | 1 | 6.27298 | 236.527 | 86.0131 | 0 | 26 | 0 | 0.988847 | 0.985959 |
| Electricity | Prev-Hint-Only | 26304 | 1024 | 1 | 6.27298 | 232.918 | 86.4346 | 0 | 26 | 0 | 0.97376 | 0.98115 |
| Traffic | Force-Rebuild | 17544 | 1024 | 1 | 5.9371 | 172.917 | 298.277 | 0 | 18 | 0 | 1 | 1 |
| Traffic | Forest-Reuse | 17544 | 1024 | 1 | 5.91629 | 173.463 | 298.553 | 0 | 18 | 0 | 1.00316 | 0.999075 |
| Traffic | Prev-Hint-Only | 17544 | 1024 | 1 | 5.91629 | 174.241 | 299.287 | 0 | 18 | 0 | 1.00766 | 0.996624 |
| UCIHydraulic | Force-Rebuild | 132300 | 1024 | 1 | 6.33603 | 278.265 | 7.90253 | 0 | 130 | 0 | 1 | 1 |
| UCIHydraulic | Forest-Reuse | 132300 | 1024 | 1 | 6.31987 | 276.474 | 8.00781 | 0 | 130 | 0 | 0.993567 | 0.986853 |
| UCIHydraulic | Prev-Hint-Only | 132300 | 1024 | 1 | 6.31987 | 277.481 | 8.07723 | 0 | 130 | 0 | 0.997183 | 0.97837 |
| ElectricityLD | Force-Rebuild | 140256 | 1024 | 1 | 4.35643 | 206.85 | 632.533 | 0 | 137 | 0 | 1 | 1 |
| ElectricityLD | Forest-Reuse | 140256 | 1024 | 1 | 4.35782 | 222.958 | 506.441 | 44 | 93 | 32.1168 | 1.07787 | 1.24898 |
| ElectricityLD | Prev-Hint-Only | 140256 | 1024 | 1 | 4.35763 | 214.901 | 621.245 | 0 | 137 | 0 | 1.03892 | 1.01817 |

## Router

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | graph_ms | route_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | Greedy | 420551 | 1024 | 1 | 7.4198 | 315.107 | 23.3597 | 0.419361 |
| JenaClimate | SlowDecay | 420551 | 1024 | 1 | 7.4198 | 308.898 | 23.8881 | 0.492401 |
| JenaClimate | ColumnCache | 420551 | 1024 | 1 | 7.4198 | 314.564 | 23.3832 | 0.459318 |
| Weather | Greedy | 52696 | 1024 | 1 | 7.26179 | 315.863 | 4.255 | 0.10523 |
| Weather | SlowDecay | 52696 | 1024 | 1 | 7.26701 | 311.449 | 4.34689 | 0.117464 |
| Weather | ColumnCache | 52696 | 1024 | 1 | 7.26701 | 316.735 | 4.40998 | 0.104125 |
| Electricity | Greedy | 26304 | 1024 | 1 | 6.27045 | 235.045 | 87.0045 | 0.749148 |
| Electricity | SlowDecay | 26304 | 1024 | 1 | 6.27206 | 237.425 | 85.7311 | 0.710207 |
| Electricity | ColumnCache | 26304 | 1024 | 1 | 6.27298 | 236.501 | 86.1444 | 0.680793 |
| Traffic | Greedy | 17544 | 1024 | 1 | 5.88788 | 172.531 | 298.008 | 0.7172 |
| Traffic | SlowDecay | 17544 | 1024 | 1 | 5.92336 | 174.152 | 301.944 | 0.658167 |
| Traffic | ColumnCache | 17544 | 1024 | 1 | 5.91629 | 174.963 | 296.836 | 0.729166 |
| UCIHydraulic | Greedy | 132300 | 1024 | 1 | 6.13466 | 285.999 | 7.92393 | 0.308664 |
| UCIHydraulic | SlowDecay | 132300 | 1024 | 1 | 6.33501 | 273.622 | 8.11804 | 0.370079 |
| UCIHydraulic | ColumnCache | 132300 | 1024 | 1 | 6.31987 | 273.509 | 8.11571 | 0.369724 |

## Parallel

| dataset | variant | rows | chunk_size | threads | cr | encode_MB_s | cr_change_vs_1T_pct | warm_vs_cold_cr_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JenaClimate | 256/1/Independent-Segments | 65536 | 256 | 1 | 5.65541 | 147.2 | 0 | 0 |
| JenaClimate | 256/1/Warm-Start | 65536 | 256 | 1 | 5.65541 | 146.734 | 0 | 0 |
| JenaClimate | 256/4/Independent-Segments | 65536 | 256 | 4 | 4.83095 | 560.562 | -14.5783 | -3.61619 |
| JenaClimate | 256/4/Warm-Start | 65536 | 256 | 4 | 4.65625 | 563.039 | -17.6673 | -3.61619 |
| JenaClimate | 256/16/Independent-Segments | 65536 | 256 | 16 | 3.93766 | 1319.29 | -30.3736 | -0.0158232 |
| JenaClimate | 256/16/Warm-Start | 65536 | 256 | 16 | 3.93704 | 1264.33 | -30.3846 | -0.0158232 |
| JenaClimate | 512/1/Independent-Segments | 65536 | 512 | 1 | 4.68288 | 276.551 | 0 | 0 |
| JenaClimate | 512/1/Warm-Start | 65536 | 512 | 1 | 4.68288 | 267.98 | 0 | 0 |
| JenaClimate | 512/4/Independent-Segments | 65536 | 512 | 4 | 4.67579 | 901.492 | -0.151357 | 0.204073 |
| JenaClimate | 512/4/Warm-Start | 65536 | 512 | 4 | 4.68533 | 984.679 | 0.0524066 | 0.204073 |
| JenaClimate | 512/16/Independent-Segments | 65536 | 512 | 16 | 4.65637 | 1684.89 | -0.56612 | 0.733353 |
| JenaClimate | 512/16/Warm-Start | 65536 | 512 | 16 | 4.69051 | 1690.53 | 0.163081 | 0.733353 |
| JenaClimate | 1024/1/Independent-Segments | 65536 | 1024 | 1 | 7.45905 | 327.684 | 0 | 0 |
| JenaClimate | 1024/1/Warm-Start | 65536 | 1024 | 1 | 7.45905 | 325.253 | 0 | 0 |
| JenaClimate | 1024/4/Independent-Segments | 65536 | 1024 | 4 | 7.45905 | 1164.71 | 0 | 0.00487807 |
| JenaClimate | 1024/4/Warm-Start | 65536 | 1024 | 4 | 7.45941 | 1119.05 | 0.00487807 | 0.00487807 |
| JenaClimate | 1024/16/Independent-Segments | 65536 | 1024 | 16 | 7.45893 | 2272.74 | -0.00162592 | 0.00650409 |
| JenaClimate | 1024/16/Warm-Start | 65536 | 1024 | 16 | 7.45941 | 1996.15 | 0.00487807 | 0.00650409 |
| JenaClimate | 2048/1/Independent-Segments | 65536 | 2048 | 1 | 7.45694 | 467.06 | 0 | 0 |
| JenaClimate | 2048/1/Warm-Start | 65536 | 2048 | 1 | 7.45694 | 471.295 | 0 | 0 |
| JenaClimate | 2048/4/Independent-Segments | 65536 | 2048 | 4 | 7.45694 | 1639.96 | 0 | 0 |
| JenaClimate | 2048/4/Warm-Start | 65536 | 2048 | 4 | 7.45694 | 1422.6 | 0 | 0 |
| JenaClimate | 2048/16/Independent-Segments | 65536 | 2048 | 16 | 7.45694 | 2688.42 | 0 | 0 |
| JenaClimate | 2048/16/Warm-Start | 65536 | 2048 | 16 | 7.45694 | 2131.42 | 0 | 0 |
| Electricity | 256/1/Independent-Segments | 24576 | 256 | 1 | 4.05838 | 95.6602 | 0 | 0 |
| Electricity | 256/1/Warm-Start | 24576 | 256 | 1 | 4.05838 | 97.2203 | 0 | 0 |
| Electricity | 256/4/Independent-Segments | 24576 | 256 | 4 | 4.03295 | 357.194 | -0.626575 | 0.457774 |
| Electricity | 256/4/Warm-Start | 24576 | 256 | 4 | 4.05141 | 341.9 | -0.17167 | 0.457774 |
| Electricity | 256/16/Independent-Segments | 24576 | 256 | 16 | 3.95336 | 897.471 | -2.58782 | 1.85045 |
| Electricity | 256/16/Warm-Start | 24576 | 256 | 16 | 4.02651 | 808.172 | -0.785261 | 1.85045 |
| Electricity | 512/1/Independent-Segments | 24576 | 512 | 1 | 4.42344 | 154.304 | 0 | 0 |
| Electricity | 512/1/Warm-Start | 24576 | 512 | 1 | 4.42344 | 154.342 | 0 | 0 |
| Electricity | 512/4/Independent-Segments | 24576 | 512 | 4 | 4.12704 | 559.411 | -6.70071 | 3.27764 |
| Electricity | 512/4/Warm-Start | 24576 | 512 | 4 | 4.26231 | 510.085 | -3.64269 | 3.27764 |
| Electricity | 512/16/Independent-Segments | 24576 | 512 | 16 | 3.71846 | 1184.85 | -15.9375 | 4.50447 |
| Electricity | 512/16/Warm-Start | 24576 | 512 | 16 | 3.88595 | 1047.41 | -12.151 | 4.50447 |
| Electricity | 1024/1/Independent-Segments | 24576 | 1024 | 1 | 6.30103 | 242.786 | 0 | 0 |
| Electricity | 1024/1/Warm-Start | 24576 | 1024 | 1 | 6.30103 | 234.779 | 0 | 0 |
| Electricity | 1024/4/Independent-Segments | 24576 | 1024 | 4 | 6.30235 | 838.243 | 0.0209608 | -0.0729751 |
| Electricity | 1024/4/Warm-Start | 24576 | 1024 | 4 | 6.29775 | 756.646 | -0.0520296 | -0.0729751 |
| Electricity | 1024/16/Independent-Segments | 24576 | 1024 | 16 | 6.31594 | 1697.55 | 0.236631 | -0.268413 |
| Electricity | 1024/16/Warm-Start | 24576 | 1024 | 16 | 6.29899 | 1315.93 | -0.0324176 | -0.268413 |
| Electricity | 2048/1/Independent-Segments | 24576 | 2048 | 1 | 6.43803 | 344.73 | 0 | 0 |
| Electricity | 2048/1/Warm-Start | 24576 | 2048 | 1 | 6.43803 | 360.432 | 0 | 0 |
| Electricity | 2048/4/Independent-Segments | 24576 | 2048 | 4 | 6.44494 | 1291.3 | 0.107349 | -0.252589 |
| Electricity | 2048/4/Warm-Start | 24576 | 2048 | 4 | 6.42866 | 1000.27 | -0.145511 | -0.252589 |
| Electricity | 2048/16/Independent-Segments | 24576 | 2048 | 16 | 6.45463 | 1675.95 | 0.257802 | -0.215669 |
| Electricity | 2048/16/Warm-Start | 24576 | 2048 | 16 | 6.44071 | 1451.8 | 0.0415766 | -0.215669 |
| Traffic | 256/1/Independent-Segments | 16384 | 256 | 1 | 4.37813 | 63.7024 | 0 | 0 |
| Traffic | 256/1/Warm-Start | 16384 | 256 | 1 | 4.37813 | 64.2184 | 0 | 0 |
| Traffic | 256/4/Independent-Segments | 16384 | 256 | 4 | 4.37581 | 236.208 | -0.0529277 | 0.0510211 |
| Traffic | 256/4/Warm-Start | 16384 | 256 | 4 | 4.37805 | 228.07 | -0.00193359 | 0.0510211 |
| Traffic | 256/16/Independent-Segments | 16384 | 256 | 16 | 4.3711 | 629.566 | -0.160547 | 0.1783 |
| Traffic | 256/16/Warm-Start | 16384 | 256 | 16 | 4.3789 | 555.839 | 0.0174677 | 0.1783 |
| Traffic | 512/1/Independent-Segments | 16384 | 512 | 1 | 4.49521 | 98.6948 | 0 | 0 |
| Traffic | 512/1/Warm-Start | 16384 | 512 | 1 | 4.49521 | 96.8036 | 0 | 0 |
| Traffic | 512/4/Independent-Segments | 16384 | 512 | 4 | 3.99782 | 361.104 | -11.065 | 12.4017 |
| Traffic | 512/4/Warm-Start | 16384 | 512 | 4 | 4.49361 | 331.275 | -0.0356318 | 12.4017 |
| Traffic | 512/16/Independent-Segments | 16384 | 512 | 16 | 3.71702 | 933.407 | -17.3117 | 20.7761 |
| Traffic | 512/16/Warm-Start | 16384 | 512 | 16 | 4.48927 | 740.084 | -0.132277 | 20.7761 |
| Traffic | 1024/1/Independent-Segments | 16384 | 1024 | 1 | 6.02897 | 175.473 | 0 | 0 |
| Traffic | 1024/1/Warm-Start | 16384 | 1024 | 1 | 6.02897 | 175.198 | 0 | 0 |
| Traffic | 1024/4/Independent-Segments | 16384 | 1024 | 4 | 6.03904 | 633.078 | 0.167081 | -0.0862159 |
| Traffic | 1024/4/Warm-Start | 16384 | 1024 | 4 | 6.03383 | 547.752 | 0.0807206 | -0.0862159 |
| Traffic | 1024/16/Independent-Segments | 16384 | 1024 | 16 | 6.0418 | 1076.94 | 0.212883 | -0.164671 |
| Traffic | 1024/16/Warm-Start | 16384 | 1024 | 16 | 6.03185 | 1021.17 | 0.0478612 | -0.164671 |
| Traffic | 2048/1/Independent-Segments | 16384 | 2048 | 1 | 6.24756 | 273.033 | 0 | 0 |
| Traffic | 2048/1/Warm-Start | 16384 | 2048 | 1 | 6.24756 | 261.776 | 0 | 0 |
| Traffic | 2048/4/Independent-Segments | 16384 | 2048 | 4 | 6.24954 | 957.506 | 0.0316559 | -0.0704252 |
| Traffic | 2048/4/Warm-Start | 16384 | 2048 | 4 | 6.24514 | 693.711 | -0.0387916 | -0.0704252 |
| Traffic | 2048/16/Independent-Segments | 16384 | 2048 | 16 | 6.24468 | 966.609 | -0.0461397 | 0.103407 |
| Traffic | 2048/16/Warm-Start | 16384 | 2048 | 16 | 6.25113 | 920.211 | 0.0572198 | 0.103407 |

Adaptive reuse is eligible on inputs with at least 32 columns. Speedups are ratios of medians against Force-Rebuild on the same dataset.

The parallel sweep uses identical contiguous worker boundaries for both start modes. Warm-start seeds workers from chunk zero. CR changes use the one-worker CR at the same chunk size. The warm-versus-cold column holds chunk size and worker count fixed.

At 16 workers, changing chunk size from 512 to 1024 changed the CR penalty versus 1T by the following percentage points.

- Electricity, Independent-Segments +16.1742 points.
- Electricity, Warm-Start +12.1185 points.
- JenaClimate, Independent-Segments +0.5645 points.
- JenaClimate, Warm-Start -0.1582 points.
- Traffic, Independent-Segments +17.5246 points.
- Traffic, Warm-Start +0.1801 points.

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
| ElectricityLD | 44 | 137 | 32.12% |
| UCIHydraulic | 0 | 130 | 0.00% |
| UCIGasDrift | 0 | 14 | 0.00% |
| UCIHARInertial | 0 | 644 | 0.00% |
