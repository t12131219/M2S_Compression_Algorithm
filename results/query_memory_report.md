# Single-column queries and streaming memory

100% IEEE-754 uint64 bit-exact verification across 7 datasets, including all full, column and point decodes and every streaming memory frame.

Up to 20 distinct columns were sampled uniformly per dataset. Each query returned the column across all chunks. Full-matrix and selective decodes were checked by comparing the IEEE-754 words against the input.

Read amplification counts decoded column payloads per chunk. The byte fraction includes chunk headers and only the directory entries and payloads for the selected column and any anchor payload. Latencies use wall time on an in-memory stream.

| Dataset | Rows | Channels | Queries | Column (ms) | Full (ms) | Speedup | Mean RAF | Max RAF | Bytes read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 17420 | 7 | 7 | 0.223 | 2.132 | 9.55× | 1.000 | 1.000 | 14.33% |
| JenaClimate | 32768 | 14 | 14 | 0.346 | 5.736 | 16.58× | 1.603 | 2.000 | 12.69% |
| Weather | 32768 | 21 | 20 | 0.315 | 6.660 | 21.12× | 1.481 | 2.000 | 8.11% |
| AppliancesEnergy | 19735 | 28 | 20 | 0.441 | 11.842 | 26.83× | 1.000 | 1.000 | 3.81% |
| Electricity | 12288 | 321 | 20 | 0.117 | 44.610 | 380.17× | 1.504 | 2.000 | 0.50% |
| ElectricityLD | 10240 | 370 | 20 | 0.090 | 31.081 | 345.52× | 1.015 | 1.300 | 0.26% |
| Traffic | 4096 | 862 | 20 | 0.089 | 45.778 | 515.96× | 1.900 | 2.000 | 0.25% |

## Random point queries

Each dataset uses 100 uniformly sampled row/column pairs. Timings start with the target chunk already located in memory and compare selective point lookup with full decoding of that same chunk. RAF counts decoded column payloads for the point.

| Dataset | Point queries | Speedup | Mean RAF | Max RAF |
| --- | ---: | ---: | ---: | ---: |
| ETTh1 | 100 | 3.59× | 1.000 | 1.000 |
| JenaClimate | 100 | 5.32× | 1.630 | 2.000 |
| Weather | 100 | 7.13× | 1.390 | 2.000 |
| AppliancesEnergy | 100 | 10.90× | 1.010 | 2.000 |
| Electricity | 100 | 38.30× | 1.610 | 2.000 |
| ElectricityLD | 100 | 39.16× | 1.000 | 1.000 |
| Traffic | 100 | 111.98× | 1.910 | 2.000 |

## Streaming memory

The traced peak covers Python and NumPy allocations during chunk-by-chunk encoding, including an incoming chunk copy. The preloaded matrix, query payload and native allocations outside tracemalloc are excluded. Output frames are spooled to a temporary file for verification after tracing. The analytical state sums one input chunk, one 64-row sketch, one int32 parent per channel and the LinUCB per-arm arrays. Native scratch space, temporary copies and object overhead are outside this analytical model. KB uses 1,024 bytes.

| Dataset | Peak KB/stream | Peak KB/channel | Chunk KB | Sketch KB | Forest KB | LinUCB arms KB | Analytical KB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 124.89 | 17.84 | 56.00 | 3.50 | 0.03 | 5.77 | 65.29 |
| JenaClimate | 236.46 | 16.89 | 112.00 | 7.00 | 0.05 | 5.77 | 124.82 |
| Weather | 347.29 | 16.54 | 168.00 | 10.50 | 0.08 | 5.77 | 184.35 |
| AppliancesEnergy | 459.13 | 16.40 | 224.00 | 14.00 | 0.11 | 5.77 | 243.88 |
| Electricity | 5147.16 | 16.03 | 2568.00 | 160.50 | 1.25 | 5.77 | 2735.52 |
| ElectricityLD | 5931.16 | 16.03 | 2960.00 | 185.00 | 1.45 | 5.77 | 3152.21 |
| Traffic | 13802.87 | 16.01 | 6896.00 | 431.00 | 3.37 | 5.77 | 7336.13 |
