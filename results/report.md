# M2S-Compress benchmark

OfflineTree-Standard-LODO uses up to four chunks per available non-target dataset. AdaEdge-inspired UCB is trained online in an independent run at each bandwidth. Sample-and-Select trial encoding is included in routing and wall-clock encode times.

Host Linux-6.18.54.1-microsoft-standard-WSL2-x86_64-with-glibc2.35, Python 3.12.16, NumPy 2.6.0. Native binary compiler GCC: (Ubuntu 11.4.0-1ubuntu1~22.04.5) 11.4.0. Codec Makefile CXXFLAGS `-O3 -mavx2 -mfma -std=c++17 -fPIC -flto -fno-semantic-interposition -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread`.

One warm-up and five timed repetitions per method and dataset. Method order is shuffled each round with a seeded random generator. IQR is P75 − P25. Static E2E uses the median of paired encode time and transmission time per trial. Size and codec counters use the median-size trial. P95 uses linear interpolation across the five encode samples. Raw trials are published in benchmark_trials.csv. Wins, ties and losses compare compressed bytes against M2S-CR. Encode intervals bootstrap timing trials within each fixed dataset. Pooled throughput uses total bytes / summed dataset median encode times.

| Method | Path | Macro CR | Pooled CR | Mean bpv | Equal-weight encode MB/s [95% CI] | Pooled encode MB/s [95% CI] | Equal-weight decode MB/s | W/T/L |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| gorilla | Native-C++ | 1.6090 | 1.4345 | 45.5872 | 1192.55 [1161.40, 1212.04] | 1135.78 [1099.83, 1179.96] | 981.49 | 0/0/18 |
| chimp | Native-C++ | 1.7551 | 1.5043 | 40.0830 | 633.33 [618.42, 641.44] | 665.93 [655.74, 677.94] | 706.61 | 0/0/18 |
| chimp128 | Native-C++ | 2.1935 | 2.2774 | 32.7595 | 601.82 [588.27, 611.16] | 629.33 [615.43, 636.03] | 852.96 | 0/0/18 |
| patas | Native-C++ | 1.8922 | 1.7990 | 38.3008 | 947.33 [928.92, 961.11] | 887.46 [843.24, 912.89] | 1559.39 | 0/0/18 |
| elf | Native-C++ | 2.9433 | 1.9861 | 26.8820 | 202.80 [200.33, 205.17] | 199.87 [197.70, 203.47] | 649.35 | 0/0/18 |
| alp | Native-C++ | 3.2639 | 2.0083 | 28.7169 | 245.08 [241.50, 248.91] | 261.08 [257.25, 265.44] | 5103.09 | 1/0/17 |
| fpzip | Native-C++ | 1.4251 | 1.4654 | 45.7686 | 162.51 [160.93, 164.95] | 166.84 [164.69, 168.63] | 102.98 | 0/0/18 |
| zstd | Native-C++ | 3.0941 | 2.9801 | 26.0304 | 291.29 [288.95, 295.22] | 310.99 [300.90, 316.93] | 979.75 | 6/0/12 |
| lz4 | Native-C++ | 2.0312 | 2.1720 | 35.0015 | 866.64 [837.83, 874.72] | 777.65 [750.39, 785.54] | 3205.70 | 0/0/18 |
| shuffle_zstd | Native-C++ | 2.3793 | 1.6389 | 33.7940 | 340.57 [333.52, 346.61] | 318.17 [313.23, 324.87] | 1485.10 | 0/0/18 |
| shuffle_lz4 | Native-C++ | 1.8920 | 1.4771 | 39.6747 | 1015.24 [996.33, 1040.03] | 1027.84 [946.23, 1046.10] | 3517.89 | 0/0/18 |
| delta_shuffle_zstd | Native-C++ | 2.2799 | 1.6149 | 34.5700 | 310.42 [306.67, 313.84] | 304.13 [301.83, 310.33] | 1123.79 | 0/0/18 |
| Static-CrossColumn-ALP | Native-C++ | 3.6035 | 2.1254 | 28.6760 | 272.74 [269.98, 276.08] | 292.30 [285.19, 302.34] | 2724.56 | 5/0/13 |
| Sample-and-Select | Python-Router | 4.0409 | 3.7506 | 18.5954 | 83.11 [81.82, 84.06] | 88.31 [86.32, 90.83] | 1132.46 | 2/0/16 |
| OfflineTree-Standard-LODO | Python-Router | 4.3341 | 2.6115 | 18.1210 | 151.96 [148.85, 154.34] | 159.81 [155.99, 167.68] | 2171.26 | 7/1/10 |
| AdaEdge-inspired UCB | Python-Router | 3.0430 | 2.7541 | 24.6836 | 164.94 [160.97, 167.07] | 175.65 [172.60, 182.32] | 1461.67 | 0/0/18 |
| AdaEdge-inspired UCB-1Mbps | Python-Router | 3.0398 | 2.7549 | 24.7187 | 166.67 [162.22, 169.24] | 178.72 [173.89, 181.21] | 1493.75 | 0/0/18 |
| AdaEdge-inspired UCB-100Mbps | Python-Router | 2.9807 | 2.7244 | 25.0609 | 190.93 [187.11, 193.58] | 195.83 [193.38, 201.07] | 1523.76 | 0/0/18 |
| M2S-CR | Native-C++ | 4.4523 | 4.4542 | 17.1087 | 253.49 [248.41, 256.86] | 261.12 [254.95, 264.33] | 2236.66 | 0/18/0 |
| M2S-E2E-1Mbps | Native-C++ | 4.4524 | 4.4542 | 17.1086 | 251.49 [248.45, 255.09] | 254.68 [251.28, 258.36] | 2210.46 | 1/15/2 |
| M2S-E2E-10Mbps | Native-C++ | 4.4499 | 4.4544 | 17.1171 | 251.62 [246.83, 254.40] | 255.79 [251.50, 262.59] | 2221.33 | 4/10/4 |
| M2S-E2E-100Mbps | Native-C++ | 4.2887 | 4.1885 | 17.6187 | 296.95 [284.78, 300.62] | 317.52 [313.68, 320.82] | 2400.63 | 4/1/13 |
| M2S-Uni-Router | Native-C++ | 4.0442 | 4.2045 | 18.4888 | 251.01 [246.27, 254.08] | 264.35 [261.33, 266.64] | 2795.47 | 4/1/13 |
| M2S-MV-Fixed-ALP | Native-C++ | 3.6424 | 2.0605 | 27.4550 | 232.32 [228.32, 235.24] | 235.84 [231.79, 239.50] | 3631.33 | 4/2/12 |
| M2S-MV-Fixed-ShuffleZstd | Native-C++ | 2.9549 | 2.0902 | 26.0503 | 278.93 [272.37, 281.30] | 266.94 [259.55, 271.98] | 1576.18 | 0/0/18 |
| M2S-MV-NoFallback | Native-C++ | 3.9430 | 2.6447 | 21.4387 | 254.10 [248.91, 257.35] | 287.37 [236.03, 304.23] | 2274.92 | 6/0/12 |
| M2S-Full-CR | Native-C++ | 4.4523 | 4.4542 | 17.1087 | 253.49 [248.49, 256.82] | 261.12 [254.93, 264.29] | 2236.66 | 0/18/0 |

## Benchmark

| Dataset | Method | Path | Bytes | CR | bpv | Encode MB/s | Encode IQR | Decode MB/s | Decode IQR | Encode P95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | gorilla | Native-C++ | 891046 | 1.095 | 58.458 | 1317.41 | 80.37 | 925.18 | 46.57 | 0.854 |
| ETTh1 | chimp | Native-C++ | 626130 | 1.558 | 41.078 | 579.81 | 34.18 | 606.59 | 34.26 | 1.894 |
| ETTh1 | chimp128 | Native-C++ | 592535 | 1.646 | 38.874 | 566.44 | 59.85 | 769.95 | 52.89 | 1.884 |
| ETTh1 | patas | Native-C++ | 604679 | 1.613 | 39.671 | 877.33 | 57.44 | 1452.20 | 95.52 | 1.273 |
| ETTh1 | elf | Native-C++ | 697807 | 1.398 | 45.780 | 198.79 | 3.65 | 750.95 | 118.64 | 5.501 |
| ETTh1 | alp | Native-C++ | 861066 | 1.133 | 56.491 | 334.98 | 6.74 | 5705.50 | 983.44 | 3.087 |
| ETTh1 | fpzip | Native-C++ | 770526 | 1.266 | 50.551 | 147.00 | 3.20 | 95.54 | 4.42 | 6.896 |
| ETTh1 | zstd | Native-C++ | 294500 | 3.312 | 19.321 | 275.90 | 14.55 | 1075.79 | 26.59 | 3.729 |
| ETTh1 | lz4 | Native-C++ | 496384 | 1.965 | 32.566 | 682.29 | 30.19 | 2808.19 | 212.85 | 1.484 |
| ETTh1 | shuffle_zstd | Native-C++ | 477788 | 2.042 | 31.346 | 252.30 | 5.42 | 900.81 | 16.15 | 4.060 |
| ETTh1 | shuffle_lz4 | Native-C++ | 623735 | 1.564 | 40.921 | 858.10 | 3.33 | 2494.33 | 392.76 | 1.145 |
| ETTh1 | delta_shuffle_zstd | Native-C++ | 510670 | 1.910 | 33.503 | 237.44 | 9.37 | 811.46 | 64.82 | 4.277 |
| ETTh1 | Static-CrossColumn-ALP | Native-C++ | 861066 | 1.133 | 56.491 | 339.81 | 19.05 | 5606.89 | 308.84 | 2.961 |
| ETTh1 | Sample-and-Select | Python-Router | 353715 | 2.758 | 23.206 | 60.10 | 4.32 | 1013.03 | 152.98 | 17.264 |
| ETTh1 | OfflineTree-Standard-LODO | Python-Router | 330254 | 2.954 | 21.667 | 162.36 | 39.79 | 1021.22 | 51.40 | 7.214 |
| ETTh1 | AdaEdge-inspired UCB | Python-Router | 552721 | 1.765 | 36.262 | 151.99 | 20.36 | 1077.95 | 72.07 | 7.140 |
| ETTh1 | AdaEdge-inspired UCB-1Mbps | Python-Router | 552998 | 1.764 | 36.280 | 163.67 | 8.91 | 1179.98 | 100.45 | 6.761 |
| ETTh1 | AdaEdge-inspired UCB-100Mbps | Python-Router | 549748 | 1.774 | 36.067 | 153.73 | 5.32 | 1135.22 | 133.27 | 6.483 |
| ETTh1 | M2S-CR | Native-C++ | 296720 | 3.288 | 19.467 | 237.79 | 22.18 | 1134.36 | 69.17 | 4.304 |
| ETTh1 | M2S-E2E-1Mbps | Native-C++ | 296720 | 3.288 | 19.467 | 244.57 | 2.22 | 1020.34 | 84.87 | 4.239 |
| ETTh1 | M2S-E2E-10Mbps | Native-C++ | 296720 | 3.288 | 19.467 | 241.94 | 8.37 | 1120.71 | 14.67 | 4.304 |
| ETTh1 | M2S-E2E-100Mbps | Native-C++ | 296720 | 3.288 | 19.467 | 263.24 | 35.22 | 1035.14 | 82.65 | 4.236 |
| ETTm1 | gorilla | Native-C++ | 3313762 | 1.178 | 54.351 | 1270.36 | 114.54 | 885.49 | 20.22 | 3.511 |
| ETTm1 | chimp | Native-C++ | 2302222 | 1.695 | 37.760 | 598.18 | 17.59 | 652.37 | 40.81 | 6.679 |
| ETTm1 | chimp128 | Native-C++ | 2191248 | 1.781 | 35.940 | 589.01 | 45.35 | 832.75 | 45.35 | 7.255 |
| ETTm1 | patas | Native-C++ | 2273113 | 1.717 | 37.282 | 954.33 | 40.62 | 1432.95 | 30.88 | 4.265 |
| ETTm1 | elf | Native-C++ | 2541824 | 1.535 | 41.690 | 200.86 | 6.95 | 720.75 | 58.52 | 20.724 |
| ETTm1 | alp | Native-C++ | 3426320 | 1.139 | 56.197 | 334.02 | 14.01 | 4559.45 | 461.37 | 12.758 |
| ETTm1 | fpzip | Native-C++ | 2892271 | 1.349 | 47.438 | 152.78 | 0.99 | 99.77 | 5.53 | 26.467 |
| ETTm1 | zstd | Native-C++ | 1088460 | 3.585 | 17.852 | 284.99 | 17.88 | 1031.09 | 49.75 | 14.207 |
| ETTm1 | lz4 | Native-C++ | 1861243 | 2.096 | 30.527 | 739.08 | 40.54 | 2797.00 | 145.76 | 5.971 |
| ETTm1 | shuffle_zstd | Native-C++ | 1812142 | 2.153 | 29.722 | 275.62 | 13.69 | 937.89 | 101.41 | 15.131 |
| ETTm1 | shuffle_lz4 | Native-C++ | 2358203 | 1.655 | 38.678 | 813.92 | 38.72 | 2375.92 | 233.13 | 4.995 |
| ETTm1 | delta_shuffle_zstd | Native-C++ | 1875857 | 2.080 | 30.767 | 249.52 | 12.69 | 842.41 | 15.22 | 16.572 |
| ETTm1 | Static-CrossColumn-ALP | Native-C++ | 3426320 | 1.139 | 56.197 | 337.99 | 4.31 | 5088.73 | 397.19 | 11.965 |
| ETTm1 | Sample-and-Select | Python-Router | 1326621 | 2.941 | 21.759 | 65.39 | 0.71 | 1084.17 | 22.35 | 63.533 |
| ETTm1 | OfflineTree-Standard-LODO | Python-Router | 1142172 | 3.416 | 18.733 | 156.35 | 6.23 | 1013.08 | 71.50 | 25.866 |
| ETTm1 | AdaEdge-inspired UCB | Python-Router | 2060589 | 1.894 | 33.797 | 138.50 | 15.17 | 1141.83 | 43.18 | 35.056 |
| ETTm1 | AdaEdge-inspired UCB-1Mbps | Python-Router | 2059789 | 1.894 | 33.784 | 165.16 | 21.01 | 1182.52 | 15.12 | 26.446 |
| ETTm1 | AdaEdge-inspired UCB-100Mbps | Python-Router | 2054448 | 1.899 | 33.696 | 157.87 | 10.87 | 1105.45 | 58.04 | 26.643 |
| ETTm1 | M2S-CR | Native-C++ | 1095981 | 3.560 | 17.976 | 241.82 | 11.32 | 1046.55 | 84.75 | 16.448 |
| ETTm1 | M2S-E2E-1Mbps | Native-C++ | 1095981 | 3.560 | 17.976 | 244.12 | 16.06 | 1063.06 | 37.63 | 16.453 |
| ETTm1 | M2S-E2E-10Mbps | Native-C++ | 1095981 | 3.560 | 17.976 | 243.12 | 7.96 | 1013.25 | 147.59 | 16.380 |
| ETTm1 | M2S-E2E-100Mbps | Native-C++ | 1090588 | 3.578 | 17.887 | 270.65 | 30.38 | 989.34 | 54.10 | 15.678 |
| AppliancesEnergy | gorilla | Native-C++ | 2558419 | 1.728 | 37.040 | 1216.43 | 99.61 | 1051.15 | 44.19 | 4.733 |
| AppliancesEnergy | chimp | Native-C++ | 2374376 | 1.862 | 34.375 | 754.54 | 50.57 | 785.49 | 18.81 | 6.283 |
| AppliancesEnergy | chimp128 | Native-C++ | 1578714 | 2.800 | 22.856 | 659.66 | 34.65 | 961.41 | 6.19 | 7.013 |
| AppliancesEnergy | patas | Native-C++ | 1940455 | 2.278 | 28.093 | 1002.59 | 11.83 | 1669.80 | 16.15 | 4.523 |
| AppliancesEnergy | elf | Native-C++ | 2228973 | 1.983 | 32.270 | 159.94 | 4.99 | 642.32 | 11.61 | 28.419 |
| AppliancesEnergy | alp | Native-C++ | 2695783 | 1.640 | 39.028 | 188.28 | 5.68 | 4432.04 | 1258.31 | 24.529 |
| AppliancesEnergy | fpzip | Native-C++ | 2428024 | 1.821 | 35.152 | 203.58 | 2.06 | 123.16 | 2.86 | 22.149 |
| AppliancesEnergy | zstd | Native-C++ | 1268084 | 3.486 | 18.359 | 288.04 | 9.45 | 1034.37 | 60.15 | 15.720 |
| AppliancesEnergy | lz4 | Native-C++ | 1808973 | 2.444 | 26.189 | 759.13 | 65.36 | 2996.94 | 60.01 | 13.593 |
| AppliancesEnergy | shuffle_zstd | Native-C++ | 1778082 | 2.486 | 25.742 | 247.60 | 16.57 | 999.80 | 44.48 | 17.995 |
| AppliancesEnergy | shuffle_lz4 | Native-C++ | 2279575 | 1.939 | 33.003 | 725.62 | 80.96 | 2645.36 | 81.27 | 6.750 |
| AppliancesEnergy | delta_shuffle_zstd | Native-C++ | 1824554 | 2.423 | 26.415 | 245.84 | 7.46 | 886.36 | 39.56 | 19.172 |
| AppliancesEnergy | Static-CrossColumn-ALP | Native-C++ | 2873687 | 1.538 | 41.604 | 181.10 | 6.63 | 1948.26 | 98.83 | 24.873 |
| AppliancesEnergy | Sample-and-Select | Python-Router | 1237969 | 3.571 | 17.923 | 65.92 | 2.21 | 1017.12 | 47.44 | 70.420 |
| AppliancesEnergy | OfflineTree-Standard-LODO | Python-Router | 1164773 | 3.795 | 16.863 | 186.32 | 6.30 | 1035.89 | 17.39 | 24.090 |
| AppliancesEnergy | AdaEdge-inspired UCB | Python-Router | 1810124 | 2.442 | 26.206 | 172.25 | 8.87 | 1136.04 | 54.88 | 27.721 |
| AppliancesEnergy | AdaEdge-inspired UCB-1Mbps | Python-Router | 1835724 | 2.408 | 26.577 | 169.72 | 14.70 | 1143.79 | 97.78 | 32.888 |
| AppliancesEnergy | AdaEdge-inspired UCB-100Mbps | Python-Router | 1791245 | 2.468 | 25.933 | 181.32 | 6.62 | 1192.62 | 23.42 | 25.706 |
| AppliancesEnergy | M2S-CR | Native-C++ | 1420208 | 3.113 | 20.561 | 449.20 | 16.82 | 989.79 | 16.91 | 9.964 |
| AppliancesEnergy | M2S-E2E-1Mbps | Native-C++ | 1420208 | 3.113 | 20.561 | 452.25 | 19.08 | 1005.38 | 65.90 | 10.201 |
| AppliancesEnergy | M2S-E2E-10Mbps | Native-C++ | 1418962 | 3.115 | 20.543 | 452.14 | 13.23 | 982.77 | 4.84 | 10.010 |
| AppliancesEnergy | M2S-E2E-100Mbps | Native-C++ | 1436276 | 3.078 | 20.794 | 448.71 | 39.76 | 953.21 | 107.99 | 16.429 |
| AirQualityUCI | gorilla | Native-C++ | 465492 | 2.091 | 30.614 | 1274.83 | 34.25 | 1214.01 | 28.43 | 0.803 |
| AirQualityUCI | chimp | Native-C++ | 424372 | 2.293 | 27.910 | 615.54 | 13.66 | 769.07 | 14.78 | 1.714 |
| AirQualityUCI | chimp128 | Native-C++ | 378005 | 2.574 | 24.860 | 609.89 | 38.65 | 939.10 | 29.73 | 1.644 |
| AirQualityUCI | patas | Native-C++ | 410720 | 2.369 | 27.012 | 937.66 | 34.63 | 1980.67 | 30.11 | 1.109 |
| AirQualityUCI | elf | Native-C++ | 217550 | 4.473 | 14.308 | 203.99 | 5.58 | 718.71 | 26.44 | 5.309 |
| AirQualityUCI | alp | Native-C++ | 187953 | 5.178 | 12.361 | 217.06 | 0.55 | 6985.49 | 800.95 | 4.539 |
| AirQualityUCI | fpzip | Native-C++ | 696808 | 1.397 | 45.827 | 164.28 | 3.24 | 101.65 | 1.32 | 6.262 |
| AirQualityUCI | zstd | Native-C++ | 242544 | 4.012 | 15.951 | 312.25 | 12.83 | 876.29 | 72.41 | 3.137 |
| AirQualityUCI | lz4 | Native-C++ | 398634 | 2.441 | 26.217 | 689.84 | 60.25 | 3130.45 | 114.12 | 1.490 |
| AirQualityUCI | shuffle_zstd | Native-C++ | 235819 | 4.127 | 15.509 | 419.63 | 20.04 | 1497.05 | 114.49 | 2.681 |
| AirQualityUCI | shuffle_lz4 | Native-C++ | 305445 | 3.186 | 20.088 | 1050.35 | 39.40 | 4615.11 | 382.09 | 0.970 |
| AirQualityUCI | delta_shuffle_zstd | Native-C++ | 257405 | 3.781 | 16.929 | 368.38 | 23.89 | 1196.42 | 37.86 | 2.783 |
| AirQualityUCI | Static-CrossColumn-ALP | Native-C++ | 162439 | 5.991 | 10.683 | 281.44 | 5.87 | 3293.50 | 75.48 | 3.597 |
| AirQualityUCI | Sample-and-Select | Python-Router | 170150 | 5.719 | 11.190 | 86.53 | 1.60 | 1300.91 | 12.73 | 11.364 |
| AirQualityUCI | OfflineTree-Standard-LODO | Python-Router | 166618 | 5.840 | 10.958 | 147.87 | 2.30 | 2725.92 | 150.85 | 6.737 |
| AirQualityUCI | AdaEdge-inspired UCB | Python-Router | 212827 | 4.572 | 13.997 | 169.26 | 6.49 | 1785.05 | 59.62 | 6.032 |
| AirQualityUCI | AdaEdge-inspired UCB-1Mbps | Python-Router | 212851 | 4.572 | 13.999 | 180.39 | 7.01 | 1817.46 | 170.54 | 5.774 |
| AirQualityUCI | AdaEdge-inspired UCB-100Mbps | Python-Router | 219302 | 4.437 | 14.423 | 211.92 | 17.21 | 2032.45 | 64.40 | 4.921 |
| AirQualityUCI | M2S-CR | Native-C++ | 166471 | 5.846 | 10.948 | 231.06 | 12.64 | 3275.08 | 341.20 | 4.626 |
| AirQualityUCI | M2S-E2E-1Mbps | Native-C++ | 166471 | 5.846 | 10.948 | 233.28 | 1.19 | 3395.14 | 61.12 | 4.981 |
| AirQualityUCI | M2S-E2E-10Mbps | Native-C++ | 166471 | 5.846 | 10.948 | 224.21 | 20.47 | 3494.11 | 77.12 | 4.764 |
| AirQualityUCI | M2S-E2E-100Mbps | Native-C++ | 171333 | 5.680 | 11.268 | 293.34 | 10.23 | 4241.06 | 74.64 | 3.463 |
| BeijingAirQuality | gorilla | Native-C++ | 1372572 | 2.248 | 28.469 | 1222.58 | 81.59 | 1104.62 | 80.87 | 2.613 |
| BeijingAirQuality | chimp | Native-C++ | 1194016 | 2.584 | 24.765 | 693.15 | 21.26 | 814.86 | 28.48 | 4.805 |
| BeijingAirQuality | chimp128 | Native-C++ | 980125 | 3.148 | 20.329 | 650.25 | 3.23 | 993.10 | 27.06 | 4.885 |
| BeijingAirQuality | patas | Native-C++ | 1114220 | 2.769 | 23.110 | 1026.61 | 34.73 | 1898.75 | 116.70 | 3.379 |
| BeijingAirQuality | elf | Native-C++ | 568839 | 5.424 | 11.798 | 227.14 | 5.65 | 714.45 | 51.37 | 14.161 |
| BeijingAirQuality | alp | Native-C++ | 516170 | 5.978 | 10.706 | 199.09 | 11.78 | 5576.54 | 836.79 | 16.851 |
| BeijingAirQuality | fpzip | Native-C++ | 2027445 | 1.522 | 42.052 | 173.14 | 10.40 | 108.99 | 6.73 | 18.074 |
| BeijingAirQuality | zstd | Native-C++ | 588487 | 5.243 | 12.206 | 384.70 | 11.00 | 927.72 | 29.52 | 8.071 |
| BeijingAirQuality | lz4 | Native-C++ | 1067588 | 2.890 | 22.143 | 902.99 | 26.51 | 3144.80 | 156.42 | 3.831 |
| BeijingAirQuality | shuffle_zstd | Native-C++ | 538599 | 5.729 | 11.171 | 422.54 | 34.61 | 1272.00 | 29.48 | 7.905 |
| BeijingAirQuality | shuffle_lz4 | Native-C++ | 774825 | 3.982 | 16.071 | 1049.17 | 62.85 | 3699.30 | 134.65 | 3.145 |
| BeijingAirQuality | delta_shuffle_zstd | Native-C++ | 577792 | 5.340 | 11.984 | 412.17 | 25.52 | 1175.20 | 102.74 | 7.818 |
| BeijingAirQuality | Static-CrossColumn-ALP | Native-C++ | 503859 | 6.124 | 10.451 | 226.80 | 6.86 | 2570.46 | 209.93 | 14.561 |
| BeijingAirQuality | Sample-and-Select | Python-Router | 530139 | 5.820 | 10.996 | 72.96 | 4.99 | 809.61 | 12.32 | 44.852 |
| BeijingAirQuality | OfflineTree-Standard-LODO | Python-Router | 417383 | 7.393 | 8.657 | 156.84 | 1.90 | 2006.85 | 148.34 | 20.837 |
| BeijingAirQuality | AdaEdge-inspired UCB | Python-Router | 716669 | 4.306 | 14.865 | 185.09 | 1.87 | 1296.17 | 58.87 | 17.054 |
| BeijingAirQuality | AdaEdge-inspired UCB-1Mbps | Python-Router | 718498 | 4.295 | 14.903 | 174.20 | 5.49 | 1262.03 | 59.01 | 18.244 |
| BeijingAirQuality | AdaEdge-inspired UCB-100Mbps | Python-Router | 732488 | 4.213 | 15.193 | 183.88 | 13.92 | 1271.24 | 87.01 | 18.709 |
| BeijingAirQuality | M2S-CR | Native-C++ | 446279 | 6.914 | 9.256 | 254.43 | 0.90 | 2027.04 | 90.27 | 12.159 |
| BeijingAirQuality | M2S-E2E-1Mbps | Native-C++ | 446279 | 6.914 | 9.256 | 254.32 | 19.13 | 2094.11 | 227.49 | 12.637 |
| BeijingAirQuality | M2S-E2E-10Mbps | Native-C++ | 447999 | 6.888 | 9.292 | 250.77 | 7.56 | 1976.68 | 39.23 | 12.770 |
| BeijingAirQuality | M2S-E2E-100Mbps | Native-C++ | 467012 | 6.607 | 9.686 | 292.90 | 1.31 | 1742.29 | 171.82 | 10.922 |
| JenaClimate | gorilla | Native-C++ | 40110492 | 1.174 | 54.501 | 965.01 | 2.70 | 844.13 | 28.03 | 56.153 |
| JenaClimate | chimp | Native-C++ | 35831453 | 1.315 | 48.686 | 538.64 | 51.72 | 621.48 | 29.03 | 93.211 |
| JenaClimate | chimp128 | Native-C++ | 16235037 | 2.901 | 22.060 | 646.40 | 45.51 | 904.39 | 36.46 | 78.717 |
| JenaClimate | patas | Native-C++ | 18264469 | 2.579 | 24.817 | 990.19 | 52.48 | 1661.10 | 145.55 | 49.024 |
| JenaClimate | elf | Native-C++ | 10557042 | 4.462 | 14.345 | 222.43 | 5.41 | 541.16 | 6.45 | 216.070 |
| JenaClimate | alp | Native-C++ | 8462044 | 5.566 | 11.498 | 281.59 | 10.10 | 4901.76 | 206.73 | 167.614 |
| JenaClimate | fpzip | Native-C++ | 34657239 | 1.359 | 47.091 | 148.70 | 1.27 | 98.41 | 4.45 | 322.012 |
| JenaClimate | zstd | Native-C++ | 14684718 | 3.208 | 19.953 | 267.25 | 4.57 | 939.34 | 8.64 | 178.352 |
| JenaClimate | lz4 | Native-C++ | 22310279 | 2.111 | 30.314 | 706.38 | 23.02 | 2654.82 | 43.57 | 71.066 |
| JenaClimate | shuffle_zstd | Native-C++ | 26229553 | 1.796 | 35.640 | 266.95 | 3.53 | 889.24 | 23.58 | 180.499 |
| JenaClimate | shuffle_lz4 | Native-C++ | 37014978 | 1.273 | 50.295 | 839.45 | 10.71 | 2963.14 | 309.30 | 57.393 |
| JenaClimate | delta_shuffle_zstd | Native-C++ | 25832037 | 1.823 | 35.100 | 285.20 | 13.56 | 823.04 | 15.39 | 176.647 |
| JenaClimate | Static-CrossColumn-ALP | Native-C++ | 6871984 | 6.854 | 9.337 | 380.07 | 14.03 | 3081.62 | 245.48 | 129.019 |
| JenaClimate | Sample-and-Select | Python-Router | 7128158 | 6.608 | 9.685 | 99.10 | 2.69 | 1005.71 | 76.22 | 480.134 |
| JenaClimate | OfflineTree-Standard-LODO | Python-Router | 6348092 | 7.420 | 8.626 | 168.81 | 5.40 | 3126.09 | 82.33 | 283.739 |
| JenaClimate | AdaEdge-inspired UCB | Python-Router | 9964285 | 4.727 | 13.539 | 196.32 | 6.53 | 1668.81 | 79.45 | 262.025 |
| JenaClimate | AdaEdge-inspired UCB-1Mbps | Python-Router | 9970469 | 4.724 | 13.547 | 195.41 | 9.23 | 1593.23 | 118.69 | 257.674 |
| JenaClimate | AdaEdge-inspired UCB-100Mbps | Python-Router | 10099230 | 4.664 | 13.722 | 227.54 | 10.62 | 1629.13 | 70.13 | 216.686 |
| JenaClimate | M2S-CR | Native-C++ | 6358030 | 7.408 | 8.639 | 351.05 | 4.18 | 3091.75 | 166.50 | 139.407 |
| JenaClimate | M2S-E2E-1Mbps | Native-C++ | 6358030 | 7.408 | 8.639 | 344.10 | 3.15 | 3131.80 | 79.22 | 139.546 |
| JenaClimate | M2S-E2E-10Mbps | Native-C++ | 6358030 | 7.408 | 8.639 | 346.10 | 9.99 | 3060.60 | 76.54 | 138.846 |
| JenaClimate | M2S-E2E-100Mbps | Native-C++ | 6573184 | 7.166 | 8.931 | 381.57 | 11.72 | 3197.12 | 638.97 | 127.597 |
| SyntheticDrift | gorilla | Native-C++ | 1919737 | 1.092 | 58.586 | 1157.45 | 121.47 | 828.21 | 40.49 | 2.398 |
| SyntheticDrift | chimp | Native-C++ | 1749527 | 1.199 | 53.391 | 647.37 | 15.61 | 672.86 | 50.74 | 3.355 |
| SyntheticDrift | chimp128 | Native-C++ | 1313317 | 1.597 | 40.079 | 605.05 | 43.76 | 803.82 | 43.93 | 3.619 |
| SyntheticDrift | patas | Native-C++ | 1585811 | 1.322 | 48.395 | 974.57 | 64.66 | 1610.66 | 211.21 | 2.318 |
| SyntheticDrift | elf | Native-C++ | 1270534 | 1.651 | 38.774 | 179.32 | 2.60 | 555.47 | 41.16 | 11.904 |
| SyntheticDrift | alp | Native-C++ | 1135682 | 1.847 | 34.658 | 252.35 | 22.82 | 5946.20 | 1293.33 | 8.971 |
| SyntheticDrift | fpzip | Native-C++ | 1667681 | 1.258 | 50.894 | 161.15 | 4.08 | 94.08 | 2.71 | 13.633 |
| SyntheticDrift | zstd | Native-C++ | 1365958 | 1.535 | 41.686 | 322.68 | 3.88 | 1077.94 | 24.82 | 6.558 |
| SyntheticDrift | lz4 | Native-C++ | 1581119 | 1.326 | 48.252 | 1134.70 | 37.93 | 4370.65 | 458.82 | 1.947 |
| SyntheticDrift | shuffle_zstd | Native-C++ | 1536517 | 1.365 | 46.891 | 354.20 | 31.79 | 1464.41 | 55.93 | 6.095 |
| SyntheticDrift | shuffle_lz4 | Native-C++ | 1783575 | 1.176 | 54.430 | 1336.13 | 114.55 | 5240.78 | 425.26 | 1.665 |
| SyntheticDrift | delta_shuffle_zstd | Native-C++ | 1522260 | 1.378 | 46.456 | 388.05 | 5.18 | 1389.49 | 94.46 | 5.552 |
| SyntheticDrift | Static-CrossColumn-ALP | Native-C++ | 1349889 | 1.554 | 41.195 | 232.38 | 5.13 | 650.81 | 28.72 | 9.787 |
| SyntheticDrift | Sample-and-Select | Python-Router | 1022001 | 2.052 | 31.189 | 89.87 | 0.58 | 1368.13 | 39.85 | 24.829 |
| SyntheticDrift | OfflineTree-Standard-LODO | Python-Router | 993841 | 2.110 | 30.330 | 150.23 | 14.87 | 3247.84 | 425.74 | 14.941 |
| SyntheticDrift | AdaEdge-inspired UCB | Python-Router | 1145453 | 1.831 | 34.956 | 153.66 | 2.92 | 1608.22 | 68.17 | 13.968 |
| SyntheticDrift | AdaEdge-inspired UCB-1Mbps | Python-Router | 1145920 | 1.830 | 34.971 | 158.49 | 7.74 | 1628.52 | 83.50 | 13.572 |
| SyntheticDrift | AdaEdge-inspired UCB-100Mbps | Python-Router | 1261824 | 1.662 | 38.508 | 216.70 | 4.76 | 1654.67 | 90.79 | 10.003 |
| SyntheticDrift | M2S-CR | Native-C++ | 997240 | 2.103 | 30.433 | 206.02 | 12.94 | 2974.41 | 272.37 | 10.704 |
| SyntheticDrift | M2S-E2E-1Mbps | Native-C++ | 997240 | 2.103 | 30.433 | 190.71 | 14.85 | 2834.86 | 751.15 | 12.951 |
| SyntheticDrift | M2S-E2E-10Mbps | Native-C++ | 997240 | 2.103 | 30.433 | 204.06 | 8.99 | 2783.85 | 510.18 | 10.817 |
| SyntheticDrift | M2S-E2E-100Mbps | Native-C++ | 1117628 | 1.876 | 34.107 | 322.19 | 27.17 | 2543.38 | 124.81 | 6.887 |
| ETTh2 | gorilla | Native-C++ | 699143 | 1.395 | 45.868 | 1290.45 | 141.00 | 1019.03 | 8.30 | 0.829 |
| ETTh2 | chimp | Native-C++ | 510983 | 1.909 | 33.524 | 613.60 | 145.75 | 715.18 | 19.06 | 2.085 |
| ETTh2 | chimp128 | Native-C++ | 503443 | 1.938 | 33.029 | 633.91 | 117.79 | 961.50 | 62.96 | 2.037 |
| ETTh2 | patas | Native-C++ | 532696 | 1.831 | 34.948 | 1062.26 | 42.20 | 1542.64 | 83.14 | 0.968 |
| ETTh2 | elf | Native-C++ | 576163 | 1.693 | 37.800 | 218.72 | 1.71 | 803.02 | 72.39 | 4.843 |
| ETTh2 | alp | Native-C++ | 788070 | 1.238 | 51.702 | 310.23 | 19.47 | 5532.89 | 414.46 | 3.779 |
| ETTh2 | fpzip | Native-C++ | 636788 | 1.532 | 41.777 | 177.91 | 6.96 | 114.02 | 3.94 | 5.686 |
| ETTh2 | zstd | Native-C++ | 292177 | 3.339 | 19.169 | 277.63 | 16.86 | 955.58 | 74.86 | 3.635 |
| ETTh2 | lz4 | Native-C++ | 448498 | 2.175 | 29.424 | 685.93 | 21.45 | 2862.55 | 411.43 | 1.567 |
| ETTh2 | shuffle_zstd | Native-C++ | 410632 | 2.376 | 26.940 | 265.17 | 18.36 | 955.74 | 53.16 | 4.005 |
| ETTh2 | shuffle_lz4 | Native-C++ | 540210 | 1.806 | 35.441 | 790.48 | 9.72 | 2401.33 | 48.21 | 1.250 |
| ETTh2 | delta_shuffle_zstd | Native-C++ | 432365 | 2.256 | 28.366 | 242.01 | 9.99 | 852.83 | 72.66 | 4.210 |
| ETTh2 | Static-CrossColumn-ALP | Native-C++ | 841458 | 1.159 | 55.205 | 198.54 | 19.94 | 1403.89 | 93.01 | 5.180 |
| ETTh2 | Sample-and-Select | Python-Router | 388522 | 2.511 | 25.489 | 63.27 | 5.08 | 982.32 | 57.41 | 15.990 |
| ETTh2 | OfflineTree-Standard-LODO | Python-Router | 323139 | 3.019 | 21.200 | 151.57 | 9.14 | 925.20 | 79.92 | 6.506 |
| ETTh2 | AdaEdge-inspired UCB | Python-Router | 498626 | 1.956 | 32.713 | 149.80 | 13.17 | 1158.50 | 77.56 | 6.947 |
| ETTh2 | AdaEdge-inspired UCB-1Mbps | Python-Router | 507786 | 1.921 | 33.314 | 154.71 | 13.40 | 1149.60 | 65.07 | 6.800 |
| ETTh2 | AdaEdge-inspired UCB-100Mbps | Python-Router | 497846 | 1.959 | 32.662 | 167.91 | 14.37 | 1156.92 | 58.40 | 6.328 |
| ETTh2 | M2S-CR | Native-C++ | 309693 | 3.150 | 20.318 | 230.69 | 20.57 | 976.80 | 40.51 | 4.496 |
| ETTh2 | M2S-E2E-1Mbps | Native-C++ | 309693 | 3.150 | 20.318 | 225.77 | 3.77 | 996.29 | 61.73 | 4.522 |
| ETTh2 | M2S-E2E-10Mbps | Native-C++ | 309897 | 3.148 | 20.331 | 223.77 | 10.25 | 964.66 | 23.24 | 5.896 |
| ETTh2 | M2S-E2E-100Mbps | Native-C++ | 301518 | 3.235 | 19.781 | 249.17 | 7.07 | 939.69 | 133.58 | 4.134 |
| ETTm2 | gorilla | Native-C++ | 2353900 | 1.658 | 38.608 | 1507.04 | 132.04 | 1130.85 | 78.39 | 3.126 |
| ETTm2 | chimp | Native-C++ | 1721373 | 2.267 | 28.233 | 689.32 | 31.32 | 783.73 | 35.68 | 5.902 |
| ETTm2 | chimp128 | Native-C++ | 1758678 | 2.219 | 28.845 | 673.96 | 39.51 | 1017.85 | 102.22 | 6.352 |
| ETTm2 | patas | Native-C++ | 1929611 | 2.022 | 31.649 | 991.96 | 54.18 | 1554.06 | 53.11 | 4.023 |
| ETTm2 | elf | Native-C++ | 1933317 | 2.018 | 31.709 | 241.70 | 30.60 | 867.40 | 76.85 | 17.339 |
| ETTm2 | alp | Native-C++ | 3054479 | 1.277 | 50.098 | 310.79 | 33.75 | 4896.20 | 997.22 | 12.795 |
| ETTm2 | fpzip | Native-C++ | 2151081 | 1.814 | 35.281 | 196.80 | 3.41 | 126.24 | 1.89 | 20.232 |
| ETTm2 | zstd | Native-C++ | 984613 | 3.963 | 16.149 | 333.57 | 13.51 | 1067.15 | 121.19 | 12.633 |
| ETTm2 | lz4 | Native-C++ | 1548997 | 2.519 | 25.406 | 772.33 | 38.71 | 2903.36 | 194.45 | 5.489 |
| ETTm2 | shuffle_zstd | Native-C++ | 1423667 | 2.741 | 23.350 | 295.26 | 29.26 | 976.07 | 166.53 | 13.707 |
| ETTm2 | shuffle_lz4 | Native-C++ | 1894804 | 2.059 | 31.078 | 759.69 | 86.94 | 2383.05 | 349.76 | 5.495 |
| ETTm2 | delta_shuffle_zstd | Native-C++ | 1450788 | 2.690 | 23.795 | 276.05 | 25.62 | 844.61 | 56.05 | 14.955 |
| ETTm2 | Static-CrossColumn-ALP | Native-C++ | 3475799 | 1.123 | 57.008 | 191.38 | 12.27 | 943.46 | 61.40 | 21.526 |
| ETTm2 | Sample-and-Select | Python-Router | 1292776 | 3.018 | 21.203 | 66.98 | 1.42 | 1111.57 | 82.71 | 60.596 |
| ETTm2 | OfflineTree-Standard-LODO | Python-Router | 1065222 | 3.663 | 17.471 | 165.34 | 8.90 | 1050.10 | 20.12 | 25.992 |
| ETTm2 | AdaEdge-inspired UCB | Python-Router | 1722095 | 2.266 | 28.245 | 170.85 | 10.29 | 1181.46 | 87.83 | 28.120 |
| ETTm2 | AdaEdge-inspired UCB-1Mbps | Python-Router | 1724917 | 2.262 | 28.291 | 165.50 | 15.76 | 1256.36 | 78.63 | 25.762 |
| ETTm2 | AdaEdge-inspired UCB-100Mbps | Python-Router | 1724862 | 2.262 | 28.290 | 187.53 | 18.64 | 1195.58 | 45.54 | 22.643 |
| ETTm2 | M2S-CR | Native-C++ | 1058289 | 3.687 | 17.358 | 264.69 | 22.77 | 1086.13 | 42.18 | 15.301 |
| ETTm2 | M2S-E2E-1Mbps | Native-C++ | 1058289 | 3.687 | 17.358 | 272.68 | 0.95 | 1040.77 | 60.50 | 15.080 |
| ETTm2 | M2S-E2E-10Mbps | Native-C++ | 1058289 | 3.687 | 17.358 | 260.25 | 11.90 | 1045.20 | 99.67 | 17.317 |
| ETTm2 | M2S-E2E-100Mbps | Native-C++ | 1030373 | 3.787 | 16.900 | 298.59 | 16.92 | 1043.07 | 54.07 | 13.864 |
| Weather | gorilla | Native-C++ | 6499894 | 1.362 | 46.989 | 1360.00 | 127.13 | 1013.34 | 22.85 | 7.233 |
| Weather | chimp | Native-C++ | 5800033 | 1.526 | 41.930 | 672.62 | 70.49 | 734.61 | 37.43 | 13.714 |
| Weather | chimp128 | Native-C++ | 2933196 | 3.018 | 21.205 | 699.18 | 16.91 | 1013.95 | 49.11 | 13.518 |
| Weather | patas | Native-C++ | 3377609 | 2.621 | 24.418 | 1036.16 | 124.79 | 2044.59 | 59.10 | 9.293 |
| Weather | elf | Native-C++ | 1879940 | 4.709 | 13.591 | 247.90 | 8.35 | 643.54 | 27.71 | 36.408 |
| Weather | alp | Native-C++ | 1658536 | 5.338 | 11.990 | 262.02 | 8.24 | 6101.26 | 281.67 | 34.498 |
| Weather | fpzip | Native-C++ | 5638183 | 1.570 | 40.760 | 180.60 | 4.39 | 116.75 | 2.97 | 49.525 |
| Weather | zstd | Native-C++ | 2481020 | 3.568 | 17.936 | 304.08 | 13.12 | 1150.01 | 41.92 | 29.862 |
| Weather | lz4 | Native-C++ | 3689070 | 2.400 | 26.669 | 803.50 | 11.31 | 3426.02 | 152.04 | 11.078 |
| Weather | shuffle_zstd | Native-C++ | 4219392 | 2.098 | 30.503 | 298.89 | 11.00 | 1018.37 | 53.08 | 30.552 |
| Weather | shuffle_lz4 | Native-C++ | 5862037 | 1.510 | 42.378 | 1122.44 | 86.58 | 4321.33 | 237.14 | 8.536 |
| Weather | delta_shuffle_zstd | Native-C++ | 4188468 | 2.114 | 30.279 | 301.54 | 15.89 | 941.57 | 17.62 | 31.301 |
| Weather | Static-CrossColumn-ALP | Native-C++ | 1303401 | 6.792 | 9.423 | 333.73 | 10.72 | 3685.57 | 155.86 | 27.834 |
| Weather | Sample-and-Select | Python-Router | 1315862 | 6.728 | 9.513 | 101.39 | 4.35 | 1149.26 | 34.69 | 91.434 |
| Weather | OfflineTree-Standard-LODO | Python-Router | 1202443 | 7.362 | 8.693 | 181.04 | 12.78 | 2880.53 | 210.22 | 52.649 |
| Weather | AdaEdge-inspired UCB | Python-Router | 1871650 | 4.730 | 13.531 | 202.24 | 10.79 | 1812.30 | 68.55 | 45.812 |
| Weather | AdaEdge-inspired UCB-1Mbps | Python-Router | 1870069 | 4.734 | 13.519 | 207.70 | 3.22 | 1945.92 | 33.29 | 48.702 |
| Weather | AdaEdge-inspired UCB-100Mbps | Python-Router | 1946699 | 4.548 | 14.073 | 236.39 | 16.43 | 1866.69 | 62.10 | 40.256 |
| Weather | M2S-CR | Native-C++ | 1215496 | 7.283 | 8.787 | 341.78 | 7.95 | 3730.47 | 223.28 | 26.448 |
| Weather | M2S-E2E-1Mbps | Native-C++ | 1215496 | 7.283 | 8.787 | 337.00 | 17.38 | 3630.74 | 237.49 | 27.674 |
| Weather | M2S-E2E-10Mbps | Native-C++ | 1215496 | 7.283 | 8.787 | 337.53 | 13.43 | 3734.12 | 156.75 | 27.467 |
| Weather | M2S-E2E-100Mbps | Native-C++ | 1319890 | 6.707 | 9.542 | 378.41 | 25.98 | 4103.91 | 564.87 | 24.240 |
| ExchangeRate | gorilla | Native-C++ | 372574 | 1.303 | 49.100 | 1281.65 | 48.95 | 1062.74 | 21.18 | 0.427 |
| ExchangeRate | chimp | Native-C++ | 350562 | 1.385 | 46.200 | 668.33 | 40.17 | 725.16 | 7.73 | 0.898 |
| ExchangeRate | chimp128 | Native-C++ | 315362 | 1.540 | 41.561 | 492.60 | 48.15 | 705.76 | 29.79 | 1.083 |
| ExchangeRate | patas | Native-C++ | 408305 | 1.189 | 53.809 | 1051.37 | 14.29 | 1485.28 | 18.50 | 0.498 |
| ExchangeRate | elf | Native-C++ | 139710 | 3.476 | 18.412 | 223.50 | 4.94 | 610.56 | 98.65 | 2.208 |
| ExchangeRate | alp | Native-C++ | 139582 | 3.479 | 18.395 | 175.69 | 10.02 | 7119.66 | 1214.31 | 3.610 |
| ExchangeRate | fpzip | Native-C++ | 332643 | 1.460 | 43.838 | 158.35 | 10.18 | 105.39 | 6.00 | 3.654 |
| ExchangeRate | zstd | Native-C++ | 327750 | 1.482 | 43.193 | 172.26 | 3.55 | 939.64 | 52.78 | 2.989 |
| ExchangeRate | lz4 | Native-C++ | 372822 | 1.303 | 49.133 | 771.21 | 66.67 | 3943.80 | 287.60 | 0.656 |
| ExchangeRate | shuffle_zstd | Native-C++ | 367598 | 1.321 | 48.445 | 482.53 | 77.80 | 2915.41 | 115.95 | 1.319 |
| ExchangeRate | shuffle_lz4 | Native-C++ | 376083 | 1.291 | 49.563 | 1342.04 | 145.11 | 5143.21 | 556.65 | 0.399 |
| ExchangeRate | delta_shuffle_zstd | Native-C++ | 368240 | 1.319 | 48.529 | 322.62 | 18.36 | 1253.28 | 28.94 | 1.573 |
| ExchangeRate | Static-CrossColumn-ALP | Native-C++ | 124272 | 3.908 | 16.377 | 224.28 | 17.15 | 4196.00 | 87.21 | 2.355 |
| ExchangeRate | Sample-and-Select | Python-Router | 130465 | 3.722 | 17.194 | 64.73 | 1.49 | 787.06 | 13.87 | 7.790 |
| ExchangeRate | OfflineTree-Standard-LODO | Python-Router | 132169 | 3.674 | 17.418 | 117.72 | 8.39 | 3635.11 | 243.60 | 4.494 |
| ExchangeRate | AdaEdge-inspired UCB | Python-Router | 229002 | 2.121 | 30.179 | 157.39 | 4.88 | 1373.26 | 38.82 | 3.594 |
| ExchangeRate | AdaEdge-inspired UCB-1Mbps | Python-Router | 226329 | 2.146 | 29.827 | 139.45 | 14.75 | 1376.09 | 17.56 | 4.276 |
| ExchangeRate | AdaEdge-inspired UCB-100Mbps | Python-Router | 229363 | 2.117 | 30.227 | 172.58 | 8.53 | 1339.64 | 24.85 | 3.206 |
| ExchangeRate | M2S-CR | Native-C++ | 134293 | 3.616 | 17.698 | 177.20 | 3.53 | 4752.48 | 403.17 | 2.874 |
| ExchangeRate | M2S-E2E-1Mbps | Native-C++ | 134293 | 3.616 | 17.698 | 169.40 | 13.06 | 4417.89 | 381.85 | 2.907 |
| ExchangeRate | M2S-E2E-10Mbps | Native-C++ | 135210 | 3.592 | 17.819 | 179.91 | 14.83 | 4710.48 | 303.34 | 3.257 |
| ExchangeRate | M2S-E2E-100Mbps | Native-C++ | 139967 | 3.470 | 18.446 | 181.33 | 15.06 | 4699.09 | 853.00 | 2.846 |
| NationalIllness | gorilla | Native-C++ | 26842 | 2.015 | 31.756 | 749.04 | 64.26 | 938.92 | 17.40 | 0.080 |
| NationalIllness | chimp | Native-C++ | 26818 | 2.017 | 31.728 | 530.40 | 13.45 | 706.95 | 37.36 | 0.114 |
| NationalIllness | chimp128 | Native-C++ | 30923 | 1.749 | 36.584 | 473.39 | 51.96 | 743.52 | 49.10 | 0.120 |
| NationalIllness | patas | Native-C++ | 34511 | 1.568 | 40.829 | 716.83 | 81.71 | 1288.64 | 191.57 | 0.112 |
| NationalIllness | elf | Native-C++ | 22911 | 2.361 | 27.106 | 162.72 | 2.04 | 637.50 | 63.28 | 0.352 |
| NationalIllness | alp | Native-C++ | 21596 | 2.505 | 25.550 | 164.41 | 3.56 | 2764.51 | 141.06 | 0.335 |
| NationalIllness | fpzip | Native-C++ | 43927 | 1.231 | 51.969 | 145.30 | 2.55 | 91.63 | 3.17 | 0.407 |
| NationalIllness | zstd | Native-C++ | 26014 | 2.079 | 30.777 | 196.90 | 4.73 | 791.70 | 20.00 | 0.286 |
| NationalIllness | lz4 | Native-C++ | 36171 | 1.496 | 42.793 | 653.46 | 17.06 | 2049.79 | 145.41 | 0.104 |
| NationalIllness | shuffle_zstd | Native-C++ | 24429 | 2.214 | 28.902 | 378.35 | 17.45 | 1449.56 | 255.21 | 0.171 |
| NationalIllness | shuffle_lz4 | Native-C++ | 25473 | 2.124 | 30.137 | 958.64 | 232.86 | 2935.85 | 503.65 | 0.062 |
| NationalIllness | delta_shuffle_zstd | Native-C++ | 24375 | 2.219 | 28.838 | 330.35 | 3.43 | 944.88 | 33.65 | 0.178 |
| NationalIllness | Static-CrossColumn-ALP | Native-C++ | 20528 | 2.635 | 24.286 | 180.69 | 11.00 | 2340.20 | 245.21 | 0.319 |
| NationalIllness | Sample-and-Select | Python-Router | 22369 | 2.418 | 26.464 | 88.31 | 6.91 | 1242.59 | 11.08 | 0.709 |
| NationalIllness | OfflineTree-Standard-LODO | Python-Router | 22240 | 2.432 | 26.312 | 119.93 | 11.43 | 1745.31 | 129.12 | 0.533 |
| NationalIllness | AdaEdge-inspired UCB | Python-Router | 23695 | 2.283 | 28.033 | 132.41 | 19.84 | 1377.40 | 120.31 | 0.528 |
| NationalIllness | AdaEdge-inspired UCB-1Mbps | Python-Router | 23695 | 2.283 | 28.033 | 137.69 | 12.81 | 1444.64 | 115.50 | 0.629 |
| NationalIllness | AdaEdge-inspired UCB-100Mbps | Python-Router | 23435 | 2.308 | 27.726 | 169.73 | 25.42 | 1268.13 | 196.57 | 0.426 |
| NationalIllness | M2S-CR | Native-C++ | 22240 | 2.432 | 26.312 | 168.30 | 34.78 | 1806.21 | 754.25 | 0.628 |
| NationalIllness | M2S-E2E-1Mbps | Native-C++ | 22240 | 2.432 | 26.312 | 170.96 | 11.64 | 1828.56 | 289.34 | 0.330 |
| NationalIllness | M2S-E2E-10Mbps | Native-C++ | 22240 | 2.432 | 26.312 | 172.11 | 15.82 | 1828.74 | 96.64 | 0.413 |
| NationalIllness | M2S-E2E-100Mbps | Native-C++ | 21690 | 2.494 | 25.661 | 244.24 | 11.02 | 1688.28 | 175.81 | 0.233 |
| Electricity | gorilla | Native-C++ | 14753852 | 4.578 | 13.979 | 1337.67 | 88.58 | 1289.82 | 29.81 | 51.287 |
| Electricity | chimp | Native-C++ | 19184574 | 3.521 | 18.177 | 645.40 | 5.88 | 771.73 | 17.85 | 105.303 |
| Electricity | chimp128 | Native-C++ | 26554282 | 2.544 | 25.159 | 698.42 | 29.68 | 897.57 | 2.57 | 100.570 |
| Electricity | patas | Native-C++ | 27056967 | 2.497 | 25.636 | 1004.28 | 35.08 | 1735.78 | 80.85 | 67.863 |
| Electricity | elf | Native-C++ | 16174381 | 4.176 | 15.325 | 187.82 | 6.59 | 783.53 | 33.27 | 361.813 |
| Electricity | alp | Native-C++ | 11298772 | 5.978 | 10.705 | 272.63 | 4.61 | 4377.28 | 211.13 | 248.915 |
| Electricity | fpzip | Native-C++ | 53173708 | 1.270 | 50.380 | 150.38 | 4.20 | 93.89 | 0.93 | 461.945 |
| Electricity | zstd | Native-C++ | 15994459 | 4.223 | 15.154 | 350.46 | 1.19 | 803.62 | 17.27 | 194.227 |
| Electricity | lz4 | Native-C++ | 28549121 | 2.366 | 27.049 | 794.64 | 37.77 | 2627.56 | 142.55 | 92.919 |
| Electricity | shuffle_zstd | Native-C++ | 12120824 | 5.573 | 11.484 | 529.44 | 33.22 | 1415.77 | 53.69 | 133.020 |
| Electricity | shuffle_lz4 | Native-C++ | 16227830 | 4.163 | 15.375 | 1371.13 | 57.01 | 3846.82 | 183.98 | 51.948 |
| Electricity | delta_shuffle_zstd | Native-C++ | 13370583 | 5.052 | 12.668 | 455.06 | 13.63 | 1115.74 | 20.71 | 150.426 |
| Electricity | Static-CrossColumn-ALP | Native-C++ | 10684881 | 6.322 | 10.124 | 365.17 | 11.79 | 3061.65 | 95.23 | 186.683 |
| Electricity | Sample-and-Select | Python-Router | 11893846 | 5.679 | 11.269 | 112.61 | 2.44 | 1742.92 | 228.10 | 611.635 |
| Electricity | OfflineTree-Standard-LODO | Python-Router | 10774079 | 6.270 | 10.208 | 153.54 | 2.61 | 3161.41 | 79.73 | 458.697 |
| Electricity | AdaEdge-inspired UCB | Python-Router | 13336009 | 5.065 | 12.635 | 184.77 | 4.33 | 1888.58 | 136.26 | 376.860 |
| Electricity | AdaEdge-inspired UCB-1Mbps | Python-Router | 13329764 | 5.068 | 12.629 | 186.35 | 3.34 | 1944.34 | 87.79 | 370.901 |
| Electricity | AdaEdge-inspired UCB-100Mbps | Python-Router | 13483634 | 5.010 | 12.775 | 224.41 | 7.26 | 1782.59 | 281.58 | 304.460 |
| Electricity | M2S-CR | Native-C++ | 10712283 | 6.306 | 10.150 | 238.87 | 3.25 | 3062.09 | 260.28 | 293.804 |
| Electricity | M2S-E2E-1Mbps | Native-C++ | 10712283 | 6.306 | 10.150 | 240.21 | 11.91 | 3160.06 | 135.86 | 292.868 |
| Electricity | M2S-E2E-10Mbps | Native-C++ | 10711216 | 6.306 | 10.149 | 238.34 | 8.76 | 3069.92 | 201.88 | 290.270 |
| Electricity | M2S-E2E-100Mbps | Native-C++ | 10857753 | 6.221 | 10.287 | 301.58 | 5.61 | 3623.78 | 71.14 | 230.313 |
| Traffic | gorilla | Native-C++ | 110509646 | 1.095 | 58.459 | 954.62 | 46.19 | 805.56 | 26.23 | 140.609 |
| Traffic | chimp | Native-C++ | 105857642 | 1.143 | 55.998 | 576.69 | 33.31 | 644.64 | 24.24 | 217.635 |
| Traffic | chimp128 | Native-C++ | 83010065 | 1.457 | 43.912 | 434.24 | 12.16 | 632.90 | 19.66 | 297.079 |
| Traffic | patas | Native-C++ | 103137853 | 1.173 | 54.560 | 702.85 | 71.32 | 1248.74 | 21.09 | 189.180 |
| Traffic | elf | Native-C++ | 34451705 | 3.512 | 18.225 | 188.99 | 7.58 | 490.93 | 29.98 | 672.572 |
| Traffic | alp | Native-C++ | 24869212 | 4.865 | 13.156 | 199.55 | 3.17 | 4168.24 | 1680.20 | 630.635 |
| Traffic | fpzip | Native-C++ | 100378137 | 1.205 | 53.100 | 145.00 | 3.73 | 90.85 | 1.85 | 873.898 |
| Traffic | zstd | Native-C++ | 57565188 | 2.102 | 30.452 | 203.56 | 18.89 | 832.89 | 107.61 | 624.370 |
| Traffic | lz4 | Native-C++ | 70560831 | 1.715 | 37.327 | 520.42 | 10.91 | 2716.92 | 44.96 | 241.270 |
| Traffic | shuffle_zstd | Native-C++ | 101344552 | 1.194 | 53.611 | 277.36 | 15.31 | 2339.40 | 867.25 | 446.075 |
| Traffic | shuffle_lz4 | Native-C++ | 102198386 | 1.184 | 54.063 | 956.90 | 167.94 | 3662.68 | 551.03 | 144.322 |
| Traffic | delta_shuffle_zstd | Native-C++ | 104410333 | 1.159 | 55.233 | 256.92 | 10.95 | 1306.13 | 148.72 | 480.414 |
| Traffic | Static-CrossColumn-ALP | Native-C++ | 20668767 | 5.853 | 10.934 | 335.26 | 10.32 | 2244.89 | 627.23 | 365.924 |
| Traffic | Sample-and-Select | Python-Router | 21803443 | 5.549 | 11.534 | 111.08 | 10.38 | 1412.27 | 212.50 | 1174.124 |
| Traffic | OfflineTree-Standard-LODO | Python-Router | 20776309 | 5.823 | 10.991 | 140.87 | 15.05 | 2043.61 | 153.74 | 924.154 |
| Traffic | AdaEdge-inspired UCB | Python-Router | 25893779 | 4.672 | 13.698 | 145.80 | 9.15 | 1582.58 | 18.71 | 860.482 |
| Traffic | AdaEdge-inspired UCB-1Mbps | Python-Router | 25872679 | 4.676 | 13.687 | 151.40 | 3.30 | 1834.26 | 218.33 | 847.593 |
| Traffic | AdaEdge-inspired UCB-100Mbps | Python-Router | 27736574 | 4.362 | 14.673 | 191.18 | 6.62 | 2405.45 | 481.45 | 654.660 |
| Traffic | M2S-CR | Native-C++ | 20432091 | 5.921 | 10.809 | 193.86 | 10.12 | 2262.58 | 159.76 | 654.945 |
| Traffic | M2S-E2E-1Mbps | Native-C++ | 20434628 | 5.921 | 10.810 | 187.76 | 6.19 | 2272.49 | 62.96 | 653.466 |
| Traffic | M2S-E2E-10Mbps | Native-C++ | 20415653 | 5.926 | 10.800 | 192.85 | 6.68 | 2254.98 | 210.27 | 658.077 |
| Traffic | M2S-E2E-100Mbps | Native-C++ | 22268137 | 5.433 | 11.780 | 250.44 | 5.07 | 3442.81 | 247.33 | 491.995 |
| ElectricityLD | gorilla | Native-C++ | 269959136 | 1.538 | 41.616 | 1199.54 | 18.19 | 1033.72 | 31.82 | 364.787 |
| ElectricityLD | chimp | Native-C++ | 259965704 | 1.597 | 40.076 | 740.89 | 15.72 | 778.24 | 36.79 | 571.346 |
| ElectricityLD | chimp128 | Native-C++ | 134719446 | 3.082 | 20.768 | 736.61 | 25.47 | 1059.64 | 39.58 | 581.593 |
| ElectricityLD | patas | Native-C++ | 184397726 | 2.251 | 28.426 | 914.45 | 57.81 | 1541.88 | 301.36 | 486.869 |
| ElectricityLD | elf | Native-C++ | 273685359 | 1.517 | 42.191 | 204.89 | 6.03 | 647.55 | 16.02 | 2045.368 |
| ElectricityLD | alp | Native-C++ | 286817346 | 1.447 | 44.215 | 306.72 | 9.79 | 4132.53 | 290.34 | 1388.352 |
| ElectricityLD | fpzip | Native-C++ | 247122407 | 1.680 | 38.096 | 186.53 | 3.78 | 120.61 | 3.43 | 2268.254 |
| ElectricityLD | zstd | Native-C++ | 95148520 | 4.363 | 14.668 | 366.10 | 19.35 | 1146.93 | 214.81 | 1187.771 |
| ElectricityLD | lz4 | Native-C++ | 146193791 | 2.840 | 22.537 | 835.28 | 13.03 | 2732.81 | 843.63 | 523.419 |
| ElectricityLD | shuffle_zstd | Native-C++ | 246075575 | 1.687 | 37.935 | 312.92 | 5.85 | 1077.64 | 47.86 | 1363.436 |
| ElectricityLD | shuffle_lz4 | Native-C++ | 273948515 | 1.515 | 42.231 | 1031.90 | 76.64 | 3320.94 | 405.28 | 455.982 |
| ElectricityLD | delta_shuffle_zstd | Native-C++ | 246878017 | 1.682 | 38.058 | 306.10 | 4.79 | 874.66 | 80.18 | 1368.567 |
| ElectricityLD | Static-CrossColumn-ALP | Native-C++ | 273660139 | 1.517 | 42.187 | 279.05 | 7.19 | 1668.62 | 28.82 | 1539.278 |
| ElectricityLD | Sample-and-Select | Python-Router | 122153295 | 3.399 | 18.831 | 83.97 | 3.11 | 949.03 | 25.73 | 5059.262 |
| ElectricityLD | OfflineTree-Standard-LODO | Python-Router | 215357056 | 1.928 | 33.199 | 173.23 | 4.95 | 1759.74 | 86.35 | 2473.470 |
| ElectricityLD | AdaEdge-inspired UCB | Python-Router | 174248154 | 2.383 | 26.862 | 187.77 | 5.38 | 1138.96 | 53.82 | 2235.456 |
| ElectricityLD | AdaEdge-inspired UCB-1Mbps | Python-Router | 174226434 | 2.383 | 26.858 | 193.29 | 6.91 | 1161.16 | 82.88 | 2239.910 |
| ElectricityLD | AdaEdge-inspired UCB-100Mbps | Python-Router | 174220319 | 2.383 | 26.858 | 193.88 | 2.17 | 1199.84 | 50.92 | 2171.225 |
| ElectricityLD | M2S-CR | Native-C++ | 95266578 | 4.358 | 14.686 | 301.14 | 9.30 | 1280.68 | 206.62 | 1438.802 |
| ElectricityLD | M2S-E2E-1Mbps | Native-C++ | 95266578 | 4.358 | 14.686 | 291.07 | 7.21 | 1164.87 | 188.30 | 1460.079 |
| ElectricityLD | M2S-E2E-10Mbps | Native-C++ | 95266578 | 4.358 | 14.686 | 290.66 | 8.61 | 1175.35 | 13.20 | 1466.239 |
| ElectricityLD | M2S-E2E-100Mbps | Native-C++ | 102948291 | 4.033 | 15.870 | 371.06 | 9.16 | 1210.07 | 168.97 | 1140.956 |
| UCIHydraulic | gorilla | Native-C++ | 13108256 | 1.373 | 46.626 | 1220.82 | 107.48 | 912.52 | 48.63 | 14.989 |
| UCIHydraulic | chimp | Native-C++ | 12079181 | 1.490 | 42.965 | 634.49 | 41.30 | 690.37 | 6.23 | 29.683 |
| UCIHydraulic | chimp128 | Native-C++ | 5553368 | 3.240 | 19.753 | 641.67 | 43.64 | 906.92 | 47.03 | 29.310 |
| UCIHydraulic | patas | Native-C++ | 7382775 | 2.437 | 26.260 | 909.47 | 113.71 | 1459.97 | 25.30 | 20.843 |
| UCIHydraulic | elf | Native-C++ | 3765679 | 4.778 | 13.394 | 233.87 | 18.08 | 563.18 | 50.89 | 79.326 |
| UCIHydraulic | alp | Native-C++ | 3105999 | 5.793 | 11.048 | 227.36 | 17.42 | 5334.11 | 161.55 | 80.703 |
| UCIHydraulic | fpzip | Native-C++ | 11517966 | 1.562 | 40.969 | 161.61 | 15.29 | 103.97 | 5.78 | 114.218 |
| UCIHydraulic | zstd | Native-C++ | 4433741 | 4.058 | 15.771 | 302.90 | 29.77 | 1102.57 | 119.33 | 61.718 |
| UCIHydraulic | lz4 | Native-C++ | 7292637 | 2.467 | 25.940 | 747.78 | 78.50 | 2932.49 | 164.86 | 26.014 |
| UCIHydraulic | shuffle_zstd | Native-C++ | 10958162 | 1.642 | 38.978 | 239.30 | 16.05 | 966.30 | 81.16 | 77.513 |
| UCIHydraulic | shuffle_lz4 | Native-C++ | 12958080 | 1.389 | 46.092 | 945.19 | 40.19 | 3456.18 | 220.06 | 19.663 |
| UCIHydraulic | delta_shuffle_zstd | Native-C++ | 11334547 | 1.587 | 40.317 | 245.38 | 5.68 | 817.61 | 55.85 | 76.188 |
| UCIHydraulic | Static-CrossColumn-ALP | Native-C++ | 2774320 | 6.485 | 9.868 | 316.62 | 26.52 | 2644.68 | 116.04 | 60.245 |
| UCIHydraulic | Sample-and-Select | Python-Router | 3221954 | 5.584 | 11.460 | 74.46 | 0.64 | 729.84 | 55.38 | 243.090 |
| UCIHydraulic | OfflineTree-Standard-LODO | Python-Router | 2930738 | 6.139 | 10.425 | 129.96 | 0.37 | 2064.66 | 109.43 | 139.372 |
| UCIHydraulic | AdaEdge-inspired UCB | Python-Router | 4817230 | 3.735 | 17.135 | 166.95 | 8.06 | 1248.89 | 150.38 | 111.720 |
| UCIHydraulic | AdaEdge-inspired UCB-1Mbps | Python-Router | 4829978 | 3.725 | 17.180 | 166.78 | 16.99 | 1214.17 | 139.91 | 111.816 |
| UCIHydraulic | AdaEdge-inspired UCB-100Mbps | Python-Router | 5004212 | 3.596 | 17.800 | 186.08 | 8.43 | 1287.23 | 73.95 | 99.222 |
| UCIHydraulic | M2S-CR | Native-C++ | 2811339 | 6.400 | 10.000 | 254.36 | 28.13 | 2224.21 | 146.76 | 76.727 |
| UCIHydraulic | M2S-E2E-1Mbps | Native-C++ | 2809754 | 6.404 | 9.994 | 254.46 | 24.79 | 2220.05 | 129.99 | 76.197 |
| UCIHydraulic | M2S-E2E-10Mbps | Native-C++ | 2809862 | 6.403 | 9.995 | 254.18 | 20.72 | 2134.94 | 261.80 | 73.622 |
| UCIHydraulic | M2S-E2E-100Mbps | Native-C++ | 3040004 | 5.919 | 10.813 | 282.71 | 11.55 | 3065.97 | 248.59 | 68.098 |
| UCIGasDrift | gorilla | Native-C++ | 13759072 | 1.035 | 61.822 | 1131.50 | 63.46 | 795.92 | 12.21 | 13.039 |
| UCIGasDrift | chimp | Native-C++ | 12735235 | 1.118 | 57.222 | 635.84 | 19.77 | 628.09 | 9.30 | 26.075 |
| UCIGasDrift | chimp128 | Native-C++ | 12549725 | 1.135 | 56.388 | 521.77 | 15.73 | 599.69 | 33.42 | 28.894 |
| UCIGasDrift | patas | Native-C++ | 15462198 | 0.921 | 69.474 | 978.93 | 21.54 | 1185.91 | 14.37 | 14.714 |
| UCIGasDrift | elf | Native-C++ | 7608649 | 1.872 | 34.187 | 167.15 | 3.02 | 478.97 | 23.03 | 88.530 |
| UCIGasDrift | alp | Native-C++ | 6145686 | 2.318 | 27.614 | 196.48 | 7.79 | 4761.71 | 655.06 | 74.249 |
| UCIGasDrift | fpzip | Native-C++ | 11980486 | 1.189 | 53.830 | 134.43 | 1.55 | 80.60 | 3.99 | 108.393 |
| UCIGasDrift | zstd | Native-C++ | 13137411 | 1.084 | 59.029 | 196.15 | 5.07 | 863.61 | 31.29 | 74.325 |
| UCIGasDrift | lz4 | Native-C++ | 14060198 | 1.013 | 63.175 | 1559.10 | 113.68 | 4539.33 | 434.21 | 9.858 |
| UCIGasDrift | shuffle_zstd | Native-C++ | 12363051 | 1.152 | 55.549 | 385.02 | 21.24 | 2896.81 | 291.77 | 38.858 |
| UCIGasDrift | shuffle_lz4 | Native-C++ | 12557408 | 1.134 | 56.423 | 1206.98 | 67.28 | 4077.96 | 299.44 | 12.040 |
| UCIGasDrift | delta_shuffle_zstd | Native-C++ | 12615155 | 1.129 | 56.682 | 323.73 | 9.46 | 2016.21 | 22.43 | 44.818 |
| UCIGasDrift | Static-CrossColumn-ALP | Native-C++ | 5388155 | 2.644 | 24.210 | 286.93 | 10.03 | 2910.00 | 247.74 | 51.091 |
| UCIGasDrift | Sample-and-Select | Python-Router | 5442157 | 2.617 | 24.453 | 126.63 | 10.10 | 2062.94 | 118.09 | 121.687 |
| UCIGasDrift | OfflineTree-Standard-LODO | Python-Router | 5319346 | 2.678 | 23.901 | 143.72 | 9.65 | 3247.01 | 370.74 | 102.568 |
| UCIGasDrift | AdaEdge-inspired UCB | Python-Router | 5679543 | 2.508 | 25.519 | 148.24 | 13.92 | 2718.41 | 104.23 | 103.202 |
| UCIGasDrift | AdaEdge-inspired UCB-1Mbps | Python-Router | 5676509 | 2.509 | 25.506 | 146.04 | 8.46 | 2667.14 | 279.51 | 100.643 |
| UCIGasDrift | AdaEdge-inspired UCB-100Mbps | Python-Router | 5707678 | 2.496 | 25.646 | 204.36 | 13.78 | 2794.70 | 137.15 | 74.392 |
| UCIGasDrift | M2S-CR | Native-C++ | 5373269 | 2.651 | 24.143 | 235.04 | 5.78 | 3209.20 | 141.85 | 62.154 |
| UCIGasDrift | M2S-E2E-1Mbps | Native-C++ | 5373269 | 2.651 | 24.143 | 230.66 | 6.10 | 3186.69 | 45.76 | 62.927 |
| UCIGasDrift | M2S-E2E-10Mbps | Native-C++ | 5373269 | 2.651 | 24.143 | 234.59 | 9.38 | 3373.89 | 199.95 | 63.455 |
| UCIGasDrift | M2S-E2E-100Mbps | Native-C++ | 5593249 | 2.547 | 25.131 | 321.53 | 17.26 | 3399.52 | 1579.95 | 46.506 |
| UCIHARInertial | gorilla | Native-C++ | 47255719 | 1.004 | 63.727 | 1009.49 | 41.01 | 811.61 | 47.31 | 49.500 |
| UCIHARInertial | chimp | Native-C++ | 42619719 | 1.114 | 57.476 | 565.07 | 39.09 | 617.65 | 13.09 | 88.446 |
| UCIHARInertial | chimp128 | Native-C++ | 42614543 | 1.114 | 57.469 | 500.20 | 5.22 | 609.51 | 22.89 | 96.015 |
| UCIHARInertial | patas | Native-C++ | 52666684 | 0.901 | 71.025 | 920.10 | 7.36 | 1275.48 | 91.36 | 56.960 |
| UCIHARInertial | elf | Native-C++ | 24450069 | 1.941 | 32.973 | 180.66 | 7.18 | 518.37 | 0.65 | 269.525 |
| UCIHARInertial | alp | Native-C++ | 23351940 | 2.032 | 31.492 | 178.22 | 14.96 | 4560.26 | 169.90 | 277.598 |
| UCIHARInertial | fpzip | Native-C++ | 40657509 | 1.167 | 54.829 | 137.62 | 5.15 | 88.13 | 0.92 | 361.131 |
| UCIHARInertial | zstd | Native-C++ | 45175934 | 1.051 | 60.923 | 403.83 | 9.08 | 1019.34 | 54.26 | 122.331 |
| UCIHARInertial | lz4 | Native-C++ | 47728528 | 0.994 | 64.365 | 1841.53 | 43.58 | 5065.21 | 391.08 | 27.092 |
| UCIHARInertial | shuffle_zstd | Native-C++ | 41951523 | 1.131 | 56.574 | 427.23 | 29.21 | 2759.58 | 169.38 | 112.688 |
| UCIHARInertial | shuffle_lz4 | Native-C++ | 42918400 | 1.106 | 57.878 | 1116.21 | 75.03 | 3738.68 | 333.95 | 45.708 |
| UCIHARInertial | delta_shuffle_zstd | Native-C++ | 43261479 | 1.097 | 58.341 | 341.15 | 9.18 | 2136.42 | 68.26 | 142.316 |
| UCIHARInertial | Static-CrossColumn-ALP | Native-C++ | 22682257 | 2.092 | 30.589 | 218.09 | 7.84 | 1702.89 | 19.66 | 225.342 |
| UCIHARInertial | Sample-and-Select | Python-Router | 23254213 | 2.041 | 31.360 | 62.71 | 4.16 | 615.84 | 30.42 | 823.142 |
| UCIHARInertial | OfflineTree-Standard-LODO | Python-Router | 22636610 | 2.097 | 30.527 | 129.48 | 9.01 | 2393.03 | 84.98 | 395.319 |
| UCIHARInertial | AdaEdge-inspired UCB | Python-Router | 31242311 | 1.519 | 42.132 | 155.67 | 14.67 | 1115.72 | 43.65 | 343.093 |
| UCIHARInertial | AdaEdge-inspired UCB-1Mbps | Python-Router | 31167541 | 1.523 | 42.032 | 144.08 | 8.26 | 1086.23 | 11.01 | 338.161 |
| UCIHARInertial | AdaEdge-inspired UCB-100Mbps | Python-Router | 31757318 | 1.494 | 42.827 | 169.66 | 4.30 | 1110.09 | 17.00 | 299.988 |
| UCIHARInertial | M2S-CR | Native-C++ | 22554991 | 2.104 | 30.417 | 185.48 | 5.07 | 1330.06 | 10.69 | 261.660 |
| UCIHARInertial | M2S-E2E-1Mbps | Native-C++ | 22557106 | 2.104 | 30.420 | 183.53 | 3.88 | 1325.09 | 82.07 | 265.481 |
| UCIHARInertial | M2S-E2E-10Mbps | Native-C++ | 22565274 | 2.103 | 30.431 | 182.60 | 5.85 | 1259.76 | 118.90 | 267.525 |
| UCIHARInertial | M2S-E2E-100Mbps | Native-C++ | 22827252 | 2.079 | 30.784 | 193.47 | 4.99 | 1293.57 | 75.32 | 254.075 |


## Ablations

| Dataset | Method | Path | Bytes | CR | bpv | Encode MB/s | Encode IQR | Decode MB/s | Decode IQR | Encode P95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | M2S-Uni-Router | Native-C++ | 296720 | 3.288 | 19.467 | 263.22 | 28.88 | 1071.22 | 103.25 | 4.632 |
| ETTh1 | M2S-MV-Fixed-ALP | Native-C++ | 861066 | 1.133 | 56.491 | 293.57 | 35.54 | 5996.19 | 199.48 | 3.887 |
| ETTh1 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 477788 | 2.042 | 31.346 | 227.00 | 6.00 | 993.14 | 58.72 | 4.461 |
| ETTh1 | M2S-MV-NoFallback | Native-C++ | 488654 | 1.996 | 32.059 | 173.63 | 7.85 | 1193.03 | 40.91 | 5.953 |
| ETTh1 | M2S-Full-CR | Native-C++ | 296720 | 3.288 | 19.467 | 237.79 | 22.18 | 1134.36 | 69.17 | 4.304 |
| ETTh1 | Static-CrossColumn-ALP | Native-C++ | 861066 | 1.133 | 56.491 | 339.81 | 19.05 | 5606.89 | 308.84 | 2.961 |
| ETTm1 | M2S-Uni-Router | Native-C++ | 1090588 | 3.578 | 17.887 | 262.15 | 8.77 | 1043.33 | 37.60 | 16.068 |
| ETTm1 | M2S-MV-Fixed-ALP | Native-C++ | 3421281 | 1.141 | 56.114 | 273.12 | 25.44 | 4556.78 | 854.94 | 15.218 |
| ETTm1 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1815678 | 2.149 | 29.780 | 237.31 | 2.91 | 955.25 | 41.20 | 17.948 |
| ETTm1 | M2S-MV-NoFallback | Native-C++ | 1901035 | 2.053 | 31.180 | 201.59 | 9.32 | 1052.21 | 96.26 | 19.749 |
| ETTm1 | M2S-Full-CR | Native-C++ | 1095981 | 3.560 | 17.976 | 241.82 | 11.32 | 1046.55 | 84.75 | 16.448 |
| ETTm1 | Static-CrossColumn-ALP | Native-C++ | 3426320 | 1.139 | 56.197 | 337.99 | 4.31 | 5088.73 | 397.19 | 11.965 |
| AppliancesEnergy | M2S-Uni-Router | Native-C++ | 1536786 | 2.877 | 22.249 | 489.35 | 24.42 | 982.12 | 3.59 | 9.228 |
| AppliancesEnergy | M2S-MV-Fixed-ALP | Native-C++ | 2573607 | 1.718 | 37.260 | 171.44 | 5.73 | 4214.37 | 250.59 | 26.382 |
| AppliancesEnergy | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1693292 | 2.611 | 24.515 | 220.37 | 2.44 | 987.88 | 25.01 | 20.408 |
| AppliancesEnergy | M2S-MV-NoFallback | Native-C++ | 2019187 | 2.189 | 29.233 | 283.16 | 2.05 | 1030.58 | 39.37 | 16.566 |
| AppliancesEnergy | M2S-Full-CR | Native-C++ | 1420208 | 3.113 | 20.561 | 449.20 | 16.82 | 989.79 | 16.91 | 9.964 |
| AppliancesEnergy | Static-CrossColumn-ALP | Native-C++ | 2873687 | 1.538 | 41.604 | 181.10 | 6.63 | 1948.26 | 98.83 | 24.873 |
| AirQualityUCI | M2S-Uni-Router | Native-C++ | 186719 | 5.212 | 12.280 | 218.91 | 11.29 | 5992.09 | 268.42 | 4.612 |
| AirQualityUCI | M2S-MV-Fixed-ALP | Native-C++ | 168315 | 5.782 | 11.070 | 212.68 | 1.35 | 3328.97 | 227.51 | 4.670 |
| AirQualityUCI | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 199191 | 4.885 | 13.100 | 328.74 | 7.92 | 1932.04 | 32.15 | 3.065 |
| AirQualityUCI | M2S-MV-NoFallback | Native-C++ | 159343 | 6.107 | 10.480 | 270.31 | 1.66 | 3234.12 | 235.64 | 3.786 |
| AirQualityUCI | M2S-Full-CR | Native-C++ | 166471 | 5.846 | 10.948 | 231.06 | 12.64 | 3275.08 | 341.20 | 4.626 |
| AirQualityUCI | Static-CrossColumn-ALP | Native-C++ | 162439 | 5.991 | 10.683 | 281.44 | 5.87 | 3293.50 | 75.48 | 3.597 |
| BeijingAirQuality | M2S-Uni-Router | Native-C++ | 454725 | 6.786 | 9.432 | 225.45 | 3.20 | 2812.80 | 225.22 | 14.211 |
| BeijingAirQuality | M2S-MV-Fixed-ALP | Native-C++ | 502228 | 6.144 | 10.417 | 201.69 | 2.19 | 3056.71 | 288.60 | 15.373 |
| BeijingAirQuality | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 530791 | 5.813 | 11.009 | 365.27 | 17.04 | 1273.06 | 40.70 | 9.261 |
| BeijingAirQuality | M2S-MV-NoFallback | Native-C++ | 484556 | 6.368 | 10.050 | 233.35 | 2.21 | 2334.85 | 125.84 | 13.326 |
| BeijingAirQuality | M2S-Full-CR | Native-C++ | 446279 | 6.914 | 9.256 | 254.43 | 0.90 | 2027.04 | 90.27 | 12.159 |
| BeijingAirQuality | Static-CrossColumn-ALP | Native-C++ | 503859 | 6.124 | 10.451 | 226.80 | 6.86 | 2570.46 | 209.93 | 14.561 |
| JenaClimate | M2S-Uni-Router | Native-C++ | 8462044 | 5.566 | 11.498 | 271.46 | 10.99 | 4566.02 | 216.67 | 177.695 |
| JenaClimate | M2S-MV-Fixed-ALP | Native-C++ | 6358030 | 7.408 | 8.639 | 339.74 | 5.88 | 3118.95 | 119.06 | 140.399 |
| JenaClimate | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 12932846 | 3.642 | 17.573 | 348.58 | 5.83 | 1485.54 | 45.07 | 139.079 |
| JenaClimate | M2S-MV-NoFallback | Native-C++ | 6508821 | 7.237 | 8.844 | 358.93 | 4.21 | 3130.43 | 116.88 | 132.773 |
| JenaClimate | M2S-Full-CR | Native-C++ | 6358030 | 7.408 | 8.639 | 351.05 | 4.18 | 3091.75 | 166.50 | 139.407 |
| JenaClimate | Static-CrossColumn-ALP | Native-C++ | 6871984 | 6.854 | 9.337 | 380.07 | 14.03 | 3081.62 | 245.48 | 129.019 |
| SyntheticDrift | M2S-Uni-Router | Native-C++ | 1116777 | 1.878 | 34.081 | 283.99 | 10.32 | 4419.85 | 421.96 | 7.845 |
| SyntheticDrift | M2S-MV-Fixed-ALP | Native-C++ | 980884 | 2.138 | 29.934 | 191.63 | 3.24 | 3467.40 | 410.21 | 11.371 |
| SyntheticDrift | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1211316 | 1.731 | 36.966 | 236.14 | 9.84 | 1939.66 | 79.91 | 9.481 |
| SyntheticDrift | M2S-MV-NoFallback | Native-C++ | 991575 | 2.115 | 30.260 | 284.69 | 8.27 | 3197.83 | 133.56 | 7.684 |
| SyntheticDrift | M2S-Full-CR | Native-C++ | 997240 | 2.103 | 30.433 | 206.02 | 12.94 | 2974.41 | 272.37 | 10.704 |
| SyntheticDrift | Static-CrossColumn-ALP | Native-C++ | 1349889 | 1.554 | 41.195 | 232.38 | 5.13 | 650.81 | 28.72 | 9.787 |
| ETTh2 | M2S-Uni-Router | Native-C++ | 302478 | 3.225 | 19.844 | 239.21 | 26.17 | 893.27 | 81.24 | 4.308 |
| ETTh2 | M2S-MV-Fixed-ALP | Native-C++ | 781391 | 1.248 | 51.264 | 249.45 | 7.47 | 4337.57 | 125.68 | 4.329 |
| ETTh2 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 415692 | 2.347 | 27.272 | 215.04 | 11.70 | 955.45 | 12.13 | 4.588 |
| ETTh2 | M2S-MV-NoFallback | Native-C++ | 520742 | 1.873 | 34.164 | 183.81 | 5.94 | 836.68 | 36.75 | 6.403 |
| ETTh2 | M2S-Full-CR | Native-C++ | 309693 | 3.150 | 20.318 | 230.69 | 20.57 | 976.80 | 40.51 | 4.496 |
| ETTh2 | Static-CrossColumn-ALP | Native-C++ | 841458 | 1.159 | 55.205 | 198.54 | 19.94 | 1403.89 | 93.01 | 5.180 |
| ETTm2 | M2S-Uni-Router | Native-C++ | 1038873 | 3.756 | 17.039 | 302.75 | 17.17 | 1034.89 | 73.66 | 13.599 |
| ETTm2 | M2S-MV-Fixed-ALP | Native-C++ | 3033599 | 1.286 | 49.756 | 263.83 | 8.91 | 4354.91 | 423.99 | 15.587 |
| ETTm2 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1434314 | 2.721 | 23.525 | 256.53 | 10.96 | 1011.55 | 114.28 | 15.907 |
| ETTm2 | M2S-MV-NoFallback | Native-C++ | 1867494 | 2.089 | 30.630 | 220.30 | 9.98 | 996.21 | 53.92 | 18.139 |
| ETTm2 | M2S-Full-CR | Native-C++ | 1058289 | 3.687 | 17.358 | 264.69 | 22.77 | 1086.13 | 42.18 | 15.301 |
| ETTm2 | Static-CrossColumn-ALP | Native-C++ | 3475799 | 1.123 | 57.008 | 191.38 | 12.27 | 943.46 | 61.40 | 21.526 |
| Weather | M2S-Uni-Router | Native-C++ | 1597066 | 5.543 | 11.546 | 288.41 | 14.03 | 5800.53 | 120.27 | 33.043 |
| Weather | M2S-MV-Fixed-ALP | Native-C++ | 1274237 | 6.948 | 9.212 | 303.12 | 16.76 | 4010.07 | 515.92 | 31.315 |
| Weather | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 2271251 | 3.898 | 16.419 | 343.76 | 10.25 | 1609.99 | 102.46 | 27.080 |
| Weather | M2S-MV-NoFallback | Native-C++ | 1220661 | 7.253 | 8.824 | 359.27 | 0.54 | 3538.65 | 128.90 | 25.423 |
| Weather | M2S-Full-CR | Native-C++ | 1215496 | 7.283 | 8.787 | 341.78 | 7.95 | 3730.47 | 223.28 | 26.448 |
| Weather | Static-CrossColumn-ALP | Native-C++ | 1303401 | 6.792 | 9.423 | 333.73 | 10.72 | 3685.57 | 155.86 | 27.834 |
| ExchangeRate | M2S-Uni-Router | Native-C++ | 139655 | 3.477 | 18.405 | 159.70 | 17.23 | 5556.37 | 506.91 | 3.589 |
| ExchangeRate | M2S-MV-Fixed-ALP | Native-C++ | 134043 | 3.623 | 17.665 | 178.19 | 20.60 | 4965.00 | 746.37 | 3.241 |
| ExchangeRate | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 300322 | 1.617 | 39.579 | 365.08 | 16.82 | 2706.18 | 21.91 | 1.742 |
| ExchangeRate | M2S-MV-NoFallback | Native-C++ | 121191 | 4.007 | 15.971 | 212.35 | 13.30 | 4068.46 | 127.18 | 2.534 |
| ExchangeRate | M2S-Full-CR | Native-C++ | 134293 | 3.616 | 17.698 | 177.20 | 3.53 | 4752.48 | 403.17 | 2.874 |
| ExchangeRate | Static-CrossColumn-ALP | Native-C++ | 124272 | 3.908 | 16.377 | 224.28 | 17.15 | 4196.00 | 87.21 | 2.355 |
| NationalIllness | M2S-Uni-Router | Native-C++ | 22807 | 2.372 | 26.983 | 163.85 | 24.40 | 1717.33 | 417.66 | 0.457 |
| NationalIllness | M2S-MV-Fixed-ALP | Native-C++ | 22240 | 2.432 | 26.312 | 167.37 | 18.32 | 1908.75 | 210.09 | 0.388 |
| NationalIllness | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 22380 | 2.417 | 26.477 | 206.55 | 13.73 | 1537.69 | 95.31 | 0.282 |
| NationalIllness | M2S-MV-NoFallback | Native-C++ | 22422 | 2.413 | 26.527 | 182.39 | 8.53 | 2161.16 | 233.71 | 0.318 |
| NationalIllness | M2S-Full-CR | Native-C++ | 22240 | 2.432 | 26.312 | 168.30 | 34.78 | 1806.21 | 754.25 | 0.628 |
| NationalIllness | Static-CrossColumn-ALP | Native-C++ | 20528 | 2.635 | 24.286 | 180.69 | 11.00 | 2340.20 | 245.21 | 0.319 |
| Electricity | M2S-Uni-Router | Native-C++ | 11279058 | 5.989 | 10.687 | 261.67 | 1.82 | 3353.55 | 1301.31 | 258.824 |
| Electricity | M2S-MV-Fixed-ALP | Native-C++ | 10732137 | 6.294 | 10.168 | 236.65 | 5.27 | 3230.15 | 222.46 | 289.035 |
| Electricity | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 11006943 | 6.137 | 10.429 | 305.94 | 6.33 | 1926.16 | 111.29 | 233.949 |
| Electricity | M2S-MV-NoFallback | Native-C++ | 10724127 | 6.299 | 10.161 | 317.96 | 21.68 | 3334.29 | 264.79 | 222.514 |
| Electricity | M2S-Full-CR | Native-C++ | 10712283 | 6.306 | 10.150 | 238.87 | 3.25 | 3062.09 | 260.28 | 293.804 |
| Electricity | Static-CrossColumn-ALP | Native-C++ | 10684881 | 6.322 | 10.124 | 365.17 | 11.79 | 3061.65 | 95.23 | 186.683 |
| Traffic | M2S-Uni-Router | Native-C++ | 24816877 | 4.875 | 13.128 | 190.51 | 5.97 | 3548.63 | 1189.13 | 654.651 |
| Traffic | M2S-MV-Fixed-ALP | Native-C++ | 20754913 | 5.829 | 10.979 | 187.62 | 15.92 | 2356.48 | 103.92 | 679.567 |
| Traffic | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 32951037 | 3.672 | 17.431 | 218.02 | 10.04 | 2074.39 | 144.61 | 616.134 |
| Traffic | M2S-MV-NoFallback | Native-C++ | 21009759 | 5.758 | 11.114 | 259.71 | 7.59 | 2420.42 | 157.71 | 487.075 |
| Traffic | M2S-Full-CR | Native-C++ | 20432091 | 5.921 | 10.809 | 193.86 | 10.12 | 2262.58 | 159.76 | 654.945 |
| Traffic | Static-CrossColumn-ALP | Native-C++ | 20668767 | 5.853 | 10.934 | 335.26 | 10.32 | 2244.89 | 627.23 | 365.924 |
| ElectricityLD | M2S-Uni-Router | Native-C++ | 95066963 | 4.367 | 14.655 | 327.78 | 3.68 | 1152.01 | 129.23 | 1287.055 |
| ElectricityLD | M2S-MV-Fixed-ALP | Native-C++ | 286598198 | 1.449 | 44.181 | 252.91 | 2.38 | 4016.57 | 773.24 | 1686.829 |
| ElectricityLD | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 245970244 | 1.688 | 37.918 | 263.81 | 13.79 | 1042.49 | 19.67 | 1621.859 |
| ElectricityLD | M2S-MV-NoFallback | Native-C++ | 208890830 | 1.987 | 32.202 | 310.92 | 4.36 | 1144.22 | 292.32 | 1794.305 |
| ElectricityLD | M2S-Full-CR | Native-C++ | 95266578 | 4.358 | 14.686 | 301.14 | 9.30 | 1280.68 | 206.62 | 1438.802 |
| ElectricityLD | Static-CrossColumn-ALP | Native-C++ | 273660139 | 1.517 | 42.187 | 279.05 | 7.19 | 1668.62 | 28.82 | 1539.278 |
| UCIHydraulic | M2S-Uni-Router | Native-C++ | 3032446 | 5.933 | 10.786 | 236.32 | 8.57 | 4097.21 | 457.85 | 80.618 |
| UCIHydraulic | M2S-MV-Fixed-ALP | Native-C++ | 2888659 | 6.229 | 10.275 | 239.63 | 5.33 | 2623.60 | 101.30 | 78.259 |
| UCIHydraulic | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 8034035 | 2.240 | 28.577 | 252.30 | 9.26 | 1019.02 | 51.38 | 75.050 |
| UCIHydraulic | M2S-MV-NoFallback | Native-C++ | 2787381 | 6.455 | 9.915 | 284.41 | 12.18 | 2757.42 | 203.19 | 64.223 |
| UCIHydraulic | M2S-Full-CR | Native-C++ | 2811339 | 6.400 | 10.000 | 254.36 | 28.13 | 2224.21 | 146.76 | 76.727 |
| UCIHydraulic | Static-CrossColumn-ALP | Native-C++ | 2774320 | 6.485 | 9.868 | 316.62 | 26.52 | 2644.68 | 116.04 | 60.245 |
| UCIGasDrift | M2S-Uni-Router | Native-C++ | 6956773 | 2.047 | 31.258 | 159.48 | 1.96 | 739.26 | 67.77 | 91.405 |
| UCIGasDrift | M2S-MV-Fixed-ALP | Native-C++ | 5369583 | 2.653 | 24.126 | 229.78 | 7.13 | 3191.94 | 155.19 | 63.156 |
| UCIGasDrift | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 6281448 | 2.268 | 28.224 | 266.08 | 9.36 | 2911.81 | 103.80 | 55.188 |
| UCIGasDrift | M2S-MV-NoFallback | Native-C++ | 5370585 | 2.652 | 24.131 | 259.56 | 10.94 | 3192.39 | 304.41 | 57.374 |
| UCIGasDrift | M2S-Full-CR | Native-C++ | 5373269 | 2.651 | 24.143 | 235.04 | 5.78 | 3209.20 | 141.85 | 62.154 |
| UCIGasDrift | Static-CrossColumn-ALP | Native-C++ | 5388155 | 2.644 | 24.210 | 286.93 | 10.03 | 2910.00 | 247.74 | 51.091 |
| UCIHARInertial | M2S-Uni-Router | Native-C++ | 23412828 | 2.027 | 31.574 | 173.90 | 1.76 | 1538.04 | 120.42 | 287.807 |
| UCIHARInertial | M2S-MV-Fixed-ALP | Native-C++ | 22488678 | 2.110 | 30.327 | 189.31 | 2.73 | 2629.52 | 84.86 | 265.126 |
| UCIHARInertial | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 36160782 | 1.312 | 48.765 | 364.20 | 20.10 | 2009.90 | 266.50 | 140.536 |
| UCIHARInertial | M2S-MV-NoFallback | Native-C++ | 22358863 | 2.123 | 30.152 | 177.42 | 7.24 | 1325.68 | 91.25 | 278.738 |
| UCIHARInertial | M2S-Full-CR | Native-C++ | 22554991 | 2.104 | 30.417 | 185.48 | 5.07 | 1330.06 | 10.69 | 261.660 |
| UCIHARInertial | Static-CrossColumn-ALP | Native-C++ | 22682257 | 2.092 | 30.589 | 218.09 | 7.84 | 1702.89 | 19.66 | 225.342 |

IEEE-754 uint64 verification passed for 468 dataset-method pairs and 44,096 chunks per round. The ablation table reuses M2S-CR and Static-CrossColumn-ALP measurements.
