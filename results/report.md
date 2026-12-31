# M2S-Compress benchmark

OfflineTree-Standard-LODO uses up to four chunks per available non-target dataset. AdaEdge-inspired UCB is trained online in an independent run at each bandwidth. Sample-and-Select trial encoding is included in routing and wall-clock encode times.

Host Linux-6.18.54.1-microsoft-standard-WSL2-x86_64-with-glibc2.35, Python 3.12.16, NumPy 2.6.0. Native binary compiler GCC: (Ubuntu 11.4.0-1ubuntu1~22.04.5) 11.4.0. Codec Makefile CXXFLAGS `-O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread`.

One warm-up and five timed repetitions per method and dataset. Method order is shuffled each round with a seeded random generator. IQR is P75 − P25. Size and codec counters use the median-size trial. P95 uses linear interpolation across the five encode samples. Raw trials are published in benchmark_trials.csv. Wins, ties and losses compare compressed bytes against M2S-CR. Encode intervals bootstrap timing trials within each fixed dataset. Pooled throughput uses total bytes / summed dataset median encode times.

| Method | Path | Macro CR | Pooled CR | Mean bpv | Equal-weight encode MB/s [95% CI] | Pooled encode MB/s [95% CI] | Equal-weight decode MB/s | W/T/L |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| gorilla | Native-C++ | 1.7819 | 1.8660 | 41.9622 | 728.02 [705.64, 741.95] | 713.98 [699.36, 786.66] | 818.38 | 0/0/15 |
| chimp | Native-C++ | 1.9423 | 1.9351 | 36.3427 | 512.86 [497.65, 522.40] | 520.61 [499.99, 543.74] | 625.39 | 0/0/15 |
| chimp128 | Native-C++ | 2.3239 | 2.3209 | 30.0422 | 496.37 [480.47, 502.80] | 500.71 [471.80, 509.95] | 630.98 | 0/0/15 |
| patas | Native-C++ | 2.0199 | 1.9388 | 34.4439 | 820.45 [782.59, 840.32] | 734.36 [709.68, 807.90] | 1231.35 | 0/0/15 |
| elf | Native-C++ | 3.0331 | 3.1209 | 25.6619 | 183.03 [180.22, 184.61] | 191.21 [188.69, 193.25] | 279.01 | 0/0/15 |
| alp | Native-C++ | 3.3461 | 3.5051 | 28.2936 | 202.66 [199.14, 204.89] | 186.64 [183.37, 188.33] | 2797.04 | 1/0/14 |
| fpzip | Native-C++ | 1.5403 | 1.5386 | 43.7595 | 151.53 [150.23, 153.66] | 152.66 [149.92, 157.28] | 99.07 | 0/0/15 |
| zstd | Native-C++ | 3.5162 | 3.5475 | 21.6764 | 279.22 [274.51, 282.44] | 288.40 [281.35, 296.03] | 807.45 | 5/0/10 |
| lz4 | Native-C++ | 2.2879 | 2.4521 | 30.9949 | 700.52 [676.53, 711.20] | 656.93 [640.36, 680.93] | 1961.19 | 0/0/15 |
| shuffle_zstd | Native-C++ | 2.6951 | 2.3142 | 29.1521 | 328.51 [321.38, 332.46] | 342.86 [331.15, 356.44] | 853.80 | 0/0/15 |
| shuffle_lz4 | Native-C++ | 2.1208 | 2.0385 | 35.4362 | 968.54 [933.84, 1005.20] | 1114.22 [984.67, 1183.75] | 1520.31 | 0/0/15 |
| delta_shuffle_zstd | Native-C++ | 2.5813 | 2.2445 | 29.8134 | 290.08 [285.08, 296.44] | 314.26 [307.05, 322.42] | 724.25 | 0/0/15 |
| Static-CrossColumn-ALP | Native-C++ | 3.6922 | 3.7411 | 28.4794 | 223.37 [218.61, 225.37] | 234.30 [228.09, 237.05] | 1294.95 | 4/0/11 |
| Sample-and-Select | Python-Router | 4.3302 | 5.2206 | 17.2797 | 78.13 [75.90, 79.23] | 98.11 [96.93, 99.21] | 640.98 | 2/0/13 |
| OfflineTree-Standard-LODO | Python-Router | 4.6959 | 5.3656 | 16.0136 | 147.47 [142.18, 149.23] | 168.28 [164.72, 170.29] | 977.47 | 5/2/8 |
| AdaEdge-inspired UCB | Python-Router | 3.2760 | 4.1288 | 23.0675 | 159.04 [153.25, 160.65] | 173.46 [169.79, 175.01] | 784.66 | 0/0/15 |
| AdaEdge-inspired UCB-1Mbps | Python-Router | 3.2632 | 4.1199 | 23.1524 | 154.58 [150.19, 157.37] | 168.97 [166.82, 172.03] | 782.94 | 0/0/15 |
| AdaEdge-inspired UCB-100Mbps | Python-Router | 3.1991 | 4.0215 | 23.4597 | 172.99 [167.30, 177.21] | 198.49 [185.72, 201.01] | 816.78 | 0/0/15 |
| M2S-CR | Native-C++ | 4.8144 | 5.8745 | 15.7998 | 213.97 [208.91, 216.80] | 212.78 [209.57, 215.28] | 1119.30 | 0/15/0 |
| M2S-E2E-1Mbps | Native-C++ | 4.8141 | 5.8733 | 15.8004 | 214.95 [209.65, 216.78] | 211.66 [208.80, 215.76] | 1106.68 | 0/14/1 |
| M2S-E2E-10Mbps | Native-C++ | 4.8105 | 5.8731 | 15.8110 | 214.84 [212.33, 217.65] | 215.88 [211.91, 219.38] | 1112.67 | 2/9/4 |
| M2S-E2E-100Mbps | Native-C++ | 4.5274 | 5.3088 | 16.4494 | 272.95 [266.73, 278.50] | 272.70 [267.18, 277.89] | 1171.88 | 4/1/10 |
| M2S-Uni-Router | Native-C++ | 4.3930 | 5.3376 | 16.8790 | 231.61 [223.77, 236.31] | 219.77 [214.67, 221.24] | 1842.88 | 4/1/10 |
| M2S-MV-Fixed-ALP | Native-C++ | 3.7577 | 3.7377 | 27.1451 | 188.14 [183.35, 190.66] | 177.48 [174.75, 180.56] | 1773.76 | 2/3/10 |
| M2S-MV-Fixed-ShuffleZstd | Native-C++ | 3.2686 | 3.7233 | 22.9587 | 240.55 [235.07, 242.42] | 242.94 [238.08, 245.61] | 812.01 | 0/0/15 |
| M2S-MV-NoFallback | Native-C++ | 4.0728 | 4.3103 | 20.7528 | 225.73 [221.68, 228.88] | 255.99 [250.74, 260.23] | 1025.80 | 3/0/12 |
| M2S-Full-CR | Native-C++ | 4.8144 | 5.8745 | 15.7998 | 213.97 [208.58, 216.71] | 212.78 [209.21, 215.41] | 1119.30 | 0/15/0 |

## Benchmark

| Dataset | Method | Path | Bytes | CR | bpv | Encode MB/s | Encode IQR | Decode MB/s | Decode IQR | Encode P95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | gorilla | Native-C++ | 891046 | 1.095 | 58.458 | 685.25 | 32.37 | 697.11 | 38.21 | 1.735 |
| ETTh1 | chimp | Native-C++ | 626130 | 1.558 | 41.078 | 418.64 | 8.22 | 557.00 | 24.06 | 2.419 |
| ETTh1 | chimp128 | Native-C++ | 592535 | 1.646 | 38.874 | 489.10 | 45.57 | 585.23 | 27.50 | 2.358 |
| ETTh1 | patas | Native-C++ | 604679 | 1.613 | 39.671 | 812.51 | 58.88 | 1141.76 | 76.12 | 1.290 |
| ETTh1 | elf | Native-C++ | 697807 | 1.398 | 45.780 | 165.61 | 17.41 | 262.32 | 8.50 | 6.222 |
| ETTh1 | alp | Native-C++ | 861066 | 1.133 | 56.491 | 276.62 | 18.62 | 2771.30 | 111.78 | 3.699 |
| ETTh1 | fpzip | Native-C++ | 770526 | 1.266 | 50.551 | 126.15 | 3.73 | 86.32 | 1.45 | 8.021 |
| ETTh1 | zstd | Native-C++ | 294500 | 3.312 | 19.321 | 251.22 | 15.29 | 885.12 | 17.52 | 4.233 |
| ETTh1 | lz4 | Native-C++ | 496384 | 1.965 | 32.566 | 591.61 | 25.47 | 1925.87 | 56.90 | 2.094 |
| ETTh1 | shuffle_zstd | Native-C++ | 477788 | 2.042 | 31.346 | 233.13 | 18.76 | 645.30 | 43.85 | 4.547 |
| ETTh1 | shuffle_lz4 | Native-C++ | 623735 | 1.564 | 40.921 | 768.49 | 25.84 | 1309.92 | 110.80 | 1.383 |
| ETTh1 | delta_shuffle_zstd | Native-C++ | 510670 | 1.910 | 33.503 | 209.72 | 20.87 | 611.13 | 57.27 | 5.967 |
| ETTh1 | Static-CrossColumn-ALP | Native-C++ | 861066 | 1.133 | 56.491 | 293.75 | 6.32 | 2764.77 | 297.08 | 3.688 |
| ETTh1 | Sample-and-Select | Python-Router | 353715 | 2.758 | 23.206 | 54.50 | 2.45 | 775.66 | 36.08 | 18.408 |
| ETTh1 | OfflineTree-Standard-LODO | Python-Router | 305753 | 3.191 | 20.059 | 148.53 | 13.15 | 892.10 | 59.17 | 7.344 |
| ETTh1 | AdaEdge-inspired UCB | Python-Router | 552721 | 1.765 | 36.262 | 153.78 | 13.23 | 741.66 | 15.55 | 7.411 |
| ETTh1 | AdaEdge-inspired UCB-1Mbps | Python-Router | 552998 | 1.764 | 36.280 | 127.58 | 11.72 | 706.64 | 34.89 | 9.017 |
| ETTh1 | AdaEdge-inspired UCB-100Mbps | Python-Router | 550067 | 1.773 | 36.088 | 148.87 | 23.57 | 725.82 | 51.63 | 7.671 |
| ETTh1 | M2S-CR | Native-C++ | 296720 | 3.288 | 19.467 | 207.93 | 13.01 | 858.30 | 27.15 | 4.747 |
| ETTh1 | M2S-E2E-1Mbps | Native-C++ | 296720 | 3.288 | 19.467 | 213.78 | 19.26 | 900.73 | 39.26 | 5.094 |
| ETTh1 | M2S-E2E-10Mbps | Native-C++ | 296720 | 3.288 | 19.467 | 201.51 | 26.42 | 846.15 | 30.64 | 5.050 |
| ETTh1 | M2S-E2E-100Mbps | Native-C++ | 296720 | 3.288 | 19.467 | 235.60 | 7.70 | 829.45 | 34.96 | 4.294 |
| ETTm1 | gorilla | Native-C++ | 1528741 | 1.200 | 53.318 | 704.58 | 26.64 | 742.47 | 49.68 | 2.724 |
| ETTm1 | chimp | Native-C++ | 1069238 | 1.716 | 37.292 | 414.34 | 33.61 | 543.35 | 16.92 | 4.768 |
| ETTm1 | chimp128 | Native-C++ | 1019927 | 1.799 | 35.572 | 469.18 | 38.40 | 622.93 | 46.01 | 4.427 |
| ETTm1 | patas | Native-C++ | 1059928 | 1.731 | 36.967 | 867.14 | 90.54 | 1080.47 | 49.76 | 2.431 |
| ETTm1 | elf | Native-C++ | 1180770 | 1.554 | 41.182 | 178.67 | 7.94 | 268.38 | 10.51 | 10.786 |
| ETTm1 | alp | Native-C++ | 1599111 | 1.148 | 55.773 | 300.33 | 18.29 | 2882.87 | 260.57 | 6.356 |
| ETTm1 | fpzip | Native-C++ | 1345817 | 1.363 | 46.938 | 139.60 | 4.08 | 89.44 | 4.49 | 13.667 |
| ETTm1 | zstd | Native-C++ | 500223 | 3.668 | 17.446 | 279.30 | 7.82 | 861.35 | 35.12 | 6.721 |
| ETTm1 | lz4 | Native-C++ | 860836 | 2.132 | 30.024 | 608.58 | 32.61 | 1734.30 | 352.03 | 3.221 |
| ETTm1 | shuffle_zstd | Native-C++ | 842168 | 2.179 | 29.372 | 243.62 | 26.73 | 652.85 | 34.36 | 8.599 |
| ETTm1 | shuffle_lz4 | Native-C++ | 1099117 | 1.670 | 38.334 | 753.66 | 51.20 | 1360.96 | 104.19 | 2.656 |
| ETTm1 | delta_shuffle_zstd | Native-C++ | 869917 | 2.109 | 30.340 | 224.94 | 1.05 | 621.10 | 25.89 | 8.882 |
| ETTm1 | Static-CrossColumn-ALP | Native-C++ | 1599111 | 1.148 | 55.773 | 308.15 | 17.19 | 2643.66 | 286.28 | 6.480 |
| ETTm1 | Sample-and-Select | Python-Router | 620932 | 2.955 | 21.656 | 59.14 | 2.70 | 819.96 | 11.00 | 31.945 |
| ETTm1 | OfflineTree-Standard-LODO | Python-Router | 532825 | 3.444 | 18.583 | 144.83 | 3.82 | 778.85 | 37.78 | 13.214 |
| ETTm1 | AdaEdge-inspired UCB | Python-Router | 952281 | 1.927 | 33.213 | 142.37 | 5.77 | 705.69 | 20.75 | 13.530 |
| ETTm1 | AdaEdge-inspired UCB-1Mbps | Python-Router | 962285 | 1.907 | 33.562 | 137.86 | 12.13 | 638.86 | 16.59 | 13.916 |
| ETTm1 | AdaEdge-inspired UCB-100Mbps | Python-Router | 951924 | 1.928 | 33.200 | 143.69 | 3.81 | 714.15 | 90.77 | 13.001 |
| ETTm1 | M2S-CR | Native-C++ | 505926 | 3.627 | 17.645 | 215.87 | 14.51 | 883.81 | 62.08 | 8.822 |
| ETTm1 | M2S-E2E-1Mbps | Native-C++ | 505926 | 3.627 | 17.645 | 218.97 | 4.25 | 826.30 | 17.65 | 8.757 |
| ETTm1 | M2S-E2E-10Mbps | Native-C++ | 505926 | 3.627 | 17.645 | 207.48 | 7.47 | 904.34 | 45.75 | 9.248 |
| ETTm1 | M2S-E2E-100Mbps | Native-C++ | 502351 | 3.653 | 17.521 | 229.12 | 8.22 | 893.34 | 24.85 | 8.713 |
| AppliancesEnergy | gorilla | Native-C++ | 2558419 | 1.728 | 37.040 | 782.60 | 4.97 | 862.54 | 10.11 | 5.784 |
| AppliancesEnergy | chimp | Native-C++ | 2374376 | 1.862 | 34.375 | 634.03 | 26.78 | 726.32 | 20.10 | 7.240 |
| AppliancesEnergy | chimp128 | Native-C++ | 1578714 | 2.800 | 22.856 | 547.95 | 6.77 | 710.51 | 28.35 | 8.113 |
| AppliancesEnergy | patas | Native-C++ | 1940455 | 2.278 | 28.093 | 884.85 | 40.82 | 1313.87 | 49.49 | 5.556 |
| AppliancesEnergy | elf | Native-C++ | 2228973 | 1.983 | 32.270 | 142.48 | 0.94 | 259.40 | 2.77 | 31.328 |
| AppliancesEnergy | alp | Native-C++ | 2697811 | 1.639 | 39.058 | 168.17 | 0.52 | 2659.38 | 738.16 | 26.490 |
| AppliancesEnergy | fpzip | Native-C++ | 2428024 | 1.821 | 35.152 | 174.10 | 2.79 | 114.11 | 3.73 | 25.580 |
| AppliancesEnergy | zstd | Native-C++ | 1268084 | 3.486 | 18.359 | 266.70 | 4.11 | 845.98 | 12.52 | 17.262 |
| AppliancesEnergy | lz4 | Native-C++ | 1808973 | 2.444 | 26.189 | 729.42 | 8.83 | 2142.25 | 208.04 | 6.333 |
| AppliancesEnergy | shuffle_zstd | Native-C++ | 1778082 | 2.486 | 25.742 | 239.14 | 9.56 | 717.15 | 14.98 | 19.410 |
| AppliancesEnergy | shuffle_lz4 | Native-C++ | 2279575 | 1.939 | 33.003 | 698.95 | 22.75 | 1426.77 | 7.89 | 6.562 |
| AppliancesEnergy | delta_shuffle_zstd | Native-C++ | 1824554 | 2.423 | 26.415 | 231.85 | 11.96 | 703.80 | 22.49 | 20.159 |
| AppliancesEnergy | Static-CrossColumn-ALP | Native-C++ | 2875227 | 1.537 | 41.626 | 167.37 | 4.08 | 1300.96 | 28.61 | 29.554 |
| AppliancesEnergy | Sample-and-Select | Python-Router | 1237969 | 3.571 | 17.923 | 59.38 | 1.00 | 704.50 | 79.57 | 76.112 |
| AppliancesEnergy | OfflineTree-Standard-LODO | Python-Router | 1335451 | 3.310 | 19.334 | 150.09 | 4.65 | 762.67 | 18.09 | 29.872 |
| AppliancesEnergy | AdaEdge-inspired UCB | Python-Router | 1814647 | 2.436 | 26.272 | 148.46 | 5.16 | 774.13 | 11.54 | 31.268 |
| AppliancesEnergy | AdaEdge-inspired UCB-1Mbps | Python-Router | 1830616 | 2.415 | 26.503 | 145.06 | 6.39 | 791.20 | 43.61 | 31.915 |
| AppliancesEnergy | AdaEdge-inspired UCB-100Mbps | Python-Router | 1809381 | 2.443 | 26.195 | 145.41 | 0.72 | 773.93 | 69.30 | 31.388 |
| AppliancesEnergy | M2S-CR | Native-C++ | 1420208 | 3.113 | 20.561 | 310.73 | 8.07 | 745.43 | 19.62 | 15.241 |
| AppliancesEnergy | M2S-E2E-1Mbps | Native-C++ | 1420208 | 3.113 | 20.561 | 310.35 | 7.20 | 724.63 | 33.71 | 14.846 |
| AppliancesEnergy | M2S-E2E-10Mbps | Native-C++ | 1418962 | 3.115 | 20.543 | 317.04 | 7.65 | 732.20 | 21.17 | 14.272 |
| AppliancesEnergy | M2S-E2E-100Mbps | Native-C++ | 1436891 | 3.077 | 20.803 | 325.60 | 11.41 | 740.10 | 34.50 | 14.030 |
| AirQualityUCI | gorilla | Native-C++ | 465492 | 2.091 | 30.614 | 758.33 | 34.01 | 1010.39 | 34.52 | 1.387 |
| AirQualityUCI | chimp | Native-C++ | 424372 | 2.293 | 27.910 | 493.96 | 36.57 | 675.96 | 25.03 | 2.300 |
| AirQualityUCI | chimp128 | Native-C++ | 378005 | 2.574 | 24.860 | 517.18 | 11.38 | 625.79 | 147.70 | 2.038 |
| AirQualityUCI | patas | Native-C++ | 410720 | 2.369 | 27.012 | 673.00 | 157.25 | 1587.22 | 16.36 | 1.827 |
| AirQualityUCI | elf | Native-C++ | 217550 | 4.473 | 14.308 | 185.41 | 2.86 | 319.50 | 19.98 | 5.510 |
| AirQualityUCI | alp | Native-C++ | 188303 | 5.168 | 12.384 | 152.30 | 11.22 | 3568.05 | 655.62 | 6.843 |
| AirQualityUCI | fpzip | Native-C++ | 696808 | 1.397 | 45.827 | 143.62 | 7.85 | 91.45 | 2.71 | 7.018 |
| AirQualityUCI | zstd | Native-C++ | 242544 | 4.012 | 15.951 | 301.94 | 8.64 | 737.81 | 64.87 | 3.323 |
| AirQualityUCI | lz4 | Native-C++ | 398634 | 2.441 | 26.217 | 680.60 | 59.22 | 2266.60 | 438.98 | 1.694 |
| AirQualityUCI | shuffle_zstd | Native-C++ | 235819 | 4.127 | 15.509 | 402.15 | 13.06 | 963.39 | 55.16 | 2.517 |
| AirQualityUCI | shuffle_lz4 | Native-C++ | 305445 | 3.186 | 20.088 | 1078.67 | 59.89 | 1988.39 | 55.26 | 1.085 |
| AirQualityUCI | delta_shuffle_zstd | Native-C++ | 257405 | 3.781 | 16.929 | 317.84 | 27.11 | 795.32 | 66.40 | 3.160 |
| AirQualityUCI | Static-CrossColumn-ALP | Native-C++ | 162449 | 5.990 | 10.684 | 218.27 | 26.12 | 1288.02 | 151.73 | 4.766 |
| AirQualityUCI | Sample-and-Select | Python-Router | 170150 | 5.719 | 11.190 | 84.01 | 7.12 | 572.51 | 16.97 | 12.607 |
| AirQualityUCI | OfflineTree-Standard-LODO | Python-Router | 168246 | 5.784 | 11.065 | 134.42 | 14.51 | 1175.06 | 124.80 | 9.252 |
| AirQualityUCI | AdaEdge-inspired UCB | Python-Router | 212827 | 4.572 | 13.997 | 169.71 | 12.51 | 847.90 | 168.37 | 6.148 |
| AirQualityUCI | AdaEdge-inspired UCB-1Mbps | Python-Router | 212851 | 4.572 | 13.999 | 157.04 | 18.24 | 846.05 | 79.57 | 6.949 |
| AirQualityUCI | AdaEdge-inspired UCB-100Mbps | Python-Router | 219292 | 4.438 | 14.422 | 195.59 | 31.10 | 1003.09 | 325.32 | 6.390 |
| AirQualityUCI | M2S-CR | Native-C++ | 166471 | 5.846 | 10.948 | 203.53 | 15.02 | 1322.64 | 59.56 | 5.175 |
| AirQualityUCI | M2S-E2E-1Mbps | Native-C++ | 166471 | 5.846 | 10.948 | 196.80 | 5.61 | 1370.33 | 109.10 | 5.326 |
| AirQualityUCI | M2S-E2E-10Mbps | Native-C++ | 166471 | 5.846 | 10.948 | 193.48 | 2.29 | 1336.07 | 174.22 | 5.282 |
| AirQualityUCI | M2S-E2E-100Mbps | Native-C++ | 177482 | 5.483 | 11.673 | 227.23 | 10.24 | 1681.60 | 19.89 | 4.318 |
| BeijingAirQuality | gorilla | Native-C++ | 1284990 | 2.244 | 28.520 | 706.76 | 94.31 | 855.18 | 59.22 | 4.632 |
| BeijingAirQuality | chimp | Native-C++ | 1115293 | 2.585 | 24.753 | 466.04 | 27.73 | 663.54 | 47.05 | 6.541 |
| BeijingAirQuality | chimp128 | Native-C++ | 913733 | 3.156 | 20.280 | 515.04 | 10.18 | 705.23 | 21.14 | 5.801 |
| BeijingAirQuality | patas | Native-C++ | 1039710 | 2.773 | 23.076 | 919.37 | 38.04 | 1458.65 | 85.73 | 3.480 |
| BeijingAirQuality | elf | Native-C++ | 529654 | 5.444 | 11.755 | 192.84 | 12.81 | 306.83 | 4.10 | 16.276 |
| BeijingAirQuality | alp | Native-C++ | 474314 | 6.079 | 10.527 | 163.98 | 4.09 | 3122.32 | 34.67 | 18.641 |
| BeijingAirQuality | fpzip | Native-C++ | 1889026 | 1.526 | 41.926 | 145.76 | 7.68 | 96.48 | 0.79 | 20.411 |
| BeijingAirQuality | zstd | Native-C++ | 548470 | 5.258 | 12.173 | 338.18 | 9.32 | 712.92 | 43.64 | 8.636 |
| BeijingAirQuality | lz4 | Native-C++ | 995024 | 2.898 | 22.084 | 735.69 | 28.13 | 2116.30 | 347.19 | 4.387 |
| BeijingAirQuality | shuffle_zstd | Native-C++ | 502395 | 5.740 | 11.150 | 392.14 | 15.09 | 878.82 | 37.38 | 7.670 |
| BeijingAirQuality | shuffle_lz4 | Native-C++ | 724329 | 3.981 | 16.076 | 946.94 | 53.15 | 1670.52 | 16.68 | 3.207 |
| BeijingAirQuality | delta_shuffle_zstd | Native-C++ | 538889 | 5.351 | 11.960 | 347.87 | 16.93 | 756.02 | 47.17 | 9.315 |
| BeijingAirQuality | Static-CrossColumn-ALP | Native-C++ | 465829 | 6.190 | 10.339 | 180.17 | 6.39 | 1548.92 | 86.00 | 16.232 |
| BeijingAirQuality | Sample-and-Select | Python-Router | 496297 | 5.810 | 11.015 | 62.93 | 0.61 | 443.37 | 8.10 | 50.017 |
| BeijingAirQuality | OfflineTree-Standard-LODO | Python-Router | 384437 | 7.501 | 8.532 | 138.90 | 4.97 | 1218.57 | 19.42 | 21.381 |
| BeijingAirQuality | AdaEdge-inspired UCB | Python-Router | 659010 | 4.376 | 14.626 | 159.29 | 5.12 | 805.34 | 30.29 | 19.246 |
| BeijingAirQuality | AdaEdge-inspired UCB-1Mbps | Python-Router | 676299 | 4.264 | 15.010 | 157.27 | 5.22 | 795.22 | 53.06 | 18.483 |
| BeijingAirQuality | AdaEdge-inspired UCB-100Mbps | Python-Router | 691444 | 4.170 | 15.346 | 169.18 | 2.24 | 853.97 | 68.77 | 17.978 |
| BeijingAirQuality | M2S-CR | Native-C++ | 413500 | 6.974 | 9.177 | 186.95 | 2.99 | 1455.00 | 81.08 | 15.904 |
| BeijingAirQuality | M2S-E2E-1Mbps | Native-C++ | 413500 | 6.974 | 9.177 | 188.34 | 2.70 | 1423.93 | 181.70 | 15.602 |
| BeijingAirQuality | M2S-E2E-10Mbps | Native-C++ | 415220 | 6.945 | 9.216 | 190.20 | 1.71 | 1397.76 | 41.87 | 15.335 |
| BeijingAirQuality | M2S-E2E-100Mbps | Native-C++ | 438800 | 6.572 | 9.739 | 214.50 | 1.71 | 1373.33 | 84.03 | 13.961 |
| JenaClimate | gorilla | Native-C++ | 3117431 | 1.177 | 54.364 | 662.46 | 48.03 | 750.35 | 6.89 | 5.916 |
| JenaClimate | chimp | Native-C++ | 2739192 | 1.340 | 47.768 | 485.95 | 61.38 | 580.45 | 69.65 | 8.571 |
| JenaClimate | chimp128 | Native-C++ | 1268545 | 2.893 | 22.122 | 498.09 | 9.03 | 685.59 | 64.49 | 7.898 |
| JenaClimate | patas | Native-C++ | 1422937 | 2.579 | 24.814 | 869.20 | 48.08 | 1326.08 | 247.29 | 4.525 |
| JenaClimate | elf | Native-C++ | 813566 | 4.511 | 14.187 | 180.74 | 5.24 | 252.44 | 2.22 | 21.521 |
| JenaClimate | alp | Native-C++ | 659456 | 5.565 | 11.500 | 168.12 | 3.38 | 3452.37 | 291.40 | 22.290 |
| JenaClimate | fpzip | Native-C++ | 2698198 | 1.360 | 47.053 | 137.64 | 4.36 | 91.42 | 0.69 | 27.307 |
| JenaClimate | zstd | Native-C++ | 1131687 | 3.243 | 19.735 | 253.63 | 5.22 | 819.68 | 21.34 | 14.985 |
| JenaClimate | lz4 | Native-C++ | 1721980 | 2.131 | 30.029 | 632.24 | 18.35 | 2199.04 | 192.12 | 5.982 |
| JenaClimate | shuffle_zstd | Native-C++ | 1986619 | 1.847 | 34.644 | 242.59 | 3.75 | 681.18 | 21.10 | 15.727 |
| JenaClimate | shuffle_lz4 | Native-C++ | 2830035 | 1.297 | 49.352 | 868.21 | 100.97 | 1582.63 | 108.57 | 4.615 |
| JenaClimate | delta_shuffle_zstd | Native-C++ | 1973155 | 1.860 | 34.409 | 241.50 | 4.47 | 645.34 | 7.59 | 15.630 |
| JenaClimate | Static-CrossColumn-ALP | Native-C++ | 537273 | 6.831 | 9.369 | 256.83 | 2.86 | 1214.75 | 189.78 | 14.567 |
| JenaClimate | Sample-and-Select | Python-Router | 552862 | 6.638 | 9.641 | 87.72 | 6.11 | 428.01 | 32.19 | 44.527 |
| JenaClimate | OfflineTree-Standard-LODO | Python-Router | 495508 | 7.407 | 8.641 | 154.49 | 4.53 | 1234.74 | 62.70 | 24.920 |
| JenaClimate | AdaEdge-inspired UCB | Python-Router | 776302 | 4.728 | 13.538 | 175.35 | 8.39 | 798.74 | 17.06 | 21.603 |
| JenaClimate | AdaEdge-inspired UCB-1Mbps | Python-Router | 780401 | 4.703 | 13.609 | 174.00 | 4.97 | 778.89 | 16.12 | 21.892 |
| JenaClimate | AdaEdge-inspired UCB-100Mbps | Python-Router | 789554 | 4.648 | 13.769 | 194.95 | 11.51 | 796.46 | 98.23 | 19.543 |
| JenaClimate | M2S-CR | Native-C++ | 495508 | 7.407 | 8.641 | 223.84 | 14.10 | 1258.15 | 124.13 | 17.531 |
| JenaClimate | M2S-E2E-1Mbps | Native-C++ | 495508 | 7.407 | 8.641 | 224.49 | 8.88 | 1242.30 | 17.49 | 16.773 |
| JenaClimate | M2S-E2E-10Mbps | Native-C++ | 495508 | 7.407 | 8.641 | 226.61 | 10.50 | 1260.86 | 97.57 | 16.759 |
| JenaClimate | M2S-E2E-100Mbps | Native-C++ | 519717 | 7.062 | 9.063 | 246.28 | 7.66 | 1383.73 | 39.97 | 15.538 |
| SyntheticDrift | gorilla | Native-C++ | 1919737 | 1.092 | 58.586 | 715.77 | 22.80 | 747.27 | 35.28 | 3.089 |
| SyntheticDrift | chimp | Native-C++ | 1749527 | 1.199 | 53.391 | 528.90 | 50.34 | 576.77 | 54.74 | 4.272 |
| SyntheticDrift | chimp128 | Native-C++ | 1313317 | 1.597 | 40.079 | 468.67 | 18.37 | 624.39 | 16.96 | 4.676 |
| SyntheticDrift | patas | Native-C++ | 1585811 | 1.322 | 48.395 | 902.06 | 79.19 | 1218.21 | 102.64 | 2.619 |
| SyntheticDrift | elf | Native-C++ | 1270534 | 1.651 | 38.774 | 154.07 | 2.73 | 236.22 | 10.53 | 14.077 |
| SyntheticDrift | alp | Native-C++ | 1137112 | 1.844 | 34.702 | 212.01 | 5.39 | 3260.74 | 261.98 | 10.189 |
| SyntheticDrift | fpzip | Native-C++ | 1667681 | 1.258 | 50.894 | 135.68 | 1.23 | 84.82 | 0.31 | 15.564 |
| SyntheticDrift | zstd | Native-C++ | 1365958 | 1.535 | 41.686 | 287.31 | 26.73 | 924.34 | 60.31 | 7.748 |
| SyntheticDrift | lz4 | Native-C++ | 1581119 | 1.326 | 48.252 | 1031.65 | 29.83 | 2771.85 | 124.94 | 2.263 |
| SyntheticDrift | shuffle_zstd | Native-C++ | 1536517 | 1.365 | 46.891 | 324.32 | 29.10 | 1014.32 | 18.66 | 6.964 |
| SyntheticDrift | shuffle_lz4 | Native-C++ | 1783575 | 1.176 | 54.430 | 1276.18 | 98.63 | 1997.06 | 145.56 | 1.737 |
| SyntheticDrift | delta_shuffle_zstd | Native-C++ | 1522260 | 1.378 | 46.456 | 351.57 | 13.46 | 897.98 | 54.24 | 6.456 |
| SyntheticDrift | Static-CrossColumn-ALP | Native-C++ | 1349889 | 1.554 | 41.195 | 211.82 | 11.95 | 437.01 | 5.54 | 10.732 |
| SyntheticDrift | Sample-and-Select | Python-Router | 1022001 | 2.052 | 31.189 | 76.00 | 6.27 | 591.35 | 33.76 | 28.984 |
| SyntheticDrift | OfflineTree-Standard-LODO | Python-Router | 1010696 | 2.075 | 30.844 | 136.94 | 5.19 | 1186.15 | 86.31 | 15.990 |
| SyntheticDrift | AdaEdge-inspired UCB | Python-Router | 1145341 | 1.831 | 34.953 | 142.55 | 5.29 | 812.24 | 150.94 | 15.427 |
| SyntheticDrift | AdaEdge-inspired UCB-1Mbps | Python-Router | 1146204 | 1.830 | 34.979 | 134.62 | 6.01 | 853.58 | 29.98 | 15.895 |
| SyntheticDrift | AdaEdge-inspired UCB-100Mbps | Python-Router | 1261632 | 1.662 | 38.502 | 187.21 | 11.35 | 931.62 | 136.53 | 11.528 |
| SyntheticDrift | M2S-CR | Native-C++ | 997240 | 2.103 | 30.433 | 182.75 | 4.99 | 1310.08 | 88.72 | 11.652 |
| SyntheticDrift | M2S-E2E-1Mbps | Native-C++ | 997240 | 2.103 | 30.433 | 179.35 | 8.50 | 1386.94 | 109.19 | 12.276 |
| SyntheticDrift | M2S-E2E-10Mbps | Native-C++ | 997240 | 2.103 | 30.433 | 183.90 | 2.34 | 1315.82 | 96.97 | 11.841 |
| SyntheticDrift | M2S-E2E-100Mbps | Native-C++ | 1118719 | 1.875 | 34.141 | 282.19 | 12.17 | 1283.89 | 91.08 | 8.293 |
| ETTh2 | gorilla | Native-C++ | 699143 | 1.395 | 45.868 | 739.51 | 47.86 | 808.07 | 27.58 | 1.548 |
| ETTh2 | chimp | Native-C++ | 510983 | 1.909 | 33.524 | 474.13 | 25.22 | 641.91 | 33.99 | 2.733 |
| ETTh2 | chimp128 | Native-C++ | 503443 | 1.938 | 33.029 | 491.11 | 106.00 | 652.36 | 60.93 | 2.478 |
| ETTh2 | patas | Native-C++ | 532696 | 1.831 | 34.948 | 839.75 | 59.90 | 1189.25 | 71.04 | 1.502 |
| ETTh2 | elf | Native-C++ | 576163 | 1.693 | 37.800 | 182.65 | 4.24 | 281.45 | 14.58 | 5.421 |
| ETTh2 | alp | Native-C++ | 788070 | 1.238 | 51.702 | 276.16 | 7.06 | 2658.93 | 284.86 | 4.211 |
| ETTh2 | fpzip | Native-C++ | 636788 | 1.532 | 41.777 | 147.76 | 9.09 | 102.57 | 1.50 | 7.023 |
| ETTh2 | zstd | Native-C++ | 292177 | 3.339 | 19.169 | 268.81 | 6.97 | 803.77 | 80.18 | 3.707 |
| ETTh2 | lz4 | Native-C++ | 448498 | 2.175 | 29.424 | 613.09 | 48.13 | 1788.83 | 287.16 | 1.796 |
| ETTh2 | shuffle_zstd | Native-C++ | 410632 | 2.376 | 26.940 | 242.00 | 11.52 | 673.70 | 44.60 | 4.707 |
| ETTh2 | shuffle_lz4 | Native-C++ | 540210 | 1.806 | 35.441 | 672.78 | 23.42 | 1314.75 | 80.00 | 1.469 |
| ETTh2 | delta_shuffle_zstd | Native-C++ | 432365 | 2.256 | 28.366 | 202.40 | 17.47 | 622.92 | 44.93 | 5.232 |
| ETTh2 | Static-CrossColumn-ALP | Native-C++ | 841458 | 1.159 | 55.205 | 185.78 | 12.85 | 811.01 | 81.10 | 5.346 |
| ETTh2 | Sample-and-Select | Python-Router | 388522 | 2.511 | 25.489 | 57.45 | 0.87 | 714.37 | 19.18 | 20.807 |
| ETTh2 | OfflineTree-Standard-LODO | Python-Router | 320620 | 3.043 | 21.035 | 120.02 | 20.63 | 712.81 | 84.43 | 9.434 |
| ETTh2 | AdaEdge-inspired UCB | Python-Router | 498626 | 1.956 | 32.713 | 143.03 | 11.41 | 714.46 | 63.23 | 7.478 |
| ETTh2 | AdaEdge-inspired UCB-1Mbps | Python-Router | 507786 | 1.921 | 33.314 | 131.31 | 3.04 | 746.01 | 43.59 | 8.332 |
| ETTh2 | AdaEdge-inspired UCB-100Mbps | Python-Router | 494322 | 1.973 | 32.431 | 125.76 | 23.38 | 680.14 | 63.03 | 9.182 |
| ETTh2 | M2S-CR | Native-C++ | 309693 | 3.150 | 20.318 | 191.02 | 2.06 | 781.03 | 13.31 | 5.398 |
| ETTh2 | M2S-E2E-1Mbps | Native-C++ | 309693 | 3.150 | 20.318 | 199.17 | 5.65 | 709.34 | 7.07 | 5.073 |
| ETTh2 | M2S-E2E-10Mbps | Native-C++ | 309897 | 3.148 | 20.331 | 197.87 | 11.03 | 777.97 | 18.57 | 5.118 |
| ETTh2 | M2S-E2E-100Mbps | Native-C++ | 302682 | 3.223 | 19.858 | 226.71 | 7.29 | 747.60 | 40.17 | 4.938 |
| ETTm2 | gorilla | Native-C++ | 1080947 | 1.698 | 37.700 | 780.70 | 28.19 | 890.45 | 61.01 | 2.854 |
| ETTm2 | chimp | Native-C++ | 795383 | 2.307 | 27.741 | 529.95 | 11.78 | 654.30 | 96.92 | 3.715 |
| ETTm2 | chimp128 | Native-C++ | 813786 | 2.255 | 28.383 | 544.38 | 42.48 | 736.22 | 39.59 | 3.913 |
| ETTm2 | patas | Native-C++ | 893707 | 2.053 | 31.170 | 936.15 | 141.25 | 1282.84 | 85.64 | 2.351 |
| ETTm2 | elf | Native-C++ | 892966 | 2.055 | 31.144 | 209.17 | 6.58 | 310.81 | 16.18 | 9.309 |
| ETTm2 | alp | Native-C++ | 1416228 | 1.296 | 49.394 | 291.05 | 11.37 | 2777.55 | 65.89 | 6.565 |
| ETTm2 | fpzip | Native-C++ | 994251 | 1.846 | 34.677 | 181.31 | 3.84 | 111.71 | 5.87 | 10.550 |
| ETTm2 | zstd | Native-C++ | 449341 | 4.084 | 15.672 | 309.96 | 27.08 | 865.64 | 31.05 | 6.788 |
| ETTm2 | lz4 | Native-C++ | 713034 | 2.574 | 24.869 | 674.96 | 32.93 | 1851.74 | 88.95 | 2.833 |
| ETTm2 | shuffle_zstd | Native-C++ | 652636 | 2.812 | 22.762 | 271.35 | 13.63 | 693.92 | 28.58 | 7.054 |
| ETTm2 | shuffle_lz4 | Native-C++ | 866591 | 2.118 | 30.224 | 709.43 | 95.98 | 1197.81 | 23.52 | 2.965 |
| ETTm2 | delta_shuffle_zstd | Native-C++ | 662289 | 2.771 | 23.099 | 252.23 | 4.95 | 632.59 | 45.43 | 7.813 |
| ETTm2 | Static-CrossColumn-ALP | Native-C++ | 1557152 | 1.178 | 54.309 | 176.59 | 6.47 | 690.32 | 18.06 | 10.644 |
| ETTm2 | Sample-and-Select | Python-Router | 600275 | 3.057 | 20.936 | 64.39 | 2.25 | 797.27 | 18.84 | 29.343 |
| ETTm2 | OfflineTree-Standard-LODO | Python-Router | 459017 | 3.998 | 16.009 | 139.76 | 10.27 | 852.08 | 29.61 | 15.531 |
| ETTm2 | AdaEdge-inspired UCB | Python-Router | 790970 | 2.320 | 27.587 | 148.86 | 12.10 | 772.10 | 80.00 | 13.280 |
| ETTm2 | AdaEdge-inspired UCB-1Mbps | Python-Router | 788655 | 2.327 | 27.506 | 146.20 | 3.49 | 791.18 | 27.62 | 13.387 |
| ETTm2 | AdaEdge-inspired UCB-100Mbps | Python-Router | 791151 | 2.319 | 27.593 | 154.09 | 22.30 | 813.63 | 156.59 | 14.132 |
| ETTm2 | M2S-CR | Native-C++ | 504413 | 3.638 | 17.593 | 238.05 | 11.04 | 853.16 | 125.00 | 9.135 |
| ETTm2 | M2S-E2E-1Mbps | Native-C++ | 504413 | 3.638 | 17.593 | 241.60 | 16.81 | 846.40 | 30.50 | 8.466 |
| ETTm2 | M2S-E2E-10Mbps | Native-C++ | 504413 | 3.638 | 17.593 | 229.84 | 7.21 | 848.79 | 20.85 | 8.790 |
| ETTm2 | M2S-E2E-100Mbps | Native-C++ | 494375 | 3.712 | 17.242 | 280.13 | 12.24 | 850.31 | 23.88 | 7.189 |
| Weather | gorilla | Native-C++ | 4108015 | 1.340 | 47.759 | 762.62 | 13.66 | 822.83 | 11.38 | 7.367 |
| Weather | chimp | Native-C++ | 3661443 | 1.504 | 42.567 | 539.73 | 47.18 | 628.14 | 22.47 | 11.777 |
| Weather | chimp128 | Native-C++ | 1846135 | 2.982 | 21.463 | 528.58 | 20.42 | 721.37 | 41.62 | 11.230 |
| Weather | patas | Native-C++ | 2111095 | 2.608 | 24.543 | 917.63 | 31.39 | 1542.08 | 156.00 | 6.074 |
| Weather | elf | Native-C++ | 1192241 | 4.617 | 13.861 | 205.09 | 6.11 | 284.49 | 5.89 | 27.634 |
| Weather | alp | Native-C++ | 1017538 | 5.410 | 11.830 | 168.29 | 4.86 | 3660.29 | 495.18 | 32.990 |
| Weather | fpzip | Native-C++ | 3555957 | 1.548 | 41.341 | 156.86 | 4.30 | 102.55 | 2.84 | 36.070 |
| Weather | zstd | Native-C++ | 1571851 | 3.502 | 18.274 | 268.75 | 4.25 | 877.12 | 54.74 | 21.382 |
| Weather | lz4 | Native-C++ | 2331252 | 2.361 | 27.103 | 722.93 | 9.15 | 2170.44 | 131.69 | 8.001 |
| Weather | shuffle_zstd | Native-C++ | 2673377 | 2.059 | 31.080 | 268.63 | 7.13 | 747.32 | 15.49 | 20.791 |
| Weather | shuffle_lz4 | Native-C++ | 3703319 | 1.487 | 43.054 | 992.05 | 132.97 | 1748.01 | 95.24 | 5.891 |
| Weather | delta_shuffle_zstd | Native-C++ | 2651497 | 2.076 | 30.826 | 264.68 | 17.31 | 687.53 | 59.28 | 22.453 |
| Weather | Static-CrossColumn-ALP | Native-C++ | 821423 | 6.702 | 9.550 | 241.72 | 3.07 | 1245.91 | 41.50 | 23.677 |
| Weather | Sample-and-Select | Python-Router | 837130 | 6.576 | 9.732 | 87.16 | 3.44 | 469.30 | 5.18 | 63.654 |
| Weather | OfflineTree-Standard-LODO | Python-Router | 761446 | 7.230 | 8.852 | 156.25 | 7.64 | 1357.99 | 129.33 | 37.533 |
| Weather | AdaEdge-inspired UCB | Python-Router | 1176685 | 4.678 | 13.680 | 182.67 | 1.94 | 808.16 | 12.03 | 31.364 |
| Weather | AdaEdge-inspired UCB-1Mbps | Python-Router | 1177701 | 4.674 | 13.692 | 181.27 | 3.01 | 834.51 | 36.85 | 30.708 |
| Weather | AdaEdge-inspired UCB-100Mbps | Python-Router | 1230490 | 4.474 | 14.305 | 207.47 | 9.60 | 872.40 | 15.10 | 27.109 |
| Weather | M2S-CR | Native-C++ | 766683 | 7.180 | 8.913 | 223.43 | 7.15 | 1352.31 | 72.89 | 25.046 |
| Weather | M2S-E2E-1Mbps | Native-C++ | 766683 | 7.180 | 8.913 | 226.55 | 8.39 | 1272.18 | 147.52 | 24.860 |
| Weather | M2S-E2E-10Mbps | Native-C++ | 766683 | 7.180 | 8.913 | 229.99 | 0.88 | 1392.96 | 83.52 | 24.311 |
| Weather | M2S-E2E-100Mbps | Native-C++ | 825980 | 6.665 | 9.603 | 255.02 | 8.54 | 1491.92 | 42.36 | 22.531 |
| ExchangeRate | gorilla | Native-C++ | 372574 | 1.303 | 49.100 | 722.24 | 35.02 | 808.59 | 76.58 | 1.060 |
| ExchangeRate | chimp | Native-C++ | 350562 | 1.385 | 46.200 | 529.91 | 37.19 | 604.96 | 24.91 | 1.041 |
| ExchangeRate | chimp128 | Native-C++ | 315362 | 1.540 | 41.561 | 385.64 | 34.93 | 511.27 | 20.68 | 1.305 |
| ExchangeRate | patas | Native-C++ | 408305 | 1.189 | 53.809 | 835.02 | 307.80 | 1153.25 | 56.38 | 1.009 |
| ExchangeRate | elf | Native-C++ | 139710 | 3.476 | 18.412 | 187.86 | 11.62 | 259.81 | 16.60 | 2.783 |
| ExchangeRate | alp | Native-C++ | 140532 | 3.456 | 18.520 | 146.31 | 4.10 | 2755.02 | 1101.34 | 3.325 |
| ExchangeRate | fpzip | Native-C++ | 332643 | 1.460 | 43.838 | 146.26 | 0.91 | 90.88 | 11.83 | 3.879 |
| ExchangeRate | zstd | Native-C++ | 327750 | 1.482 | 43.193 | 143.52 | 17.04 | 716.83 | 67.64 | 3.609 |
| ExchangeRate | lz4 | Native-C++ | 372822 | 1.303 | 49.133 | 621.53 | 11.10 | 2370.60 | 174.11 | 0.796 |
| ExchangeRate | shuffle_zstd | Native-C++ | 367598 | 1.321 | 48.445 | 442.99 | 33.96 | 1406.54 | 149.52 | 1.163 |
| ExchangeRate | shuffle_lz4 | Native-C++ | 376083 | 1.291 | 49.563 | 1167.85 | 27.89 | 1878.36 | 153.37 | 0.449 |
| ExchangeRate | delta_shuffle_zstd | Native-C++ | 368240 | 1.319 | 48.529 | 255.96 | 50.83 | 833.68 | 145.13 | 2.037 |
| ExchangeRate | Static-CrossColumn-ALP | Native-C++ | 124272 | 3.908 | 16.377 | 197.19 | 17.89 | 1544.11 | 95.24 | 2.670 |
| ExchangeRate | Sample-and-Select | Python-Router | 130465 | 3.722 | 17.194 | 54.80 | 2.37 | 308.90 | 18.78 | 9.059 |
| ExchangeRate | OfflineTree-Standard-LODO | Python-Router | 132265 | 3.672 | 17.431 | 108.29 | 5.73 | 531.98 | 48.92 | 4.878 |
| ExchangeRate | AdaEdge-inspired UCB | Python-Router | 229002 | 2.121 | 30.179 | 134.57 | 2.46 | 709.90 | 28.63 | 4.844 |
| ExchangeRate | AdaEdge-inspired UCB-1Mbps | Python-Router | 226329 | 2.146 | 29.827 | 136.55 | 9.83 | 680.94 | 22.65 | 3.819 |
| ExchangeRate | AdaEdge-inspired UCB-100Mbps | Python-Router | 228813 | 2.122 | 30.155 | 119.60 | 22.77 | 720.79 | 20.33 | 4.885 |
| ExchangeRate | M2S-CR | Native-C++ | 135157 | 3.593 | 17.812 | 146.49 | 3.44 | 1887.28 | 275.17 | 3.425 |
| ExchangeRate | M2S-E2E-1Mbps | Native-C++ | 135157 | 3.593 | 17.812 | 149.61 | 13.40 | 1949.02 | 74.80 | 4.048 |
| ExchangeRate | M2S-E2E-10Mbps | Native-C++ | 136132 | 3.567 | 17.940 | 153.01 | 13.98 | 1751.57 | 146.97 | 3.494 |
| ExchangeRate | M2S-E2E-100Mbps | Native-C++ | 142593 | 3.406 | 18.792 | 155.07 | 6.80 | 2108.79 | 441.65 | 3.770 |
| NationalIllness | gorilla | Native-C++ | 26842 | 2.015 | 31.756 | 552.29 | 20.84 | 841.18 | 35.92 | 0.102 |
| NationalIllness | chimp | Native-C++ | 26818 | 2.017 | 31.728 | 394.09 | 23.12 | 629.22 | 7.37 | 0.162 |
| NationalIllness | chimp128 | Native-C++ | 30923 | 1.749 | 36.584 | 386.75 | 31.86 | 493.34 | 115.88 | 0.203 |
| NationalIllness | patas | Native-C++ | 34511 | 1.568 | 40.829 | 655.74 | 49.53 | 1081.96 | 231.91 | 0.087 |
| NationalIllness | elf | Native-C++ | 22911 | 2.361 | 27.106 | 142.69 | 1.42 | 244.80 | 14.69 | 0.437 |
| NationalIllness | alp | Native-C++ | 21596 | 2.505 | 25.550 | 153.98 | 4.14 | 2085.67 | 240.27 | 0.377 |
| NationalIllness | fpzip | Native-C++ | 43927 | 1.231 | 51.969 | 131.87 | 3.64 | 86.80 | 1.32 | 0.422 |
| NationalIllness | zstd | Native-C++ | 26014 | 2.079 | 30.777 | 181.54 | 10.79 | 694.51 | 25.35 | 0.350 |
| NationalIllness | lz4 | Native-C++ | 36171 | 1.496 | 42.793 | 566.22 | 101.78 | 1582.49 | 247.93 | 0.194 |
| NationalIllness | shuffle_zstd | Native-C++ | 24429 | 2.214 | 28.902 | 371.66 | 24.64 | 1004.31 | 80.04 | 0.160 |
| NationalIllness | shuffle_lz4 | Native-C++ | 25473 | 2.124 | 30.137 | 911.84 | 110.76 | 1581.20 | 271.36 | 0.105 |
| NationalIllness | delta_shuffle_zstd | Native-C++ | 24375 | 2.219 | 28.838 | 314.58 | 6.77 | 757.19 | 23.13 | 0.175 |
| NationalIllness | Static-CrossColumn-ALP | Native-C++ | 20528 | 2.635 | 24.286 | 171.53 | 17.70 | 1233.32 | 98.81 | 0.395 |
| NationalIllness | Sample-and-Select | Python-Router | 22369 | 2.418 | 26.464 | 87.06 | 22.82 | 791.62 | 44.18 | 0.928 |
| NationalIllness | OfflineTree-Standard-LODO | Python-Router | 22240 | 2.432 | 26.312 | 114.39 | 44.58 | 1023.75 | 260.07 | 0.741 |
| NationalIllness | AdaEdge-inspired UCB | Python-Router | 23695 | 2.283 | 28.033 | 109.75 | 55.36 | 845.37 | 103.06 | 0.813 |
| NationalIllness | AdaEdge-inspired UCB-1Mbps | Python-Router | 23695 | 2.283 | 28.033 | 123.09 | 8.60 | 840.16 | 237.49 | 0.843 |
| NationalIllness | AdaEdge-inspired UCB-100Mbps | Python-Router | 23435 | 2.308 | 27.726 | 157.91 | 1.66 | 665.47 | 7.71 | 0.404 |
| NationalIllness | M2S-CR | Native-C++ | 22240 | 2.432 | 26.312 | 162.08 | 10.53 | 1032.21 | 65.09 | 0.552 |
| NationalIllness | M2S-E2E-1Mbps | Native-C++ | 22240 | 2.432 | 26.312 | 155.85 | 18.54 | 1015.66 | 197.71 | 0.539 |
| NationalIllness | M2S-E2E-10Mbps | Native-C++ | 22240 | 2.432 | 26.312 | 155.82 | 1.88 | 996.85 | 26.10 | 0.355 |
| NationalIllness | M2S-E2E-100Mbps | Native-C++ | 21690 | 2.494 | 25.661 | 223.43 | 8.92 | 1047.97 | 3.51 | 0.279 |
| Electricity | gorilla | Native-C++ | 6897479 | 4.575 | 13.989 | 739.64 | 11.21 | 840.48 | 37.07 | 43.110 |
| Electricity | chimp | Native-C++ | 8964177 | 3.520 | 18.181 | 434.57 | 10.89 | 609.13 | 20.61 | 76.172 |
| Electricity | chimp128 | Native-C++ | 12406982 | 2.543 | 25.163 | 496.20 | 30.42 | 560.47 | 27.18 | 67.106 |
| Electricity | patas | Native-C++ | 12641511 | 2.496 | 25.639 | 771.59 | 10.31 | 1069.14 | 38.00 | 43.489 |
| Electricity | elf | Native-C++ | 7561136 | 4.173 | 15.335 | 173.24 | 1.84 | 302.67 | 8.54 | 186.182 |
| Electricity | alp | Native-C++ | 5281286 | 5.975 | 10.711 | 181.66 | 0.35 | 1730.17 | 26.30 | 174.458 |
| Electricity | fpzip | Native-C++ | 24853986 | 1.270 | 50.408 | 131.89 | 3.96 | 85.73 | 4.27 | 250.788 |
| Electricity | zstd | Native-C++ | 7498048 | 4.209 | 15.207 | 308.60 | 10.87 | 548.81 | 57.34 | 108.059 |
| Electricity | lz4 | Native-C++ | 13384815 | 2.358 | 27.147 | 627.66 | 24.69 | 1340.09 | 3.98 | 53.671 |
| Electricity | shuffle_zstd | Native-C++ | 5671835 | 5.564 | 11.503 | 477.17 | 6.62 | 763.84 | 25.57 | 68.659 |
| Electricity | shuffle_lz4 | Native-C++ | 7602621 | 4.151 | 15.419 | 1284.25 | 114.49 | 1255.24 | 68.83 | 27.157 |
| Electricity | delta_shuffle_zstd | Native-C++ | 6265523 | 5.036 | 12.708 | 420.92 | 20.47 | 659.77 | 19.52 | 78.566 |
| Electricity | Static-CrossColumn-ALP | Native-C++ | 4993472 | 6.319 | 10.128 | 276.52 | 8.52 | 954.18 | 55.32 | 117.920 |
| Electricity | Sample-and-Select | Python-Router | 5569565 | 5.666 | 11.296 | 100.12 | 1.36 | 770.65 | 25.07 | 326.757 |
| Electricity | OfflineTree-Standard-LODO | Python-Router | 5062570 | 6.233 | 10.268 | 161.59 | 1.98 | 887.89 | 15.09 | 199.617 |
| Electricity | AdaEdge-inspired UCB | Python-Router | 6238740 | 5.058 | 12.653 | 165.35 | 0.65 | 757.38 | 20.62 | 194.268 |
| Electricity | AdaEdge-inspired UCB-1Mbps | Python-Router | 6239325 | 5.058 | 12.654 | 162.87 | 3.31 | 751.04 | 34.33 | 200.133 |
| Electricity | AdaEdge-inspired UCB-100Mbps | Python-Router | 6314944 | 4.997 | 12.808 | 198.63 | 4.29 | 779.04 | 20.38 | 162.258 |
| Electricity | M2S-CR | Native-C++ | 5016550 | 6.290 | 10.174 | 184.90 | 1.46 | 1070.24 | 56.51 | 177.319 |
| Electricity | M2S-E2E-1Mbps | Native-C++ | 5016550 | 6.290 | 10.174 | 181.50 | 6.85 | 1015.82 | 19.02 | 178.200 |
| Electricity | M2S-E2E-10Mbps | Native-C++ | 5015483 | 6.292 | 10.172 | 185.49 | 2.05 | 1039.46 | 54.06 | 177.487 |
| Electricity | M2S-E2E-100Mbps | Native-C++ | 5086224 | 6.204 | 10.316 | 220.41 | 12.33 | 1181.38 | 65.70 | 147.935 |
| Traffic | gorilla | Native-C++ | 25810216 | 1.094 | 58.481 | 494.08 | 170.40 | 623.60 | 28.77 | 59.737 |
| Traffic | chimp | Native-C++ | 24580603 | 1.149 | 55.695 | 421.68 | 87.63 | 486.39 | 10.50 | 72.905 |
| Traffic | chimp128 | Native-C++ | 19176218 | 1.473 | 43.450 | 371.16 | 54.42 | 477.88 | 22.71 | 88.364 |
| Traffic | patas | Native-C++ | 23830443 | 1.185 | 53.995 | 524.55 | 179.89 | 859.48 | 51.67 | 57.419 |
| Traffic | elf | Native-C++ | 7981535 | 3.539 | 18.085 | 166.72 | 7.12 | 234.19 | 7.10 | 174.572 |
| Traffic | alp | Native-C++ | 5634666 | 5.013 | 12.767 | 173.07 | 3.86 | 2807.04 | 169.94 | 165.796 |
| Traffic | fpzip | Native-C++ | 23307827 | 1.212 | 52.811 | 123.94 | 9.33 | 84.30 | 0.53 | 237.510 |
| Traffic | zstd | Native-C++ | 13016091 | 2.170 | 29.492 | 189.75 | 13.74 | 653.21 | 36.59 | 154.022 |
| Traffic | lz4 | Native-C++ | 15954766 | 1.770 | 36.150 | 435.96 | 7.47 | 1467.73 | 179.16 | 65.816 |
| Traffic | shuffle_zstd | Native-C++ | 23011447 | 1.227 | 52.139 | 231.54 | 32.91 | 1079.38 | 78.00 | 130.392 |
| Traffic | shuffle_lz4 | Native-C++ | 23270958 | 1.214 | 52.727 | 1039.49 | 134.87 | 1239.33 | 74.36 | 38.401 |
| Traffic | delta_shuffle_zstd | Native-C++ | 23730953 | 1.190 | 53.770 | 210.51 | 10.61 | 855.10 | 13.34 | 139.843 |
| Traffic | Static-CrossColumn-ALP | Native-C++ | 4627847 | 6.103 | 10.486 | 266.25 | 17.67 | 683.99 | 0.78 | 113.457 |
| Traffic | Sample-and-Select | Python-Router | 4933182 | 5.726 | 11.178 | 106.45 | 3.74 | 482.69 | 47.86 | 273.398 |
| Traffic | OfflineTree-Standard-LODO | Python-Router | 5624873 | 5.022 | 12.745 | 140.99 | 7.48 | 779.71 | 163.29 | 211.996 |
| Traffic | AdaEdge-inspired UCB | Python-Router | 5804578 | 4.866 | 13.152 | 139.11 | 5.10 | 603.26 | 12.02 | 212.714 |
| Traffic | AdaEdge-inspired UCB-1Mbps | Python-Router | 5803454 | 4.867 | 13.150 | 132.59 | 5.56 | 638.98 | 88.72 | 214.384 |
| Traffic | AdaEdge-inspired UCB-100Mbps | Python-Router | 6273230 | 4.503 | 14.214 | 176.52 | 7.14 | 852.86 | 146.40 | 166.729 |
| Traffic | M2S-CR | Native-C++ | 4559245 | 6.195 | 10.330 | 161.07 | 4.91 | 752.71 | 27.20 | 180.306 |
| Traffic | M2S-E2E-1Mbps | Native-C++ | 4563239 | 6.190 | 10.339 | 159.17 | 6.05 | 720.95 | 87.66 | 178.748 |
| Traffic | M2S-E2E-10Mbps | Native-C++ | 4563239 | 6.190 | 10.339 | 164.09 | 7.36 | 835.73 | 111.36 | 174.433 |
| Traffic | M2S-E2E-100Mbps | Native-C++ | 5137353 | 5.498 | 11.640 | 200.75 | 7.08 | 1058.49 | 229.96 | 144.211 |
| ElectricityLD | gorilla | Native-C++ | 11309431 | 2.680 | 23.880 | 1113.52 | 11.21 | 975.19 | 11.85 | 28.486 |
| ElectricityLD | chimp | Native-C++ | 10863779 | 2.790 | 22.939 | 927.02 | 19.80 | 803.46 | 27.65 | 35.879 |
| ElectricityLD | chimp128 | Native-C++ | 7746941 | 3.913 | 16.358 | 736.59 | 18.90 | 752.06 | 14.24 | 41.675 |
| ElectricityLD | patas | Native-C++ | 11222539 | 2.701 | 23.696 | 898.18 | 29.29 | 1165.97 | 13.13 | 35.855 |
| ElectricityLD | elf | Native-C++ | 11806449 | 2.567 | 24.929 | 278.28 | 6.38 | 361.78 | 8.06 | 110.363 |
| ElectricityLD | alp | Native-C++ | 11127182 | 2.724 | 23.495 | 207.87 | 3.44 | 1763.85 | 129.11 | 154.703 |
| ElectricityLD | fpzip | Native-C++ | 10054835 | 3.015 | 21.231 | 250.46 | 6.42 | 167.44 | 1.61 | 123.776 |
| ElectricityLD | zstd | Native-C++ | 4116305 | 7.363 | 8.692 | 539.16 | 9.39 | 1164.64 | 28.25 | 57.905 |
| ElectricityLD | lz4 | Native-C++ | 6129950 | 4.945 | 12.943 | 1235.61 | 81.10 | 1689.66 | 847.55 | 26.890 |
| ElectricityLD | shuffle_zstd | Native-C++ | 9877187 | 3.069 | 20.856 | 545.21 | 36.93 | 885.05 | 33.47 | 60.119 |
| ElectricityLD | shuffle_lz4 | Native-C++ | 10785162 | 2.810 | 22.773 | 1359.38 | 310.91 | 1253.70 | 423.63 | 24.382 |
| ElectricityLD | delta_shuffle_zstd | Native-C++ | 9971241 | 3.040 | 21.054 | 504.69 | 20.62 | 784.23 | 29.70 | 64.421 |
| ElectricityLD | Static-CrossColumn-ALP | Native-C++ | 10122428 | 2.994 | 21.373 | 198.64 | 7.65 | 1063.35 | 77.83 | 158.585 |
| ElectricityLD | Sample-and-Select | Python-Router | 5250102 | 5.773 | 11.086 | 130.85 | 1.14 | 944.51 | 44.53 | 234.047 |
| ElectricityLD | OfflineTree-Standard-LODO | Python-Router | 4970014 | 6.099 | 10.494 | 262.58 | 8.71 | 1267.67 | 51.49 | 120.565 |
| ElectricityLD | AdaEdge-inspired UCB | Python-Router | 7177160 | 4.223 | 15.154 | 270.73 | 21.94 | 1073.64 | 343.41 | 118.662 |
| ElectricityLD | AdaEdge-inspired UCB-1Mbps | Python-Router | 7183999 | 4.219 | 15.169 | 271.36 | 10.43 | 1050.82 | 103.91 | 116.666 |
| ElectricityLD | AdaEdge-inspired UCB-100Mbps | Python-Router | 7171412 | 4.227 | 15.142 | 270.00 | 23.85 | 1068.32 | 72.49 | 143.959 |
| ElectricityLD | M2S-CR | Native-C++ | 4106666 | 7.381 | 8.671 | 370.94 | 24.88 | 1227.08 | 103.67 | 83.896 |
| ElectricityLD | M2S-E2E-1Mbps | Native-C++ | 4106666 | 7.381 | 8.671 | 378.78 | 13.51 | 1195.64 | 77.08 | 83.387 |
| ElectricityLD | M2S-E2E-10Mbps | Native-C++ | 4106666 | 7.381 | 8.671 | 386.33 | 10.70 | 1253.56 | 69.63 | 81.259 |
| ElectricityLD | M2S-E2E-100Mbps | Native-C++ | 5315465 | 5.702 | 11.224 | 772.21 | 62.59 | 906.31 | 78.97 | 42.362 |


## Ablations

| Dataset | Method | Path | Bytes | CR | bpv | Encode MB/s | Encode IQR | Decode MB/s | Decode IQR | Encode P95 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETTh1 | M2S-Uni-Router | Native-C++ | 296720 | 3.288 | 19.467 | 234.35 | 12.77 | 860.52 | 32.95 | 4.538 |
| ETTh1 | M2S-MV-Fixed-ALP | Native-C++ | 861066 | 1.133 | 56.491 | 237.67 | 5.90 | 2823.50 | 128.95 | 4.246 |
| ETTh1 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 477788 | 2.042 | 31.346 | 195.45 | 7.63 | 672.48 | 42.94 | 5.159 |
| ETTh1 | M2S-MV-NoFallback | Native-C++ | 488654 | 1.996 | 32.059 | 157.90 | 5.25 | 740.04 | 56.69 | 6.606 |
| ETTh1 | M2S-Full-CR | Native-C++ | 296720 | 3.288 | 19.467 | 207.93 | 13.01 | 858.30 | 27.15 | 4.747 |
| ETTh1 | Static-CrossColumn-ALP | Native-C++ | 861066 | 1.133 | 56.491 | 293.75 | 6.32 | 2764.77 | 297.08 | 3.688 |
| ETTm1 | M2S-Uni-Router | Native-C++ | 502351 | 3.653 | 17.521 | 246.43 | 9.96 | 829.51 | 13.38 | 7.940 |
| ETTm1 | M2S-MV-Fixed-ALP | Native-C++ | 1597894 | 1.148 | 55.730 | 227.00 | 13.45 | 2488.11 | 406.12 | 9.270 |
| ETTm1 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 844363 | 2.173 | 29.449 | 199.31 | 16.77 | 689.92 | 11.51 | 10.122 |
| ETTm1 | M2S-MV-NoFallback | Native-C++ | 947485 | 1.937 | 33.046 | 183.19 | 4.85 | 778.82 | 22.67 | 10.558 |
| ETTm1 | M2S-Full-CR | Native-C++ | 505926 | 3.627 | 17.645 | 215.87 | 14.51 | 883.81 | 62.08 | 8.822 |
| ETTm1 | Static-CrossColumn-ALP | Native-C++ | 1599111 | 1.148 | 55.773 | 308.15 | 17.19 | 2643.66 | 286.28 | 6.480 |
| AppliancesEnergy | M2S-Uni-Router | Native-C++ | 1536786 | 2.877 | 22.249 | 425.32 | 31.14 | 760.53 | 45.80 | 11.012 |
| AppliancesEnergy | M2S-MV-Fixed-ALP | Native-C++ | 2575635 | 1.716 | 37.289 | 142.29 | 2.38 | 2833.10 | 45.27 | 31.756 |
| AppliancesEnergy | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1693292 | 2.611 | 24.515 | 185.01 | 2.30 | 722.66 | 40.48 | 24.271 |
| AppliancesEnergy | M2S-MV-NoFallback | Native-C++ | 2019187 | 2.189 | 29.233 | 238.98 | 8.36 | 745.84 | 45.33 | 18.591 |
| AppliancesEnergy | M2S-Full-CR | Native-C++ | 1420208 | 3.113 | 20.561 | 310.73 | 8.07 | 745.43 | 19.62 | 15.241 |
| AppliancesEnergy | Static-CrossColumn-ALP | Native-C++ | 2875227 | 1.537 | 41.626 | 167.37 | 4.08 | 1300.96 | 28.61 | 29.554 |
| AirQualityUCI | M2S-Uni-Router | Native-C++ | 187059 | 5.202 | 12.302 | 166.56 | 10.69 | 3023.97 | 431.29 | 6.193 |
| AirQualityUCI | M2S-MV-Fixed-ALP | Native-C++ | 168325 | 5.781 | 11.070 | 174.32 | 12.35 | 1382.69 | 191.52 | 5.657 |
| AirQualityUCI | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 199191 | 4.885 | 13.100 | 297.36 | 5.09 | 978.37 | 49.54 | 3.367 |
| AirQualityUCI | M2S-MV-NoFallback | Native-C++ | 159343 | 6.107 | 10.480 | 224.63 | 18.45 | 1186.70 | 82.27 | 4.769 |
| AirQualityUCI | M2S-Full-CR | Native-C++ | 166471 | 5.846 | 10.948 | 203.53 | 15.02 | 1322.64 | 59.56 | 5.175 |
| AirQualityUCI | Static-CrossColumn-ALP | Native-C++ | 162449 | 5.990 | 10.684 | 218.27 | 26.12 | 1288.02 | 151.73 | 4.766 |
| BeijingAirQuality | M2S-Uni-Router | Native-C++ | 420600 | 6.856 | 9.335 | 191.57 | 4.60 | 1859.47 | 122.71 | 15.796 |
| BeijingAirQuality | M2S-MV-Fixed-ALP | Native-C++ | 462988 | 6.228 | 10.276 | 163.28 | 3.70 | 2012.11 | 29.77 | 18.543 |
| BeijingAirQuality | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 495867 | 5.815 | 11.006 | 296.76 | 3.65 | 869.82 | 17.13 | 10.028 |
| BeijingAirQuality | M2S-MV-NoFallback | Native-C++ | 451968 | 6.380 | 10.031 | 188.98 | 8.54 | 1552.92 | 111.10 | 15.986 |
| BeijingAirQuality | M2S-Full-CR | Native-C++ | 413500 | 6.974 | 9.177 | 186.95 | 2.99 | 1455.00 | 81.08 | 15.904 |
| BeijingAirQuality | Static-CrossColumn-ALP | Native-C++ | 465829 | 6.190 | 10.339 | 180.17 | 6.39 | 1548.92 | 86.00 | 16.232 |
| JenaClimate | M2S-Uni-Router | Native-C++ | 659456 | 5.565 | 11.500 | 164.73 | 2.42 | 3444.13 | 123.03 | 23.187 |
| JenaClimate | M2S-MV-Fixed-ALP | Native-C++ | 495508 | 7.407 | 8.641 | 226.22 | 5.34 | 1228.30 | 89.63 | 16.696 |
| JenaClimate | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 989215 | 3.710 | 17.251 | 270.04 | 13.81 | 754.90 | 63.35 | 14.450 |
| JenaClimate | M2S-MV-NoFallback | Native-C++ | 505315 | 7.263 | 8.812 | 249.91 | 13.36 | 1160.20 | 49.86 | 15.143 |
| JenaClimate | M2S-Full-CR | Native-C++ | 495508 | 7.407 | 8.641 | 223.84 | 14.10 | 1258.15 | 124.13 | 17.531 |
| JenaClimate | Static-CrossColumn-ALP | Native-C++ | 537273 | 6.831 | 9.369 | 256.83 | 2.86 | 1214.75 | 189.78 | 14.567 |
| SyntheticDrift | M2S-Uni-Router | Native-C++ | 1118207 | 1.875 | 34.125 | 221.48 | 7.20 | 2195.40 | 8.69 | 10.371 |
| SyntheticDrift | M2S-MV-Fixed-ALP | Native-C++ | 980884 | 2.138 | 29.934 | 178.59 | 3.36 | 1585.31 | 151.82 | 12.327 |
| SyntheticDrift | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1211316 | 1.731 | 36.966 | 207.18 | 11.86 | 986.93 | 21.98 | 10.391 |
| SyntheticDrift | M2S-MV-NoFallback | Native-C++ | 991575 | 2.115 | 30.260 | 246.97 | 6.41 | 1289.37 | 24.87 | 9.175 |
| SyntheticDrift | M2S-Full-CR | Native-C++ | 997240 | 2.103 | 30.433 | 182.75 | 4.99 | 1310.08 | 88.72 | 11.652 |
| SyntheticDrift | Static-CrossColumn-ALP | Native-C++ | 1349889 | 1.554 | 41.195 | 211.82 | 11.95 | 437.01 | 5.54 | 10.732 |
| ETTh2 | M2S-Uni-Router | Native-C++ | 302478 | 3.225 | 19.844 | 228.96 | 40.79 | 677.71 | 178.19 | 5.662 |
| ETTh2 | M2S-MV-Fixed-ALP | Native-C++ | 781391 | 1.248 | 51.264 | 205.27 | 21.81 | 2358.81 | 493.09 | 6.414 |
| ETTh2 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 415692 | 2.347 | 27.272 | 178.55 | 8.78 | 532.03 | 111.01 | 6.167 |
| ETTh2 | M2S-MV-NoFallback | Native-C++ | 520742 | 1.873 | 34.164 | 166.99 | 9.61 | 629.39 | 54.69 | 6.570 |
| ETTh2 | M2S-Full-CR | Native-C++ | 309693 | 3.150 | 20.318 | 191.02 | 2.06 | 781.03 | 13.31 | 5.398 |
| ETTh2 | Static-CrossColumn-ALP | Native-C++ | 841458 | 1.159 | 55.205 | 185.78 | 12.85 | 811.01 | 81.10 | 5.346 |
| ETTm2 | M2S-Uni-Router | Native-C++ | 502875 | 3.649 | 17.539 | 250.25 | 64.79 | 695.48 | 134.93 | 10.546 |
| ETTm2 | M2S-MV-Fixed-ALP | Native-C++ | 1412634 | 1.299 | 49.269 | 220.78 | 10.80 | 2277.11 | 329.49 | 8.625 |
| ETTm2 | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 653299 | 2.809 | 22.785 | 212.35 | 6.34 | 715.19 | 91.38 | 8.925 |
| ETTm2 | M2S-MV-NoFallback | Native-C++ | 898890 | 2.041 | 31.351 | 206.24 | 2.54 | 698.69 | 45.79 | 9.083 |
| ETTm2 | M2S-Full-CR | Native-C++ | 504413 | 3.638 | 17.593 | 238.05 | 11.04 | 853.16 | 125.00 | 9.135 |
| ETTm2 | Static-CrossColumn-ALP | Native-C++ | 1557152 | 1.178 | 54.309 | 176.59 | 6.47 | 690.32 | 18.06 | 10.644 |
| Weather | M2S-Uni-Router | Native-C++ | 1002163 | 5.493 | 11.651 | 181.59 | 5.42 | 3414.44 | 474.99 | 31.592 |
| Weather | M2S-MV-Fixed-ALP | Native-C++ | 782058 | 7.039 | 9.092 | 206.09 | 1.76 | 1247.34 | 88.93 | 27.089 |
| Weather | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 1436726 | 3.832 | 16.703 | 277.56 | 10.40 | 814.33 | 31.12 | 20.579 |
| Weather | M2S-MV-NoFallback | Native-C++ | 775510 | 7.099 | 9.016 | 249.57 | 12.07 | 1270.03 | 25.63 | 22.517 |
| Weather | M2S-Full-CR | Native-C++ | 766683 | 7.180 | 8.913 | 223.43 | 7.15 | 1352.31 | 72.89 | 25.046 |
| Weather | Static-CrossColumn-ALP | Native-C++ | 821423 | 6.702 | 9.550 | 241.72 | 3.07 | 1245.91 | 41.50 | 23.677 |
| ExchangeRate | M2S-Uni-Router | Native-C++ | 140782 | 3.450 | 18.553 | 146.76 | 7.65 | 2762.16 | 180.82 | 3.503 |
| ExchangeRate | M2S-MV-Fixed-ALP | Native-C++ | 134993 | 3.597 | 17.790 | 152.64 | 14.34 | 1808.60 | 235.33 | 3.622 |
| ExchangeRate | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 300322 | 1.617 | 39.579 | 298.06 | 4.76 | 1213.40 | 406.62 | 1.823 |
| ExchangeRate | M2S-MV-NoFallback | Native-C++ | 121191 | 4.007 | 15.971 | 191.47 | 21.53 | 1440.78 | 53.70 | 2.680 |
| ExchangeRate | M2S-Full-CR | Native-C++ | 135157 | 3.593 | 17.812 | 146.49 | 3.44 | 1887.28 | 275.17 | 3.425 |
| ExchangeRate | Static-CrossColumn-ALP | Native-C++ | 124272 | 3.908 | 16.377 | 197.19 | 17.89 | 1544.11 | 95.24 | 2.670 |
| NationalIllness | M2S-Uni-Router | Native-C++ | 22807 | 2.372 | 26.983 | 164.42 | 5.85 | 1476.50 | 179.63 | 0.343 |
| NationalIllness | M2S-MV-Fixed-ALP | Native-C++ | 22240 | 2.432 | 26.312 | 162.93 | 18.46 | 937.02 | 36.14 | 0.372 |
| NationalIllness | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 22380 | 2.417 | 26.477 | 184.58 | 40.48 | 776.83 | 172.83 | 0.358 |
| NationalIllness | M2S-MV-NoFallback | Native-C++ | 22422 | 2.413 | 26.527 | 180.43 | 7.82 | 1145.06 | 188.11 | 0.317 |
| NationalIllness | M2S-Full-CR | Native-C++ | 22240 | 2.432 | 26.312 | 162.08 | 10.53 | 1032.21 | 65.09 | 0.552 |
| NationalIllness | Static-CrossColumn-ALP | Native-C++ | 20528 | 2.635 | 24.286 | 171.53 | 17.70 | 1233.32 | 98.81 | 0.395 |
| Electricity | M2S-Uni-Router | Native-C++ | 5270895 | 5.987 | 10.690 | 176.04 | 3.13 | 1714.64 | 228.64 | 182.026 |
| Electricity | M2S-MV-Fixed-ALP | Native-C++ | 5027081 | 6.277 | 10.196 | 181.61 | 4.28 | 1063.26 | 116.91 | 178.099 |
| Electricity | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 5156986 | 6.119 | 10.459 | 255.24 | 12.15 | 795.83 | 29.10 | 126.895 |
| Electricity | M2S-MV-NoFallback | Native-C++ | 5022599 | 6.283 | 10.187 | 236.32 | 8.13 | 960.68 | 68.56 | 138.061 |
| Electricity | M2S-Full-CR | Native-C++ | 5016550 | 6.290 | 10.174 | 184.90 | 1.46 | 1070.24 | 56.51 | 177.319 |
| Electricity | Static-CrossColumn-ALP | Native-C++ | 4993472 | 6.319 | 10.128 | 276.52 | 8.52 | 954.18 | 55.32 | 117.920 |
| Traffic | M2S-Uni-Router | Native-C++ | 5634666 | 5.013 | 12.767 | 168.31 | 5.90 | 2653.29 | 1128.99 | 177.532 |
| Traffic | M2S-MV-Fixed-ALP | Native-C++ | 4559245 | 6.195 | 10.330 | 164.58 | 6.32 | 748.78 | 51.62 | 178.664 |
| Traffic | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 7331292 | 3.853 | 16.611 | 174.42 | 4.35 | 735.84 | 44.31 | 168.063 |
| Traffic | M2S-MV-NoFallback | Native-C++ | 4594797 | 6.147 | 10.411 | 208.76 | 9.16 | 700.35 | 5.13 | 136.605 |
| Traffic | M2S-Full-CR | Native-C++ | 4559245 | 6.195 | 10.330 | 161.07 | 4.91 | 752.71 | 27.20 | 180.306 |
| Traffic | Static-CrossColumn-ALP | Native-C++ | 4627847 | 6.103 | 10.486 | 266.25 | 17.67 | 683.99 | 0.78 | 113.457 |
| ElectricityLD | M2S-Uni-Router | Native-C++ | 4101324 | 7.390 | 8.660 | 507.37 | 5.41 | 1275.52 | 57.45 | 60.154 |
| ElectricityLD | M2S-MV-Fixed-ALP | Native-C++ | 11125684 | 2.724 | 23.492 | 178.86 | 1.26 | 1812.33 | 154.82 | 175.755 |
| ElectricityLD | M2S-MV-Fixed-ShuffleZstd | Native-C++ | 9880024 | 3.068 | 20.862 | 376.38 | 14.24 | 921.68 | 9.19 | 85.946 |
| ElectricityLD | M2S-MV-NoFallback | Native-C++ | 9351410 | 3.241 | 19.745 | 455.62 | 34.23 | 1088.08 | 47.67 | 72.885 |
| ElectricityLD | M2S-Full-CR | Native-C++ | 4106666 | 7.381 | 8.671 | 370.94 | 24.88 | 1227.08 | 103.67 | 83.896 |
| ElectricityLD | Static-CrossColumn-ALP | Native-C++ | 10122428 | 2.994 | 21.373 | 198.64 | 7.65 | 1063.35 | 77.83 | 158.585 |

IEEE-754 uint64 verification passed for 390 dataset-method pairs and 7,202 chunks per round. The ablation table reuses M2S-CR and Static-CrossColumn-ALP measurements.
