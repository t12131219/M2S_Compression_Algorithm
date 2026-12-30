# Single-column queries and streaming memory

100% IEEE-754 uint64 bit-exact verification across 7 datasets, including all full, column and point decodes and every streaming memory frame.

Up to 20 distinct columns were sampled uniformly per dataset. Each query returned the column across all chunks. Full-matrix and selective decodes were checked by comparing the IEEE-754 words against the input.

Read amplification counts decoded column payloads per chunk. The byte fraction includes all frame headers read, plus the selected column and any anchor payload. Latencies use wall time on an in-memory stream.

| Dataset | Rows | Channels | Queries | Column (ms) | Full (ms) | Speedup | Mean RAF | Max RAF | Bytes read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 17420 | 7 | 7 | 0.212 | 2.545 | 11.98× | 1.000 | 1.000 | 14.62% |
| JenaClimate | 32768 | 14 | 14 | 0.677 | 8.466 | 12.51× | 1.607 | 1.969 | 13.06% |
| Weather | 32768 | 21 | 20 | 0.781 | 12.874 | 16.48× | 1.550 | 2.000 | 8.58% |
| AppliancesEnergy | 19735 | 28 | 20 | 0.373 | 8.368 | 22.40× | 1.000 | 1.000 | 4.16% |
| Electricity | 12288 | 321 | 20 | 0.963 | 77.829 | 80.78× | 1.688 | 2.000 | 1.24% |
| ElectricityLD | 10240 | 370 | 20 | 0.716 | 42.037 | 58.69× | 1.005 | 1.100 | 0.89% |
| Traffic | 4096 | 862 | 20 | 0.701 | 63.620 | 90.78× | 1.913 | 2.000 | 0.82% |

## Random point queries

Each dataset uses 100 uniformly sampled row/column pairs. Timings start with the target chunk already located in memory and compare selective point lookup with full decoding of that same chunk. RAF counts decoded column payloads for the point.

| Dataset | Point queries | Speedup | Mean RAF | Max RAF |
| --- | ---: | ---: | ---: | ---: |
| ETTh1 | 100 | 4.80× | 1.000 | 1.000 |
| JenaClimate | 100 | 6.52× | 1.640 | 2.000 |
| Weather | 100 | 7.57× | 1.600 | 2.000 |
| AppliancesEnergy | 100 | 12.39× | 1.010 | 2.000 |
| Electricity | 100 | 37.32× | 1.750 | 2.000 |
| ElectricityLD | 100 | 29.55× | 1.000 | 1.000 |
| Traffic | 100 | 58.74× | 1.940 | 2.000 |

## Streaming memory

The traced peak covers Python and NumPy allocations during chunk-by-chunk encoding, including an incoming chunk copy. The preloaded matrix, query payload and native allocations outside tracemalloc are excluded. Output frames are spooled to a temporary file for verification after tracing. The analytical state sums one input chunk, one 64-row sketch, one int32 parent per channel and the LinUCB per-arm arrays. Native scratch space, temporary copies and object overhead are outside this analytical model. KB uses 1,024 bytes.

| Dataset | Peak KB/stream | Peak KB/channel | Chunk KB | Sketch KB | Forest KB | LinUCB arms KB | Analytical KB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 226.49 | 32.36 | 56.00 | 3.50 | 0.03 | 5.28 | 64.81 |
| JenaClimate | 304.82 | 21.77 | 112.00 | 7.00 | 0.05 | 5.28 | 124.34 |
| Weather | 467.96 | 22.28 | 168.00 | 10.50 | 0.08 | 5.28 | 183.86 |
| AppliancesEnergy | 815.40 | 29.12 | 224.00 | 14.00 | 0.11 | 5.28 | 243.39 |
| Electricity | 6954.17 | 21.66 | 2568.00 | 160.50 | 1.25 | 5.28 | 2735.04 |
| ElectricityLD | 8895.08 | 24.04 | 2960.00 | 185.00 | 1.45 | 5.28 | 3151.73 |
| Traffic | 17952.78 | 20.83 | 6896.00 | 431.00 | 3.37 | 5.28 | 7335.65 |
