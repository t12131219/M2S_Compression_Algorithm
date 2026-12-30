# Dynamic bandwidth trace

100% IEEE-754 uint64 bit-exact verification across 4,800 encoded method–chunk pairs.

Each stream contains 80 chunks of 1,024 rows. Short datasets cycle through full chunks and discard any partial tail. The four synthetic regimes use independent realizations and return to the industrial regime in phase five. MixedDomain uses the first seven channels of each source.

| Chunks | Network | Mbps | SyntheticDrift regime | MixedDomain source |
| --- | --- | ---: | --- | --- |
| 0–15 | NB-IoT | 0.5 | Industrial | ETTh1 |
| 16–31 | 4G LTE | 10 | Decoupled faults | Weather |
| 32–47 | Wi-Fi / Edge LAN | 200 | Noise | ExchangeRate |
| 48–63 | Congested cellular | 1 | Coupled wave | JenaClimate |
| 64–79 | 5G burst | 150 | Industrial return | AirQualityUCI |

One encoder per method retains router and forest state across chunks. Fixed codecs encode each channel independently in the same M2S frame format. Wall-clock encode time includes routing and shadow probes. The first and last chunks account for the stream header and end marker. E2E adds compressed bytes divided by the actual uplink in bytes/s. The oracle takes the fastest measured method per chunk. Cumulative average regret is the mean excess E2E latency over this oracle through the current chunk.

AdaEdge-MAB receives the live uplink rate. IoTDB-StaticTree excludes the target dataset and every source in MixedDomain from its training fold. BtrBlocks-Sampler timings include trial encodes on each independently routed column's sketch.

| Stream | Method | CR | Mean encode (ms) | Mean E2E (ms) | Final mean regret (ms/chunk) |
| --- | --- | ---: | ---: | ---: | ---: |
| JenaClimate | M2S-Dynamic-LinUCB | 5.987 | 0.912 | 92.954 | 4.948 |
| JenaClimate | M2S-Static-CR | 6.231 | 0.874 | 92.156 | 4.149 |
| JenaClimate | M2S-Static-100Mbps | 6.115 | 0.854 | 93.609 | 5.603 |
| JenaClimate | alp | 5.589 | 0.685 | 101.327 | 13.321 |
| JenaClimate | patas | 2.585 | 0.213 | 218.426 | 130.420 |
| JenaClimate | elf | 4.504 | 0.660 | 121.925 | 33.919 |
| JenaClimate | chimp128 | 2.914 | 0.313 | 190.647 | 102.641 |
| JenaClimate | fpzip | 1.366 | 0.891 | 410.894 | 322.888 |
| JenaClimate | delta_shuffle_zstd | 1.852 | 0.603 | 299.160 | 211.153 |
| JenaClimate | zstd | 3.258 | 0.421 | 167.657 | 79.651 |
| JenaClimate | lz4 | 2.123 | 0.212 | 260.504 | 172.498 |
| JenaClimate | AdaEdge-MAB | 4.272 | 0.733 | 132.346 | 44.340 |
| JenaClimate | BtrBlocks-Sampler | 5.851 | 1.220 | 97.114 | 9.108 |
| JenaClimate | IoTDB-StaticTree | 6.495 | 0.761 | 88.818 | 0.812 |
| JenaClimate | C3-Static-MCC | 6.140 | 0.582 | 91.655 | 3.649 |
| JenaClimate | Hindsight-Oracle | 6.332 | 0.661 | 88.006 | 0.000 |
| AppliancesEnergy | M2S-Dynamic-LinUCB | 3.425 | 1.709 | 330.855 | 35.939 |
| AppliancesEnergy | M2S-Static-CR | 3.441 | 1.627 | 330.069 | 35.153 |
| AppliancesEnergy | M2S-Static-100Mbps | 3.448 | 1.657 | 327.217 | 32.301 |
| AppliancesEnergy | alp | 1.649 | 1.348 | 691.030 | 396.113 |
| AppliancesEnergy | patas | 2.287 | 0.379 | 496.299 | 201.382 |
| AppliancesEnergy | elf | 1.986 | 1.617 | 575.580 | 280.664 |
| AppliancesEnergy | chimp128 | 2.809 | 0.533 | 404.336 | 109.420 |
| AppliancesEnergy | fpzip | 1.824 | 1.365 | 627.348 | 332.432 |
| AppliancesEnergy | delta_shuffle_zstd | 2.425 | 1.011 | 471.680 | 176.764 |
| AppliancesEnergy | zstd | 3.527 | 0.723 | 320.909 | 25.992 |
| AppliancesEnergy | lz4 | 2.445 | 0.368 | 464.711 | 169.795 |
| AppliancesEnergy | AdaEdge-MAB | 2.439 | 1.285 | 469.295 | 174.379 |
| AppliancesEnergy | BtrBlocks-Sampler | 3.597 | 3.155 | 317.235 | 22.318 |
| AppliancesEnergy | IoTDB-StaticTree | 3.837 | 1.180 | 295.001 | 0.084 |
| AppliancesEnergy | C3-Static-MCC | 1.506 | 1.371 | 759.348 | 464.432 |
| AppliancesEnergy | Hindsight-Oracle | 3.717 | 1.006 | 294.916 | 0.000 |
| SyntheticDrift | M2S-Dynamic-LinUCB | 2.292 | 0.917 | 219.545 | 17.422 |
| SyntheticDrift | M2S-Static-CR | 2.309 | 0.883 | 218.448 | 16.324 |
| SyntheticDrift | M2S-Static-100Mbps | 2.305 | 0.858 | 217.698 | 15.575 |
| SyntheticDrift | alp | 2.127 | 0.661 | 271.078 | 68.954 |
| SyntheticDrift | patas | 1.474 | 0.217 | 390.581 | 188.458 |
| SyntheticDrift | elf | 1.914 | 0.836 | 281.024 | 78.901 |
| SyntheticDrift | chimp128 | 1.777 | 0.340 | 317.809 | 115.686 |
| SyntheticDrift | fpzip | 1.301 | 0.970 | 465.925 | 263.802 |
| SyntheticDrift | delta_shuffle_zstd | 1.451 | 0.542 | 410.630 | 208.507 |
| SyntheticDrift | zstd | 1.705 | 0.388 | 350.865 | 148.741 |
| SyntheticDrift | lz4 | 1.426 | 0.184 | 431.288 | 229.165 |
| SyntheticDrift | AdaEdge-MAB | 2.035 | 0.768 | 239.217 | 37.094 |
| SyntheticDrift | BtrBlocks-Sampler | 2.318 | 1.415 | 216.307 | 14.184 |
| SyntheticDrift | IoTDB-StaticTree | 2.277 | 0.735 | 238.162 | 36.038 |
| SyntheticDrift | C3-Static-MCC | 1.251 | 0.781 | 410.840 | 208.716 |
| SyntheticDrift | Hindsight-Oracle | 2.425 | 0.483 | 202.123 | 0.000 |
| MixedDomain | M2S-Dynamic-LinUCB | 4.315 | 0.497 | 77.754 | 6.453 |
| MixedDomain | M2S-Static-CR | 4.435 | 0.465 | 77.320 | 6.018 |
| MixedDomain | M2S-Static-100Mbps | 4.284 | 0.448 | 79.956 | 8.655 |
| MixedDomain | alp | 3.001 | 0.327 | 180.271 | 108.969 |
| MixedDomain | patas | 1.933 | 0.106 | 152.928 | 81.627 |
| MixedDomain | elf | 3.065 | 0.335 | 152.750 | 81.448 |
| MixedDomain | chimp128 | 2.207 | 0.160 | 145.680 | 74.379 |
| MixedDomain | fpzip | 1.401 | 0.427 | 217.368 | 146.066 |
| MixedDomain | delta_shuffle_zstd | 1.976 | 0.292 | 149.031 | 77.729 |
| MixedDomain | zstd | 2.803 | 0.209 | 86.431 | 15.129 |
| MixedDomain | lz4 | 1.948 | 0.114 | 141.315 | 70.013 |
| MixedDomain | AdaEdge-MAB | 2.724 | 0.367 | 129.687 | 58.385 |
| MixedDomain | BtrBlocks-Sampler | 4.300 | 0.796 | 84.647 | 13.346 |
| MixedDomain | IoTDB-StaticTree | 4.247 | 0.377 | 95.487 | 24.186 |
| MixedDomain | C3-Static-MCC | 3.001 | 0.317 | 180.261 | 108.959 |
| MixedDomain | Hindsight-Oracle | 4.799 | 0.323 | 71.301 | 0.000 |
