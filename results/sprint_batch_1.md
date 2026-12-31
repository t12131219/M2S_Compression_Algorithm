# Sprint Batch 1 diagnostic

Batch 1 and Batch 2 publish the same refreshed measurements. Each method has one timed round trip. Macro CR and mean bpv are arithmetic means across the configured datasets. Pooled CR uses total raw and compressed bytes. Encode MB/s is the arithmetic mean of per-dataset wall-clock throughput. Negative-gain edges emitted a strictly larger payload than the smallest of twelve canonical native v4 root payloads and the eligible constant/RLE fast path. Oracle encoding runs outside the timed measurements.

OfflineTree-Standard-LODO was retrained on the current features with one dataset held out per run. It uses the gain-driven forest and routes all root columns through the tree. ALP and Zstd are fixed univariate baselines.

| Method | Macro CR | Pooled CR | Mean bpv | Traffic CR | JenaClimate CR | ElectricityLD CR | Negative MV edges | Wasted bytes | Encode MB/s | Decode MB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M2S-Greedy | 4.428170448 | 4.450996105 | 17.127387404 | 5.887875787 | 7.419796179 | 4.357897462 | 3.492704% (900/25768) | 316,338 | 184.829168 | 894.858869 |
| M2S-SlowDecay | 4.446976141 | 4.457893936 | 17.098881994 | 5.923360794 | 7.419796179 | 4.357949062 | 3.492704% (900/25768) | 316,338 | 185.199879 | 883.282967 |
| M2S-ColumnCache (M2S-CR) | 4.446030687 | 4.455592320 | 17.105554792 | 5.916293612 | 7.419796179 | 4.357816312 | 3.492704% (900/25768) | 316,338 | 187.015318 | 965.094458 |
| M2S-DualCost (10 Mbps) | 4.444720003 | 4.456159854 | 17.111329336 | 5.920372606 | 7.419796179 | 4.357816312 | 3.492704% (900/25768) | 316,338 | 179.439624 | 907.453313 |
| M2S-DualCost (100 Mbps) | 4.311699420 | 4.084435791 | 17.520197219 | 5.494950493 | 7.365035087 | 3.811211909 | 7.085421% (1824/25743) | 441,415 | 206.340904 | 1019.539240 |
| OfflineTree-Standard-LODO | 4.338571871 | 2.610730112 | 18.115891888 | 5.823137668 | 7.419821893 | 1.926903839 | 3.571290% (921/25789) | 323,927 | 130.840406 | 885.240517 |
| ALP | 3.257207023 | 2.005490172 | 28.723997402 | 4.826391420 | 5.558393105 | 1.444927430 | — | 0 | 182.715529 | 2139.409606 |
| Zstd | 3.094123967 | 2.980053570 | 26.030440329 | 2.101676868 | 3.207532620 | 4.363260301 | — | 0 | 234.258215 | 694.024033 |

## Native M2S-CR stage timings

Fit includes full-chunk decimal scaling and model fitting. Pack includes residual mode selection, payload compression and patch writing. Times are totals per dataset.

| Dataset | Sketch (ms) | Graph (ms) | Fit (ms) | Pack (ms) | Router (ms) | Codec and framing (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 0.315 | 0.394 | 0.000 | 0.000 | 0.025 | 3.421 |
| ETTm1 | 1.334 | 1.707 | 0.002 | 0.140 | 0.097 | 12.861 |
| AppliancesEnergy | 1.406 | 3.524 | 0.207 | 0.159 | 0.128 | 7.831 |
| AirQualityUCI | 0.274 | 0.441 | 0.233 | 1.022 | 0.017 | 2.816 |
| BeijingAirQuality | 0.820 | 1.171 | 0.452 | 0.989 | 0.065 | 11.040 |
| JenaClimate | 12.601 | 25.045 | 16.529 | 34.549 | 0.525 | 109.679 |
| SyntheticDrift | 0.559 | 2.925 | 0.314 | 2.300 | 0.032 | 4.440 |
| ETTh2 | 0.380 | 0.723 | 0.004 | 0.320 | 0.037 | 3.540 |
| ETTm2 | 1.505 | 2.568 | 0.011 | 0.935 | 0.129 | 11.939 |
| Weather | 2.342 | 5.094 | 2.993 | 7.249 | 0.132 | 22.509 |
| ExchangeRate | 0.120 | 0.457 | 0.093 | 0.241 | 0.010 | 2.131 |
| NationalIllness | 0.014 | 0.045 | 0.013 | 0.136 | 0.000 | 0.089 |
| Electricity | 24.461 | 105.025 | 25.780 | 86.234 | 0.932 | 176.639 |
| Traffic | 55.229 | 428.471 | 105.539 | 243.641 | 1.033 | 149.672 |
| ElectricityLD | 199.373 | 583.419 | 3.314 | 7.229 | 11.689 | 1280.184 |
| UCIHydraulic | 5.495 | 10.351 | 5.006 | 13.684 | 0.596 | 67.545 |
| UCIGasDrift | 4.977 | 28.165 | 12.114 | 34.135 | 0.125 | 8.517 |
| UCIHARInertial | 16.185 | 34.762 | 18.678 | 37.150 | 1.589 | 241.557 |

Verified 13,568 chunk round trips by comparing IEEE-754 uint64 words.
