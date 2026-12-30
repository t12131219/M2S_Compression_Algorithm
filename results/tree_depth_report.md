# Tree-depth Pareto benchmark

100% IEEE-754 uint64 bit-exact verification across 20 runs and 400 chunks, plus all selective queries.

Each run used 1,024-row chunks, the configured dataset row and cell limits, and the default adaptive routing and residual cost gate. Compression ratios include stream framing. MV edge percentage is the share of available forest edge slots used.

D=1 uses the existing shortlist of 16 candidate parents per channel. Deeper searches consider all correlations above the threshold. The unbounded search honors directional residual eligibility when merging and rooting trees.

Each depth uses the same sample of up to 40 columns per dataset. Queries also include the deepest leaf in any chunk and the column with the largest number of decoded ancestors across all chunks, when those columns are outside the sample. RAF is the number of column payloads decoded per chunk, including the requested column. Query latencies are single in-memory whole-column queries. All full and selective decodes passed IEEE-754 word comparisons.

| Dataset | Rows | Channels | D | CR | Bits/val | MV edges | Max depth | Queries | Mean RAF | Max RAF | Mean query (ms) | Worst query (ms) | Full decode (ms) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| JenaClimate | 32768 | 14 | 1 (Star) | 6.289 | 10.177 | 65.38% | 1 | 14 | 1.607 | 1.969 | 0.667 | 1.197 | 10.021 |
| JenaClimate | 32768 | 14 | 2 | 6.451 | 9.920 | 66.11% | 2 | 14 | 1.850 | 2.438 | 0.735 | 1.251 | 7.376 |
| JenaClimate | 32768 | 14 | 3 | 6.488 | 9.864 | 67.07% | 3 | 14 | 1.975 | 2.688 | 0.801 | 1.421 | 7.143 |
| JenaClimate | 32768 | 14 | inf (MST) | 6.541 | 9.785 | 68.27% | 5 | 14 | 2.036 | 3.156 | 0.769 | 1.164 | 7.189 |
| Weather | 32768 | 21 | 1 (Star) | 5.823 | 10.990 | 57.19% | 1 | 21 | 1.545 | 2.000 | 0.665 | 0.912 | 11.336 |
| Weather | 32768 | 21 | 2 | 5.927 | 10.797 | 58.44% | 2 | 21 | 1.751 | 2.594 | 0.869 | 1.873 | 9.022 |
| Weather | 32768 | 21 | 3 | 5.992 | 10.681 | 59.69% | 3 | 21 | 1.882 | 2.812 | 0.810 | 1.400 | 11.148 |
| Weather | 32768 | 21 | inf (MST) | 6.005 | 10.658 | 62.81% | 9 | 21 | 2.165 | 4.250 | 0.899 | 1.766 | 11.660 |
| AppliancesEnergy | 19735 | 28 | 1 (Star) | 3.433 | 18.643 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.319 | 0.461 | 7.884 |
| AppliancesEnergy | 19735 | 28 | 2 | 3.433 | 18.643 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.330 | 0.565 | 6.296 |
| AppliancesEnergy | 19735 | 28 | 3 | 3.433 | 18.643 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.333 | 0.498 | 7.510 |
| AppliancesEnergy | 19735 | 28 | inf (MST) | 3.433 | 18.643 | 3.70% | 1 | 28 | 1.036 | 2.000 | 0.326 | 0.569 | 6.663 |
| Electricity | 12288 | 321 | 1 (Star) | 5.969 | 10.721 | 72.94% | 1 | 42 | 1.734 | 2.000 | 0.988 | 1.507 | 67.756 |
| Electricity | 12288 | 321 | 2 | 6.023 | 10.626 | 76.90% | 2 | 42 | 2.468 | 3.000 | 1.097 | 1.628 | 60.432 |
| Electricity | 12288 | 321 | 3 | 6.030 | 10.614 | 78.49% | 3 | 42 | 3.123 | 4.000 | 1.208 | 1.853 | 61.839 |
| Electricity | 12288 | 321 | inf (MST) | 6.108 | 10.477 | 81.95% | 36 | 42 | 12.355 | 26.500 | 2.453 | 4.394 | 62.369 |
| Traffic | 4096 | 862 | 1 (Star) | 5.380 | 11.895 | 89.98% | 1 | 42 | 1.899 | 2.000 | 0.710 | 0.943 | 63.022 |
| Traffic | 4096 | 862 | 2 | 5.333 | 12.001 | 96.14% | 2 | 41 | 2.945 | 3.000 | 0.804 | 1.000 | 57.043 |
| Traffic | 4096 | 862 | 3 | 5.387 | 11.880 | 97.01% | 3 | 41 | 3.884 | 4.000 | 0.884 | 1.148 | 67.287 |
| Traffic | 4096 | 862 | inf (MST) | 5.686 | 11.255 | 98.98% | 51 | 42 | 24.369 | 38.500 | 1.846 | 2.476 | 59.867 |

## Compression ratio versus maximum RAF

A depth is on the frontier if no depth has at least as much compression and at most as much maximum RAF, with a strict improvement in either metric. Tied depths are listed together.

| Dataset | Frontier depths |
| --- | --- |
| JenaClimate | 1, 2, 3, inf |
| Weather | 1, 2, 3, inf |
| AppliancesEnergy | 1, 2, 3, inf |
| Electricity | 1, 2, 3, inf |
| Traffic | 1, 3, inf |
