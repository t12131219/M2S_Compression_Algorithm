# Single-column queries and streaming memory

100% IEEE-754 uint64 bit-exact verification across 7 datasets, including all full, column and point decodes and every streaming memory frame.

Up to 20 distinct columns were sampled uniformly per dataset. Each query returned the column across all chunks. Full-matrix and selective decodes were checked by comparing the IEEE-754 words against the input.

Read amplification counts decoded column payloads per chunk. The byte fraction includes chunk headers and only the directory entries and payloads for the selected column and any anchor payload. Latencies use wall time on an in-memory stream.

| Dataset | Rows | Channels | Queries | Column (ms) | Full (ms) | Speedup | Mean RAF | Max RAF | Bytes read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 17420 | 7 | 7 | 0.202 | 1.083 | 5.35× | 1.000 | 1.000 | 14.33% |
| JenaClimate | 420551 | 14 | 14 | 2.835 | 13.848 | 4.88× | 1.600 | 1.990 | 12.53% |
| Weather | 52696 | 21 | 20 | 0.344 | 3.325 | 9.67× | 1.483 | 2.000 | 8.13% |
| AppliancesEnergy | 19735 | 28 | 20 | 0.219 | 3.905 | 17.86× | 1.000 | 1.000 | 3.81% |
| Electricity | 26304 | 321 | 20 | 0.216 | 22.449 | 104.08× | 1.550 | 2.000 | 0.51% |
| ElectricityLD | 140256 | 370 | 20 | 1.286 | 356.974 | 277.54× | 1.036 | 1.730 | 0.25% |
| Traffic | 17544 | 862 | 20 | 0.165 | 50.478 | 306.29× | 1.831 | 1.944 | 0.24% |

## Random point queries

Each dataset uses 100 uniformly sampled row/column pairs. Timings start with the target chunk already located in memory and compare selective point lookup with full decoding of that same chunk. RAF counts decoded column payloads for the point.

| Dataset | Point queries | Speedup | Mean RAF | Max RAF |
| --- | ---: | ---: | ---: | ---: |
| ETTh1 | 100 | 3.45× | 1.000 | 1.000 |
| JenaClimate | 100 | 2.69× | 1.630 | 2.000 |
| Weather | 100 | 4.08× | 1.520 | 2.000 |
| AppliancesEnergy | 100 | 10.41× | 1.010 | 2.000 |
| Electricity | 100 | 26.98× | 1.590 | 2.000 |
| ElectricityLD | 100 | 56.32× | 1.010 | 2.000 |
| Traffic | 100 | 57.43× | 1.840 | 2.000 |

## Streaming memory

The traced peak covers Python and NumPy allocations during chunk-by-chunk encoding, including an incoming chunk copy. The preloaded matrix, query payload and native allocations outside tracemalloc are excluded. Output frames are spooled to a temporary file for verification after tracing. The analytical state sums one input chunk, one 64-row sketch, one int32 parent per channel and the LinUCB per-arm arrays. Native scratch space, temporary copies and object overhead are outside this analytical model. KB uses 1,024 bytes.

| Dataset | Peak KB/stream | Peak KB/channel | Chunk KB | Sketch KB | Forest KB | LinUCB arms KB | Analytical KB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 126.09 | 18.01 | 56.00 | 3.50 | 0.03 | 5.77 | 65.29 |
| JenaClimate | 236.78 | 16.91 | 112.00 | 7.00 | 0.05 | 5.77 | 124.82 |
| Weather | 349.47 | 16.64 | 168.00 | 10.50 | 0.08 | 5.77 | 184.35 |
| AppliancesEnergy | 460.65 | 16.45 | 224.00 | 14.00 | 0.11 | 5.77 | 243.88 |
| Electricity | 5148.59 | 16.04 | 2568.00 | 160.50 | 1.25 | 5.77 | 2735.52 |
| ElectricityLD | 5932.70 | 16.03 | 2960.00 | 185.00 | 1.45 | 5.77 | 3152.21 |
| Traffic | 13804.63 | 16.01 | 6896.00 | 431.00 | 3.37 | 5.77 | 7336.13 |
