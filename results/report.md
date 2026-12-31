# M2S-Compress benchmark

OfflineTree-Standard-LODO uses up to four chunks per available non-target dataset. AdaEdge-inspired UCB is trained online in an independent run at each bandwidth. Sample-and-Select trial encoding is included in routing and wall-clock encode times.

Host Linux-6.18.54.1-microsoft-standard-WSL2-x86_64-with-glibc2.35, Python 3.12.16, NumPy 2.6.0. Native binary compiler GCC: (Ubuntu 11.4.0-1ubuntu1~22.04.5) 11.4.0. Codec Makefile CXXFLAGS `-O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread`.

One warm-up and five timed repetitions per method and dataset. Method order is shuffled each round with a seeded random generator. IQR is P75 − P25. Static E2E uses the median of paired encode time and transmission time per trial. Size and codec counters use the median-size trial. P95 uses linear interpolation across the five encode samples. Raw trials are published in benchmark_trials.csv. Wins, ties and losses compare compressed bytes against M2S-CR. Encode intervals bootstrap timing trials within each fixed dataset. Pooled throughput uses total bytes / summed dataset median encode times.

| Method | Path | Macro CR | Pooled CR | Mean bpv | Equal-weight encode MB/s [95% CI] | Pooled encode MB/s [95% CI] | Equal-weight decode MB/s | W/T/L |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| gorilla | Native-C++ | 1.6090 | 1.4345 | 45.5872 | 632.96 [603.35, 655.17] | 568.60 [521.92, 616.91] | 728.88 | 0/0/18 |
| chimp | Native-C++ | 1.7551 | 1.5043 | 40.0830 | 474.78 [458.82, 481.32] | 469.12 [440.58, 479.97] | 565.60 | 0/0/18 |
| chimp128 | Native-C++ | 2.1935 | 2.2774 | 32.7595 | 446.57 [430.64, 456.82] | 430.31 [407.28, 469.46] | 576.35 | 0/0/18 |
| patas | Native-C++ | 1.8922 | 1.7990 | 38.3008 | 765.77 [729.30, 782.38] | 649.89 [618.81, 700.64] | 1070.05 | 0/0/18 |
| elf | Native-C++ | 2.9433 | 1.9861 | 26.8820 | 161.99 [157.93, 166.64] | 157.44 [138.98, 164.67] | 246.86 | 0/0/18 |
| alp | Native-C++ | 3.2572 | 2.0055 | 28.7240 | 188.11 [182.54, 191.22] | 185.36 [172.17, 193.40] | 2320.33 | 1/0/17 |
| fpzip | Native-C++ | 1.4251 | 1.4654 | 45.7686 | 133.39 [130.55, 136.78] | 131.66 [124.22, 137.60] | 89.40 | 0/0/18 |
| zstd | Native-C++ | 3.0941 | 2.9801 | 26.0304 | 250.86 [241.95, 255.26] | 256.00 [243.84, 272.49] | 742.58 | 6/0/12 |
| lz4 | Native-C++ | 2.0312 | 2.1720 | 35.0015 | 705.75 [690.96, 721.75] | 621.43 [581.04, 646.63] | 1770.75 | 0/0/18 |
| shuffle_zstd | Native-C++ | 2.3793 | 1.6389 | 33.7940 | 300.91 [285.30, 304.64] | 272.87 [253.47, 279.30] | 820.34 | 0/0/18 |
| shuffle_lz4 | Native-C++ | 1.8920 | 1.4771 | 39.6747 | 844.09 [804.14, 865.56] | 714.33 [648.35, 824.63] | 1391.95 | 0/0/18 |
| delta_shuffle_zstd | Native-C++ | 2.2799 | 1.6149 | 34.5700 | 261.00 [248.87, 267.61] | 243.55 [236.13, 265.06] | 714.00 | 0/0/18 |
| Static-CrossColumn-ALP | Native-C++ | 3.6035 | 2.1237 | 28.6744 | 217.50 [210.58, 221.54] | 218.22 [198.73, 230.88] | 1146.48 | 5/0/13 |
| Sample-and-Select | Python-Router | 4.0409 | 3.7506 | 18.5954 | 70.17 [68.06, 71.60] | 67.27 [65.73, 75.77] | 559.52 | 2/0/16 |
| OfflineTree-Standard-LODO | Python-Router | 4.3341 | 2.6115 | 18.1210 | 127.06 [122.83, 131.35] | 127.70 [121.09, 136.79] | 972.19 | 7/1/10 |
| AdaEdge-inspired UCB | Python-Router | 3.0480 | 2.7542 | 24.6620 | 136.72 [131.19, 140.59] | 147.65 [124.48, 149.39] | 687.59 | 0/0/18 |
| AdaEdge-inspired UCB-1Mbps | Python-Router | 3.0419 | 2.7538 | 24.7220 | 136.54 [130.75, 140.68] | 138.17 [120.21, 150.39] | 682.87 | 0/0/18 |
| AdaEdge-inspired UCB-100Mbps | Python-Router | 2.9761 | 2.7251 | 25.0943 | 158.17 [149.43, 162.94] | 156.29 [145.29, 166.38] | 734.80 | 0/0/18 |
| M2S-CR | Native-C++ | 4.4460 | 4.4556 | 17.1056 | 183.38 [177.19, 188.57] | 184.01 [167.90, 191.56] | 940.19 | 0/18/0 |
| M2S-E2E-1Mbps | Native-C++ | 4.4461 | 4.4557 | 17.1054 | 190.23 [182.19, 193.06] | 191.18 [168.19, 193.96] | 948.27 | 2/16/0 |
| M2S-E2E-10Mbps | Native-C++ | 4.4438 | 4.4561 | 17.1130 | 190.84 [185.02, 193.49] | 191.28 [175.27, 193.00] | 985.31 | 6/9/3 |
| M2S-E2E-100Mbps | Native-C++ | 4.2807 | 4.2315 | 17.6289 | 228.53 [218.08, 230.94] | 245.18 [225.56, 262.55] | 1094.96 | 4/1/13 |
| M2S-Uni-Router | Native-C++ | 4.0300 | 4.2031 | 18.5039 | 196.55 [189.18, 199.79] | 209.61 [202.81, 214.69] | 1455.73 | 4/1/13 |
| M2S-MV-Fixed-ALP | Native-C++ | 3.6483 | 2.0592 | 27.4286 | 178.68 [173.36, 180.66] | 165.52 [140.03, 170.80] | 1535.79 | 4/2/12 |
| M2S-MV-Fixed-ShuffleZstd | Native-C++ | 2.9639 | 2.0925 | 25.9464 | 210.39 [202.27, 218.55] | 180.96 [165.90, 196.71] | 756.04 | 0/0/18 |
| M2S-MV-NoFallback | Native-C++ | 3.9422 | 2.5303 | 21.5304 | 200.60 [193.94, 204.17] | 225.71 [206.57, 229.38] | 898.88 | 6/0/12 |
| M2S-Full-CR | Native-C++ | 4.4460 | 4.4556 | 17.1056 | 183.38 [177.22, 188.77] | 184.01 [167.92, 191.78] | 940.19 | 0/18/0 |

## Benchmark

| Dataset | Method | Path | Bytes | CR | bpv | Encode MB/s | Encode IQR | Decode MB/s | Decode IQR | Encode P95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | gorilla | Native-C++ | 891046 | 1.095 | 58.458 | 719.33 | 24.94 | 740.53 | 22.28 | 2.131 |
| ETTh1 | chimp | Native-C++ | 626130 | 1.558 | 41.078 | 417.07 | 17.90 | 523.00 | 31.07 | 3.557 |
| ETTh1 | chimp128 | Native-C++ | 592535 | 1.646 | 38.874 | 469.81 | 7.83 | 594.35 | 1.52 | 2.118 |
| ETTh1 | patas | Native-C++ | 604679 | 1.613 | 39.671 | 700.61 | 220.66 | 1134.83 | 25.01 | 2.105 |
| ETTh1 | elf | Native-C++ | 697807 | 1.398 | 45.780 | 167.16 | 4.41 | 211.58 | 29.64 | 6.059 |
| ETTh1 | alp | Native-C++ | 861066 | 1.133 | 56.491 | 287.57 | 24.92 | 2835.87 | 165.37 | 3.633 |
| ETTh1 | fpzip | Native-C++ | 770526 | 1.266 | 50.551 | 125.44 | 3.64 | 80.80 | 2.07 | 9.713 |
| ETTh1 | zstd | Native-C++ | 294500 | 3.312 | 19.321 | 254.75 | 12.69 | 818.61 | 102.06 | 4.195 |
| ETTh1 | lz4 | Native-C++ | 496384 | 1.965 | 32.566 | 591.88 | 29.50 | 1920.20 | 160.02 | 1.755 |
| ETTh1 | shuffle_zstd | Native-C++ | 477788 | 2.042 | 31.346 | 204.33 | 32.39 | 673.84 | 11.42 | 5.325 |
| ETTh1 | shuffle_lz4 | Native-C++ | 623735 | 1.564 | 40.921 | 713.13 | 7.76 | 1284.07 | 98.25 | 1.673 |
| ETTh1 | delta_shuffle_zstd | Native-C++ | 510670 | 1.910 | 33.503 | 222.58 | 2.48 | 634.71 | 20.58 | 4.606 |
| ETTh1 | Static-CrossColumn-ALP | Native-C++ | 861066 | 1.133 | 56.491 | 294.72 | 4.81 | 2760.23 | 48.51 | 3.399 |
| ETTh1 | Sample-and-Select | Python-Router | 353715 | 2.758 | 23.206 | 60.68 | 0.93 | 798.30 | 37.50 | 16.477 |
| ETTh1 | OfflineTree-Standard-LODO | Python-Router | 330254 | 2.954 | 21.667 | 138.70 | 20.04 | 827.53 | 42.33 | 7.360 |
| ETTh1 | AdaEdge-inspired UCB | Python-Router | 552721 | 1.765 | 36.262 | 141.37 | 6.82 | 692.12 | 79.54 | 7.233 |
| ETTh1 | AdaEdge-inspired UCB-1Mbps | Python-Router | 552998 | 1.764 | 36.280 | 153.21 | 4.55 | 689.02 | 68.01 | 7.284 |
| ETTh1 | AdaEdge-inspired UCB-100Mbps | Python-Router | 550896 | 1.771 | 36.142 | 155.51 | 10.28 | 747.79 | 53.17 | 6.848 |
| ETTh1 | M2S-CR | Native-C++ | 296720 | 3.288 | 19.467 | 169.10 | 3.50 | 615.43 | 105.13 | 6.485 |
| ETTh1 | M2S-E2E-1Mbps | Native-C++ | 296720 | 3.288 | 19.467 | 218.19 | 11.96 | 883.55 | 22.64 | 4.702 |
| ETTh1 | M2S-E2E-10Mbps | Native-C++ | 296720 | 3.288 | 19.467 | 215.44 | 5.35 | 869.13 | 7.15 | 4.568 |
| ETTh1 | M2S-E2E-100Mbps | Native-C++ | 296720 | 3.288 | 19.467 | 234.45 | 12.20 | 866.44 | 46.76 | 4.820 |
| ETTm1 | gorilla | Native-C++ | 3313762 | 1.178 | 54.351 | 687.19 | 31.95 | 725.39 | 9.98 | 6.593 |
| ETTm1 | chimp | Native-C++ | 2302222 | 1.695 | 37.760 | 395.40 | 58.29 | 553.39 | 20.06 | 11.312 |
| ETTm1 | chimp128 | Native-C++ | 2191248 | 1.781 | 35.940 | 472.51 | 52.93 | 600.57 | 8.46 | 10.681 |
| ETTm1 | patas | Native-C++ | 2273113 | 1.717 | 37.282 | 789.89 | 67.65 | 1041.92 | 78.69 | 5.243 |
| ETTm1 | elf | Native-C++ | 2541824 | 1.535 | 41.690 | 174.06 | 6.60 | 262.55 | 4.88 | 23.617 |
| ETTm1 | alp | Native-C++ | 3426320 | 1.139 | 56.197 | 286.65 | 20.22 | 2524.22 | 353.52 | 14.961 |
| ETTm1 | fpzip | Native-C++ | 2892271 | 1.349 | 47.438 | 127.50 | 7.70 | 86.17 | 6.75 | 31.327 |
| ETTm1 | zstd | Native-C++ | 1088460 | 3.585 | 17.852 | 268.83 | 31.87 | 853.21 | 31.54 | 16.889 |
| ETTm1 | lz4 | Native-C++ | 1861243 | 2.096 | 30.527 | 613.01 | 23.12 | 1721.99 | 170.21 | 6.605 |
| ETTm1 | shuffle_zstd | Native-C++ | 1812142 | 2.153 | 29.722 | 242.05 | 11.27 | 659.91 | 53.43 | 18.408 |
| ETTm1 | shuffle_lz4 | Native-C++ | 2358203 | 1.655 | 38.678 | 688.71 | 52.60 | 1168.78 | 91.80 | 6.141 |
| ETTm1 | delta_shuffle_zstd | Native-C++ | 1875857 | 2.080 | 30.767 | 210.48 | 7.96 | 625.51 | 3.66 | 19.882 |
| ETTm1 | Static-CrossColumn-ALP | Native-C++ | 3426320 | 1.139 | 56.197 | 274.45 | 32.34 | 2224.36 | 75.79 | 15.670 |
| ETTm1 | Sample-and-Select | Python-Router | 1326621 | 2.941 | 21.759 | 55.51 | 3.35 | 780.00 | 11.16 | 75.747 |
| ETTm1 | OfflineTree-Standard-LODO | Python-Router | 1142172 | 3.416 | 18.733 | 151.20 | 18.09 | 724.85 | 74.91 | 29.649 |
| ETTm1 | AdaEdge-inspired UCB | Python-Router | 2053597 | 1.900 | 33.682 | 136.54 | 7.58 | 681.94 | 35.50 | 33.320 |
| ETTm1 | AdaEdge-inspired UCB-1Mbps | Python-Router | 2069728 | 1.885 | 33.947 | 142.76 | 5.83 | 632.27 | 44.62 | 28.321 |
| ETTm1 | AdaEdge-inspired UCB-100Mbps | Python-Router | 2056734 | 1.897 | 33.734 | 136.72 | 16.18 | 711.40 | 45.86 | 29.344 |
| ETTm1 | M2S-CR | Native-C++ | 1095981 | 3.560 | 17.976 | 217.97 | 8.63 | 828.59 | 22.96 | 18.339 |
| ETTm1 | M2S-E2E-1Mbps | Native-C++ | 1095981 | 3.560 | 17.976 | 201.80 | 16.34 | 841.06 | 23.81 | 21.426 |
| ETTm1 | M2S-E2E-10Mbps | Native-C++ | 1095981 | 3.560 | 17.976 | 207.50 | 17.28 | 790.19 | 65.38 | 22.906 |
| ETTm1 | M2S-E2E-100Mbps | Native-C++ | 1090588 | 3.578 | 17.887 | 243.50 | 2.27 | 864.68 | 32.40 | 17.072 |
| AppliancesEnergy | gorilla | Native-C++ | 2558419 | 1.728 | 37.040 | 730.96 | 34.66 | 865.89 | 59.39 | 8.726 |
| AppliancesEnergy | chimp | Native-C++ | 2374376 | 1.862 | 34.375 | 615.85 | 20.72 | 700.50 | 6.12 | 7.311 |
| AppliancesEnergy | chimp128 | Native-C++ | 1578714 | 2.800 | 22.856 | 454.00 | 39.68 | 673.41 | 135.16 | 10.604 |
| AppliancesEnergy | patas | Native-C++ | 1940455 | 2.278 | 28.093 | 844.89 | 13.36 | 1284.92 | 27.97 | 5.583 |
| AppliancesEnergy | elf | Native-C++ | 2228973 | 1.983 | 32.270 | 139.97 | 4.30 | 241.87 | 7.28 | 34.772 |
| AppliancesEnergy | alp | Native-C++ | 2697811 | 1.639 | 39.058 | 160.77 | 10.73 | 2724.58 | 551.39 | 31.292 |
| AppliancesEnergy | fpzip | Native-C++ | 2428024 | 1.821 | 35.152 | 156.90 | 30.83 | 106.23 | 1.45 | 32.819 |
| AppliancesEnergy | zstd | Native-C++ | 1268084 | 3.486 | 18.359 | 251.35 | 4.30 | 841.51 | 159.39 | 19.095 |
| AppliancesEnergy | lz4 | Native-C++ | 1808973 | 2.444 | 26.189 | 670.18 | 37.53 | 2118.25 | 95.20 | 6.931 |
| AppliancesEnergy | shuffle_zstd | Native-C++ | 1778082 | 2.486 | 25.742 | 231.80 | 21.14 | 562.27 | 107.26 | 21.321 |
| AppliancesEnergy | shuffle_lz4 | Native-C++ | 2279575 | 1.939 | 33.003 | 615.59 | 49.21 | 1380.88 | 261.25 | 9.611 |
| AppliancesEnergy | delta_shuffle_zstd | Native-C++ | 1824554 | 2.423 | 26.415 | 218.75 | 9.25 | 659.59 | 124.08 | 22.696 |
| AppliancesEnergy | Static-CrossColumn-ALP | Native-C++ | 2875227 | 1.537 | 41.626 | 162.23 | 9.65 | 1270.87 | 134.56 | 27.928 |
| AppliancesEnergy | Sample-and-Select | Python-Router | 1237969 | 3.571 | 17.923 | 57.87 | 2.64 | 749.23 | 23.99 | 80.875 |
| AppliancesEnergy | OfflineTree-Standard-LODO | Python-Router | 1164773 | 3.795 | 16.863 | 164.05 | 6.74 | 856.23 | 66.31 | 34.796 |
| AppliancesEnergy | AdaEdge-inspired UCB | Python-Router | 1801243 | 2.454 | 26.078 | 142.86 | 6.18 | 733.47 | 54.71 | 39.921 |
| AppliancesEnergy | AdaEdge-inspired UCB-1Mbps | Python-Router | 1835724 | 2.408 | 26.577 | 139.21 | 3.84 | 745.63 | 19.16 | 36.313 |
| AppliancesEnergy | AdaEdge-inspired UCB-100Mbps | Python-Router | 1803442 | 2.451 | 26.109 | 148.39 | 3.25 | 786.81 | 27.43 | 33.032 |
| AppliancesEnergy | M2S-CR | Native-C++ | 1420208 | 3.113 | 20.561 | 298.01 | 6.16 | 735.80 | 8.75 | 15.730 |
| AppliancesEnergy | M2S-E2E-1Mbps | Native-C++ | 1420208 | 3.113 | 20.561 | 306.48 | 11.85 | 671.11 | 62.00 | 17.131 |
| AppliancesEnergy | M2S-E2E-10Mbps | Native-C++ | 1418962 | 3.115 | 20.543 | 299.37 | 23.72 | 744.41 | 33.47 | 15.833 |
| AppliancesEnergy | M2S-E2E-100Mbps | Native-C++ | 1435570 | 3.079 | 20.784 | 322.61 | 9.71 | 751.03 | 9.73 | 14.170 |
| AirQualityUCI | gorilla | Native-C++ | 465492 | 2.091 | 30.614 | 639.57 | 119.43 | 907.49 | 94.55 | 1.590 |
| AirQualityUCI | chimp | Native-C++ | 424372 | 2.293 | 27.910 | 473.93 | 14.26 | 637.22 | 47.03 | 2.724 |
| AirQualityUCI | chimp128 | Native-C++ | 378005 | 2.574 | 24.860 | 535.44 | 23.13 | 632.59 | 82.63 | 1.958 |
| AirQualityUCI | patas | Native-C++ | 410720 | 2.369 | 27.012 | 809.03 | 74.25 | 1453.78 | 139.41 | 1.328 |
| AirQualityUCI | elf | Native-C++ | 217550 | 4.473 | 14.308 | 164.47 | 30.52 | 306.62 | 9.98 | 7.291 |
| AirQualityUCI | alp | Native-C++ | 188303 | 5.168 | 12.384 | 146.46 | 21.44 | 2777.56 | 230.25 | 7.515 |
| AirQualityUCI | fpzip | Native-C++ | 696808 | 1.397 | 45.827 | 138.53 | 12.68 | 90.66 | 6.42 | 7.465 |
| AirQualityUCI | zstd | Native-C++ | 242544 | 4.012 | 15.951 | 283.18 | 55.77 | 728.83 | 58.33 | 4.106 |
| AirQualityUCI | lz4 | Native-C++ | 398634 | 2.441 | 26.217 | 662.53 | 11.17 | 2056.07 | 190.76 | 1.518 |
| AirQualityUCI | shuffle_zstd | Native-C++ | 235819 | 4.127 | 15.509 | 373.98 | 55.32 | 943.58 | 43.57 | 3.031 |
| AirQualityUCI | shuffle_lz4 | Native-C++ | 305445 | 3.186 | 20.088 | 1008.71 | 20.89 | 1915.23 | 102.60 | 1.127 |
| AirQualityUCI | delta_shuffle_zstd | Native-C++ | 257405 | 3.781 | 16.929 | 312.98 | 19.10 | 797.41 | 13.13 | 3.371 |
| AirQualityUCI | Static-CrossColumn-ALP | Native-C++ | 162449 | 5.990 | 10.684 | 223.21 | 30.94 | 1192.66 | 181.11 | 6.193 |
| AirQualityUCI | Sample-and-Select | Python-Router | 170150 | 5.719 | 11.190 | 76.39 | 13.00 | 556.82 | 24.96 | 15.202 |
| AirQualityUCI | OfflineTree-Standard-LODO | Python-Router | 166618 | 5.840 | 10.958 | 119.21 | 35.11 | 1116.31 | 378.29 | 9.562 |
| AirQualityUCI | AdaEdge-inspired UCB | Python-Router | 212827 | 4.572 | 13.997 | 147.78 | 13.73 | 761.59 | 80.15 | 9.825 |
| AirQualityUCI | AdaEdge-inspired UCB-1Mbps | Python-Router | 212851 | 4.572 | 13.999 | 135.56 | 39.76 | 816.78 | 53.38 | 9.756 |
| AirQualityUCI | AdaEdge-inspired UCB-100Mbps | Python-Router | 220326 | 4.417 | 14.490 | 167.48 | 22.55 | 881.41 | 162.86 | 6.612 |
| AirQualityUCI | M2S-CR | Native-C++ | 166471 | 5.846 | 10.948 | 155.14 | 61.16 | 771.88 | 580.93 | 8.029 |
| AirQualityUCI | M2S-E2E-1Mbps | Native-C++ | 166471 | 5.846 | 10.948 | 170.80 | 22.15 | 1221.77 | 84.31 | 6.242 |
| AirQualityUCI | M2S-E2E-10Mbps | Native-C++ | 166471 | 5.846 | 10.948 | 180.76 | 34.62 | 1242.18 | 281.61 | 6.965 |
| AirQualityUCI | M2S-E2E-100Mbps | Native-C++ | 177482 | 5.483 | 11.673 | 226.42 | 6.13 | 1516.04 | 20.85 | 4.495 |
| BeijingAirQuality | gorilla | Native-C++ | 1372572 | 2.248 | 28.469 | 663.50 | 114.30 | 809.68 | 62.30 | 6.224 |
| BeijingAirQuality | chimp | Native-C++ | 1194016 | 2.584 | 24.765 | 500.51 | 34.10 | 577.07 | 181.94 | 8.020 |
| BeijingAirQuality | chimp128 | Native-C++ | 980125 | 3.148 | 20.329 | 443.25 | 81.68 | 616.27 | 156.50 | 8.117 |
| BeijingAirQuality | patas | Native-C++ | 1114220 | 2.769 | 23.110 | 790.07 | 154.53 | 1146.78 | 188.73 | 4.613 |
| BeijingAirQuality | elf | Native-C++ | 568839 | 5.424 | 11.798 | 157.58 | 17.71 | 258.45 | 23.65 | 19.760 |
| BeijingAirQuality | alp | Native-C++ | 512958 | 6.015 | 10.639 | 140.81 | 4.91 | 2619.47 | 583.00 | 23.598 |
| BeijingAirQuality | fpzip | Native-C++ | 2027445 | 1.522 | 42.052 | 128.42 | 12.09 | 87.17 | 6.11 | 26.921 |
| BeijingAirQuality | zstd | Native-C++ | 588487 | 5.243 | 12.206 | 298.10 | 23.72 | 578.27 | 183.39 | 12.078 |
| BeijingAirQuality | lz4 | Native-C++ | 1067588 | 2.890 | 22.143 | 670.89 | 63.15 | 1586.95 | 298.19 | 4.873 |
| BeijingAirQuality | shuffle_zstd | Native-C++ | 538599 | 5.729 | 11.171 | 370.55 | 114.03 | 829.00 | 288.19 | 14.621 |
| BeijingAirQuality | shuffle_lz4 | Native-C++ | 774825 | 3.982 | 16.071 | 859.66 | 246.94 | 1472.54 | 434.91 | 4.692 |
| BeijingAirQuality | delta_shuffle_zstd | Native-C++ | 577792 | 5.340 | 11.984 | 290.45 | 42.65 | 759.71 | 184.21 | 18.575 |
| BeijingAirQuality | Static-CrossColumn-ALP | Native-C++ | 500647 | 6.163 | 10.384 | 167.07 | 33.37 | 1102.90 | 752.82 | 22.390 |
| BeijingAirQuality | Sample-and-Select | Python-Router | 530139 | 5.820 | 10.996 | 58.32 | 6.11 | 354.47 | 102.74 | 58.248 |
| BeijingAirQuality | OfflineTree-Standard-LODO | Python-Router | 417383 | 7.393 | 8.657 | 118.00 | 17.60 | 1187.87 | 299.68 | 32.567 |
| BeijingAirQuality | AdaEdge-inspired UCB | Python-Router | 705965 | 4.371 | 14.643 | 113.11 | 34.68 | 645.75 | 217.48 | 29.632 |
| BeijingAirQuality | AdaEdge-inspired UCB-1Mbps | Python-Router | 715225 | 4.314 | 14.835 | 119.99 | 50.54 | 724.39 | 231.70 | 30.095 |
| BeijingAirQuality | AdaEdge-inspired UCB-100Mbps | Python-Router | 734882 | 4.199 | 15.242 | 138.93 | 42.99 | 757.05 | 190.16 | 29.723 |
| BeijingAirQuality | M2S-CR | Native-C++ | 446347 | 6.913 | 9.258 | 193.05 | 35.85 | 1339.22 | 298.63 | 20.789 |
| BeijingAirQuality | M2S-E2E-1Mbps | Native-C++ | 446347 | 6.913 | 9.258 | 172.20 | 44.32 | 931.05 | 122.94 | 22.409 |
| BeijingAirQuality | M2S-E2E-10Mbps | Native-C++ | 448067 | 6.887 | 9.293 | 184.51 | 24.46 | 1324.00 | 57.97 | 19.162 |
| BeijingAirQuality | M2S-E2E-100Mbps | Native-C++ | 465895 | 6.623 | 9.663 | 192.31 | 40.04 | 1296.61 | 46.92 | 19.163 |
| JenaClimate | gorilla | Native-C++ | 40110492 | 1.174 | 54.501 | 508.87 | 103.37 | 644.54 | 28.58 | 103.434 |
| JenaClimate | chimp | Native-C++ | 35831453 | 1.315 | 48.686 | 363.38 | 82.05 | 479.37 | 88.43 | 147.455 |
| JenaClimate | chimp128 | Native-C++ | 16235037 | 2.901 | 22.060 | 433.28 | 58.63 | 561.35 | 100.70 | 127.451 |
| JenaClimate | patas | Native-C++ | 18264469 | 2.579 | 24.817 | 768.75 | 10.22 | 958.31 | 144.69 | 61.631 |
| JenaClimate | elf | Native-C++ | 10557042 | 4.462 | 14.345 | 163.89 | 2.52 | 233.63 | 7.94 | 305.734 |
| JenaClimate | alp | Native-C++ | 8473980 | 5.558 | 11.514 | 156.58 | 4.22 | 1798.86 | 281.29 | 317.950 |
| JenaClimate | fpzip | Native-C++ | 34657239 | 1.359 | 47.091 | 119.67 | 6.01 | 83.96 | 6.66 | 416.788 |
| JenaClimate | zstd | Native-C++ | 14684718 | 3.208 | 19.953 | 203.33 | 11.40 | 595.64 | 156.76 | 237.197 |
| JenaClimate | lz4 | Native-C++ | 22310279 | 2.111 | 30.314 | 544.70 | 32.55 | 1299.82 | 86.58 | 90.598 |
| JenaClimate | shuffle_zstd | Native-C++ | 26229553 | 1.796 | 35.640 | 216.75 | 5.65 | 450.77 | 80.10 | 222.484 |
| JenaClimate | shuffle_lz4 | Native-C++ | 37014978 | 1.273 | 50.295 | 637.62 | 82.59 | 1279.46 | 149.36 | 77.741 |
| JenaClimate | delta_shuffle_zstd | Native-C++ | 25832037 | 1.823 | 35.100 | 216.24 | 20.59 | 534.04 | 26.39 | 229.780 |
| JenaClimate | Static-CrossColumn-ALP | Native-C++ | 6854262 | 6.872 | 9.313 | 226.10 | 11.76 | 905.87 | 128.42 | 225.112 |
| JenaClimate | Sample-and-Select | Python-Router | 7128158 | 6.608 | 9.685 | 76.89 | 9.85 | 399.93 | 47.65 | 685.824 |
| JenaClimate | OfflineTree-Standard-LODO | Python-Router | 6348092 | 7.420 | 8.626 | 121.14 | 22.37 | 782.33 | 352.38 | 419.521 |
| JenaClimate | AdaEdge-inspired UCB | Python-Router | 9985787 | 4.717 | 13.568 | 152.67 | 14.95 | 535.53 | 89.49 | 368.863 |
| JenaClimate | AdaEdge-inspired UCB-1Mbps | Python-Router | 9961143 | 4.729 | 13.535 | 157.43 | 28.99 | 587.28 | 98.20 | 391.323 |
| JenaClimate | AdaEdge-inspired UCB-100Mbps | Python-Router | 10106486 | 4.661 | 13.732 | 176.48 | 47.50 | 623.80 | 151.26 | 344.146 |
| JenaClimate | M2S-CR | Native-C++ | 6348114 | 7.420 | 8.626 | 203.41 | 16.75 | 838.04 | 111.01 | 270.676 |
| JenaClimate | M2S-E2E-1Mbps | Native-C++ | 6348114 | 7.420 | 8.626 | 202.75 | 6.61 | 1008.62 | 178.90 | 254.482 |
| JenaClimate | M2S-E2E-10Mbps | Native-C++ | 6348114 | 7.420 | 8.626 | 213.52 | 10.80 | 867.78 | 231.64 | 236.910 |
| JenaClimate | M2S-E2E-100Mbps | Native-C++ | 6565516 | 7.174 | 8.921 | 208.12 | 11.99 | 969.12 | 140.40 | 231.972 |
| SyntheticDrift | gorilla | Native-C++ | 1919737 | 1.092 | 58.586 | 623.62 | 88.47 | 701.16 | 39.05 | 4.831 |
| SyntheticDrift | chimp | Native-C++ | 1749527 | 1.199 | 53.391 | 533.94 | 89.77 | 536.03 | 126.50 | 5.068 |
| SyntheticDrift | chimp128 | Native-C++ | 1313317 | 1.597 | 40.079 | 451.14 | 65.79 | 607.84 | 14.29 | 5.417 |
| SyntheticDrift | patas | Native-C++ | 1585811 | 1.322 | 48.395 | 817.60 | 134.84 | 1148.50 | 202.92 | 3.605 |
| SyntheticDrift | elf | Native-C++ | 1270534 | 1.651 | 38.774 | 113.80 | 35.75 | 224.88 | 46.47 | 19.247 |
| SyntheticDrift | alp | Native-C++ | 1137112 | 1.844 | 34.702 | 188.38 | 25.77 | 2744.57 | 881.79 | 12.360 |
| SyntheticDrift | fpzip | Native-C++ | 1667681 | 1.258 | 50.894 | 133.11 | 18.40 | 84.96 | 7.74 | 19.802 |
| SyntheticDrift | zstd | Native-C++ | 1365958 | 1.535 | 41.686 | 271.81 | 38.04 | 835.63 | 171.15 | 14.370 |
| SyntheticDrift | lz4 | Native-C++ | 1581119 | 1.326 | 48.252 | 773.82 | 51.69 | 2264.23 | 408.16 | 2.861 |
| SyntheticDrift | shuffle_zstd | Native-C++ | 1536517 | 1.365 | 46.891 | 335.01 | 66.44 | 920.23 | 94.18 | 9.032 |
| SyntheticDrift | shuffle_lz4 | Native-C++ | 1783575 | 1.176 | 54.430 | 979.51 | 363.88 | 1820.92 | 301.33 | 3.041 |
| SyntheticDrift | delta_shuffle_zstd | Native-C++ | 1522260 | 1.378 | 46.456 | 324.55 | 58.02 | 816.09 | 89.97 | 8.488 |
| SyntheticDrift | Static-CrossColumn-ALP | Native-C++ | 1349889 | 1.554 | 41.195 | 190.38 | 52.07 | 412.02 | 146.83 | 14.414 |
| SyntheticDrift | Sample-and-Select | Python-Router | 1022001 | 2.052 | 31.189 | 62.73 | 9.51 | 482.47 | 195.03 | 37.391 |
| SyntheticDrift | OfflineTree-Standard-LODO | Python-Router | 993841 | 2.110 | 30.330 | 140.89 | 3.06 | 1344.49 | 385.93 | 17.435 |
| SyntheticDrift | AdaEdge-inspired UCB | Python-Router | 1145527 | 1.831 | 34.959 | 125.72 | 27.12 | 684.95 | 258.38 | 19.157 |
| SyntheticDrift | AdaEdge-inspired UCB-1Mbps | Python-Router | 1145920 | 1.830 | 34.971 | 100.38 | 3.29 | 615.31 | 285.78 | 21.949 |
| SyntheticDrift | AdaEdge-inspired UCB-100Mbps | Python-Router | 1261858 | 1.662 | 38.509 | 192.63 | 56.74 | 871.94 | 23.26 | 21.122 |
| SyntheticDrift | M2S-CR | Native-C++ | 997240 | 2.103 | 30.433 | 129.30 | 53.89 | 1281.06 | 139.73 | 16.769 |
| SyntheticDrift | M2S-E2E-1Mbps | Native-C++ | 997240 | 2.103 | 30.433 | 175.84 | 57.12 | 1016.40 | 519.20 | 17.929 |
| SyntheticDrift | M2S-E2E-10Mbps | Native-C++ | 997240 | 2.103 | 30.433 | 160.72 | 13.24 | 1273.63 | 412.47 | 16.356 |
| SyntheticDrift | M2S-E2E-100Mbps | Native-C++ | 1120402 | 1.872 | 34.192 | 266.21 | 55.84 | 1224.44 | 80.62 | 10.162 |
| ETTh2 | gorilla | Native-C++ | 699143 | 1.395 | 45.868 | 440.34 | 91.20 | 462.86 | 351.77 | 2.584 |
| ETTh2 | chimp | Native-C++ | 510983 | 1.909 | 33.524 | 451.76 | 32.73 | 601.05 | 23.69 | 2.505 |
| ETTh2 | chimp128 | Native-C++ | 503443 | 1.938 | 33.029 | 484.14 | 167.35 | 609.96 | 209.74 | 3.285 |
| ETTh2 | patas | Native-C++ | 532696 | 1.831 | 34.948 | 850.58 | 244.10 | 1037.53 | 212.28 | 1.726 |
| ETTh2 | elf | Native-C++ | 576163 | 1.693 | 37.800 | 144.38 | 34.63 | 250.70 | 85.55 | 7.472 |
| ETTh2 | alp | Native-C++ | 788070 | 1.238 | 51.702 | 275.62 | 17.99 | 2409.15 | 69.06 | 4.056 |
| ETTh2 | fpzip | Native-C++ | 636788 | 1.532 | 41.777 | 120.79 | 29.76 | 92.93 | 17.86 | 9.200 |
| ETTh2 | zstd | Native-C++ | 292177 | 3.339 | 19.169 | 254.17 | 23.34 | 761.18 | 77.37 | 5.178 |
| ETTh2 | lz4 | Native-C++ | 448498 | 2.175 | 29.424 | 576.91 | 45.58 | 1803.08 | 234.03 | 1.764 |
| ETTh2 | shuffle_zstd | Native-C++ | 410632 | 2.376 | 26.940 | 223.93 | 59.77 | 624.25 | 183.00 | 6.292 |
| ETTh2 | shuffle_lz4 | Native-C++ | 540210 | 1.806 | 35.441 | 532.20 | 55.57 | 1129.64 | 142.29 | 1.865 |
| ETTh2 | delta_shuffle_zstd | Native-C++ | 432365 | 2.256 | 28.366 | 199.74 | 26.30 | 594.17 | 31.73 | 6.120 |
| ETTh2 | Static-CrossColumn-ALP | Native-C++ | 841458 | 1.159 | 55.205 | 159.62 | 30.19 | 853.99 | 234.88 | 6.339 |
| ETTh2 | Sample-and-Select | Python-Router | 388522 | 2.511 | 25.489 | 54.93 | 9.43 | 718.86 | 147.76 | 22.794 |
| ETTh2 | OfflineTree-Standard-LODO | Python-Router | 323139 | 3.019 | 21.200 | 98.42 | 41.83 | 682.91 | 11.02 | 11.185 |
| ETTh2 | AdaEdge-inspired UCB | Python-Router | 498626 | 1.956 | 32.713 | 130.63 | 6.37 | 632.73 | 59.92 | 8.788 |
| ETTh2 | AdaEdge-inspired UCB-1Mbps | Python-Router | 507786 | 1.921 | 33.314 | 110.11 | 22.23 | 482.00 | 141.53 | 9.801 |
| ETTh2 | AdaEdge-inspired UCB-100Mbps | Python-Router | 498563 | 1.957 | 32.709 | 132.96 | 4.16 | 705.80 | 262.67 | 10.560 |
| ETTh2 | M2S-CR | Native-C++ | 309693 | 3.150 | 20.318 | 192.21 | 25.30 | 746.36 | 246.89 | 7.063 |
| ETTh2 | M2S-E2E-1Mbps | Native-C++ | 309693 | 3.150 | 20.318 | 192.56 | 30.73 | 713.55 | 57.70 | 6.775 |
| ETTh2 | M2S-E2E-10Mbps | Native-C++ | 309897 | 3.148 | 20.331 | 189.28 | 4.19 | 745.89 | 36.75 | 5.837 |
| ETTh2 | M2S-E2E-100Mbps | Native-C++ | 302682 | 3.223 | 19.858 | 228.67 | 53.62 | 737.85 | 58.43 | 5.983 |
| ETTm2 | gorilla | Native-C++ | 2353900 | 1.658 | 38.608 | 699.59 | 79.27 | 784.21 | 169.19 | 7.487 |
| ETTm2 | chimp | Native-C++ | 1721373 | 2.267 | 28.233 | 511.66 | 48.49 | 600.50 | 141.48 | 8.681 |
| ETTm2 | chimp128 | Native-C++ | 1758678 | 2.219 | 28.845 | 436.79 | 47.53 | 565.15 | 195.04 | 9.901 |
| ETTm2 | patas | Native-C++ | 1929611 | 2.022 | 31.649 | 692.68 | 174.61 | 907.19 | 149.01 | 6.666 |
| ETTm2 | elf | Native-C++ | 1933317 | 2.018 | 31.709 | 188.57 | 4.69 | 249.54 | 73.59 | 27.044 |
| ETTm2 | alp | Native-C++ | 3054479 | 1.277 | 50.098 | 227.54 | 22.79 | 1849.97 | 173.93 | 22.747 |
| ETTm2 | fpzip | Native-C++ | 2151081 | 1.814 | 35.281 | 155.62 | 14.62 | 101.99 | 11.74 | 26.759 |
| ETTm2 | zstd | Native-C++ | 984613 | 3.963 | 16.149 | 255.18 | 25.55 | 702.35 | 158.80 | 18.585 |
| ETTm2 | lz4 | Native-C++ | 1548997 | 2.519 | 25.406 | 600.88 | 70.85 | 1548.32 | 254.78 | 7.856 |
| ETTm2 | shuffle_zstd | Native-C++ | 1423667 | 2.741 | 23.350 | 233.66 | 14.58 | 582.87 | 87.20 | 20.019 |
| ETTm2 | shuffle_lz4 | Native-C++ | 1894804 | 2.059 | 31.078 | 628.65 | 130.86 | 1022.64 | 284.28 | 8.137 |
| ETTm2 | delta_shuffle_zstd | Native-C++ | 1450788 | 2.690 | 23.795 | 208.54 | 57.91 | 504.77 | 99.72 | 23.772 |
| ETTm2 | Static-CrossColumn-ALP | Native-C++ | 3475799 | 1.123 | 57.008 | 165.23 | 51.32 | 589.00 | 72.39 | 34.643 |
| ETTm2 | Sample-and-Select | Python-Router | 1292776 | 3.018 | 21.203 | 50.12 | 5.09 | 601.11 | 89.59 | 94.175 |
| ETTm2 | OfflineTree-Standard-LODO | Python-Router | 1065222 | 3.663 | 17.471 | 106.13 | 10.71 | 695.27 | 152.16 | 38.883 |
| ETTm2 | AdaEdge-inspired UCB | Python-Router | 1729895 | 2.256 | 28.373 | 113.61 | 29.56 | 627.14 | 141.54 | 52.037 |
| ETTm2 | AdaEdge-inspired UCB-1Mbps | Python-Router | 1722991 | 2.265 | 28.260 | 130.96 | 6.87 | 623.96 | 159.19 | 50.619 |
| ETTm2 | AdaEdge-inspired UCB-100Mbps | Python-Router | 1725581 | 2.261 | 28.302 | 136.18 | 42.87 | 735.05 | 147.33 | 44.494 |
| ETTm2 | M2S-CR | Native-C++ | 1058289 | 3.687 | 17.358 | 184.97 | 8.38 | 606.87 | 32.51 | 23.087 |
| ETTm2 | M2S-E2E-1Mbps | Native-C++ | 1058289 | 3.687 | 17.358 | 198.18 | 34.80 | 650.19 | 87.21 | 21.916 |
| ETTm2 | M2S-E2E-10Mbps | Native-C++ | 1058289 | 3.687 | 17.358 | 217.01 | 35.45 | 800.02 | 14.64 | 21.839 |
| ETTm2 | M2S-E2E-100Mbps | Native-C++ | 1030749 | 3.786 | 16.906 | 262.21 | 54.69 | 820.97 | 305.39 | 20.468 |
| Weather | gorilla | Native-C++ | 6499894 | 1.362 | 46.989 | 689.47 | 21.51 | 746.35 | 87.27 | 18.494 |
| Weather | chimp | Native-C++ | 5800033 | 1.526 | 41.930 | 547.01 | 35.01 | 580.62 | 67.74 | 16.390 |
| Weather | chimp128 | Native-C++ | 2933196 | 3.018 | 21.205 | 514.84 | 18.88 | 670.74 | 48.17 | 17.649 |
| Weather | patas | Native-C++ | 3377609 | 2.621 | 24.418 | 888.73 | 54.90 | 1386.65 | 150.81 | 11.050 |
| Weather | elf | Native-C++ | 1879940 | 4.709 | 13.591 | 191.96 | 14.75 | 277.41 | 11.56 | 48.507 |
| Weather | alp | Native-C++ | 1633672 | 5.419 | 11.810 | 167.64 | 11.11 | 2975.32 | 401.39 | 71.043 |
| Weather | fpzip | Native-C++ | 5638183 | 1.570 | 40.760 | 151.39 | 1.84 | 95.90 | 2.86 | 61.543 |
| Weather | zstd | Native-C++ | 2481020 | 3.568 | 17.936 | 244.19 | 25.71 | 859.98 | 54.66 | 40.361 |
| Weather | lz4 | Native-C++ | 3689070 | 2.400 | 26.669 | 682.23 | 82.06 | 1400.63 | 899.46 | 14.441 |
| Weather | shuffle_zstd | Native-C++ | 4219392 | 2.098 | 30.503 | 264.88 | 7.07 | 684.82 | 106.80 | 40.761 |
| Weather | shuffle_lz4 | Native-C++ | 5862037 | 1.510 | 42.378 | 931.51 | 112.65 | 1620.57 | 258.62 | 11.868 |
| Weather | delta_shuffle_zstd | Native-C++ | 4188468 | 2.114 | 30.279 | 217.05 | 35.42 | 665.64 | 154.71 | 42.130 |
| Weather | Static-CrossColumn-ALP | Native-C++ | 1302535 | 6.797 | 9.416 | 211.64 | 2.33 | 1193.48 | 110.27 | 44.643 |
| Weather | Sample-and-Select | Python-Router | 1315862 | 6.728 | 9.513 | 80.20 | 6.47 | 415.32 | 36.03 | 158.966 |
| Weather | OfflineTree-Standard-LODO | Python-Router | 1202443 | 7.362 | 8.693 | 149.80 | 26.91 | 977.77 | 39.72 | 79.326 |
| Weather | AdaEdge-inspired UCB | Python-Router | 1863610 | 4.750 | 13.472 | 138.95 | 42.96 | 719.06 | 200.37 | 80.701 |
| Weather | AdaEdge-inspired UCB-1Mbps | Python-Router | 1861752 | 4.755 | 13.459 | 171.21 | 16.73 | 811.20 | 39.48 | 71.062 |
| Weather | AdaEdge-inspired UCB-100Mbps | Python-Router | 1954980 | 4.528 | 14.133 | 166.28 | 56.01 | 613.02 | 285.20 | 78.551 |
| Weather | M2S-CR | Native-C++ | 1218236 | 7.267 | 8.807 | 205.46 | 7.69 | 1279.70 | 175.93 | 46.646 |
| Weather | M2S-E2E-1Mbps | Native-C++ | 1218236 | 7.267 | 8.807 | 227.09 | 24.33 | 1308.19 | 104.02 | 45.264 |
| Weather | M2S-E2E-10Mbps | Native-C++ | 1217338 | 7.272 | 8.800 | 203.78 | 17.33 | 1279.26 | 72.03 | 45.378 |
| Weather | M2S-E2E-100Mbps | Native-C++ | 1319272 | 6.710 | 9.537 | 242.12 | 43.39 | 960.94 | 519.76 | 43.022 |
| ExchangeRate | gorilla | Native-C++ | 372574 | 1.303 | 49.100 | 629.89 | 29.27 | 817.31 | 21.37 | 0.873 |
| ExchangeRate | chimp | Native-C++ | 350562 | 1.385 | 46.200 | 518.53 | 9.57 | 589.80 | 24.96 | 0.982 |
| ExchangeRate | chimp128 | Native-C++ | 315362 | 1.540 | 41.561 | 396.22 | 5.72 | 530.39 | 19.69 | 1.326 |
| ExchangeRate | patas | Native-C++ | 408305 | 1.189 | 53.809 | 837.85 | 43.07 | 1152.67 | 10.28 | 0.806 |
| ExchangeRate | elf | Native-C++ | 139710 | 3.476 | 18.412 | 184.64 | 12.56 | 255.06 | 19.07 | 3.782 |
| ExchangeRate | alp | Native-C++ | 140532 | 3.456 | 18.520 | 158.76 | 5.09 | 2861.30 | 275.42 | 3.150 |
| ExchangeRate | fpzip | Native-C++ | 332643 | 1.460 | 43.838 | 143.48 | 3.84 | 96.35 | 3.51 | 3.417 |
| ExchangeRate | zstd | Native-C++ | 327750 | 1.482 | 43.193 | 150.10 | 4.40 | 703.37 | 53.54 | 3.337 |
| ExchangeRate | lz4 | Native-C++ | 372822 | 1.303 | 49.133 | 634.78 | 18.10 | 2268.29 | 93.94 | 0.822 |
| ExchangeRate | shuffle_zstd | Native-C++ | 367598 | 1.321 | 48.445 | 428.61 | 15.18 | 1316.74 | 58.58 | 1.238 |
| ExchangeRate | shuffle_lz4 | Native-C++ | 376083 | 1.291 | 49.563 | 1022.39 | 155.92 | 1562.35 | 299.37 | 0.742 |
| ExchangeRate | delta_shuffle_zstd | Native-C++ | 368240 | 1.319 | 48.529 | 277.54 | 15.11 | 795.83 | 44.96 | 1.923 |
| ExchangeRate | Static-CrossColumn-ALP | Native-C++ | 124272 | 3.908 | 16.377 | 193.65 | 16.03 | 1458.60 | 46.69 | 2.685 |
| ExchangeRate | Sample-and-Select | Python-Router | 130465 | 3.722 | 17.194 | 54.52 | 9.82 | 310.45 | 20.09 | 12.046 |
| ExchangeRate | OfflineTree-Standard-LODO | Python-Router | 132169 | 3.674 | 17.418 | 109.02 | 11.37 | 1210.15 | 120.31 | 5.079 |
| ExchangeRate | AdaEdge-inspired UCB | Python-Router | 229002 | 2.121 | 30.179 | 131.71 | 9.14 | 655.82 | 25.70 | 4.654 |
| ExchangeRate | AdaEdge-inspired UCB-1Mbps | Python-Router | 226329 | 2.146 | 29.827 | 135.35 | 2.75 | 658.76 | 2.90 | 3.710 |
| ExchangeRate | AdaEdge-inspired UCB-100Mbps | Python-Router | 229568 | 2.115 | 30.254 | 136.98 | 9.34 | 671.23 | 21.04 | 3.743 |
| ExchangeRate | M2S-CR | Native-C++ | 135157 | 3.593 | 17.812 | 152.33 | 2.29 | 1722.94 | 128.26 | 3.252 |
| ExchangeRate | M2S-E2E-1Mbps | Native-C++ | 135157 | 3.593 | 17.812 | 140.15 | 14.39 | 1716.11 | 42.11 | 4.393 |
| ExchangeRate | M2S-E2E-10Mbps | Native-C++ | 136132 | 3.567 | 17.940 | 152.98 | 2.61 | 1732.03 | 82.14 | 3.374 |
| ExchangeRate | M2S-E2E-100Mbps | Native-C++ | 142593 | 3.406 | 18.792 | 155.52 | 10.67 | 2017.41 | 130.12 | 3.287 |
| NationalIllness | gorilla | Native-C++ | 26842 | 2.015 | 31.756 | 513.64 | 79.74 | 812.19 | 70.32 | 0.160 |
| NationalIllness | chimp | Native-C++ | 26818 | 2.017 | 31.728 | 385.24 | 20.52 | 605.77 | 41.99 | 0.157 |
| NationalIllness | chimp128 | Native-C++ | 30923 | 1.749 | 36.584 | 381.59 | 6.88 | 568.44 | 8.34 | 0.165 |
| NationalIllness | patas | Native-C++ | 34511 | 1.568 | 40.829 | 632.40 | 36.09 | 1052.47 | 57.78 | 0.096 |
| NationalIllness | elf | Native-C++ | 22911 | 2.361 | 27.106 | 142.43 | 3.59 | 237.95 | 2.36 | 0.382 |
| NationalIllness | alp | Native-C++ | 21596 | 2.505 | 25.550 | 151.80 | 6.64 | 1269.62 | 597.06 | 0.417 |
| NationalIllness | fpzip | Native-C++ | 43927 | 1.231 | 51.969 | 127.75 | 0.81 | 85.84 | 6.54 | 0.433 |
| NationalIllness | zstd | Native-C++ | 26014 | 2.079 | 30.777 | 189.92 | 0.27 | 688.68 | 23.63 | 0.291 |
| NationalIllness | lz4 | Native-C++ | 36171 | 1.496 | 42.793 | 547.51 | 20.05 | 1540.45 | 26.21 | 0.109 |
| NationalIllness | shuffle_zstd | Native-C++ | 24429 | 2.214 | 28.902 | 340.53 | 9.45 | 962.36 | 21.12 | 0.207 |
| NationalIllness | shuffle_lz4 | Native-C++ | 25473 | 2.124 | 30.137 | 887.46 | 44.69 | 1607.46 | 89.53 | 0.064 |
| NationalIllness | delta_shuffle_zstd | Native-C++ | 24375 | 2.219 | 28.838 | 294.31 | 25.49 | 718.46 | 79.63 | 0.417 |
| NationalIllness | Static-CrossColumn-ALP | Native-C++ | 20528 | 2.635 | 24.286 | 173.30 | 2.95 | 1315.82 | 105.57 | 0.329 |
| NationalIllness | Sample-and-Select | Python-Router | 22369 | 2.418 | 26.464 | 84.92 | 3.21 | 802.03 | 28.06 | 0.658 |
| NationalIllness | OfflineTree-Standard-LODO | Python-Router | 22240 | 2.432 | 26.312 | 111.43 | 0.55 | 1010.18 | 8.44 | 0.512 |
| NationalIllness | AdaEdge-inspired UCB | Python-Router | 23695 | 2.283 | 28.033 | 119.55 | 4.98 | 840.82 | 58.88 | 0.663 |
| NationalIllness | AdaEdge-inspired UCB-1Mbps | Python-Router | 23695 | 2.283 | 28.033 | 110.20 | 16.76 | 773.71 | 77.47 | 0.654 |
| NationalIllness | AdaEdge-inspired UCB-100Mbps | Python-Router | 23435 | 2.308 | 27.726 | 142.54 | 4.57 | 618.07 | 59.62 | 0.551 |
| NationalIllness | M2S-CR | Native-C++ | 22240 | 2.432 | 26.312 | 157.48 | 4.90 | 1000.93 | 49.97 | 0.355 |
| NationalIllness | M2S-E2E-1Mbps | Native-C++ | 22240 | 2.432 | 26.312 | 157.57 | 10.16 | 998.54 | 49.74 | 0.357 |
| NationalIllness | M2S-E2E-10Mbps | Native-C++ | 22240 | 2.432 | 26.312 | 149.95 | 12.31 | 901.04 | 138.25 | 0.390 |
| NationalIllness | M2S-E2E-100Mbps | Native-C++ | 21690 | 2.494 | 25.661 | 213.44 | 11.95 | 1001.50 | 26.90 | 0.256 |
| Electricity | gorilla | Native-C++ | 14753852 | 4.578 | 13.979 | 776.97 | 11.66 | 850.11 | 21.12 | 88.453 |
| Electricity | chimp | Native-C++ | 19184574 | 3.521 | 18.177 | 429.16 | 3.97 | 593.50 | 12.72 | 169.751 |
| Electricity | chimp128 | Native-C++ | 26554282 | 2.544 | 25.159 | 490.12 | 46.03 | 537.23 | 28.67 | 149.092 |
| Electricity | patas | Native-C++ | 27056967 | 2.497 | 25.636 | 741.08 | 22.05 | 942.06 | 146.05 | 101.029 |
| Electricity | elf | Native-C++ | 16174381 | 4.176 | 15.325 | 166.00 | 4.58 | 288.33 | 14.21 | 412.715 |
| Electricity | alp | Native-C++ | 11424578 | 5.913 | 10.824 | 168.36 | 3.98 | 1692.66 | 335.15 | 410.231 |
| Electricity | fpzip | Native-C++ | 53173708 | 1.270 | 50.380 | 122.45 | 3.34 | 83.37 | 2.53 | 576.540 |
| Electricity | zstd | Native-C++ | 15994459 | 4.223 | 15.154 | 294.08 | 11.87 | 526.58 | 45.80 | 240.349 |
| Electricity | lz4 | Native-C++ | 28549121 | 2.366 | 27.049 | 611.21 | 5.99 | 1350.62 | 108.09 | 119.232 |
| Electricity | shuffle_zstd | Native-C++ | 12120824 | 5.573 | 11.484 | 467.07 | 13.10 | 743.76 | 20.10 | 153.430 |
| Electricity | shuffle_lz4 | Native-C++ | 16227830 | 4.163 | 15.375 | 1254.86 | 130.94 | 1258.18 | 290.43 | 63.379 |
| Electricity | delta_shuffle_zstd | Native-C++ | 13370583 | 5.052 | 12.668 | 398.82 | 15.41 | 660.35 | 37.05 | 179.888 |
| Electricity | Static-CrossColumn-ALP | Native-C++ | 10751011 | 6.283 | 10.186 | 270.77 | 7.13 | 950.68 | 29.14 | 256.511 |
| Electricity | Sample-and-Select | Python-Router | 11893846 | 5.679 | 11.269 | 91.79 | 4.15 | 761.33 | 69.01 | 748.150 |
| Electricity | OfflineTree-Standard-LODO | Python-Router | 10774079 | 6.270 | 10.208 | 125.95 | 14.01 | 960.30 | 17.98 | 590.311 |
| Electricity | AdaEdge-inspired UCB | Python-Router | 13331609 | 5.067 | 12.631 | 155.17 | 3.91 | 723.87 | 122.19 | 491.467 |
| Electricity | AdaEdge-inspired UCB-1Mbps | Python-Router | 13321622 | 5.071 | 12.622 | 153.70 | 5.59 | 726.28 | 55.99 | 491.027 |
| Electricity | AdaEdge-inspired UCB-100Mbps | Python-Router | 13488564 | 5.008 | 12.780 | 191.28 | 10.72 | 724.77 | 68.05 | 376.492 |
| Electricity | M2S-CR | Native-C++ | 10768201 | 6.273 | 10.202 | 174.67 | 2.88 | 981.96 | 31.72 | 389.728 |
| Electricity | M2S-E2E-1Mbps | Native-C++ | 10768201 | 6.273 | 10.202 | 179.45 | 12.26 | 962.80 | 29.05 | 407.487 |
| Electricity | M2S-E2E-10Mbps | Native-C++ | 10767134 | 6.274 | 10.201 | 174.33 | 12.33 | 1072.13 | 62.83 | 396.695 |
| Electricity | M2S-E2E-100Mbps | Native-C++ | 10916434 | 6.188 | 10.343 | 213.86 | 9.50 | 1228.10 | 173.89 | 332.635 |
| Traffic | gorilla | Native-C++ | 110509646 | 1.095 | 58.459 | 486.32 | 5.39 | 538.54 | 23.30 | 257.467 |
| Traffic | chimp | Native-C++ | 105857642 | 1.143 | 55.998 | 378.08 | 12.84 | 423.61 | 4.18 | 321.959 |
| Traffic | chimp128 | Native-C++ | 83010065 | 1.457 | 43.912 | 317.38 | 8.78 | 412.22 | 20.04 | 402.890 |
| Traffic | patas | Native-C++ | 103137853 | 1.173 | 54.560 | 492.61 | 32.40 | 682.91 | 73.64 | 253.505 |
| Traffic | elf | Native-C++ | 34451705 | 3.512 | 18.225 | 159.42 | 1.56 | 225.40 | 6.55 | 797.076 |
| Traffic | alp | Native-C++ | 25067056 | 4.826 | 13.260 | 159.17 | 4.49 | 1394.77 | 160.70 | 783.694 |
| Traffic | fpzip | Native-C++ | 100378137 | 1.205 | 53.100 | 115.89 | 3.58 | 77.45 | 2.97 | 1102.715 |
| Traffic | zstd | Native-C++ | 57565188 | 2.102 | 30.452 | 181.12 | 1.29 | 644.77 | 18.05 | 731.885 |
| Traffic | lz4 | Native-C++ | 70560831 | 1.715 | 37.327 | 413.14 | 8.56 | 1077.79 | 57.89 | 301.526 |
| Traffic | shuffle_zstd | Native-C++ | 101344552 | 1.194 | 53.611 | 234.31 | 16.84 | 889.23 | 119.93 | 540.289 |
| Traffic | shuffle_lz4 | Native-C++ | 102198386 | 1.184 | 54.063 | 696.30 | 23.78 | 993.07 | 176.64 | 185.623 |
| Traffic | delta_shuffle_zstd | Native-C++ | 104410333 | 1.159 | 55.233 | 232.23 | 6.56 | 661.51 | 41.29 | 540.166 |
| Traffic | Static-CrossColumn-ALP | Native-C++ | 20685469 | 5.849 | 10.943 | 258.73 | 10.12 | 619.31 | 13.83 | 484.520 |
| Traffic | Sample-and-Select | Python-Router | 21803443 | 5.549 | 11.534 | 95.43 | 5.31 | 444.42 | 63.31 | 1360.194 |
| Traffic | OfflineTree-Standard-LODO | Python-Router | 20776309 | 5.823 | 10.991 | 118.31 | 5.26 | 622.87 | 49.67 | 1107.830 |
| Traffic | AdaEdge-inspired UCB | Python-Router | 25892289 | 4.673 | 13.697 | 124.81 | 2.78 | 593.05 | 16.10 | 999.234 |
| Traffic | AdaEdge-inspired UCB-1Mbps | Python-Router | 25871900 | 4.676 | 13.686 | 122.25 | 6.76 | 568.75 | 22.33 | 1043.855 |
| Traffic | AdaEdge-inspired UCB-100Mbps | Python-Router | 27737577 | 4.362 | 14.673 | 155.04 | 1.92 | 656.10 | 32.39 | 837.176 |
| Traffic | M2S-CR | Native-C++ | 20449192 | 5.916 | 10.818 | 149.22 | 6.15 | 656.27 | 25.85 | 827.914 |
| Traffic | M2S-E2E-1Mbps | Native-C++ | 20443768 | 5.918 | 10.815 | 148.98 | 6.34 | 649.21 | 39.12 | 874.209 |
| Traffic | M2S-E2E-10Mbps | Native-C++ | 20437420 | 5.920 | 10.811 | 149.94 | 11.25 | 622.06 | 131.55 | 865.403 |
| Traffic | M2S-E2E-100Mbps | Native-C++ | 22351632 | 5.413 | 11.824 | 185.16 | 4.60 | 843.93 | 22.65 | 688.448 |
| ElectricityLD | gorilla | Native-C++ | 269959136 | 1.538 | 41.616 | 560.60 | 134.58 | 564.07 | 83.58 | 850.635 |
| ElectricityLD | chimp | Native-C++ | 259965704 | 1.597 | 40.076 | 527.80 | 37.98 | 502.51 | 34.81 | 883.881 |
| ElectricityLD | chimp128 | Native-C++ | 134719446 | 3.082 | 20.768 | 476.44 | 104.92 | 531.60 | 138.39 | 947.846 |
| ElectricityLD | patas | Native-C++ | 184397726 | 2.251 | 28.426 | 657.39 | 70.09 | 799.99 | 105.10 | 677.582 |
| ElectricityLD | elf | Native-C++ | 273685359 | 1.517 | 42.191 | 154.48 | 28.01 | 227.17 | 27.80 | 3280.301 |
| ElectricityLD | alp | Native-C++ | 287320838 | 1.445 | 44.293 | 207.74 | 38.42 | 987.48 | 234.62 | 2288.586 |
| ElectricityLD | fpzip | Native-C++ | 247122407 | 1.680 | 38.096 | 141.47 | 13.22 | 95.08 | 11.32 | 3198.025 |
| ElectricityLD | zstd | Native-C++ | 95148520 | 4.363 | 14.668 | 286.36 | 34.33 | 755.12 | 117.77 | 1568.304 |
| ElectricityLD | lz4 | Native-C++ | 146193791 | 2.840 | 22.537 | 672.78 | 38.75 | 1034.12 | 80.28 | 688.049 |
| ElectricityLD | shuffle_zstd | Native-C++ | 246075575 | 1.687 | 37.935 | 267.72 | 29.23 | 600.84 | 121.13 | 1751.445 |
| ElectricityLD | shuffle_lz4 | Native-C++ | 273948515 | 1.515 | 42.231 | 646.25 | 190.11 | 920.02 | 244.58 | 730.382 |
| ElectricityLD | delta_shuffle_zstd | Native-C++ | 246878017 | 1.682 | 38.058 | 230.56 | 36.07 | 518.10 | 156.78 | 1880.902 |
| ElectricityLD | Static-CrossColumn-ALP | Native-C++ | 273966903 | 1.515 | 42.234 | 202.69 | 24.26 | 758.19 | 65.10 | 2328.346 |
| ElectricityLD | Sample-and-Select | Python-Router | 122153295 | 3.399 | 18.831 | 59.67 | 13.04 | 562.31 | 135.36 | 7165.916 |
| ElectricityLD | OfflineTree-Standard-LODO | Python-Router | 215357056 | 1.928 | 33.199 | 133.21 | 15.89 | 892.51 | 135.27 | 3350.326 |
| ElectricityLD | AdaEdge-inspired UCB | Python-Router | 174259979 | 2.382 | 26.864 | 158.75 | 21.41 | 633.33 | 125.76 | 3440.303 |
| ElectricityLD | AdaEdge-inspired UCB-1Mbps | Python-Router | 174310137 | 2.382 | 26.871 | 139.15 | 25.36 | 592.13 | 137.18 | 3630.602 |
| ElectricityLD | AdaEdge-inspired UCB-100Mbps | Python-Router | 174044886 | 2.385 | 26.830 | 150.69 | 17.39 | 729.01 | 109.44 | 3032.711 |
| ElectricityLD | M2S-CR | Native-C++ | 95267384 | 4.358 | 14.686 | 202.18 | 42.30 | 762.47 | 191.68 | 2427.117 |
| ElectricityLD | M2S-E2E-1Mbps | Native-C++ | 95267384 | 4.358 | 14.686 | 217.36 | 21.45 | 779.12 | 48.68 | 2379.987 |
| ElectricityLD | M2S-E2E-10Mbps | Native-C++ | 95267384 | 4.358 | 14.686 | 216.75 | 11.32 | 717.82 | 105.57 | 2214.800 |
| ElectricityLD | M2S-E2E-100Mbps | Native-C++ | 101273366 | 4.099 | 15.612 | 309.84 | 36.08 | 687.69 | 93.24 | 1572.197 |
| UCIHydraulic | gorilla | Native-C++ | 13108256 | 1.373 | 46.626 | 745.68 | 38.33 | 801.77 | 38.70 | 34.458 |
| UCIHydraulic | chimp | Native-C++ | 12079181 | 1.490 | 42.965 | 538.42 | 18.57 | 620.52 | 1.52 | 35.284 |
| UCIHydraulic | chimp128 | Native-C++ | 5553368 | 3.240 | 19.753 | 532.00 | 29.47 | 707.88 | 50.25 | 36.957 |
| UCIHydraulic | patas | Native-C++ | 7382775 | 2.437 | 26.260 | 827.03 | 49.59 | 1219.26 | 37.31 | 29.349 |
| UCIHydraulic | elf | Native-C++ | 3765679 | 4.778 | 13.394 | 205.70 | 1.30 | 280.27 | 10.91 | 88.110 |
| UCIHydraulic | alp | Native-C++ | 3166694 | 5.682 | 11.264 | 171.72 | 1.62 | 3129.02 | 227.06 | 105.210 |
| UCIHydraulic | fpzip | Native-C++ | 11517966 | 1.562 | 40.969 | 149.87 | 2.90 | 101.44 | 0.04 | 122.718 |
| UCIHydraulic | zstd | Native-C++ | 4433741 | 4.058 | 15.771 | 295.81 | 7.30 | 976.24 | 40.97 | 64.284 |
| UCIHydraulic | lz4 | Native-C++ | 7292637 | 2.467 | 25.940 | 689.10 | 57.78 | 1916.05 | 47.88 | 28.511 |
| UCIHydraulic | shuffle_zstd | Native-C++ | 10958162 | 1.642 | 38.978 | 240.98 | 2.57 | 725.85 | 42.61 | 76.353 |
| UCIHydraulic | shuffle_lz4 | Native-C++ | 12958080 | 1.389 | 46.092 | 935.69 | 21.58 | 1592.29 | 55.70 | 20.311 |
| UCIHydraulic | delta_shuffle_zstd | Native-C++ | 11334547 | 1.587 | 40.317 | 225.70 | 15.09 | 648.70 | 15.39 | 81.867 |
| UCIHydraulic | Static-CrossColumn-ALP | Native-C++ | 2784062 | 6.463 | 9.903 | 272.16 | 15.33 | 1016.99 | 15.63 | 69.459 |
| UCIHydraulic | Sample-and-Select | Python-Router | 3221954 | 5.584 | 11.460 | 70.02 | 0.41 | 364.43 | 39.69 | 264.513 |
| UCIHydraulic | OfflineTree-Standard-LODO | Python-Router | 2930738 | 6.139 | 10.425 | 129.60 | 6.63 | 1213.79 | 74.96 | 141.851 |
| UCIHydraulic | AdaEdge-inspired UCB | Python-Router | 4813732 | 3.738 | 17.122 | 162.40 | 3.17 | 794.57 | 24.45 | 113.707 |
| UCIHydraulic | AdaEdge-inspired UCB-1Mbps | Python-Router | 4830834 | 3.725 | 17.183 | 164.62 | 7.60 | 780.90 | 10.69 | 117.697 |
| UCIHydraulic | AdaEdge-inspired UCB-100Mbps | Python-Router | 4998430 | 3.600 | 17.779 | 184.82 | 7.28 | 849.19 | 24.76 | 101.392 |
| UCIHydraulic | M2S-CR | Native-C++ | 2847019 | 6.320 | 10.127 | 189.74 | 5.37 | 1337.52 | 109.75 | 98.112 |
| UCIHydraulic | M2S-E2E-1Mbps | Native-C++ | 2847019 | 6.320 | 10.127 | 190.85 | 2.22 | 1271.12 | 30.89 | 94.915 |
| UCIHydraulic | M2S-E2E-10Mbps | Native-C++ | 2846532 | 6.321 | 10.125 | 191.96 | 7.77 | 1282.46 | 104.81 | 97.825 |
| UCIHydraulic | M2S-E2E-100Mbps | Native-C++ | 3007484 | 5.983 | 10.698 | 199.20 | 4.01 | 1632.43 | 97.39 | 96.314 |
| UCIGasDrift | gorilla | Native-C++ | 13759072 | 1.035 | 61.822 | 675.63 | 32.62 | 698.44 | 44.68 | 21.388 |
| UCIGasDrift | chimp | Native-C++ | 12735235 | 1.118 | 57.222 | 515.95 | 18.41 | 548.23 | 25.61 | 33.738 |
| UCIGasDrift | chimp128 | Native-C++ | 12549725 | 1.135 | 56.388 | 397.57 | 13.00 | 495.76 | 3.52 | 37.008 |
| UCIGasDrift | patas | Native-C++ | 15462198 | 0.921 | 69.474 | 928.89 | 13.79 | 991.90 | 12.92 | 15.570 |
| UCIGasDrift | elf | Native-C++ | 7608649 | 1.872 | 34.187 | 151.86 | 2.89 | 209.53 | 5.49 | 94.141 |
| UCIGasDrift | alp | Native-C++ | 6173896 | 2.307 | 27.740 | 166.37 | 4.51 | 2784.70 | 230.83 | 87.671 |
| UCIGasDrift | fpzip | Native-C++ | 11980486 | 1.189 | 53.830 | 126.65 | 0.31 | 80.91 | 2.08 | 114.643 |
| UCIGasDrift | zstd | Native-C++ | 13137411 | 1.084 | 59.029 | 194.29 | 3.90 | 730.00 | 36.43 | 74.191 |
| UCIGasDrift | lz4 | Native-C++ | 14060198 | 1.013 | 63.175 | 1373.58 | 72.59 | 2456.14 | 230.69 | 12.293 |
| UCIGasDrift | shuffle_zstd | Native-C++ | 12363051 | 1.152 | 55.549 | 380.58 | 11.16 | 1329.07 | 78.82 | 38.262 |
| UCIGasDrift | shuffle_lz4 | Native-C++ | 12557408 | 1.134 | 56.423 | 1214.09 | 18.57 | 1576.57 | 63.86 | 12.025 |
| UCIGasDrift | delta_shuffle_zstd | Native-C++ | 12615155 | 1.129 | 56.682 | 317.98 | 9.92 | 1160.37 | 38.21 | 45.977 |
| UCIGasDrift | Static-CrossColumn-ALP | Native-C++ | 5388155 | 2.644 | 24.210 | 269.83 | 4.84 | 1007.71 | 25.68 | 53.815 |
| UCIGasDrift | Sample-and-Select | Python-Router | 5442157 | 2.617 | 24.453 | 118.65 | 10.19 | 730.94 | 68.01 | 124.780 |
| UCIGasDrift | OfflineTree-Standard-LODO | Python-Router | 5319346 | 2.678 | 23.901 | 141.66 | 4.12 | 999.34 | 62.46 | 103.277 |
| UCIGasDrift | AdaEdge-inspired UCB | Python-Router | 5679315 | 2.508 | 25.518 | 141.11 | 4.32 | 875.82 | 3.44 | 104.203 |
| UCIGasDrift | AdaEdge-inspired UCB-1Mbps | Python-Router | 5677889 | 2.509 | 25.512 | 142.43 | 0.46 | 907.88 | 53.18 | 109.792 |
| UCIGasDrift | AdaEdge-inspired UCB-100Mbps | Python-Router | 5705060 | 2.497 | 25.634 | 195.34 | 7.53 | 948.36 | 80.50 | 76.032 |
| UCIGasDrift | M2S-CR | Native-C++ | 5323032 | 2.676 | 23.917 | 180.78 | 6.00 | 940.72 | 67.12 | 84.215 |
| UCIGasDrift | M2S-E2E-1Mbps | Native-C++ | 5323032 | 2.676 | 23.917 | 180.62 | 2.74 | 973.85 | 81.87 | 83.131 |
| UCIGasDrift | M2S-E2E-10Mbps | Native-C++ | 5323032 | 2.676 | 23.917 | 183.11 | 3.07 | 999.79 | 6.74 | 79.792 |
| UCIGasDrift | M2S-E2E-100Mbps | Native-C++ | 5584443 | 2.551 | 25.092 | 249.85 | 11.94 | 1101.63 | 14.37 | 60.382 |
| UCIHARInertial | gorilla | Native-C++ | 47255719 | 1.004 | 63.727 | 602.06 | 34.48 | 649.36 | 31.69 | 85.819 |
| UCIHARInertial | chimp | Native-C++ | 42619719 | 1.114 | 57.476 | 442.32 | 11.02 | 508.04 | 2.54 | 110.888 |
| UCIHARInertial | chimp128 | Native-C++ | 42614543 | 1.114 | 57.469 | 351.82 | 6.74 | 458.59 | 11.91 | 137.493 |
| UCIHARInertial | patas | Native-C++ | 52666684 | 0.901 | 71.025 | 713.79 | 50.51 | 919.21 | 15.23 | 68.599 |
| UCIHARInertial | elf | Native-C++ | 24450069 | 1.941 | 32.973 | 145.43 | 2.08 | 202.61 | 9.35 | 330.692 |
| UCIHARInertial | alp | Native-C++ | 22975678 | 2.066 | 30.984 | 164.10 | 2.72 | 2386.88 | 31.35 | 294.241 |
| UCIHARInertial | fpzip | Native-C++ | 40657509 | 1.167 | 54.829 | 116.03 | 0.41 | 78.04 | 1.69 | 438.637 |
| UCIHARInertial | zstd | Native-C++ | 45175934 | 1.051 | 60.923 | 338.90 | 16.15 | 766.50 | 20.00 | 140.730 |
| UCIHARInertial | lz4 | Native-C++ | 47728528 | 0.994 | 64.365 | 1374.42 | 61.29 | 2510.53 | 181.18 | 36.078 |
| UCIHARInertial | shuffle_zstd | Native-C++ | 41951523 | 1.131 | 56.574 | 359.69 | 1.35 | 1266.71 | 36.02 | 132.887 |
| UCIHARInertial | shuffle_lz4 | Native-C++ | 42918400 | 1.106 | 57.878 | 941.36 | 53.83 | 1450.35 | 219.12 | 51.882 |
| UCIHARInertial | delta_shuffle_zstd | Native-C++ | 43261479 | 1.097 | 58.341 | 299.48 | 11.42 | 1096.95 | 31.46 | 177.899 |
| UCIHARInertial | Static-CrossColumn-ALP | Native-C++ | 22601007 | 2.100 | 30.479 | 199.19 | 5.66 | 1003.99 | 107.44 | 248.840 |
| UCIHARInertial | Sample-and-Select | Python-Router | 23254213 | 2.041 | 31.360 | 54.36 | 0.37 | 238.99 | 5.04 | 885.084 |
| UCIHARInertial | OfflineTree-Standard-LODO | Python-Router | 22636610 | 2.097 | 30.527 | 110.40 | 2.50 | 1394.66 | 51.51 | 430.614 |
| UCIHARInertial | AdaEdge-inspired UCB | Python-Router | 31236949 | 1.519 | 42.125 | 124.30 | 3.16 | 545.03 | 42.28 | 386.285 |
| UCIHARInertial | AdaEdge-inspired UCB-1Mbps | Python-Router | 31207781 | 1.521 | 42.086 | 129.27 | 4.17 | 555.44 | 14.13 | 377.621 |
| UCIHARInertial | AdaEdge-inspired UCB-100Mbps | Python-Router | 31825025 | 1.491 | 42.918 | 138.92 | 1.88 | 595.65 | 9.30 | 356.392 |
| UCIHARInertial | M2S-CR | Native-C++ | 22449858 | 2.114 | 30.275 | 145.77 | 3.60 | 477.63 | 28.60 | 337.934 |
| UCIHARInertial | M2S-E2E-1Mbps | Native-C++ | 22449525 | 2.114 | 30.275 | 143.27 | 3.98 | 472.67 | 18.48 | 337.034 |
| UCIHARInertial | M2S-E2E-10Mbps | Native-C++ | 22442695 | 2.115 | 30.265 | 144.19 | 3.48 | 471.83 | 2.43 | 335.784 |
| UCIHARInertial | M2S-E2E-100Mbps | Native-C++ | 22551313 | 2.104 | 30.412 | 159.98 | 3.12 | 1188.46 | 476.63 | 307.062 |


## Ablations

| Dataset | Method | Path | Bytes | CR | bpv | Encode MB/s | Encode IQR | Decode MB/s | Decode IQR | Encode P95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | M2S-Uni-Router | Native-C++ | 296720 | 3.288 | 19.467 | 228.20 | 47.09 | 838.67 | 70.37 | 5.033 |
| ETTh1 | M2S-MV-Fixed-ALP | Native-C++ | 861066 | 1.133 | 56.491 | 237.26 | 8.92 | 2945.34 | 120.31 | 4.184 |
| ETTh1 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 477788 | 2.042 | 31.346 | 196.74 | 7.63 | 667.15 | 95.89 | 5.056 |
| ETTh1 | M2S-MV-NoFallback | Native-C++ | 488654 | 1.996 | 32.059 | 164.00 | 2.11 | 809.39 | 60.47 | 6.874 |
| ETTh1 | M2S-Full-CR | Native-C++ | 296720 | 3.288 | 19.467 | 169.10 | 3.50 | 615.43 | 105.13 | 6.485 |
| ETTh1 | Static-CrossColumn-ALP | Native-C++ | 861066 | 1.133 | 56.491 | 294.72 | 4.81 | 2760.23 | 48.51 | 3.399 |
| ETTm1 | M2S-Uni-Router | Native-C++ | 1090588 | 3.578 | 17.887 | 243.01 | 5.41 | 830.54 | 39.36 | 16.412 |
| ETTm1 | M2S-MV-Fixed-ALP | Native-C++ | 3421281 | 1.141 | 56.114 | 237.80 | 3.00 | 2413.86 | 45.01 | 17.495 |
| ETTm1 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1815678 | 2.149 | 29.780 | 200.43 | 15.92 | 670.40 | 34.12 | 21.115 |
| ETTm1 | M2S-MV-NoFallback | Native-C++ | 1901035 | 2.053 | 31.180 | 174.31 | 13.36 | 701.80 | 50.69 | 23.508 |
| ETTm1 | M2S-Full-CR | Native-C++ | 1095981 | 3.560 | 17.976 | 217.97 | 8.63 | 828.59 | 22.96 | 18.339 |
| ETTm1 | Static-CrossColumn-ALP | Native-C++ | 3426320 | 1.139 | 56.197 | 274.45 | 32.34 | 2224.36 | 75.79 | 15.670 |
| AppliancesEnergy | M2S-Uni-Router | Native-C++ | 1536786 | 2.877 | 22.249 | 411.08 | 7.88 | 682.63 | 16.16 | 12.599 |
| AppliancesEnergy | M2S-MV-Fixed-ALP | Native-C++ | 2575635 | 1.716 | 37.289 | 126.73 | 10.37 | 2435.80 | 561.73 | 37.329 |
| AppliancesEnergy | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1693292 | 2.611 | 24.515 | 157.12 | 34.89 | 715.43 | 207.01 | 30.842 |
| AppliancesEnergy | M2S-MV-NoFallback | Native-C++ | 2019187 | 2.189 | 29.233 | 232.38 | 23.81 | 607.28 | 132.13 | 21.688 |
| AppliancesEnergy | M2S-Full-CR | Native-C++ | 1420208 | 3.113 | 20.561 | 298.01 | 6.16 | 735.80 | 8.75 | 15.730 |
| AppliancesEnergy | Static-CrossColumn-ALP | Native-C++ | 2875227 | 1.537 | 41.626 | 162.23 | 9.65 | 1270.87 | 134.56 | 27.928 |
| AirQualityUCI | M2S-Uni-Router | Native-C++ | 187059 | 5.202 | 12.302 | 156.81 | 36.12 | 2738.24 | 36.43 | 7.673 |
| AirQualityUCI | M2S-MV-Fixed-ALP | Native-C++ | 168325 | 5.781 | 11.070 | 165.97 | 22.50 | 1021.99 | 197.14 | 6.771 |
| AirQualityUCI | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 199191 | 4.885 | 13.100 | 285.95 | 3.84 | 909.15 | 64.52 | 4.647 |
| AirQualityUCI | M2S-MV-NoFallback | Native-C++ | 159343 | 6.107 | 10.480 | 222.69 | 42.05 | 1098.57 | 416.74 | 5.627 |
| AirQualityUCI | M2S-Full-CR | Native-C++ | 166471 | 5.846 | 10.948 | 155.14 | 61.16 | 771.88 | 580.93 | 8.029 |
| AirQualityUCI | Static-CrossColumn-ALP | Native-C++ | 162449 | 5.990 | 10.684 | 223.21 | 30.94 | 1192.66 | 181.11 | 6.193 |
| BeijingAirQuality | M2S-Uni-Router | Native-C++ | 454933 | 6.783 | 9.436 | 174.88 | 19.44 | 1795.27 | 257.08 | 20.659 |
| BeijingAirQuality | M2S-MV-Fixed-ALP | Native-C++ | 499016 | 6.183 | 10.350 | 142.25 | 5.71 | 1457.63 | 390.82 | 22.779 |
| BeijingAirQuality | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 530791 | 5.813 | 11.009 | 219.73 | 100.76 | 646.31 | 112.14 | 15.777 |
| BeijingAirQuality | M2S-MV-NoFallback | Native-C++ | 484624 | 6.367 | 10.052 | 155.51 | 8.86 | 1279.53 | 305.36 | 22.781 |
| BeijingAirQuality | M2S-Full-CR | Native-C++ | 446347 | 6.913 | 9.258 | 193.05 | 35.85 | 1339.22 | 298.63 | 20.789 |
| BeijingAirQuality | Static-CrossColumn-ALP | Native-C++ | 500647 | 6.163 | 10.384 | 167.07 | 33.37 | 1102.90 | 752.82 | 22.390 |
| JenaClimate | M2S-Uni-Router | Native-C++ | 8473980 | 5.558 | 11.514 | 145.11 | 13.83 | 2194.82 | 134.80 | 336.096 |
| JenaClimate | M2S-MV-Fixed-ALP | Native-C++ | 6348114 | 7.420 | 8.626 | 214.81 | 1.61 | 941.63 | 98.57 | 238.976 |
| JenaClimate | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 12932846 | 3.642 | 17.573 | 220.30 | 39.14 | 624.90 | 91.96 | 226.020 |
| JenaClimate | M2S-MV-NoFallback | Native-C++ | 6488925 | 7.259 | 8.817 | 212.02 | 28.57 | 943.41 | 105.01 | 232.725 |
| JenaClimate | M2S-Full-CR | Native-C++ | 6348114 | 7.420 | 8.626 | 203.41 | 16.75 | 838.04 | 111.01 | 270.676 |
| JenaClimate | Static-CrossColumn-ALP | Native-C++ | 6854262 | 6.872 | 9.313 | 226.10 | 11.76 | 905.87 | 128.42 | 225.112 |
| SyntheticDrift | M2S-Uni-Router | Native-C++ | 1118207 | 1.875 | 34.125 | 192.39 | 40.20 | 1675.17 | 652.74 | 16.140 |
| SyntheticDrift | M2S-MV-Fixed-ALP | Native-C++ | 980884 | 2.138 | 29.934 | 170.33 | 12.94 | 1464.97 | 44.44 | 18.106 |
| SyntheticDrift | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1211316 | 1.731 | 36.966 | 172.82 | 39.88 | 640.41 | 212.53 | 20.560 |
| SyntheticDrift | M2S-MV-NoFallback | Native-C++ | 991575 | 2.115 | 30.260 | 195.07 | 22.48 | 1061.37 | 271.61 | 11.718 |
| SyntheticDrift | M2S-Full-CR | Native-C++ | 997240 | 2.103 | 30.433 | 129.30 | 53.89 | 1281.06 | 139.73 | 16.769 |
| SyntheticDrift | Static-CrossColumn-ALP | Native-C++ | 1349889 | 1.554 | 41.195 | 190.38 | 52.07 | 412.02 | 146.83 | 14.414 |
| ETTh2 | M2S-Uni-Router | Native-C++ | 302478 | 3.225 | 19.844 | 170.73 | 3.45 | 757.60 | 146.14 | 6.163 |
| ETTh2 | M2S-MV-Fixed-ALP | Native-C++ | 781391 | 1.248 | 51.264 | 199.80 | 2.82 | 2054.43 | 176.66 | 6.392 |
| ETTh2 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 415692 | 2.347 | 27.272 | 167.37 | 52.10 | 656.04 | 84.84 | 8.072 |
| ETTh2 | M2S-MV-NoFallback | Native-C++ | 520742 | 1.873 | 34.164 | 136.02 | 32.90 | 571.79 | 60.16 | 7.778 |
| ETTh2 | M2S-Full-CR | Native-C++ | 309693 | 3.150 | 20.318 | 192.21 | 25.30 | 746.36 | 246.89 | 7.063 |
| ETTh2 | Static-CrossColumn-ALP | Native-C++ | 841458 | 1.159 | 55.205 | 159.62 | 30.19 | 853.99 | 234.88 | 6.339 |
| ETTm2 | M2S-Uni-Router | Native-C++ | 1038873 | 3.756 | 17.039 | 247.85 | 29.19 | 693.23 | 152.89 | 18.237 |
| ETTm2 | M2S-MV-Fixed-ALP | Native-C++ | 3033599 | 1.286 | 49.756 | 214.08 | 15.40 | 2111.77 | 266.74 | 22.959 |
| ETTm2 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1434314 | 2.721 | 23.525 | 193.66 | 19.60 | 674.59 | 136.56 | 22.939 |
| ETTm2 | M2S-MV-NoFallback | Native-C++ | 1867494 | 2.089 | 30.630 | 177.27 | 14.38 | 554.35 | 103.17 | 24.344 |
| ETTm2 | M2S-Full-CR | Native-C++ | 1058289 | 3.687 | 17.358 | 184.97 | 8.38 | 606.87 | 32.51 | 23.087 |
| ETTm2 | Static-CrossColumn-ALP | Native-C++ | 3475799 | 1.123 | 57.008 | 165.23 | 51.32 | 589.00 | 72.39 | 34.643 |
| Weather | M2S-Uni-Router | Native-C++ | 1605184 | 5.515 | 11.604 | 172.21 | 6.58 | 2765.22 | 144.06 | 55.234 |
| Weather | M2S-MV-Fixed-ALP | Native-C++ | 1244951 | 7.111 | 9.000 | 190.98 | 18.76 | 1284.43 | 132.75 | 50.838 |
| Weather | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 2271251 | 3.898 | 16.419 | 244.00 | 25.03 | 706.64 | 80.63 | 44.303 |
| Weather | M2S-MV-NoFallback | Native-C++ | 1222705 | 7.240 | 8.839 | 239.28 | 27.42 | 1131.86 | 60.38 | 51.566 |
| Weather | M2S-Full-CR | Native-C++ | 1218236 | 7.267 | 8.807 | 205.46 | 7.69 | 1279.70 | 175.93 | 46.646 |
| Weather | Static-CrossColumn-ALP | Native-C++ | 1302535 | 6.797 | 9.416 | 211.64 | 2.33 | 1193.48 | 110.27 | 44.643 |
| ExchangeRate | M2S-Uni-Router | Native-C++ | 140782 | 3.450 | 18.553 | 149.03 | 5.21 | 2617.86 | 403.08 | 4.041 |
| ExchangeRate | M2S-MV-Fixed-ALP | Native-C++ | 134993 | 3.597 | 17.790 | 157.31 | 1.41 | 1835.01 | 72.19 | 3.541 |
| ExchangeRate | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 300322 | 1.617 | 39.579 | 289.63 | 5.65 | 1186.74 | 96.56 | 1.744 |
| ExchangeRate | M2S-MV-NoFallback | Native-C++ | 121191 | 4.007 | 15.971 | 199.83 | 4.02 | 1296.59 | 44.46 | 2.909 |
| ExchangeRate | M2S-Full-CR | Native-C++ | 135157 | 3.593 | 17.812 | 152.33 | 2.29 | 1722.94 | 128.26 | 3.252 |
| ExchangeRate | Static-CrossColumn-ALP | Native-C++ | 124272 | 3.908 | 16.377 | 193.65 | 16.03 | 1458.60 | 46.69 | 2.685 |
| NationalIllness | M2S-Uni-Router | Native-C++ | 22807 | 2.372 | 26.983 | 164.70 | 9.19 | 1289.75 | 89.14 | 0.348 |
| NationalIllness | M2S-MV-Fixed-ALP | Native-C++ | 22240 | 2.432 | 26.312 | 159.54 | 3.79 | 951.36 | 79.05 | 0.351 |
| NationalIllness | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 22380 | 2.417 | 26.477 | 191.70 | 7.53 | 891.38 | 52.56 | 0.455 |
| NationalIllness | M2S-MV-NoFallback | Native-C++ | 22422 | 2.413 | 26.527 | 173.82 | 6.52 | 1114.21 | 124.74 | 0.324 |
| NationalIllness | M2S-Full-CR | Native-C++ | 22240 | 2.432 | 26.312 | 157.48 | 4.90 | 1000.93 | 49.97 | 0.355 |
| NationalIllness | Static-CrossColumn-ALP | Native-C++ | 20528 | 2.635 | 24.286 | 173.30 | 2.95 | 1315.82 | 105.57 | 0.329 |
| Electricity | M2S-Uni-Router | Native-C++ | 11392690 | 5.929 | 10.794 | 165.45 | 3.27 | 1778.53 | 168.35 | 415.041 |
| Electricity | M2S-MV-Fixed-ALP | Native-C++ | 10800229 | 6.254 | 10.233 | 173.26 | 2.91 | 1012.97 | 166.58 | 398.773 |
| Electricity | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 11006943 | 6.137 | 10.429 | 240.96 | 12.39 | 763.09 | 28.71 | 292.374 |
| Electricity | M2S-MV-NoFallback | Native-C++ | 10735085 | 6.292 | 10.171 | 235.81 | 4.15 | 957.27 | 47.25 | 301.535 |
| Electricity | M2S-Full-CR | Native-C++ | 10768201 | 6.273 | 10.202 | 174.67 | 2.88 | 981.96 | 31.72 | 389.728 |
| Electricity | Static-CrossColumn-ALP | Native-C++ | 10751011 | 6.283 | 10.186 | 270.77 | 7.13 | 950.68 | 29.14 | 256.511 |
| Traffic | M2S-Uni-Router | Native-C++ | 25014721 | 4.836 | 13.233 | 155.60 | 1.57 | 1520.02 | 142.76 | 820.844 |
| Traffic | M2S-MV-Fixed-ALP | Native-C++ | 20771193 | 5.825 | 10.988 | 144.51 | 4.24 | 643.09 | 19.71 | 851.052 |
| Traffic | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 32951037 | 3.672 | 17.431 | 160.97 | 4.56 | 573.43 | 105.63 | 788.651 |
| Traffic | M2S-MV-NoFallback | Native-C++ | 20483488 | 5.906 | 10.836 | 205.85 | 6.22 | 617.78 | 41.83 | 608.022 |
| Traffic | M2S-Full-CR | Native-C++ | 20449192 | 5.916 | 10.818 | 149.22 | 6.15 | 656.27 | 25.85 | 827.914 |
| Traffic | Static-CrossColumn-ALP | Native-C++ | 20685469 | 5.849 | 10.943 | 258.73 | 10.12 | 619.31 | 13.83 | 484.520 |
| ElectricityLD | M2S-Uni-Router | Native-C++ | 95066963 | 4.367 | 14.655 | 284.37 | 11.72 | 844.13 | 143.64 | 1555.007 |
| ElectricityLD | M2S-MV-Fixed-ALP | Native-C++ | 287096990 | 1.446 | 44.258 | 166.72 | 21.11 | 1097.36 | 225.50 | 3213.866 |
| ElectricityLD | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 245973561 | 1.688 | 37.919 | 168.04 | 33.54 | 574.52 | 106.22 | 2808.221 |
| ElectricityLD | M2S-MV-NoFallback | Native-C++ | 222562999 | 1.865 | 34.310 | 245.43 | 18.16 | 653.81 | 92.07 | 1962.931 |
| ElectricityLD | M2S-Full-CR | Native-C++ | 95267384 | 4.358 | 14.686 | 202.18 | 42.30 | 762.47 | 191.68 | 2427.117 |
| ElectricityLD | Static-CrossColumn-ALP | Native-C++ | 273966903 | 1.515 | 42.234 | 202.69 | 24.26 | 758.19 | 65.10 | 2328.346 |
| UCIHydraulic | M2S-Uni-Router | Native-C++ | 3088051 | 5.827 | 10.984 | 172.63 | 3.26 | 2249.35 | 47.81 | 108.134 |
| UCIHydraulic | M2S-MV-Fixed-ALP | Native-C++ | 2931104 | 6.139 | 10.426 | 181.17 | 8.79 | 1583.34 | 16.40 | 103.665 |
| UCIHydraulic | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 8034035 | 2.240 | 28.577 | 228.89 | 2.91 | 748.74 | 49.34 | 90.810 |
| UCIHydraulic | M2S-MV-NoFallback | Native-C++ | 2816024 | 6.389 | 10.017 | 232.62 | 3.85 | 1200.75 | 48.67 | 79.172 |
| UCIHydraulic | M2S-Full-CR | Native-C++ | 2847019 | 6.320 | 10.127 | 189.74 | 5.37 | 1337.52 | 109.75 | 98.112 |
| UCIHydraulic | Static-CrossColumn-ALP | Native-C++ | 2784062 | 6.463 | 9.903 | 272.16 | 15.33 | 1016.99 | 15.63 | 69.459 |
| UCIGasDrift | M2S-Uni-Router | Native-C++ | 6961303 | 2.046 | 31.278 | 154.49 | 2.33 | 327.39 | 15.49 | 93.163 |
| UCIGasDrift | M2S-MV-Fixed-ALP | Native-C++ | 5319346 | 2.678 | 23.901 | 180.66 | 9.08 | 1002.63 | 19.42 | 81.996 |
| UCIGasDrift | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 5865031 | 2.429 | 26.353 | 193.90 | 7.02 | 921.40 | 51.18 | 76.395 |
| UCIGasDrift | M2S-MV-NoFallback | Native-C++ | 5354270 | 2.660 | 24.058 | 247.58 | 0.84 | 961.03 | 79.83 | 68.545 |
| UCIGasDrift | M2S-Full-CR | Native-C++ | 5323032 | 2.676 | 23.917 | 180.78 | 6.00 | 940.72 | 67.12 | 84.215 |
| UCIGasDrift | Static-CrossColumn-ALP | Native-C++ | 5388155 | 2.644 | 24.210 | 269.83 | 4.84 | 1007.71 | 25.68 | 53.815 |
| UCIHARInertial | M2S-Uni-Router | Native-C++ | 23077646 | 2.056 | 31.122 | 149.33 | 2.73 | 604.67 | 7.25 | 321.156 |
| UCIHARInertial | M2S-MV-Fixed-ALP | Native-C++ | 22181286 | 2.140 | 29.913 | 153.07 | 3.20 | 1386.71 | 166.79 | 317.143 |
| UCIHARInertial | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 36160782 | 1.312 | 48.765 | 254.74 | 12.26 | 1038.40 | 120.19 | 199.920 |
| UCIHARInertial | M2S-MV-NoFallback | Native-C++ | 22204391 | 2.137 | 29.944 | 161.37 | 3.63 | 619.13 | 39.49 | 302.181 |
| UCIHARInertial | M2S-Full-CR | Native-C++ | 22449858 | 2.114 | 30.275 | 145.77 | 3.60 | 477.63 | 28.60 | 337.934 |
| UCIHARInertial | Static-CrossColumn-ALP | Native-C++ | 22601007 | 2.100 | 30.479 | 199.19 | 5.66 | 1003.99 | 107.44 | 248.840 |

IEEE-754 uint64 verification passed for 468 dataset-method pairs and 44,096 chunks per round. The ablation table reuses M2S-CR and Static-CrossColumn-ALP measurements.
