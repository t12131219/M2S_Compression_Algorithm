# Single-column queries and streaming memory

100% IEEE-754 uint64 bit-exact verification across 7 datasets, including all full, column and point decodes and every streaming memory frame.

Up to 20 distinct columns were sampled uniformly per dataset. Each query returned the column across all chunks. Full-matrix and selective decodes were checked by comparing the IEEE-754 words against the input.

Read amplification counts decoded column payloads per chunk. The byte fraction includes chunk headers and only the directory entries and payloads for the selected column and any anchor payload. Latencies use wall time on an in-memory stream.

| Dataset | Rows | Channels | Queries | Column (ms) | Full (ms) | Speedup | Mean RAF | Max RAF | Bytes read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 17420 | 7 | 7 | 0.199 | 1.369 | 6.88× | 1.000 | 1.000 | 14.33% |
| JenaClimate | 420551 | 14 | 14 | 3.992 | 53.868 | 13.49× | 1.600 | 1.990 | 12.59% |
| Weather | 52696 | 21 | 20 | 0.448 | 6.221 | 13.89× | 1.483 | 2.000 | 8.16% |
| AppliancesEnergy | 19735 | 28 | 20 | 0.286 | 5.577 | 19.51× | 1.000 | 1.000 | 3.81% |
| Electricity | 26304 | 321 | 20 | 0.251 | 62.997 | 250.99× | 1.550 | 2.000 | 0.51% |
| ElectricityLD | 140256 | 370 | 20 | 1.329 | 586.472 | 441.39× | 1.039 | 1.774 | 0.26% |
| Traffic | 17544 | 862 | 20 | 0.262 | 194.460 | 742.33× | 1.831 | 1.944 | 0.24% |

## Random point queries

Each dataset uses 100 uniformly sampled row/column pairs. Timings start with the target chunk already located in memory and compare selective point lookup with full decoding of that same chunk. RAF counts decoded column payloads for the point.

| Dataset | Point queries | Speedup | Mean RAF | Max RAF |
| --- | ---: | ---: | ---: | ---: |
| ETTh1 | 100 | 3.78× | 1.000 | 1.000 |
| JenaClimate | 100 | 5.34× | 1.630 | 2.000 |
| Weather | 100 | 7.45× | 1.520 | 2.000 |
| AppliancesEnergy | 100 | 11.63× | 1.010 | 2.000 |
| Electricity | 100 | 47.24× | 1.590 | 2.000 |
| ElectricityLD | 100 | 62.16× | 1.010 | 2.000 |
| Traffic | 100 | 117.43× | 1.840 | 2.000 |

## Streaming memory

The traced peak covers Python and NumPy allocations during chunk-by-chunk encoding, including an incoming chunk copy. The preloaded matrix, query payload and native allocations outside tracemalloc are excluded. Output frames are spooled to a temporary file for verification after tracing. The analytical state sums one input chunk, one 64-row sketch, one int32 parent per channel and the LinUCB per-arm arrays. Native scratch space, temporary copies and object overhead are outside this analytical model. KB uses 1,024 bytes.

| Dataset | Peak KB/stream | Peak KB/channel | Chunk KB | Sketch KB | Forest KB | LinUCB arms KB | Analytical KB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | 126.04 | 18.01 | 56.00 | 3.50 | 0.03 | 5.77 | 65.29 |
| JenaClimate | 236.78 | 16.91 | 112.00 | 7.00 | 0.05 | 5.77 | 124.82 |
| Weather | 348.67 | 16.60 | 168.00 | 10.50 | 0.08 | 5.77 | 184.35 |
| AppliancesEnergy | 460.51 | 16.45 | 224.00 | 14.00 | 0.11 | 5.77 | 243.88 |
| Electricity | 5148.54 | 16.04 | 2568.00 | 160.50 | 1.25 | 5.77 | 2735.52 |
| ElectricityLD | 5932.61 | 16.03 | 2960.00 | 185.00 | 1.45 | 5.77 | 3152.21 |
| Traffic | 13804.54 | 16.01 | 6896.00 | 431.00 | 3.37 | 5.77 | 7336.13 |
