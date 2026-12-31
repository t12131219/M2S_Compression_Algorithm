# Sprint Batch 1 diagnostic

Macro CR and mean bpv are arithmetic means across the 15 datasets. Pooled CR uses total raw and compressed bytes. Encode MB/s is the arithmetic mean of per-dataset wall-clock throughput. Negative-gain edges emitted a strictly larger payload than the smallest of the nine router candidates and the eligible constant/RLE fast path. Oracle encoding runs outside the timed measurements.

StaticTree was retrained on the current features with one dataset held out per run. It uses the gain-driven forest and routes all root columns through the tree. ALP and Zstd are fixed univariate baselines. The previous M2S-CR row comes from the post-alignment benchmark CSV, which has no per-edge oracle measurements.

| Method | Macro CR | Pooled CR | Mean bpv | Traffic CR | JenaClimate CR | ElectricityLD CR | Negative MV edges | Encode MB/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M2S-Greedy | 4.542934039 | 5.381090488 | 17.024743631 | 6.169159723 | 7.434178436 | 5.697066660 | 5.063906% (313/6181) | 108.451713 |
| M2S-SlowDecay | 4.632364591 | 5.457873130 | 16.338709733 | 6.169159723 | 7.434178436 | 5.698572612 | 5.063906% (313/6181) | 107.730662 |
| M2S-ColumnCache (M2S-CR) | 4.632373414 | 5.457070557 | 16.345320488 | 6.169159723 | 7.434178436 | 5.698572612 | 5.063906% (313/6181) | 104.726511 |
| M2S-DualCost (10 Mbps) | 4.631716206 | 5.456656120 | 16.346999961 | 6.169159723 | 7.434178436 | 5.698572612 | 5.063906% (313/6181) | 104.844506 |
| M2S-DualCost (100 Mbps) | 4.570916075 | 5.430074799 | 16.614859732 | 6.158517526 | 7.362738686 | 5.702009504 | 5.063906% (313/6181) | 103.022951 |
| StaticTree | 4.718959409 | 5.423279740 | 16.158042800 | 5.264393905 | 7.434178436 | 6.100952831 | 5.063906% (313/6181) | 143.661406 |
| ALP | 3.344722253 | 3.503678335 | 28.298956470 | 5.009848357 | 5.562518188 | 2.723100373 | — | 191.675501 |
| Zstd | 3.533721154 | 3.562663678 | 21.599270631 | 2.177060611 | 3.256418310 | 7.423062964 | — | 314.256894 |
| Previous M2S-CR | 4.341274322 | 5.232711515 | 16.897425857 | 5.380345198 | 6.288678201 | 5.874364677 | — | 122.527472 |

Verified 2,216 chunk round trips by comparing IEEE-754 uint64 words.
