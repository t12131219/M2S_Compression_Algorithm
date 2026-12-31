# Tree-depth Pareto benchmark

100% IEEE-754 uint64 bit-exact verification across 20 runs and 400 chunks, plus all selective queries.

Each run used 1,024-row chunks, the configured dataset row and cell limits, and the default adaptive routing and residual cost gate. Compression ratios include stream framing. MV edge percentage is the share of available forest edge slots used.

D=1 uses the existing shortlist of 16 candidate parents per channel. Deeper searches consider all correlations above the threshold. The unbounded search honors directional residual eligibility when merging and rooting trees.

Each depth uses the same sample of up to 40 columns per dataset. Queries also include the deepest leaf in any chunk and the column with the largest number of decoded ancestors across all chunks, when those columns are outside the sample. RAF is the number of column payloads decoded per chunk, including the requested column. Query latencies are single in-memory whole-column queries. All full and selective decodes passed IEEE-754 word comparisons.

| Dataset | Rows | Channels | D | CR | Bits/val | MV edges | Max depth | Queries | Mean RAF | Max RAF | Mean query (ms) | Worst query (ms) | Full decode (ms) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| JenaClimate | 32768 | 14 | 1 (Star) | 7.407 | 8.641 | 64.90% | 1 | 14 | 1.603 | 2.000 | 0.287 | 0.390 | 4.113 |
| JenaClimate | 32768 | 14 | 2 | 7.458 | 8.582 | 65.87% | 2 | 14 | 1.812 | 2.438 | 0.320 | 0.479 | 3.810 |
| JenaClimate | 32768 | 14 | 3 | 7.530 | 8.499 | 67.55% | 3 | 14 | 1.953 | 3.062 | 0.378 | 0.619 | 3.831 |
| JenaClimate | 32768 | 14 | inf (MST) | 7.597 | 8.424 | 70.43% | 7 | 14 | 2.208 | 3.125 | 0.447 | 0.680 | 4.148 |
| Weather | 32768 | 21 | 1 (Star) | 7.180 | 8.913 | 53.12% | 1 | 21 | 1.506 | 2.000 | 0.297 | 0.528 | 6.032 |
| Weather | 32768 | 21 | 2 | 7.243 | 8.836 | 54.53% | 2 | 21 | 1.689 | 2.688 | 0.310 | 0.539 | 4.569 |
| Weather | 32768 | 21 | 3 | 7.290 | 8.779 | 55.78% | 3 | 21 | 1.811 | 3.125 | 0.329 | 0.539 | 5.195 |
| Weather | 32768 | 21 | inf (MST) | 7.388 | 8.662 | 60.62% | 7 | 21 | 2.144 | 3.594 | 0.398 | 0.718 | 5.244 |
| AppliancesEnergy | 19735 | 28 | 1 (Star) | 3.110 | 20.582 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.265 | 0.450 | 6.566 |
| AppliancesEnergy | 19735 | 28 | 2 | 3.110 | 20.582 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.254 | 0.408 | 5.516 |
| AppliancesEnergy | 19735 | 28 | 3 | 3.110 | 20.582 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.257 | 0.392 | 5.287 |
| AppliancesEnergy | 19735 | 28 | inf (MST) | 3.110 | 20.582 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.259 | 0.415 | 5.459 |
| Electricity | 12288 | 321 | 1 (Star) | 6.293 | 10.171 | 59.14% | 1 | 42 | 1.601 | 2.000 | 0.119 | 0.295 | 33.399 |
| Electricity | 12288 | 321 | 2 | 6.290 | 10.175 | 61.33% | 2 | 42 | 2.105 | 3.000 | 0.147 | 0.279 | 27.007 |
| Electricity | 12288 | 321 | 3 | 6.298 | 10.162 | 62.84% | 3 | 42 | 2.567 | 4.000 | 0.173 | 0.289 | 27.525 |
| Electricity | 12288 | 321 | inf (MST) | 6.310 | 10.143 | 66.22% | 12 | 41 | 3.787 | 7.000 | 0.251 | 0.429 | 29.121 |
| Traffic | 4096 | 862 | 1 (Star) | 6.141 | 10.422 | 88.27% | 1 | 41 | 1.909 | 2.000 | 0.057 | 0.137 | 33.933 |
| Traffic | 4096 | 862 | 2 | 6.137 | 10.428 | 90.51% | 2 | 41 | 2.720 | 3.000 | 0.077 | 0.157 | 31.374 |
| Traffic | 4096 | 862 | 3 | 6.195 | 10.331 | 91.43% | 3 | 41 | 3.555 | 4.000 | 0.104 | 0.182 | 31.170 |
| Traffic | 4096 | 862 | inf (MST) | 6.610 | 9.683 | 96.17% | 27 | 42 | 11.083 | 19.750 | 0.369 | 0.777 | 30.071 |

## Compression ratio versus maximum RAF

A depth is on the frontier if no depth has at least as much compression and at most as much maximum RAF, with a strict improvement in either metric. Tied depths are listed together.

| Dataset | Frontier depths |
| --- | --- |
| JenaClimate | 1, 2, 3, inf |
| Weather | 1, 2, 3, inf |
| AppliancesEnergy | 1, 2, 3, inf |
| Electricity | 1, 3, inf |
| Traffic | 1, 3, inf |
