#!/usr/bin/env python3
"""Measure bit-exact column reads and peak allocations during streaming encoding."""

import argparse
import csv
from pathlib import Path
import sys
from tempfile import TemporaryFile
from time import perf_counter
import tracemalloc

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from m2s_compress import M2SCompressor
from m2s_compress.codecs.base import verify_lossless
from m2s_compress.datasets import PROCESSED_DIR, RAW_DIR, benchmark_row_limit, load_dataset
from m2s_compress.router.features import SKETCH_SIZE

from benchmark_verification import verify_chunks

DATASETS = ("ETTh1", "JenaClimate", "Weather", "AppliancesEnergy", "Electricity",
            "ElectricityLD", "Traffic")
KIB = 1024


def _evaluate_queries(values, payload, rng):
    decoder = M2SCompressor()
    start = perf_counter()
    decoded = decoder.decode(payload)
    full_decode_s = perf_counter() - start
    if not verify_lossless(values, decoded):
        raise RuntimeError("full-matrix decode failed bit-exact verification")
    del decoded

    channels = values.shape[1]
    columns = rng.choice(channels, size=min(20, channels), replace=False)
    queries = []
    for column in columns:
        result, stats = decoder.decode_column_with_stats(payload, column)
        if not verify_lossless(values[:, column], result):
            raise RuntimeError(f"column {column} failed bit-exact verification")
        if stats["read_amplification_factor"] > 2.0:
            raise RuntimeError(f"column {column} exceeded 2x read amplification")
        queries.append(stats)
    single_col_s = float(np.mean([query["decode_s"] for query in queries]))
    amplifications = [query["read_amplification_factor"] for query in queries]
    return {
        "queries": len(queries),
        "single_col_s": single_col_s,
        "full_decode_s": full_decode_s,
        "query_speedup": full_decode_s / single_col_s,
        "mean_read_amplification_factor": float(np.mean(amplifications)),
        "max_read_amplification_factor": max(amplifications),
        "mean_byte_read_ratio": float(np.mean([query["byte_read_ratio"] for query in queries])),
    }


def _evaluate_memory(values, chunk_size):
    rows, channels = values.shape

    def chunks():
        for offset in range(0, rows, chunk_size):
            # Simulate an incoming, independently owned chunk.
            yield values[offset:offset + chunk_size].copy()

    with TemporaryFile() as stream:
        tracemalloc.start()
        try:
            compressor = M2SCompressor(chunk_size=chunk_size)
            for frame in compressor.iter_encode(chunks(), columns=channels):
                stream.write(frame)
                del frame
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()

        stream.seek(0)
        verified = verify_chunks(values, M2SCompressor().iter_decode(stream),
                                 chunk_size, "streaming memory run")

    buffer_rows = min(rows, chunk_size)
    chunk_kb = buffer_rows * channels * values.itemsize / KIB
    sketch_kb = min(buffer_rows, SKETCH_SIZE) * channels * values.itemsize / KIB
    forest_kb = channels * np.dtype(np.int32).itemsize / KIB
    # Nine native arms each hold an 8x8 inverse, two response vectors, and two timestamps.
    arm_kb = 9 * (8 * 8 + 2 * 8 + 2) * np.dtype(np.float64).itemsize / KIB
    return {
        "memory_verified_chunks": verified,
        "peak_kb_per_stream": peak / KIB,
        "peak_kb_per_channel": peak / KIB / channels,
        "chunk_buffer_kb": chunk_kb,
        "sketch_kb": sketch_kb,
        "forest_kb": forest_kb,
        "linucb_arm_state_kb": arm_kb,
        "analytical_state_kb": chunk_kb + sketch_kb + forest_kb + arm_kb,
    }


def _evaluate_points(values, frames, chunk_size, rng):
    """Compare point reads with full decoding of the same indexed chunk."""
    decoder = M2SCompressor()
    header, trailer = frames[0], frames[-1]
    full_s = selective_s = 0.
    amplifications = []
    for _ in range(100):
        row = int(rng.integers(len(values)))
        column = int(rng.integers(values.shape[1]))
        chunk, offset = divmod(row, chunk_size)
        payload = b"".join((header, frames[chunk + 1], trailer))
        start = perf_counter()
        result, stats = decoder.decode_column_with_stats(payload, column)
        point = result[offset:offset + 1]
        selective_s += perf_counter() - start
        start = perf_counter()
        full_point = decoder.decode(payload)[offset:offset + 1, column]
        full_s += perf_counter() - start
        expected = values[row:row + 1, column]
        if not (verify_lossless(expected, point) and verify_lossless(expected, full_point)):
            raise RuntimeError(f"point ({row}, {column}) failed bit-exact verification")
        raf = stats["read_amplification_factor"]
        if raf > 2.0:
            raise RuntimeError(f"point ({row}, {column}) exceeded 2x read amplification")
        amplifications.append(raf)
    return {
        "point_queries": len(amplifications),
        "point_query_speedup": full_s / selective_s,
        "point_mean_raf": float(np.mean(amplifications)),
        "point_max_raf": max(amplifications),
    }


def _write_report(path, rows):
    lines = [
        "# Single-column queries and streaming memory", "",
        f"100% IEEE-754 uint64 bit-exact verification across {len(rows)} datasets, "
        "including all full, column and point decodes and every streaming memory frame.", "",
        "Up to 20 distinct columns were sampled uniformly per dataset. Each query "
        "returned the column across all chunks. Full-matrix and selective decodes "
        "were checked by comparing the IEEE-754 words against the input.", "",
        "Read amplification counts decoded column payloads per chunk. The byte "
        "fraction includes chunk headers and only the directory entries and payloads for the selected column and "
        "any anchor payload. Latencies use wall time on an in-memory stream.", "",
        "| Dataset | Rows | Channels | Queries | Column (ms) | Full (ms) | Speedup | Mean RAF | Max RAF | Bytes read |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(
            "| {dataset} | {rows} | {channels} | {queries} | {column_ms:.3f} | "
            "{full_ms:.3f} | {query_speedup:.2f}× | {mean_read_amplification_factor:.3f} | "
            "{max_read_amplification_factor:.3f} | {mean_byte_read_ratio:.2%} |".format(
                **row, column_ms=row["single_col_s"] * 1000, full_ms=row["full_decode_s"] * 1000,
            )
        )
    lines.extend([
        "", "## Random point queries", "",
        "Each dataset uses 100 uniformly sampled row/column pairs. Timings start with the "
        "target chunk already located in memory and compare selective point lookup with "
        "full decoding of that same chunk. RAF counts decoded column payloads for the point.", "",
        "| Dataset | Point queries | Speedup | Mean RAF | Max RAF |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    lines.extend(
        "| {dataset} | {point_queries} | {point_query_speedup:.2f}× | "
        "{point_mean_raf:.3f} | {point_max_raf:.3f} |".format(**row) for row in rows
    )
    lines.extend([
        "", "## Streaming memory", "",
        "The traced peak covers Python and NumPy allocations during chunk-by-chunk "
        "encoding, including an incoming chunk copy. The preloaded matrix, query "
        "payload and native allocations outside tracemalloc are excluded. Output "
        "frames are spooled to a temporary file for verification after tracing. The analytical state sums one "
        "input chunk, one 64-row sketch, one int32 parent per channel and the "
        "LinUCB per-arm arrays. Native scratch space, temporary copies and object "
        "overhead are outside this analytical model. KB uses 1,024 bytes.", "",
        "| Dataset | Peak KB/stream | Peak KB/channel | Chunk KB | Sketch KB | Forest KB | LinUCB arms KB | Analytical KB |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for row in rows:
        lines.append(
            "| {dataset} | {peak_kb_per_stream:.2f} | {peak_kb_per_channel:.2f} | "
            "{chunk_buffer_kb:.2f} | {sketch_kb:.2f} | {forest_kb:.2f} | "
            "{linucb_arm_state_kb:.2f} | {analytical_state_kb:.2f} |".format(**row)
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs" / "benchmark_config.yaml")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--cache-dir", type=Path, default=PROCESSED_DIR)
    args = parser.parse_args()
    with args.config.open(encoding="utf-8") as source:
        config = yaml.safe_load(source)

    rng = np.random.default_rng(config.get("seed", 42))
    point_rng = np.random.default_rng(config.get("seed", 42))
    chunk_size = config["chunk_size"]
    records = []
    for name in DATASETS:
        values = load_dataset(name, raw_dir=args.raw_dir, cache_dir=args.cache_dir,
                              max_rows=benchmark_row_limit(name, config))
        rows, channels = values.shape
        compressor = M2SCompressor(chunk_size=chunk_size)
        frames = list(compressor.iter_encode((values,), columns=channels))
        payload = b"".join(frames)
        query = _evaluate_queries(values, payload, rng)
        verified = verify_chunks(values, M2SCompressor().iter_decode(payload), chunk_size, name)
        del payload
        points = _evaluate_points(values, frames, chunk_size, point_rng)
        del frames
        memory = _evaluate_memory(values, chunk_size)
        records.append({"dataset": name, "rows": rows, "channels": channels,
                        "query_verified_chunks": verified, "lossless": True,
                        **query, **points, **memory})
        print(f"{name}: max RAF {query['max_read_amplification_factor']:.3f}, "
              f"peak {memory['peak_kb_per_stream']:.2f} KB/stream", flush=True)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "query_memory_summary.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    _write_report(args.output_dir / "query_memory_report.md", records)


if __name__ == "__main__":
    main()
