# Controlled dynamic traces

Verified 8,800 encoded method–chunk pairs bit-exact as IEEE-754 uint64.

Trace A replays the same ten chunks per stream in every bandwidth phase. Trace B replays the same 80 MixedDomain and SyntheticDrift chunks independently at 2, 50, and 500 Mbps. SyntheticDrift switches to quantized plateaus in phase five. Trace C changes bandwidth every ten chunks and domain every sixteen chunks. Its phase boundaries follow the bandwidth schedule. The phase CSV lists all domains represented in each phase.

All methods use 1,024-row frames with continuous compressor state within a stream. Method order rotates per chunk. The offline tree excludes every family represented in its test stream. E2E equals wall-clock encoding plus wire time at the live bandwidth. The oracle takes the best measured method per chunk. Each phase contributes equally to the macro mean of its latency divided by the oracle's latency for that phase.

## Trace A crossover and wide-stream speedup

B* is the lowest tested rate where DualCost has lower mean E2E latency than Static-CR. Repeated phases at the same rate are averaged. Reported speedups use NoBypass / DualCost.

| Stream | B* (Mbps) |
| --- | ---: |
| JenaClimate | 10 |
| Electricity | 1 |
| Traffic | 1 |
| All | 1 |

| Stream | Mbps | Encode speedup | E2E speedup | MV bypass |
| --- | ---: | ---: | ---: | ---: |
| Electricity | 500 | 1.964× | 1.378× | 95% |
| Electricity | 1000 | 2.152× | 1.653× | 100% |
| Traffic | 500 | 3.247× | 2.480× | 95% |
| Traffic | 1000 | 2.859× | 2.525× | 90% |

## Aggregate phase-normalized E2E

| Trace | Method | Macro E2E vs oracle | Mean E2E (ms/chunk) |
| --- | --- | ---: | ---: |
| A | M2S-Dynamic-DualCost | 1.058× | 1275.174 |
| A | M2S-Dynamic-NoBypass | 1.367× | 1293.212 |
| A | M2S-Static-CR | 1.461× | 1295.120 |
| A | M2S-Static-100Mbps | 1.137× | 1457.029 |
| A | AdaEdge-inspired UCB | 1.734× | 1567.537 |
| A | Sample-and-Select | 1.883× | 1396.391 |
| A | OfflineTree-GroupLODO | 1.605× | 1463.391 |
| A | ALP | 1.219× | 1465.589 |
| A | Zstd | 1.744× | 3066.214 |
| A | LZ4 | 2.286× | 4031.320 |
| A | Patas | 2.471× | 5476.911 |
| A | Hindsight-Oracle | 1.000× | 1272.452 |
| B-2Mbps | M2S-Dynamic-DualCost | 1.096× | 124.292 |
| B-2Mbps | M2S-Dynamic-NoBypass | 1.096× | 124.274 |
| B-2Mbps | M2S-Static-CR | 1.096× | 124.273 |
| B-2Mbps | M2S-Static-100Mbps | 1.205× | 134.204 |
| B-2Mbps | AdaEdge-inspired UCB | 1.573× | 155.216 |
| B-2Mbps | Sample-and-Select | 1.195× | 130.441 |
| B-2Mbps | OfflineTree-GroupLODO | 1.134× | 126.554 |
| B-2Mbps | ALP | 2.390× | 162.890 |
| B-2Mbps | Zstd | 1.925× | 178.645 |
| B-2Mbps | LZ4 | 2.723× | 218.099 |
| B-2Mbps | Patas | 3.666× | 231.379 |
| B-2Mbps | Hindsight-Oracle | 1.000× | 121.977 |
| B-50Mbps | M2S-Dynamic-DualCost | 1.120× | 5.428 |
| B-50Mbps | M2S-Dynamic-NoBypass | 1.094× | 5.369 |
| B-50Mbps | M2S-Static-CR | 1.089× | 5.366 |
| B-50Mbps | M2S-Static-100Mbps | 1.163× | 5.727 |
| B-50Mbps | AdaEdge-inspired UCB | 1.590× | 6.788 |
| B-50Mbps | Sample-and-Select | 1.387× | 6.221 |
| B-50Mbps | OfflineTree-GroupLODO | 1.195× | 5.610 |
| B-50Mbps | ALP | 2.349× | 6.946 |
| B-50Mbps | Zstd | 1.791× | 7.438 |
| B-50Mbps | LZ4 | 2.400× | 8.825 |
| B-50Mbps | Patas | 3.208× | 9.360 |
| B-50Mbps | Hindsight-Oracle | 1.000× | 5.256 |
| B-500Mbps | M2S-Dynamic-DualCost | 1.113× | 0.809 |
| B-500Mbps | M2S-Dynamic-NoBypass | 1.116× | 0.823 |
| B-500Mbps | M2S-Static-CR | 1.198× | 0.918 |
| B-500Mbps | M2S-Static-100Mbps | 1.148× | 0.853 |
| B-500Mbps | AdaEdge-inspired UCB | 1.712× | 1.167 |
| B-500Mbps | Sample-and-Select | 2.305× | 1.581 |
| B-500Mbps | OfflineTree-GroupLODO | 1.562× | 1.087 |
| B-500Mbps | ALP | 2.450× | 1.102 |
| B-500Mbps | Zstd | 1.441× | 1.017 |
| B-500Mbps | LZ4 | 1.413× | 0.980 |
| B-500Mbps | Patas | 1.838× | 1.036 |
| B-500Mbps | Hindsight-Oracle | 1.000× | 0.768 |
| C | M2S-Dynamic-DualCost | 1.058× | 24.693 |
| C | M2S-Dynamic-NoBypass | 1.033× | 24.581 |
| C | M2S-Static-CR | 1.067× | 24.435 |
| C | M2S-Static-100Mbps | 1.053× | 24.503 |
| C | AdaEdge-inspired UCB | 1.693× | 43.022 |
| C | Sample-and-Select | 1.744× | 28.888 |
| C | OfflineTree-GroupLODO | 1.278× | 28.362 |
| C | ALP | 1.546× | 58.646 |
| C | Zstd | 1.627× | 30.422 |
| C | LZ4 | 2.089× | 48.752 |
| C | Patas | 2.036× | 53.327 |
| C | Hindsight-Oracle | 1.000× | 24.111 |
| All | M2S-Dynamic-DualCost | 1.083× | 411.127 |
| All | M2S-Dynamic-NoBypass | 1.195× | 416.515 |
| All | M2S-Static-CR | 1.249× | 417.091 |
| All | M2S-Static-100Mbps | 1.143× | 467.716 |
| All | AdaEdge-inspired UCB | 1.676× | 507.197 |
| All | Sample-and-Select | 1.742× | 449.455 |
| All | OfflineTree-GroupLODO | 1.414× | 468.504 |
| All | ALP | 1.831× | 479.729 |
| All | Zstd | 1.717× | 960.326 |
| All | LZ4 | 2.209× | 1259.852 |
| All | Patas | 2.624× | 1696.761 |
| All | Hindsight-Oracle | 1.000× | 409.747 |
