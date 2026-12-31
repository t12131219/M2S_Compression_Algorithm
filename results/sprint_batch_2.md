# Sprint Batch 2 diagnostic

Macro CR and mean bpv are arithmetic means across the configured datasets. Pooled CR uses total raw and compressed bytes. Encode MB/s is the arithmetic mean of per-dataset wall-clock throughput. Negative-gain edges emitted a strictly larger payload than the smallest of the nine router candidates and the eligible constant/RLE fast path. Oracle encoding runs outside the timed measurements.

StaticTree was retrained on the current features with one dataset held out per run. It uses the gain-driven forest and routes all root columns through the tree. ALP and Zstd are fixed univariate baselines.

| Method | Macro CR | Pooled CR | Mean bpv | Traffic CR | JenaClimate CR | ElectricityLD CR | Negative MV edges | Encode MB/s | Decode MB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M2S-Greedy | 4.805906444 | 5.844186582 | 15.859166873 | 6.141143157 | 7.406572649 | 7.377724531 | 5.063906% (313/6181) | 204.663120 | 1068.167938 |
| M2S-SlowDecay | 4.813015545 | 5.847214281 | 15.849795034 | 6.141143157 | 7.406572649 | 7.375677910 | 5.063906% (313/6181) | 211.368469 | 1217.240598 |
| M2S-ColumnCache (M2S-CR) | 4.813550830 | 5.846358348 | 15.851346250 | 6.141143157 | 7.406572649 | 7.375677910 | 5.063906% (313/6181) | 211.375862 | 1295.155052 |
| M2S-DualCost (10 Mbps) | 4.810035603 | 5.846185420 | 15.862002758 | 6.141143157 | 7.406572649 | 7.375677910 | 5.063906% (313/6181) | 209.826089 | 1284.337545 |
| M2S-DualCost (100 Mbps) | 4.597107504 | 5.376135710 | 16.226810470 | 5.638305483 | 7.310759718 | 5.709667879 | 8.930594% (552/6181) | 228.298446 | 1273.019092 |
| StaticTree | 4.702653409 | 5.401120652 | 16.203180298 | 5.241199897 | 7.406572649 | 6.071412976 | 5.063906% (313/6181) | 152.286484 | 1108.264775 |
| ALP | 3.346137342 | 3.505065311 | 28.293598354 | 5.012899789 | 5.565217391 | 2.723996067 | — | 216.845444 | 3270.456784 |
| Zstd | 3.516198820 | 3.547495343 | 21.676424396 | 2.170084398 | 3.242960288 | 7.363497117 | — | 303.600761 | 926.851537 |
| Batch 1 M2S-CR | 4.632373414 | 5.457070557 | 16.345320488 | 6.169159723 | 7.434178436 | 5.698572612 | 5.063906% (313/6181) | 104.726511 | 764.015505 |

## Native M2S-CR stage timings

Fit includes full-chunk decimal scaling and model fitting. Pack includes residual mode selection, payload compression and patch writing. Times are totals per dataset.

| Dataset | Sketch (ms) | Graph (ms) | Fit (ms) | Pack (ms) | Router (ms) | Codec and framing (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 0.308 | 0.205 | 0.000 | 0.000 | 0.025 | 3.370 |
| ETTm1 | 0.580 | 0.430 | 0.000 | 0.000 | 0.042 | 5.742 |
| AppliancesEnergy | 1.370 | 3.493 | 0.209 | 0.086 | 0.121 | 7.563 |
| AirQualityUCI | 0.213 | 0.402 | 0.232 | 1.017 | 0.025 | 2.474 |
| BeijingAirQuality | 0.710 | 0.922 | 0.396 | 0.828 | 0.058 | 10.293 |
| JenaClimate | 0.870 | 1.638 | 1.215 | 2.390 | 0.033 | 7.688 |
| SyntheticDrift | 0.559 | 1.182 | 0.241 | 0.254 | 0.045 | 4.776 |
| ETTh2 | 0.329 | 0.530 | 0.000 | 0.000 | 0.039 | 3.312 |
| ETTm2 | 0.635 | 1.010 | 0.000 | 0.000 | 0.054 | 5.095 |
| Weather | 1.172 | 2.546 | 1.751 | 4.023 | 0.076 | 12.789 |
| ExchangeRate | 0.116 | 0.264 | 0.095 | 0.236 | 0.010 | 2.186 |
| NationalIllness | 0.014 | 0.019 | 0.012 | 0.053 | 0.001 | 0.155 |
| Electricity | 7.622 | 159.874 | 9.014 | 32.457 | 0.349 | 66.081 |
| Traffic | 8.773 | 497.033 | 14.727 | 39.781 | 0.112 | 16.471 |
| ElectricityLD | 7.916 | 94.078 | 0.136 | 0.285 | 0.308 | 41.924 |

Verified 2,216 chunk round trips by comparing IEEE-754 uint64 words.
