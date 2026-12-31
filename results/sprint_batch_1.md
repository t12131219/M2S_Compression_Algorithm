# Sprint Batch 1 diagnostic

Batch 1 and Batch 2 publish the same refreshed measurements. Each method has one timed round trip. Macro CR and mean bpv are arithmetic means across the configured datasets. Pooled CR uses total raw and compressed bytes. Encode MB/s is the arithmetic mean of per-dataset wall-clock throughput. Negative-gain edges emitted a strictly larger payload than the smallest of the nine router candidates and the eligible constant/RLE fast path. Oracle encoding runs outside the timed measurements.

OfflineTree-Standard-LODO was retrained on the current features with one dataset held out per run. It uses the gain-driven forest and routes all root columns through the tree. ALP and Zstd are fixed univariate baselines.

| Method | Macro CR | Pooled CR | Mean bpv | Traffic CR | JenaClimate CR | ElectricityLD CR | Negative MV edges | Encode MB/s | Decode MB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M2S-Greedy | 4.807113757 | 5.872928943 | 15.803117747 | 6.195327516 | 7.406572649 | 7.382829874 | 4.815489% (291/6043) | 222.094677 | 1082.262256 |
| M2S-SlowDecay | 4.813926322 | 5.875333429 | 15.798203508 | 6.195327516 | 7.406572649 | 7.380780419 | 4.815489% (291/6043) | 221.076050 | 1150.880068 |
| M2S-ColumnCache (M2S-CR) | 4.814412731 | 5.874469244 | 15.799754724 | 6.195327516 | 7.406572649 | 7.380780419 | 4.815489% (291/6043) | 224.143565 | 1206.678960 |
| M2S-DualCost (10 Mbps) | 4.811439042 | 5.870303269 | 15.803610606 | 6.189905021 | 7.406572649 | 7.380780419 | 4.815489% (291/6043) | 225.714237 | 1170.452006 |
| M2S-DualCost (100 Mbps) | 4.599471641 | 5.372334093 | 16.301470943 | 5.671495581 | 7.287460262 | 5.706871747 | 9.308113% (561/6027) | 263.530272 | 1171.648080 |
| OfflineTree-Standard-LODO | 4.699819132 | 5.362115522 | 16.009674377 | 5.021627333 | 7.406572649 | 6.072836207 | 4.846981% (293/6045) | 159.456259 | 966.630533 |
| ALP | 3.346137342 | 3.505065311 | 28.293598354 | 5.012899789 | 5.565217391 | 2.723996067 | — | 212.310212 | 2975.915127 |
| Zstd | 3.516198820 | 3.547495343 | 21.676424396 | 2.170084398 | 3.242960288 | 7.363497117 | — | 286.228743 | 783.267658 |

## Native M2S-CR stage timings

Fit includes full-chunk decimal scaling and model fitting. Pack includes residual mode selection, payload compression and patch writing. Times are totals per dataset.

| Dataset | Sketch (ms) | Graph (ms) | Fit (ms) | Pack (ms) | Router (ms) | Codec and framing (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 0.298 | 0.401 | 0.000 | 0.000 | 0.022 | 3.194 |
| ETTm1 | 0.619 | 1.121 | 0.001 | 0.081 | 0.048 | 6.309 |
| AppliancesEnergy | 1.330 | 3.276 | 0.202 | 0.151 | 0.115 | 7.515 |
| AirQualityUCI | 0.219 | 0.415 | 0.219 | 1.027 | 0.014 | 2.576 |
| BeijingAirQuality | 0.688 | 0.939 | 0.381 | 0.806 | 0.049 | 9.599 |
| JenaClimate | 1.087 | 2.468 | 1.602 | 3.502 | 0.037 | 9.911 |
| SyntheticDrift | 0.652 | 2.929 | 0.273 | 2.289 | 0.032 | 4.415 |
| ETTh2 | 0.357 | 0.659 | 0.003 | 0.258 | 0.027 | 3.192 |
| ETTm2 | 0.571 | 1.023 | 0.001 | 0.075 | 0.049 | 4.680 |
| Weather | 1.143 | 2.261 | 1.411 | 3.752 | 0.058 | 11.718 |
| ExchangeRate | 0.112 | 0.229 | 0.085 | 0.218 | 0.008 | 2.044 |
| NationalIllness | 0.014 | 0.039 | 0.012 | 0.124 | 0.000 | 0.079 |
| Electricity | 8.611 | 38.144 | 9.521 | 33.271 | 0.358 | 71.962 |
| Traffic | 10.289 | 64.997 | 18.176 | 45.122 | 0.143 | 26.236 |
| ElectricityLD | 10.570 | 20.509 | 0.126 | 0.204 | 0.357 | 48.772 |

Verified 2,216 chunk round trips by comparing IEEE-754 uint64 words.
