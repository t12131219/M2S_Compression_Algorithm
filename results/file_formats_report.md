# File-format benchmark

All 270 dataset/format combinations passed IEEE-754 uint64 round trips. Each format had one warm-up and three randomized timed trials. WholeFile-LZMA, WholeFile-Brotli, and WholeFile-Zstd-L9 used one timed trial above 50 decimal MB. Parquet row groups, FPZIP blocks, and M2S chunks contain up to 1,024 rows. FPZIP includes a 4-byte length per block and uses externally supplied matrix dimensions. Whole-matrix formats consume little-endian row-major binary64 with external shape. Blosc2 and Parquet decoding use one thread. W/T/L compares compressed bytes against M2S-CR.

| Format | Category | Single-column access | Macro CR | Pooled CR | Mean bpv | Equal-weight encode/decode MB/s | Pooled encode/decode MB/s | W/T/L |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M2S-CR | M2S bounded-dependency columnar | O(1)-Bounded (<=2 cols) | 4.4460 | 4.4556 | 17.1056 | 241.49 / 1085.36 | 218.04 / 771.85 | 0/18/0 |
| M2S-Star-ZM | M2S bounded-dependency columnar | O(1)-Bounded (<=2 cols) | 4.4231 | 4.4361 | 17.1700 | 232.08 / 1101.05 | 207.66 / 806.03 | 0/0/18 |
| ALP | Univariate columnar | O(1)-Independent (1 col) | 3.2572 | 2.0055 | 28.7240 | 320.86 / 2725.68 | 306.87 / 1362.38 | 1/0/17 |
| Zstd | Univariate columnar | O(1)-Independent (1 col) | 3.0941 | 2.9801 | 26.0304 | 275.73 / 791.90 | 285.60 / 717.05 | 6/0/12 |
| Parquet-Zstd-Dict | Industrial columnar | RowGroup-Columnar | 2.9732 | 2.7562 | 29.4577 | 153.75 / 530.15 | 165.29 / 555.71 | 5/0/13 |
| Parquet-BSS-Zstd | Industrial columnar | RowGroup-Columnar | 2.2356 | 1.5874 | 35.1385 | 236.67 / 553.28 | 240.85 / 550.59 | 0/0/18 |
| Parquet-Snappy | Industrial columnar | RowGroup-Columnar | 2.4825 | 2.4190 | 34.1965 | 245.73 / 805.93 | 263.69 / 796.04 | 2/0/16 |
| FPZIP-2D | Multivariate array and whole file | None (Whole-Matrix/Block) | 1.3048 | 1.3600 | 49.3297 | 135.37 / 96.03 | 136.83 / 97.59 | 0/0/18 |
| Blosc2-BitShuf-Zstd | Multivariate array and whole file | None (Whole-Matrix/Block) | 1.9198 | 1.3693 | 38.9547 | 569.29 / 2444.29 | 498.36 / 1875.33 | 0/0/18 |
| Blosc2-ByteShuf-LZ4 | Multivariate array and whole file | None (Whole-Matrix/Block) | 1.5081 | 1.3210 | 46.1123 | 1571.12 / 4069.92 | 1430.66 / 3171.13 | 0/0/18 |
| WholeFile-Zstd-L3 | Multivariate array and whole file | None (Whole-Matrix/Block) | 3.0291 | 2.6583 | 25.3865 | 346.52 / 1431.47 | 310.80 / 1163.94 | 5/0/13 |
| WholeFile-Zstd-L9 | Multivariate array and whole file | None (Whole-Matrix/Block) | 3.2747 | 3.3700 | 22.5852 | 75.73 / 1501.45 | 72.60 / 1045.62 | 5/0/13 |
| WholeFile-LZ4 | Multivariate array and whole file | None (Whole-Matrix/Block) | 1.9200 | 1.5775 | 36.4645 | 765.73 / 3153.93 | 631.07 / 1275.21 | 0/0/18 |
| WholeFile-LZMA | Multivariate array and whole file | None (Whole-Matrix/Block) | 3.9791 | 4.1848 | 19.1029 | 9.62 / 151.45 | 4.94 / 149.42 | 6/0/12 |
| WholeFile-Brotli | Multivariate array and whole file | None (Whole-Matrix/Block) | 3.2143 | 3.0067 | 23.2429 | 68.45 / 520.96 | 78.14 / 441.49 | 5/0/13 |
