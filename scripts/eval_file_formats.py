#!/usr/bin/env python3
"""Compare columnar and whole-matrix compression on the uncapped corpus."""

import argparse
import lzma
from functools import partial
from pathlib import Path
import random
from statistics import median
from struct import Struct
from time import perf_counter

import blosc2
import brotli
import lz4.frame
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import yaml
import zstandard as zstd

from m2s_compress import M2SCompressor
from m2s_compress.codecs.native_bridge import fpzip2d_decode, fpzip2d_encode
from m2s_compress.datasets import RAW_DIR, load_dataset
from run_benchmark import ROOT, _write_csv, aggregate_methods

N = 1024
LENGTH = Struct("<I")
BOUNDED = "O(1)-Bounded (<=2 cols)"
INDEPENDENT = "O(1)-Independent (1 col)"
ROW_GROUP = "RowGroup-Columnar"
WHOLE = "None (Whole-Matrix/Block)"
SLOW = {"WholeFile-LZMA", "WholeFile-Brotli", "WholeFile-Zstd-L9"}


def encode_fpzip(values):
    payload = bytearray()
    for offset in range(0, len(values), N):
        block = fpzip2d_encode(values[offset:offset + N])
        payload.extend(LENGTH.pack(len(block)))
        payload.extend(block)
    return payload


def decode_fpzip(payload, shape):
    result = np.empty(shape, dtype=np.float64)
    position = 0
    for offset in range(0, shape[0], N):
        size, = LENGTH.unpack_from(payload, position)
        position += LENGTH.size
        block = result[offset:offset + N]
        block[:] = fpzip2d_decode(memoryview(payload)[position:position + size], len(block), shape[1])
        position += size
    if position != len(payload):
        raise ValueError("unexpected FPZIP block framing")
    return result


def encode_parquet(values, *, row_group_size=N, **options):
    table = pa.Table.from_arrays([pa.array(values[:, i]) for i in range(values.shape[1])],
                                 names=[f"c{i}" for i in range(values.shape[1])])
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink, row_group_size=row_group_size, write_statistics=True, **options)
    return sink.getvalue()


def decode_parquet(payload):
    table = pq.ParquetFile(pa.BufferReader(payload)).read(use_threads=False)
    return np.column_stack([col.to_numpy() for col in table.columns])


def methods(shape):
    for name, access, options in (
        ("M2S-CR", BOUNDED, {}),
        ("M2S-Star-ZM", BOUNDED, {"enable_zone_map": True}),
        ("ALP", INDEPENDENT, {"fixed_codec": "alp"}),
        ("Zstd", INDEPENDENT, {"fixed_codec": "zstd"}),
    ):
        if access == INDEPENDENT:
            options.update(enable_mv=False, enable_router=False)
        codec = M2SCompressor(chunk_size=N, **options)
        yield name, access, codec.encode, codec.decode

    for name, options in (
        ("Parquet-Zstd-Dict", dict(compression="zstd", compression_level=3, use_dictionary=True)),
        ("Parquet-BSS-Zstd", dict(compression="zstd", compression_level=3,
                                  use_dictionary=False, use_byte_stream_split=True)),
        ("Parquet-Snappy", dict(compression="snappy", use_dictionary=True)),
    ):
        yield name, ROW_GROUP, partial(encode_parquet, **options), decode_parquet

    yield "FPZIP-2D", WHOLE, encode_fpzip, partial(decode_fpzip, shape=shape)

    def whole_matrix(name, encode, decode):
        return (name, WHOLE, lambda values: encode(memoryview(values).cast("B")),
                lambda payload: np.frombuffer(decode(payload), dtype="<f8").reshape(shape))

    for name, filt, codec, level in (
        ("Blosc2-BitShuf-Zstd", blosc2.Filter.BITSHUFFLE, blosc2.Codec.ZSTD, 3),
        ("Blosc2-ByteShuf-LZ4", blosc2.Filter.SHUFFLE, blosc2.Codec.LZ4, 5),
    ):
        yield whole_matrix(name, partial(blosc2.compress2, typesize=8, codec=codec, clevel=level,
                                          filters=[blosc2.Filter.NOFILTER] * 5 + [filt], nthreads=1),
                           partial(blosc2.decompress2, nthreads=1))
    for level in (3, 9):
        yield whole_matrix(f"WholeFile-Zstd-L{level}", zstd.ZstdCompressor(level=level).compress,
                           zstd.ZstdDecompressor().decompress)
    yield whole_matrix("WholeFile-LZ4", lz4.frame.compress, lz4.frame.decompress)
    yield whole_matrix("WholeFile-LZMA", partial(lzma.compress, preset=3), lzma.decompress)
    yield whole_matrix("WholeFile-Brotli", partial(brotli.compress, quality=5), brotli.decompress)


def measure(values, dataset, rng, records):
    formats = list(methods(values.shape))
    samples = {name: [] for name, *_ in formats}
    canonical_formats = formats.copy()
    for trial in range(4):
        rng.shuffle(formats)
        for order, (name, access, encode, decode) in enumerate(formats, 1):
            repeats = 1 if name in SLOW and values.nbytes > 50_000_000 else 3
            if trial > repeats:
                continue
            start = perf_counter()
            payload = encode(values)
            encode_s = perf_counter() - start
            start = perf_counter()
            decoded = decode(payload)
            decode_s = perf_counter() - start
            if not np.array_equal(decoded.view("<u8"), values.view("<u8")):
                raise RuntimeError(f"{dataset}/{name} trial {trial} failed uint64 verification")
            size = len(payload)
            del payload, decoded
            print(f"  {name} {'warm-up' if not trial else trial}: {size:,} B", flush=True)
            records.append(dict(dataset=dataset, method=name, trial=trial, execution_order=order,
                                rows=len(values), channels=values.shape[1], raw_bytes=values.nbytes,
                                compressed_bytes=size, encode_wall_s=encode_s, decode_wall_s=decode_s,
                                lossless=True))
            if trial:
                samples[name].append((size, encode_s, decode_s))
    for name, access, *_ in canonical_formats:
        trials = samples[name]
        size, encode_s, decode_s = [median(metric) for metric in zip(*trials)]
        raw = values.nbytes
        category = ("M2S bounded-dependency columnar" if access == BOUNDED else
                    "Univariate columnar" if access == INDEPENDENT else
                    "Industrial columnar" if access == ROW_GROUP else "Multivariate array and whole file")
        yield dict(dataset=dataset, method=name, rows=len(values), channels=values.shape[1],
                   raw_bytes=raw, compressed_bytes=size, compression_ratio=raw / size,
                   encode_wall_s=encode_s, decode_wall_s=decode_s, execution_path=category,
                   single_column_access=access, timed_trials=len(trials), lossless=True,
                   **{"Bits/val": size * 8 / values.size, "Encode MB/s": raw / encode_s / 1e6,
                      "Decode MB/s": raw / decode_s / 1e6})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config = yaml.safe_load((ROOT / "configs/benchmark_config.yaml").read_text())
    rng = random.Random(config["seed"])
    rows = []
    records = []
    for name in config["datasets"]:
        values = load_dataset(name, raw_dir=args.raw_dir, cache_dir=args.cache_dir, seed=config["seed"])
        print(f"{name} {values.shape} ({values.nbytes:,} B)", flush=True)
        rows.extend(measure(values, name, rng, records))
    access = {r["method"]: r["single_column_access"] for r in rows}
    summary = list(aggregate_methods(rows))
    for row in summary:
        row["single_column_access"] = access[row["method"]]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(args.output_dir / "file_formats_trials.csv", records, list(records[0]))
    _write_csv(args.output_dir / "file_formats_summary.csv", rows, list(rows[0]))
    _write_csv(args.output_dir / "file_formats_method_summary.csv", summary, list(summary[0]))
    lines = ["# File-format benchmark", "",
             f"All {len(rows)} dataset/format combinations passed IEEE-754 uint64 round trips. "
             "Each format had one warm-up and three randomized timed trials. WholeFile-LZMA, "
             "WholeFile-Brotli, and WholeFile-Zstd-L9 used one timed trial above 50 decimal MB. "
             "Parquet row groups, FPZIP blocks, and M2S chunks contain up to 1,024 rows. "
             "FPZIP includes a 4-byte length per block and uses externally supplied matrix dimensions. "
             "Whole-matrix formats consume little-endian row-major binary64 with external shape. "
             "Blosc2 and Parquet decoding use one thread. W/T/L compares compressed bytes against M2S-CR.", "",
             "| Format | Category | Single-column access | Macro CR | Pooled CR | Mean bpv | Equal-weight encode/decode MB/s | Pooled encode/decode MB/s | W/T/L |",
             "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in summary:
        lines.append("| {method} | {execution_path} | {single_column_access} | {macro_cr:.4f} | "
                     "{pooled_cr:.4f} | {mean_bpv:.4f} | {equal_weight_encode_mbs:.2f} / "
                     "{equal_weight_decode_mbs:.2f} | {pooled_encode_mbs:.2f} / "
                     "{pooled_decode_mbs:.2f} | {wins}/{ties}/{losses} |".format(**row))
    (args.output_dir / "file_formats_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
