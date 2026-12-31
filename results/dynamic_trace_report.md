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

One encoder per method retains router and forest state across chunks. Fixed codecs encode each channel independently in the same M2S frame format. Wall-clock encode time includes routing and shadow probes. M2S-Dynamic-LinUCB enables the chunk-level dual-cost MV bypass. The first and last chunks account for the stream header and end marker. E2E adds compressed bytes divided by the actual uplink in bytes/s. The oracle takes the fastest measured method per chunk. Cumulative average regret is the mean excess E2E latency over this oracle through the current chunk.

AdaEdge-inspired UCB receives the live uplink rate. OfflineTree-Standard-LODO excludes the target dataset and every source in MixedDomain from its training fold. Sample-and-Select timings include trial encodes on each independently routed column's sketch.

| Stream | Method | CR | Mean encode (ms) | Mean E2E (ms) | Final mean regret (ms/chunk) |
| --- | --- | ---: | ---: | ---: | ---: |
| JenaClimate | M2S-Dynamic-LinUCB | 7.297 | 0.509 | 77.084 | 0.680 |
| JenaClimate | M2S-Static-CR | 7.459 | 0.513 | 76.539 | 0.135 |
| JenaClimate | M2S-Static-100Mbps | 7.189 | 0.476 | 81.219 | 4.815 |
| JenaClimate | alp | 5.592 | 0.682 | 101.275 | 24.871 |
| JenaClimate | patas | 2.586 | 0.149 | 218.312 | 141.908 |
| JenaClimate | elf | 4.506 | 0.644 | 121.859 | 45.456 |
| JenaClimate | chimp128 | 2.914 | 0.268 | 190.552 | 114.149 |
| JenaClimate | fpzip | 1.366 | 0.845 | 410.799 | 334.395 |
| JenaClimate | delta_shuffle_zstd | 1.849 | 0.515 | 299.453 | 223.049 |
| JenaClimate | zstd | 3.244 | 0.482 | 168.465 | 92.061 |
| JenaClimate | lz4 | 2.131 | 0.204 | 259.470 | 183.066 |
| JenaClimate | AdaEdge-inspired UCB | 4.746 | 0.778 | 119.022 | 42.618 |
| JenaClimate | Sample-and-Select | 6.678 | 1.332 | 84.902 | 8.498 |
| JenaClimate | OfflineTree-Standard-LODO | 7.459 | 0.787 | 76.814 | 0.410 |
| JenaClimate | Static-CrossColumn-ALP | 6.906 | 0.454 | 80.485 | 4.081 |
| JenaClimate | Hindsight-Oracle | 7.444 | 0.461 | 76.404 | 0.000 |
| AppliancesEnergy | M2S-Dynamic-LinUCB | 3.136 | 0.714 | 363.848 | 47.099 |
| AppliancesEnergy | M2S-Static-CR | 3.157 | 0.764 | 361.421 | 44.671 |
| AppliancesEnergy | M2S-Static-100Mbps | 3.079 | 0.670 | 365.926 | 49.177 |
| AppliancesEnergy | alp | 1.649 | 1.373 | 690.935 | 374.186 |
| AppliancesEnergy | patas | 2.287 | 0.303 | 496.103 | 179.353 |
| AppliancesEnergy | elf | 1.987 | 1.678 | 575.522 | 258.772 |
| AppliancesEnergy | chimp128 | 2.810 | 0.462 | 404.145 | 87.396 |
| AppliancesEnergy | fpzip | 1.824 | 1.310 | 627.174 | 310.425 |
| AppliancesEnergy | delta_shuffle_zstd | 2.420 | 1.067 | 472.593 | 155.843 |
| AppliancesEnergy | zstd | 3.514 | 0.900 | 322.265 | 5.516 |
| AppliancesEnergy | lz4 | 2.456 | 0.359 | 462.631 | 145.881 |
| AppliancesEnergy | AdaEdge-inspired UCB | 2.465 | 1.800 | 467.166 | 150.417 |
| AppliancesEnergy | Sample-and-Select | 3.592 | 3.995 | 318.486 | 1.737 |
| AppliancesEnergy | OfflineTree-Standard-LODO | 3.335 | 1.623 | 340.358 | 23.609 |
| AppliancesEnergy | Static-CrossColumn-ALP | 1.543 | 1.417 | 741.125 | 424.376 |
| AppliancesEnergy | Hindsight-Oracle | 3.514 | 2.087 | 316.749 | 0.000 |
| SyntheticDrift | M2S-Dynamic-LinUCB | 2.297 | 0.552 | 202.124 | 17.373 |
| SyntheticDrift | M2S-Static-CR | 2.541 | 0.664 | 186.266 | 1.516 |
| SyntheticDrift | M2S-Static-100Mbps | 2.234 | 0.527 | 227.477 | 42.727 |
| SyntheticDrift | alp | 2.128 | 0.641 | 270.997 | 86.247 |
| SyntheticDrift | patas | 1.474 | 0.161 | 390.465 | 205.715 |
| SyntheticDrift | elf | 1.914 | 0.796 | 280.925 | 96.175 |
| SyntheticDrift | chimp128 | 1.778 | 0.285 | 317.695 | 132.945 |
| SyntheticDrift | fpzip | 1.301 | 0.928 | 465.824 | 281.073 |
| SyntheticDrift | delta_shuffle_zstd | 1.450 | 0.436 | 411.173 | 226.422 |
| SyntheticDrift | zstd | 1.703 | 0.477 | 351.538 | 166.788 |
| SyntheticDrift | lz4 | 1.427 | 0.157 | 430.961 | 246.211 |
| SyntheticDrift | AdaEdge-inspired UCB | 2.214 | 0.937 | 196.664 | 11.913 |
| SyntheticDrift | Sample-and-Select | 2.473 | 1.483 | 188.067 | 3.317 |
| SyntheticDrift | OfflineTree-Standard-LODO | 2.497 | 0.851 | 186.802 | 2.052 |
| SyntheticDrift | Static-CrossColumn-ALP | 1.887 | 0.555 | 284.408 | 99.658 |
| SyntheticDrift | Hindsight-Oracle | 2.574 | 0.518 | 184.750 | 0.000 |
| MixedDomain | M2S-Dynamic-LinUCB | 5.014 | 0.296 | 70.297 | 0.776 |
| MixedDomain | M2S-Static-CR | 5.057 | 0.296 | 70.089 | 0.568 |
| MixedDomain | M2S-Static-100Mbps | 5.015 | 0.279 | 70.278 | 0.757 |
| MixedDomain | alp | 3.002 | 0.310 | 180.239 | 110.718 |
| MixedDomain | patas | 1.933 | 0.082 | 152.889 | 83.368 |
| MixedDomain | elf | 3.065 | 0.335 | 152.735 | 83.214 |
| MixedDomain | chimp128 | 2.208 | 0.142 | 145.647 | 76.126 |
| MixedDomain | fpzip | 1.402 | 0.421 | 217.348 | 147.827 |
| MixedDomain | delta_shuffle_zstd | 1.973 | 0.243 | 149.217 | 79.696 |
| MixedDomain | zstd | 2.793 | 0.265 | 86.877 | 17.356 |
| MixedDomain | lz4 | 1.955 | 0.106 | 140.804 | 71.283 |
| MixedDomain | AdaEdge-inspired UCB | 2.905 | 0.457 | 127.748 | 58.227 |
| MixedDomain | Sample-and-Select | 4.514 | 0.879 | 82.834 | 13.313 |
| MixedDomain | OfflineTree-Standard-LODO | 4.931 | 0.447 | 72.068 | 2.547 |
| MixedDomain | Static-CrossColumn-ALP | 3.002 | 0.325 | 180.254 | 110.733 |
| MixedDomain | Hindsight-Oracle | 5.056 | 0.287 | 69.521 | 0.000 |
