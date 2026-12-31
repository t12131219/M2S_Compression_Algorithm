# Tree-depth Pareto benchmark

100% IEEE-754 uint64 bit-exact verification across 28 runs and 2,684 chunks, plus all selective queries.

Each run used 1,024-row chunks, the configured dataset row and cell limits, and the default adaptive routing and residual cost gate. Compression ratios include stream framing. MV edge percentage is the share of available forest edge slots used.

D=1, 2, 3 and 0 use the same shortlist of up to 16 candidate parents per channel. The unbounded search honors directional residual eligibility when merging and rooting trees.

Each depth uses the same sample of up to 40 columns per dataset. Queries also include the deepest leaf in any chunk and the column with the largest number of decoded ancestors across all chunks, when those columns are outside the sample. RAF is the number of column payloads decoded per chunk, including the requested column. Query latencies are single in-memory whole-column queries. All full and selective decodes passed IEEE-754 word comparisons.

| Dataset | Rows | Channels | D | CR | Bits/val | MV edges | Max depth | Queries | Mean RAF | Max RAF | Mean query (ms) | Worst query (ms) | Full decode (ms) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| JenaClimate | 420551 | 14 | 1 (Star) | 7.420 | 8.626 | 64.61% | 1 | 14 | 1.600 | 1.990 | 6.767 | 13.398 | 88.080 |
| JenaClimate | 420551 | 14 | 2 | 7.529 | 8.500 | 66.11% | 2 | 14 | 1.834 | 2.642 | 6.476 | 10.269 | 78.137 |
| JenaClimate | 420551 | 14 | 3 | 7.612 | 8.408 | 67.88% | 3 | 14 | 1.984 | 2.949 | 6.429 | 10.363 | 60.573 |
| JenaClimate | 420551 | 14 | inf (MST) | 7.714 | 8.296 | 70.75% | 7 | 14 | 2.186 | 3.039 | 7.101 | 11.429 | 58.534 |
| Weather | 52696 | 21 | 1 (Star) | 7.267 | 8.807 | 53.17% | 1 | 21 | 1.506 | 2.000 | 0.688 | 1.264 | 11.094 |
| Weather | 52696 | 21 | 2 | 7.333 | 8.728 | 54.62% | 2 | 21 | 1.686 | 2.654 | 0.599 | 1.512 | 6.789 |
| Weather | 52696 | 21 | 3 | 7.392 | 8.658 | 55.96% | 3 | 21 | 1.795 | 2.942 | 0.639 | 1.587 | 7.676 |
| Weather | 52696 | 21 | inf (MST) | 7.500 | 8.533 | 60.38% | 7 | 21 | 2.099 | 3.462 | 0.730 | 1.531 | 6.977 |
| AppliancesEnergy | 19735 | 28 | 1 (Star) | 3.113 | 20.561 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.307 | 0.528 | 5.829 |
| AppliancesEnergy | 19735 | 28 | 2 | 3.113 | 20.561 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.282 | 0.478 | 5.824 |
| AppliancesEnergy | 19735 | 28 | 3 | 3.113 | 20.561 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.296 | 0.492 | 6.320 |
| AppliancesEnergy | 19735 | 28 | inf (MST) | 3.113 | 20.561 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.363 | 0.775 | 5.944 |
| Electricity | 26304 | 321 | 1 (Star) | 6.273 | 10.202 | 57.82% | 1 | 42 | 1.603 | 2.000 | 0.287 | 0.599 | 70.576 |
| Electricity | 26304 | 321 | 2 | 6.284 | 10.185 | 60.55% | 2 | 42 | 2.076 | 2.885 | 0.380 | 0.905 | 67.511 |
| Electricity | 26304 | 321 | 3 | 6.294 | 10.169 | 62.04% | 3 | 41 | 2.432 | 3.692 | 0.409 | 1.022 | 77.574 |
| Electricity | 26304 | 321 | inf (MST) | 6.314 | 10.136 | 65.19% | 20 | 42 | 3.848 | 6.038 | 0.592 | 0.936 | 71.766 |
| Traffic | 17544 | 862 | 1 (Star) | 5.916 | 10.818 | 80.38% | 1 | 41 | 1.798 | 2.000 | 0.312 | 0.836 | 187.155 |
| Traffic | 17544 | 862 | 2 | 6.029 | 10.615 | 84.42% | 2 | 42 | 2.566 | 2.944 | 0.364 | 0.469 | 227.893 |
| Traffic | 17544 | 862 | 3 | 6.095 | 10.500 | 86.11% | 3 | 41 | 3.257 | 3.833 | 0.563 | 1.112 | 189.817 |
| Traffic | 17544 | 862 | inf (MST) | 6.427 | 9.958 | 90.76% | 48 | 42 | 11.201 | 18.667 | 2.072 | 4.879 | 249.014 |
| UCIHydraulic | 132300 | 17 | 1 (Star) | 6.320 | 10.127 | 37.60% | 1 | 17 | 1.354 | 1.985 | 1.474 | 3.378 | 13.823 |
| UCIHydraulic | 132300 | 17 | 2 | 6.429 | 9.955 | 40.34% | 2 | 17 | 1.482 | 2.485 | 1.481 | 2.880 | 14.767 |
| UCIHydraulic | 132300 | 17 | 3 | 6.440 | 9.937 | 40.58% | 3 | 17 | 1.497 | 2.500 | 1.682 | 3.166 | 13.807 |
| UCIHydraulic | 132300 | 17 | inf (MST) | 6.498 | 9.849 | 44.66% | 6 | 17 | 1.687 | 2.654 | 1.957 | 4.044 | 14.799 |
| UCIGasDrift | 13910 | 128 | 1 (Star) | 2.676 | 23.917 | 92.18% | 1 | 41 | 1.936 | 2.000 | 0.211 | 0.440 | 14.283 |
| UCIGasDrift | 13910 | 128 | 2 | 2.708 | 23.629 | 95.05% | 2 | 42 | 2.696 | 3.000 | 0.299 | 0.463 | 17.935 |
| UCIGasDrift | 13910 | 128 | 3 | 2.723 | 23.500 | 96.12% | 3 | 41 | 3.425 | 4.000 | 0.342 | 0.615 | 19.316 |
| UCIGasDrift | 13910 | 128 | inf (MST) | 2.779 | 23.032 | 98.20% | 23 | 41 | 8.892 | 13.357 | 1.113 | 3.238 | 17.435 |

## Compression ratio versus maximum RAF

A depth is on the frontier if no depth has at least as much compression and at most as much maximum RAF, with a strict improvement in either metric. Tied depths are listed together.

| Dataset | Frontier depths |
| --- | --- |
| JenaClimate | 1, 2, 3, inf |
| Weather | 1, 2, 3, inf |
| AppliancesEnergy | 1, 2, 3, inf |
| Electricity | 1, 2, 3, inf |
| Traffic | 1, 2, 3, inf |
| UCIHydraulic | 1, 2, 3, inf |
| UCIGasDrift | 1, 2, 3, inf |
