# Controlled dynamic traces

Verified 8,800 encoded method–chunk pairs bit-exact as IEEE-754 uint64.

Trace A replays the same ten chunks per stream in every bandwidth phase. Trace B replays the same 80 MixedDomain and SyntheticDrift chunks independently at 2, 50, and 500 Mbps. SyntheticDrift switches to quantized plateaus in phase five. Trace C changes bandwidth every ten chunks and domain every sixteen chunks. Its phase boundaries follow the bandwidth schedule. The phase CSV lists all domains represented in each phase.

All methods use 1,024-row frames with continuous compressor state within a stream. Method order rotates per chunk. The offline tree excludes every family represented in its test stream. E2E equals wall-clock encoding plus wire time at the live bandwidth. The oracle takes the best measured method per chunk. Each phase contributes equally to the macro mean of its latency divided by the oracle's latency for that phase.

## Trace A crossover and wide-stream speedup

B* is the lowest tested rate where DualCost has lower mean E2E latency than Static-CR. Repeated phases at the same rate are averaged. Reported speedups use NoBypass / DualCost.

| Stream | B* (Mbps) |
| --- | ---: |
| JenaClimate | 500 |
| Electricity | 1 |
| Traffic | 1 |
| All | 10 |

| Stream | Mbps | Encode speedup | E2E speedup | MV bypass |
| --- | ---: | ---: | ---: | ---: |
| Electricity | 500 | 0.953× | 0.946× | 25% |
| Electricity | 1000 | 0.988× | 0.985× | 10% |
| Traffic | 500 | 0.902× | 0.914× | 55% |
| Traffic | 1000 | 1.077× | 1.058× | 10% |

## Aggregate phase-normalized E2E

| Trace | Method | Macro E2E vs oracle | Mean E2E (ms/chunk) |
| --- | --- | ---: | ---: |
| A | M2S-Dynamic-DualCost | 1.059× | 1245.809 |
| A | M2S-Dynamic-NoBypass | 1.019× | 1243.612 |
| A | M2S-Static-CR | 1.128× | 1246.184 |
| A | M2S-Static-100Mbps | 1.094× | 1331.498 |
| A | AdaEdge-inspired UCB | 1.428× | 1569.956 |
| A | Sample-and-Select | 1.627× | 1365.982 |
| A | OfflineTree-GroupLODO | 1.319× | 1460.653 |
| A | ALP | 1.279× | 1466.682 |
| A | Zstd | 1.835× | 3067.803 |
| A | LZ4 | 2.365× | 4031.665 |
| A | Patas | 2.578× | 5477.465 |
| A | Hindsight-Oracle | 1.000× | 1242.139 |
| B-2Mbps | M2S-Dynamic-DualCost | 1.096× | 124.309 |
| B-2Mbps | M2S-Dynamic-NoBypass | 1.096× | 124.296 |
| B-2Mbps | M2S-Static-CR | 1.096× | 124.296 |
| B-2Mbps | M2S-Static-100Mbps | 1.163× | 132.916 |
| B-2Mbps | AdaEdge-inspired UCB | 1.573× | 155.203 |
| B-2Mbps | Sample-and-Select | 1.196× | 130.483 |
| B-2Mbps | OfflineTree-GroupLODO | 1.134× | 126.572 |
| B-2Mbps | ALP | 2.391× | 162.902 |
| B-2Mbps | Zstd | 1.925× | 178.658 |
| B-2Mbps | LZ4 | 2.724× | 218.106 |
| B-2Mbps | Patas | 3.666× | 231.385 |
| B-2Mbps | Hindsight-Oracle | 1.000× | 121.983 |
| B-50Mbps | M2S-Dynamic-DualCost | 1.142× | 5.565 |
| B-50Mbps | M2S-Dynamic-NoBypass | 1.095× | 5.388 |
| B-50Mbps | M2S-Static-CR | 1.093× | 5.388 |
| B-50Mbps | M2S-Static-100Mbps | 1.153× | 5.660 |
| B-50Mbps | AdaEdge-inspired UCB | 1.587× | 6.808 |
| B-50Mbps | Sample-and-Select | 1.395× | 6.276 |
| B-50Mbps | OfflineTree-GroupLODO | 1.199× | 5.638 |
| B-50Mbps | ALP | 2.357× | 6.975 |
| B-50Mbps | Zstd | 1.788× | 7.452 |
| B-50Mbps | LZ4 | 2.393× | 8.835 |
| B-50Mbps | Patas | 3.187× | 9.370 |
| B-50Mbps | Hindsight-Oracle | 1.000× | 5.270 |
| B-500Mbps | M2S-Dynamic-DualCost | 1.121× | 0.811 |
| B-500Mbps | M2S-Dynamic-NoBypass | 1.112× | 0.822 |
| B-500Mbps | M2S-Static-CR | 1.215× | 0.924 |
| B-500Mbps | M2S-Static-100Mbps | 1.151× | 0.852 |
| B-500Mbps | AdaEdge-inspired UCB | 1.711× | 1.165 |
| B-500Mbps | Sample-and-Select | 2.328× | 1.590 |
| B-500Mbps | OfflineTree-GroupLODO | 1.577× | 1.102 |
| B-500Mbps | ALP | 2.435× | 1.118 |
| B-500Mbps | Zstd | 1.452× | 1.028 |
| B-500Mbps | LZ4 | 1.404× | 0.977 |
| B-500Mbps | Patas | 1.859× | 1.035 |
| B-500Mbps | Hindsight-Oracle | 1.000× | 0.767 |
| C | M2S-Dynamic-DualCost | 1.085× | 24.989 |
| C | M2S-Dynamic-NoBypass | 1.033× | 24.584 |
| C | M2S-Static-CR | 1.053× | 24.422 |
| C | M2S-Static-100Mbps | 1.037× | 24.516 |
| C | AdaEdge-inspired UCB | 1.657× | 43.117 |
| C | Sample-and-Select | 1.720× | 28.886 |
| C | OfflineTree-GroupLODO | 1.270× | 28.359 |
| C | ALP | 1.533× | 58.642 |
| C | Zstd | 1.627× | 30.416 |
| C | LZ4 | 2.089× | 48.750 |
| C | Patas | 2.033× | 53.326 |
| C | Hindsight-Oracle | 1.000× | 24.129 |
| All | M2S-Dynamic-DualCost | 1.092× | 402.378 |
| All | M2S-Dynamic-NoBypass | 1.060× | 401.643 |
| All | M2S-Static-CR | 1.122× | 402.419 |
| All | M2S-Static-100Mbps | 1.116× | 429.787 |
| All | AdaEdge-inspired UCB | 1.552× | 507.934 |
| All | Sample-and-Select | 1.645× | 440.353 |
| All | OfflineTree-GroupLODO | 1.305× | 467.694 |
| All | ALP | 1.851× | 480.068 |
| All | Zstd | 1.753× | 960.810 |
| All | LZ4 | 2.237× | 1259.958 |
| All | Patas | 2.665× | 1696.930 |
| All | Hindsight-Oracle | 1.000× | 400.659 |
