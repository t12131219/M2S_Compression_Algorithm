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

AdaEdge-MAB receives the live uplink rate. IoTDB-StaticTree excludes the target dataset and every source in MixedDomain from its training fold. BtrBlocks-Sampler timings include trial encodes on each independently routed column's sketch.

| Stream | Method | CR | Mean encode (ms) | Mean E2E (ms) | Final mean regret (ms/chunk) |
| --- | --- | ---: | ---: | ---: | ---: |
| JenaClimate | M2S-Dynamic-LinUCB | 7.322 | 0.493 | 77.066 | 0.686 |
| JenaClimate | M2S-Static-CR | 7.459 | 0.479 | 76.505 | 0.126 |
| JenaClimate | M2S-Static-100Mbps | 7.189 | 0.450 | 81.193 | 4.813 |
| JenaClimate | alp | 5.592 | 0.648 | 101.241 | 24.861 |
| JenaClimate | patas | 2.586 | 0.158 | 218.321 | 141.941 |
| JenaClimate | elf | 4.506 | 0.636 | 121.852 | 45.472 |
| JenaClimate | chimp128 | 2.914 | 0.257 | 190.541 | 114.161 |
| JenaClimate | fpzip | 1.366 | 0.835 | 410.789 | 334.409 |
| JenaClimate | delta_shuffle_zstd | 1.849 | 0.492 | 299.430 | 223.050 |
| JenaClimate | zstd | 3.244 | 0.452 | 168.435 | 92.055 |
| JenaClimate | lz4 | 2.131 | 0.196 | 259.462 | 183.082 |
| JenaClimate | AdaEdge-MAB | 4.766 | 0.770 | 118.511 | 42.132 |
| JenaClimate | BtrBlocks-Sampler | 6.678 | 1.303 | 84.873 | 8.494 |
| JenaClimate | IoTDB-StaticTree | 7.459 | 0.763 | 76.790 | 0.411 |
| JenaClimate | C3-Static-MCC | 6.906 | 0.431 | 80.461 | 4.082 |
| JenaClimate | Hindsight-Oracle | 7.447 | 0.437 | 76.379 | 0.000 |
| AppliancesEnergy | M2S-Dynamic-LinUCB | 3.117 | 0.740 | 360.239 | 43.435 |
| AppliancesEnergy | M2S-Static-CR | 3.157 | 0.790 | 361.447 | 44.643 |
| AppliancesEnergy | M2S-Static-100Mbps | 3.087 | 0.703 | 365.576 | 48.772 |
| AppliancesEnergy | alp | 1.649 | 1.392 | 690.955 | 374.150 |
| AppliancesEnergy | patas | 2.287 | 0.307 | 496.107 | 179.302 |
| AppliancesEnergy | elf | 1.987 | 1.747 | 575.590 | 258.786 |
| AppliancesEnergy | chimp128 | 2.810 | 0.504 | 404.188 | 87.383 |
| AppliancesEnergy | fpzip | 1.824 | 1.357 | 627.221 | 310.417 |
| AppliancesEnergy | delta_shuffle_zstd | 2.420 | 1.044 | 472.571 | 155.766 |
| AppliancesEnergy | zstd | 3.514 | 0.915 | 322.280 | 5.475 |
| AppliancesEnergy | lz4 | 2.456 | 0.379 | 462.651 | 145.846 |
| AppliancesEnergy | AdaEdge-MAB | 2.458 | 1.944 | 466.824 | 150.019 |
| AppliancesEnergy | BtrBlocks-Sampler | 3.592 | 3.938 | 318.429 | 1.625 |
| AppliancesEnergy | IoTDB-StaticTree | 3.335 | 1.643 | 340.379 | 23.574 |
| AppliancesEnergy | C3-Static-MCC | 1.543 | 1.442 | 741.150 | 424.346 |
| AppliancesEnergy | Hindsight-Oracle | 3.536 | 2.160 | 316.805 | 0.000 |
| SyntheticDrift | M2S-Dynamic-LinUCB | 2.308 | 0.598 | 202.566 | 17.769 |
| SyntheticDrift | M2S-Static-CR | 2.541 | 0.679 | 186.281 | 1.483 |
| SyntheticDrift | M2S-Static-100Mbps | 2.239 | 0.532 | 227.495 | 42.697 |
| SyntheticDrift | alp | 2.128 | 0.636 | 270.993 | 86.196 |
| SyntheticDrift | patas | 1.474 | 0.172 | 390.477 | 205.679 |
| SyntheticDrift | elf | 1.914 | 0.838 | 280.967 | 96.169 |
| SyntheticDrift | chimp128 | 1.778 | 0.305 | 317.715 | 132.917 |
| SyntheticDrift | fpzip | 1.301 | 0.994 | 465.890 | 281.092 |
| SyntheticDrift | delta_shuffle_zstd | 1.450 | 0.455 | 411.191 | 226.394 |
| SyntheticDrift | zstd | 1.703 | 0.488 | 351.549 | 166.751 |
| SyntheticDrift | lz4 | 1.427 | 0.164 | 430.968 | 246.170 |
| SyntheticDrift | AdaEdge-MAB | 2.212 | 1.063 | 196.907 | 12.109 |
| SyntheticDrift | BtrBlocks-Sampler | 2.473 | 1.580 | 188.164 | 3.366 |
| SyntheticDrift | IoTDB-StaticTree | 2.497 | 0.898 | 186.850 | 2.052 |
| SyntheticDrift | C3-Static-MCC | 1.887 | 0.589 | 284.442 | 99.644 |
| SyntheticDrift | Hindsight-Oracle | 2.592 | 0.561 | 184.798 | 0.000 |
| MixedDomain | M2S-Dynamic-LinUCB | 5.026 | 0.286 | 70.264 | 0.744 |
| MixedDomain | M2S-Static-CR | 5.057 | 0.277 | 70.070 | 0.549 |
| MixedDomain | M2S-Static-100Mbps | 4.890 | 0.274 | 72.093 | 2.572 |
| MixedDomain | alp | 3.002 | 0.308 | 180.237 | 110.716 |
| MixedDomain | patas | 1.933 | 0.085 | 152.892 | 83.371 |
| MixedDomain | elf | 3.065 | 0.325 | 152.724 | 83.204 |
| MixedDomain | chimp128 | 2.208 | 0.137 | 145.643 | 76.122 |
| MixedDomain | fpzip | 1.402 | 0.414 | 217.340 | 147.820 |
| MixedDomain | delta_shuffle_zstd | 1.973 | 0.232 | 149.207 | 79.686 |
| MixedDomain | zstd | 2.793 | 0.253 | 86.864 | 17.344 |
| MixedDomain | lz4 | 1.955 | 0.104 | 140.802 | 71.281 |
| MixedDomain | AdaEdge-MAB | 2.906 | 0.462 | 127.929 | 58.409 |
| MixedDomain | BtrBlocks-Sampler | 4.514 | 0.862 | 82.818 | 13.297 |
| MixedDomain | IoTDB-StaticTree | 4.931 | 0.525 | 72.146 | 2.625 |
| MixedDomain | C3-Static-MCC | 3.002 | 0.302 | 180.231 | 110.711 |
| MixedDomain | Hindsight-Oracle | 5.027 | 0.284 | 69.521 | 0.000 |
