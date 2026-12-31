# File-format benchmark

All 270 dataset/format combinations passed IEEE-754 uint64 round trips. Each format had one warm-up and three randomized timed trials. WholeFile-LZMA, WholeFile-Brotli, and WholeFile-Zstd-L9 used one timed trial above 50 decimal MB. Parquet row groups, FPZIP blocks, and M2S chunks contain up to 1,024 rows. FPZIP includes a 4-byte length per block and uses externally supplied matrix dimensions. Whole-matrix formats consume little-endian row-major binary64 with external shape. Blosc2 and Parquet decoding use one thread. W/T/L compares compressed bytes against M2S-CR.

| Format | Category | Single-column access | Macro CR | Pooled CR | Mean bpv | Equal-weight encode/decode MB/s | Pooled encode/decode MB/s | W/T/L |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M2S-CR | M2S bounded-dependency columnar | O(1)-Bounded (<=2 cols) | 4.4460 | 4.4556 | 17.1056 | 206.33 / 912.80 | 195.99 / 710.48 | 0/18/0 |
| M2S-Star-ZM | M2S bounded-dependency columnar | O(1)-Bounded (<=2 cols) | 4.4231 | 4.4361 | 17.1700 | 203.19 / 906.25 | 184.03 / 696.92 | 0/0/18 |
| ALP | Univariate columnar | O(1)-Independent (1 col) | 3.2572 | 2.0055 | 28.7240 | 272.71 / 2116.81 | 265.81 / 1171.08 | 1/0/17 |
| Zstd | Univariate columnar | O(1)-Independent (1 col) | 3.0941 | 2.9801 | 26.0304 | 242.85 / 720.28 | 246.14 / 611.76 | 6/0/12 |
| Parquet-Zstd | Industrial columnar | RowGroup-Columnar | 2.9732 | 2.7562 | 29.4577 | 128.86 / 450.00 | 130.32 / 428.92 | 5/0/13 |
| Parquet-BSS-Zstd | Industrial columnar | RowGroup-Columnar | 2.2356 | 1.5874 | 35.1385 | 208.07 / 465.75 | 200.54 / 474.66 | 0/0/18 |
| Parquet-Snappy | Industrial columnar | RowGroup-Columnar | 2.4825 | 2.4190 | 34.1965 | 210.84 / 679.69 | 208.81 / 678.12 | 2/0/16 |
| FPZIP-2D | Multivariate array and whole file | None (Whole-Matrix/Block) | 1.3048 | 1.3600 | 49.3297 | 121.52 / 84.66 | 124.46 / 84.04 | 0/0/18 |
| Blosc2-BitShuf-Zstd | Multivariate array and whole file | None (Whole-Matrix/Block) | 1.9198 | 1.3693 | 38.9547 | 479.81 / 2037.64 | 399.47 / 1514.61 | 0/0/18 |
| Blosc2-ByteShuf-LZ4 | Multivariate array and whole file | None (Whole-Matrix/Block) | 1.5081 | 1.3210 | 46.1123 | 1332.39 / 3630.29 | 1223.29 / 2817.30 | 0/0/18 |
| WholeFile-Zstd-L3 | Multivariate array and whole file | None (Whole-Matrix/Block) | 3.0291 | 2.6583 | 25.3865 | 292.04 / 1199.60 | 252.60 / 993.04 | 5/0/13 |
| WholeFile-Zstd-L9 | Multivariate array and whole file | None (Whole-Matrix/Block) | 3.2747 | 3.3700 | 22.5852 | 60.64 / 1270.88 | 57.91 / 1011.17 | 5/0/13 |
| WholeFile-LZ4 | Multivariate array and whole file | None (Whole-Matrix/Block) | 1.9200 | 1.5775 | 36.4645 | 665.49 / 2601.45 | 544.04 / 1042.65 | 0/0/18 |
| WholeFile-LZMA | Multivariate array and whole file | None (Whole-Matrix/Block) | 3.9791 | 4.1848 | 19.1029 | 6.57 / 133.92 | 3.53 / 130.59 | 6/0/12 |
| WholeFile-Brotli | Multivariate array and whole file | None (Whole-Matrix/Block) | 3.2143 | 3.0067 | 23.2429 | 58.05 / 479.69 | 68.84 / 427.84 | 5/0/13 |
