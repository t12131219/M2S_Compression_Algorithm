# Tree-depth Pareto benchmark

100% IEEE-754 uint64 bit-exact verification across 20 runs and 400 chunks, plus all selective queries.

Each run used 1,024-row chunks, the configured dataset row and cell limits, and the default adaptive routing and residual cost gate. Compression ratios include stream framing. MV edge percentage is the share of available forest edge slots used.

D=1, 2, 3 and 0 use the same shortlist of up to 16 candidate parents per channel. The unbounded search honors directional residual eligibility when merging and rooting trees.

Each depth uses the same sample of up to 40 columns per dataset. Queries also include the deepest leaf in any chunk and the column with the largest number of decoded ancestors across all chunks, when those columns are outside the sample. RAF is the number of column payloads decoded per chunk, including the requested column. Query latencies are single in-memory whole-column queries. All full and selective decodes passed IEEE-754 word comparisons.

| Dataset | Rows | Channels | D | CR | Bits/val | MV edges | Max depth | Queries | Mean RAF | Max RAF | Mean query (ms) | Worst query (ms) | Full decode (ms) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| JenaClimate | 32768 | 14 | 1 (Star) | 7.407 | 8.641 | 64.90% | 1 | 14 | 1.603 | 2.000 | 0.341 | 0.436 | 8.941 |
| JenaClimate | 32768 | 14 | 2 | 7.458 | 8.582 | 65.87% | 2 | 14 | 1.812 | 2.438 | 0.392 | 0.634 | 4.187 |
| JenaClimate | 32768 | 14 | 3 | 7.530 | 8.499 | 67.55% | 3 | 14 | 1.953 | 3.062 | 0.407 | 0.610 | 4.490 |
| JenaClimate | 32768 | 14 | inf (MST) | 7.597 | 8.424 | 70.43% | 7 | 14 | 2.208 | 3.125 | 0.480 | 0.774 | 4.401 |
| Weather | 32768 | 21 | 1 (Star) | 7.180 | 8.913 | 53.12% | 1 | 21 | 1.506 | 2.000 | 0.343 | 0.601 | 8.648 |
| Weather | 32768 | 21 | 2 | 7.243 | 8.836 | 54.53% | 2 | 21 | 1.689 | 2.688 | 0.349 | 0.551 | 5.733 |
| Weather | 32768 | 21 | 3 | 7.290 | 8.779 | 55.78% | 3 | 21 | 1.811 | 3.125 | 0.468 | 1.049 | 6.457 |
| Weather | 32768 | 21 | inf (MST) | 7.388 | 8.662 | 60.62% | 7 | 21 | 2.144 | 3.594 | 0.454 | 0.811 | 6.176 |
| AppliancesEnergy | 19735 | 28 | 1 (Star) | 3.113 | 20.561 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.284 | 0.517 | 9.366 |
| AppliancesEnergy | 19735 | 28 | 2 | 3.113 | 20.561 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.358 | 0.755 | 7.940 |
| AppliancesEnergy | 19735 | 28 | 3 | 3.113 | 20.561 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.326 | 0.551 | 6.032 |
| AppliancesEnergy | 19735 | 28 | inf (MST) | 3.113 | 20.561 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.302 | 0.515 | 5.866 |
| Electricity | 12288 | 321 | 1 (Star) | 6.290 | 10.174 | 57.84% | 1 | 42 | 1.591 | 2.000 | 0.118 | 0.170 | 31.744 |
| Electricity | 12288 | 321 | 2 | 6.300 | 10.159 | 60.44% | 2 | 42 | 2.075 | 3.000 | 0.154 | 0.244 | 32.576 |
| Electricity | 12288 | 321 | 3 | 6.309 | 10.144 | 62.11% | 3 | 42 | 2.456 | 3.917 | 0.205 | 0.453 | 27.700 |
| Electricity | 12288 | 321 | inf (MST) | 6.326 | 10.117 | 65.26% | 20 | 42 | 3.841 | 7.167 | 0.314 | 0.673 | 47.354 |
| Traffic | 4096 | 862 | 1 (Star) | 6.195 | 10.330 | 84.47% | 1 | 41 | 1.841 | 2.000 | 0.063 | 0.137 | 42.811 |
| Traffic | 4096 | 862 | 2 | 6.306 | 10.148 | 88.73% | 2 | 41 | 2.634 | 3.000 | 0.144 | 0.190 | 35.923 |
| Traffic | 4096 | 862 | 3 | 6.362 | 10.060 | 90.19% | 3 | 41 | 3.335 | 4.000 | 0.191 | 0.272 | 53.960 |
| Traffic | 4096 | 862 | inf (MST) | 6.715 | 9.531 | 95.41% | 48 | 41 | 13.878 | 29.000 | 0.493 | 0.989 | 38.950 |

## Compression ratio versus maximum RAF

A depth is on the frontier if no depth has at least as much compression and at most as much maximum RAF, with a strict improvement in either metric. Tied depths are listed together.

| Dataset | Frontier depths |
| --- | --- |
| JenaClimate | 1, 2, 3, inf |
| Weather | 1, 2, 3, inf |
| AppliancesEnergy | 1, 2, 3, inf |
| Electricity | 1, 2, 3, inf |
| Traffic | 1, 2, 3, inf |
