"""Load the local C++ codec library and manage its buffer ownership."""

import ctypes as ct
import os
from operator import index
from functools import lru_cache
from pathlib import Path
import struct
import subprocess
from threading import Lock

import numpy as np

from .base import Codec, as_float64

_NATIVE = Path(__file__).with_name("native")
_COUNT = struct.Struct("<Q")
_POINTER = ct.c_void_p
_SIZE = ct.c_size_t
_NAMES = ("gorilla", "chimp", "chimp128", "patas", "elf", "alp", "fpzip", "mv_a", "mv_b")
_BUILD_LOCK = Lock()


@lru_cache(maxsize=1)
def _library():
    path = _NATIVE / "libm2s_codecs.so"
    with _BUILD_LOCK:
        if not path.is_file():
            subprocess.run(["make", "-C", str(_NATIVE)], check=True)
    lib = ct.CDLL(str(path))
    lib.m2s_free.argtypes = [_POINTER]
    lib.m2s_free.restype = None
    for name in _NAMES:
        mv = name.startswith("mv_")
        encoder = getattr(lib, f"m2s_{name}_encode")
        decoder = getattr(lib, f"m2s_{name}_decode")
        encoder.argtypes = [_POINTER] * (2 if mv else 1) + [_SIZE, ct.POINTER(_POINTER), ct.POINTER(_SIZE)]
        decoder.argtypes = [_POINTER, _SIZE] + [_POINTER] * (2 if mv else 1) + [_SIZE]
        encoder.restype = decoder.restype = ct.c_int
    lib.m2s_fpzip2d_encode.argtypes = [_POINTER, _SIZE, _SIZE, ct.POINTER(_POINTER), ct.POINTER(_SIZE)]
    lib.m2s_fpzip2d_decode.argtypes = [_POINTER, _SIZE, _POINTER, _SIZE, _SIZE]
    lib.m2s_fpzip2d_encode.restype = lib.m2s_fpzip2d_decode.restype = ct.c_int
    for mode in ("stateful", "independent"):
        encoder = getattr(lib, f"m2s_alp_{mode}_encode_chunks")
        encoder.argtypes = [_POINTER, _SIZE, _SIZE, ct.POINTER(_POINTER), ct.POINTER(_SIZE)]
        encoder.restype = ct.c_int
    lib.m2s_alp_stateful_decode_chunks.argtypes = [_POINTER, _SIZE, _POINTER, _SIZE, _SIZE]
    lib.m2s_alp_stateful_decode_chunks.restype = ct.c_int
    for name in ("mv_a", "mv_b"):
        encoder = getattr(lib, f"m2s_{name}_encode_gated")
        encoder.argtypes = [_POINTER, _POINTER, _SIZE, ct.c_int,
                            ct.POINTER(_POINTER), ct.POINTER(_SIZE)]
        encoder.restype = ct.c_int
        decoder = getattr(lib, f"m2s_{name}_legacy_decode")
        decoder.argtypes = getattr(lib, f"m2s_{name}_decode").argtypes
        decoder.restype = ct.c_int
    lib.m2s_try_const_rle_encode.argtypes = [_POINTER, _SIZE, ct.POINTER(_POINTER), ct.POINTER(_SIZE)]
    lib.m2s_const_rle_decode.argtypes = [_POINTER, _SIZE, _POINTER, _SIZE]
    lib.m2s_try_const_rle_encode.restype = lib.m2s_const_rle_decode.restype = ct.c_int
    lib.m2s_extract_chunk_features.argtypes = [_POINTER, _SIZE, _SIZE, _POINTER]
    lib.m2s_extract_chunk_features.restype = None
    lib.m2s_build_star_forest.argtypes = [
        _POINTER, _SIZE, _SIZE, ct.c_double, ct.c_double, ct.c_int,
        _POINTER, _POINTER, _POINTER,
    ]
    lib.m2s_build_star_forest.restype = ct.c_int
    lib.m2s_build_corr_forest.argtypes = [*lib.m2s_build_star_forest.argtypes, ct.c_int]
    lib.m2s_build_corr_forest.restype = ct.c_int
    lib.m2s_build_corr_forest_gated.argtypes = [*lib.m2s_build_corr_forest.argtypes, ct.c_int]
    lib.m2s_build_corr_forest_gated.restype = ct.c_int
    lib.m2s_build_forest_from_weights.argtypes = [_POINTER, _SIZE, ct.c_double, _POINTER, _POINTER, ct.c_int]
    lib.m2s_build_forest_from_weights.restype = ct.c_int
    return lib


def alp_stateful_encode_chunks(values, chunk_size=1024, *, reuse=True):
    """Encode one column as uint32-length-prefixed, independently decodable ALP payloads."""
    values = as_float64(values)
    if values.ndim != 1 or not 1 <= index(chunk_size) <= 1024:
        raise ValueError("expected one column and an ALP chunk size in 1..1024")
    lib = _library()
    encode = lib.m2s_alp_stateful_encode_chunks if reuse else lib.m2s_alp_independent_encode_chunks
    output, length = _POINTER(), _SIZE()
    _check_native(encode(values.ctypes.data, values.size, chunk_size,
                         ct.byref(output), ct.byref(length)), "ALP chunk encode")
    try:
        return ct.string_at(output, length.value) if length.value else b""
    finally:
        lib.m2s_free(output)


def alp_stateful_decode_chunks(payload, rows, chunk_size=1024):
    """Decode a complete stream or a single length-prefixed chunk."""
    if index(rows) < 0 or not 1 <= index(chunk_size) <= 1024:
        raise ValueError("invalid ALP row count or chunk size")
    source = np.frombuffer(payload, dtype=np.uint8)
    out = np.empty(rows, dtype=np.float64)
    _check_native(_library().m2s_alp_stateful_decode_chunks(
        source.ctypes.data, source.size, out.ctypes.data, rows, chunk_size,
    ), "ALP chunk decode")
    return out


def extract_chunk_features_native(chunk):
    chunk = as_float64(chunk)
    rows, cols = chunk.shape
    features = np.empty((6, cols), dtype=np.float64)
    _library().m2s_extract_chunk_features(chunk.ctypes.data, rows, cols, features.ctypes.data)
    return features


def normalize_max_depth(max_depth):
    depth = 0 if max_depth is None else index(max_depth)
    if not 0 <= depth <= 2**31 - 1:
        raise ValueError("max_depth must be a nonnegative int32 or None")
    return depth


def _parent_array(previous_parents, cols):
    if previous_parents is None:
        return None
    previous_parents = np.require(previous_parents, dtype=np.int32, requirements=["C", "A"])
    if previous_parents.shape != (cols,):
        raise ValueError("previous_parents must contain one entry per channel")
    return previous_parents


def build_corr_forest_native(chunk, corr_threshold=0.75, delta=0.03, *,
                             enable_fallback=True, previous_parents=None, features=None, max_depth=1,
                             allow_zstd_residual=True):
    max_depth = normalize_max_depth(max_depth)
    chunk = as_float64(chunk)
    rows, cols = chunk.shape
    previous_parents = _parent_array(previous_parents, cols)
    if enable_fallback:
        if features is None:
            features = extract_chunk_features_native(chunk)
        else:
            features = np.require(features, dtype=np.float64, requirements=["C", "A"])
            if features.shape != (6, cols):
                raise ValueError("features must have shape (6, channels)")
    parents = np.empty(cols, dtype=np.int32)
    status = _library().m2s_build_corr_forest_gated(
        chunk.ctypes.data, rows, cols, corr_threshold, delta, enable_fallback,
        previous_parents.ctypes.data if previous_parents is not None else None,
        features.ctypes.data if enable_fallback else None, parents.ctypes.data, max_depth, allow_zstd_residual,
    )
    if status:
        raise ValueError("native correlation forest construction failed")
    return parents


def build_star_forest_native(chunk, corr_threshold=0.75, delta=0.03, *,
                             enable_fallback=True, previous_parents=None, features=None):
    return build_corr_forest_native(
        chunk, corr_threshold, delta, enable_fallback=enable_fallback,
        previous_parents=previous_parents, features=features,
    )


def build_forest_from_weights_native(weights, delta, previous_parents, max_depth):
    weights = np.require(weights, dtype=np.float64, requirements=["C", "A"])
    if weights.ndim != 2 or weights.shape[0] != weights.shape[1]:
        raise ValueError("weights must be a square matrix")
    cols = weights.shape[0]
    previous_parents = _parent_array(previous_parents, cols)
    parents = np.empty(cols, dtype=np.int32)
    status = _library().m2s_build_forest_from_weights(
        weights.ctypes.data, cols, delta, previous_parents.ctypes.data if previous_parents is not None else None,
        parents.ctypes.data, max_depth,
    )
    if status:
        raise ValueError("native correlation forest construction failed")
    return parents


def _encode(name, values, anchor=None, allow_zstd_residual=True):
    lib = _library()
    inputs = [values.ctypes.data]
    if anchor is not None:
        inputs.insert(0, anchor.ctypes.data)
    pointer, length = _POINTER(), _SIZE()
    encode = getattr(lib, f"m2s_{name}_encode")
    inputs.append(values.size)
    if anchor is not None and not allow_zstd_residual:
        encode = getattr(lib, f"m2s_{name}_encode_gated")
        inputs.append(0)
    if encode(*inputs, ct.byref(pointer), ct.byref(length)):
        raise ValueError(f"{name} native encode failed")
    try:
        return ct.string_at(pointer, length.value) if length.value else b""
    finally:
        lib.m2s_free(pointer)


def _decode(name, payload, count, anchor=None):
    result = np.empty(count, dtype=np.float64)
    inputs = [result.ctypes.data]
    if anchor is not None:
        inputs.insert(0, anchor.ctypes.data)
    raw = bytes(payload)
    if getattr(_library(), f"m2s_{name}_decode")(raw, len(raw), *inputs, count):
        raise ValueError(f"invalid {name} native stream")
    return result


def try_const_rle_encode(values):
    values = as_float64(values)
    lib = _library()
    pointer, length = _POINTER(), _SIZE()
    status = lib.m2s_try_const_rle_encode(values.ctypes.data, values.size,
                                         ct.byref(pointer), ct.byref(length))
    if status == 1:
        return None
    if status:
        raise ValueError("native const_rle encode failed")
    try:
        return ct.string_at(pointer, length.value)
    finally:
        lib.m2s_free(pointer)


def decode_const_rle(payload, count):
    return _decode("const_rle", payload, count)


class _NativeCodec(Codec):
    def encode(self, values):
        values = as_float64(values)
        return _COUNT.pack(values.size) + _encode(self.name, values)

    def decode(self, payload, count=None):
        if len(payload) < _COUNT.size:
            raise ValueError("truncated native codec header")
        stored_count, = _COUNT.unpack_from(payload)
        if count is not None and stored_count != count:
            raise ValueError("unexpected native codec value count")
        return _decode(self.name, payload[_COUNT.size:], stored_count)


class GorillaCodec(_NativeCodec):
    name = "gorilla"


class ChimpCodec(_NativeCodec):
    name = "chimp"


class Chimp128Codec(_NativeCodec):
    name = "chimp128"


class ElfCodec(_NativeCodec):
    name = "elf"


class ALPCodec(_NativeCodec):
    name = "alp"


class PatasCodec(_NativeCodec):
    name = "patas"


class FPZIPCodec(_NativeCodec):
    name = "fpzip"


def fpzip2d_encode(values):
    values = as_float64(values)
    if values.ndim != 2:
        raise ValueError("FPZIP-2D expects a rows-by-columns float64 matrix")
    lib = _library()
    output, length = _POINTER(), _SIZE()
    _check_native(lib.m2s_fpzip2d_encode(values.ctypes.data, *values.shape,
                                         ct.byref(output), ct.byref(length)), "FPZIP-2D encode")
    try:
        return ct.string_at(output, length.value)
    finally:
        lib.m2s_free(output)


def fpzip2d_decode(payload, rows, cols):
    source = np.frombuffer(payload, dtype=np.uint8)
    out = np.empty((rows, cols), dtype=np.float64)
    _check_native(_library().m2s_fpzip2d_decode(source.ctypes.data, source.size,
                                               out.ctypes.data, rows, cols), "FPZIP-2D decode")
    return out


def encode_mv_a(anchor, target, *, allow_zstd_residual=True):
    return _encode_residual("mv_a", anchor, target, allow_zstd_residual)


def encode_mv_b(anchor, target, *, allow_zstd_residual=True):
    return _encode_residual("mv_b", anchor, target, allow_zstd_residual)


def _encode_residual(name, anchor, target, allow_zstd_residual=True):
    anchor, target = as_float64(anchor), as_float64(target)
    if anchor.ndim != 1 or anchor.shape != target.shape:
        raise ValueError("anchor and target must have the same one-dimensional shape")
    return _encode(name, target, anchor, allow_zstd_residual)


def decode_mv_a(anchor, payload, *, legacy=False):
    return _decode_residual("mv_a_legacy" if legacy else "mv_a", anchor, payload)


def decode_mv_b(anchor, payload, *, legacy=False):
    return _decode_residual("mv_b_legacy" if legacy else "mv_b", anchor, payload)


def _decode_residual(name, anchor, payload):
    anchor = as_float64(anchor)
    if anchor.ndim != 1:
        raise ValueError("anchor must be one-dimensional")
    return _decode(name, payload, anchor.size, anchor)


class _EngineConfig(ct.Structure):
    _fields_ = [("cols", _SIZE), ("bandwidth", ct.c_double), ("threshold", ct.c_double),
                ("delta", ct.c_double)] + [(name, ct.c_int) for name in (
                    "depth", "fixed_tag", "mv", "fallback", "routing", "static_graph",
                    "path_a_only", "const_rle", "e2e", "mode", "cache", "mv_bypass", "zone_map", "reuse_forest", "top_k",
                )]


class _EngineStats(ct.Structure):
    _fields_ = [(name, ct.c_double) for name in (
        "sketch_s", "mv_s", "route_s", "encode_s", "mv_edge_activation_ratio",
        "graph_s", "fit_s", "pack_s",
    )] + [("counts", ct.c_uint64 * 15), ("forest_reused_chunks", ct.c_uint64),
         ("forest_rebuilt_chunks", ct.c_uint64), ("mv_bypassed", ct.c_int)]


@lru_cache(maxsize=1)
def _engine_library():
    lib = _library()
    lib.m2s_engine_create.argtypes = [ct.POINTER(_EngineConfig)]
    lib.m2s_engine_create.restype = _POINTER
    lib.m2s_engine_destroy.argtypes = [_POINTER]
    lib.m2s_engine_destroy.restype = None
    lib.m2s_engine_reset.argtypes = [_POINTER]
    lib.m2s_engine_reset.restype = ct.c_int
    lib.m2s_engine_set_bandwidth.argtypes = [_POINTER, ct.c_double]
    lib.m2s_engine_set_bandwidth.restype = ct.c_int
    lib.m2s_engine_get_stats.argtypes = [_POINTER, ct.POINTER(_EngineStats)]
    lib.m2s_engine_get_stats.restype = None
    for name in ("m2s_engine_encode_chunk", "m2s_encode_chunk_native"):
        encode = getattr(lib, name)
        encode.argtypes = [_POINTER, _POINTER, _SIZE, ct.POINTER(_POINTER),
                           ct.POINTER(_SIZE), ct.POINTER(_EngineStats)]
        encode.restype = ct.c_int
    lib.m2s_engine_encode_stream.argtypes = [
        ct.POINTER(_EngineConfig), _POINTER, _SIZE, _SIZE,
        ct.POINTER(_POINTER), ct.POINTER(_SIZE),
        ct.POINTER(_EngineStats), ct.POINTER(_EngineStats),
    ]
    lib.m2s_engine_encode_stream.restype = ct.c_int
    lib.m2s_stream_decode_info.argtypes = [_POINTER, _SIZE, ct.POINTER(_SIZE), ct.POINTER(_SIZE)]
    lib.m2s_stream_decode_info.restype = ct.c_int
    lib.m2s_stream_decode_native.argtypes = [_POINTER, _SIZE, _POINTER, _SIZE, _SIZE, ct.POINTER(ct.c_double)]
    lib.m2s_stream_decode_native.restype = ct.c_int
    lib.m2s_decode_chunk_native.argtypes = [_POINTER, _SIZE, _SIZE, _SIZE, _POINTER, ct.c_int]
    lib.m2s_decode_column_native.argtypes = [
        _POINTER, _SIZE, _SIZE, _SIZE, _SIZE, _POINTER, ct.POINTER(_SIZE), ct.POINTER(_SIZE), ct.c_int,
    ]
    lib.m2s_decode_root_v4.argtypes = [ct.c_uint, ct.c_uint, _POINTER, _SIZE, _POINTER, _SIZE]
    return lib


class NativeChunkEngine:
    def __init__(self, *config):
        self._lib = _engine_library()
        self._handle = self._lib.m2s_engine_create(ct.byref(_EngineConfig(*config)))
        if not self._handle:
            raise ValueError("native M2S engine creation failed")
        self._stats = _EngineStats()

    def close(self):
        if self._handle:
            self._lib.m2s_engine_destroy(self._handle)
            self._handle = None

    def __del__(self):
        if getattr(self, "_handle", None):
            self.close()

    def reset(self):
        if self._lib.m2s_engine_reset(self._handle):
            raise ValueError("native M2S engine reset failed")

    def set_bandwidth(self, bandwidth):
        if self._lib.m2s_engine_set_bandwidth(self._handle, bandwidth):
            raise ValueError("invalid native M2S bandwidth")

    def encode(self, chunk):
        output, length = _POINTER(), _SIZE()
        if self._lib.m2s_engine_encode_chunk(
            self._handle, chunk.ctypes.data, len(chunk), ct.byref(output), ct.byref(length),
            ct.byref(self._stats),
        ):
            raise ValueError("native M2S chunk encoding failed")
        return ct.string_at(output, length.value), self._stats


def encode_stream_native(config, values, chunk_size):
    lib = _engine_library()
    cfg = _EngineConfig(*config)
    output, length = _POINTER(), _SIZE()
    total_stats, last_stats = _EngineStats(), _EngineStats()
    if lib.m2s_engine_encode_stream(
        ct.byref(cfg), values.ctypes.data, len(values), chunk_size,
        ct.byref(output), ct.byref(length), ct.byref(total_stats), ct.byref(last_stats),
    ):
        raise ValueError("native M2S stream encoding failed")
    return ct.string_at(output, length.value), total_stats, last_stats


def decode_stream_native(payload):
    lib = _engine_library()
    source = np.frombuffer(payload, dtype=np.uint8)
    rows, cols = _SIZE(), _SIZE()
    if lib.m2s_stream_decode_info(source.ctypes.data, source.size, ct.byref(rows), ct.byref(cols)):
        raise ValueError("invalid M2S v4/v5 stream")
    output = np.empty((rows.value, cols.value), dtype=np.float64)
    decode_s = ct.c_double(0.0)
    if lib.m2s_stream_decode_native(
        source.ctypes.data, source.size, output.ctypes.data,
        rows.value, cols.value, ct.byref(decode_s),
    ):
        raise ValueError("invalid M2S v4/v5 chunk or residual reference")
    return output, decode_s.value


def decode_chunk_native(frame, rows, columns, *, zone_map=False):
    source = np.frombuffer(frame, dtype=np.uint8)
    output = np.empty((rows, columns), dtype=np.float64)
    if _engine_library().m2s_decode_chunk_native(
        source.ctypes.data, source.size, columns, rows, output.ctypes.data, zone_map,
    ):
        raise ValueError("invalid M2S v4 chunk or residual reference")
    return output


def decode_column_native(frame, rows, columns, column, *, zone_map=False):
    source = np.frombuffer(frame, dtype=np.uint8)
    output = np.empty(rows, dtype=np.float64)
    decoded, read = _SIZE(), _SIZE()
    if _engine_library().m2s_decode_column_native(
        source.ctypes.data, source.size, columns, rows, column, output.ctypes.data,
        ct.byref(decoded), ct.byref(read), zone_map,
    ):
        raise ValueError("invalid M2S v4 column or residual reference")
    return output, decoded.value, read.value


def decode_root_v4(tag, flags, payload, rows):
    output = np.empty(rows, dtype=np.float64)
    if _engine_library().m2s_decode_root_v4(tag, flags, payload, len(payload), output.ctypes.data, rows):
        raise ValueError("invalid M2S v4 root payload")
    return output


class QueryStats(ct.Structure):
    """Native wall time, TSC ticks, and logical input reads for one operation."""

    @property
    def tsc_ticks(self):
        return self.cycles

    @property
    def chunks_target_payload_actually_avoided(self):
        return self.chunks_without_target_request - self.chunks_target_already_decoded_as_ancestor

    @property
    def chunks_skipped_target(self):
        return self.chunks_without_target_request

    _fields_ = [("wall_s", ct.c_double)] + [(name, ct.c_uint64) for name in (
        "cycles", "bytes_read", "cols_decoded", "chunks_skipped", "rows_matched",
        "chunks_pruned_zonemap", "chunks_without_target_request",
        "chunks_target_already_decoded_as_ancestor", "pread_bytes", "pread_calls",
        "cache_resident_pages", "cache_total_pages",
    )]


@lru_cache(maxsize=1)
def _query_library():
    lib = _library()
    lib.m2s_query_index.argtypes = [_POINTER, _SIZE]
    lib.m2s_raw_index.argtypes = [_POINTER, _SIZE, _SIZE, _SIZE]
    lib.m2s_query_index.restype = lib.m2s_raw_index.restype = _POINTER
    lib.m2s_query_index_free.argtypes = [_POINTER]
    lib.m2s_query_index_free.restype = None
    lib.m2s_query_shape.argtypes = [_POINTER, ct.POINTER(_SIZE)]
    lib.m2s_query_shape.restype = None
    lib.m2s_query_chunk_info.argtypes = [_POINTER, _SIZE, ct.POINTER(_SIZE), _POINTER]
    lib.m2s_query_chunk_info.restype = ct.c_int
    signatures = {
        "scan_cols": [_POINTER, _SIZE, _SIZE, _SIZE, ct.c_int],
        "sum_cols": [_POINTER, _SIZE, ct.c_int],
        "filter_sum": [_SIZE, _SIZE, ct.c_double, ct.c_int],
        "point_batch": [_POINTER, _POINTER, _SIZE],
        "slice": [_SIZE, _SIZE, _SIZE],
    }
    for prefix in ("query", "raw"):
        for name, signature in signatures.items():
            function = getattr(lib, f"m2s_{prefix}_{name}")
            function.argtypes = [_POINTER, *signature, _POINTER, ct.POINTER(QueryStats)]
            function.restype = ct.c_int
    for prefix in ("file_query", "raw_file_query"):
        for name in ("scan_cols", "filter_sum"):
            function = getattr(lib, f"m2s_{prefix}_{name}")
            signature = signatures[name][:2] if name == "scan_cols" else signatures[name]
            function.argtypes = [ct.c_char_p, _SIZE, _SIZE, _SIZE, ct.c_int,
                                 *signature, _POINTER, ct.POINTER(QueryStats)]
            function.restype = ct.c_int
    lib.m2s_encode_parallel.argtypes = [
        ct.POINTER(_EngineConfig), _POINTER, _SIZE, _SIZE, ct.c_int, ct.c_int,
        ct.POINTER(_POINTER), ct.POINTER(_SIZE), ct.POINTER(QueryStats),
    ]
    lib.m2s_decode_parallel.argtypes = [_POINTER, ct.c_int, _POINTER, ct.POINTER(QueryStats)]
    lib.m2s_sum_parallel.argtypes = [
        _POINTER, _POINTER, _SIZE, ct.c_int, _POINTER, ct.POINTER(QueryStats),
    ]
    lib.m2s_raw_parallel_scan_sum.argtypes = [
        _POINTER, _POINTER, _SIZE, ct.c_int, ct.c_int, _POINTER, ct.POINTER(QueryStats),
    ]
    lib.m2s_encode_parallel.restype = lib.m2s_decode_parallel.restype = ct.c_int
    lib.m2s_sum_parallel.restype = lib.m2s_raw_parallel_scan_sum.restype = ct.c_int
    lib.m2s_tsc_ghz.argtypes = []
    lib.m2s_tsc_ghz.restype = ct.c_double
    return lib


def _check_native(status, operation):
    if status:
        raise ValueError(f"native M2S {operation} failed")


def _thread_count(threads):
    threads = index(threads)
    if not 1 <= threads <= 16:
        raise ValueError("threads must be between 1 and 16")
    return threads


def _indices(values, limit):
    values = np.asarray(values)
    if values.ndim != 1 or (values.size and values.dtype.kind not in "iu"):
        raise ValueError("expected a one-dimensional integer index list")
    if np.any(values < 0) or np.any(values >= limit):
        raise IndexError("index outside query input")
    return np.ascontiguousarray(values, dtype=np.uintp)


class NativeQueryStream:
    """Reusable index over immutable M2S v4 or v5 bytes.

    Methods return (value, QueryStats). Scans return (columns, rows) in C order.
    Full parallel decode returns (rows, columns) in C order. Sums reduce
    within each chunk in row order, then combine chunks in stream order.
    Aggregates canonicalize NaN results. Value reads preserve all input bits.
    """

    _prefix = "query"

    def __init__(self, stream):
        self._lib = _query_library()
        self._source = np.frombuffer(bytes(stream), dtype=np.uint8)
        self._init_index(self._lib.m2s_query_index(self._source.ctypes.data, self._source.size))

    def _init_index(self, handle):
        self._handle = handle
        if not handle:
            raise ValueError("invalid native query stream")
        shape = (_SIZE * 3)()
        self._lib.m2s_query_shape(handle, shape)
        self.rows, self.cols, self.num_chunks = shape

    def __del__(self):
        if getattr(self, "_handle", None):
            self._lib.m2s_query_index_free(self._handle)

    def chunk_info(self, chunk, *, parents=False):
        """Return (start_row, row_count, parents or None) for one chunk."""
        chunk = index(chunk)
        if not 0 <= chunk < self.num_chunks:
            raise IndexError("chunk out of bounds")
        if parents and self._prefix != "query":
            raise ValueError("raw chunks have no parent directory")
        info = (_SIZE * 2)()
        forest = np.empty(self.cols, dtype=np.int32) if parents else None
        _check_native(self._lib.m2s_query_chunk_info(
            self._handle, chunk, info, None if forest is None else forest.ctypes.data,
        ), "chunk lookup")
        return info[0], info[1], forest

    def _call(self, name, shape, *args, symbol=None):
        output = np.empty(shape, dtype=np.float64)
        stats = QueryStats()
        function = getattr(self._lib, symbol or f"m2s_{self._prefix}_{name}")
        _check_native(function(self._handle, *args, output.ctypes.data, ct.byref(stats)), name)
        return output, stats

    def scan_cols(self, columns, start_chunk=0, end_chunk=None, *, reuse_anchors=True):
        columns = _indices(columns, self.cols)
        first = index(start_chunk)
        end = self.num_chunks if end_chunk is None else index(end_chunk)
        if not 0 <= first <= end <= self.num_chunks:
            raise IndexError("invalid chunk range")
        rows = 0
        if first < end:
            start_row = self.chunk_info(first)[0]
            last, count, _ = self.chunk_info(end - 1)
            rows = last + count - start_row
        return self._call("scan_cols", (columns.size, rows), columns.ctypes.data, columns.size,
                          first, end, bool(reuse_anchors))

    def sum_cols(self, columns, *, reuse_anchors=True):
        columns = _indices(columns, self.cols)
        return self._call("sum_cols", columns.size, columns.ctypes.data, columns.size, bool(reuse_anchors))

    def filter_sum(self, filter_col, target_col, threshold, op=0):
        columns = _indices([filter_col, target_col], self.cols)
        op = index(op)
        if not 0 <= op <= 3:
            raise ValueError("filter opcode must be between 0 and 3")
        output, stats = self._call("filter_sum", (), int(columns[0]), int(columns[1]), threshold, op)
        return output.item(), stats

    def point_batch(self, rows, columns):
        rows, columns = _indices(rows, self.rows), _indices(columns, self.cols)
        if rows.size != columns.size:
            raise ValueError("each point requires one row and one column")
        return self._call("point_batch", rows.size, rows.ctypes.data, columns.ctypes.data, rows.size)

    def slice(self, row_start, row_end, column):
        first, end, column = index(row_start), index(row_end), index(column)
        if not (0 <= first <= end <= self.rows and 0 <= column < self.cols):
            raise IndexError("slice outside query input")
        return self._call("slice", end - first, first, end, column)

    def decode_parallel(self, threads=1):
        return self._call("decode_parallel", (self.rows, self.cols), _thread_count(threads),
                          symbol="m2s_decode_parallel")

    def sum_parallel(self, columns=None, threads=1):
        columns = _indices(np.arange(self.cols) if columns is None else columns, self.cols)
        return self._call("sum_parallel", columns.size, columns.ctypes.data, columns.size,
                          _thread_count(threads), symbol="m2s_sum_parallel")


class NativeFileQueryStream:
    """Selective pread queries over an M2S file or chunked raw columnar file."""

    def __init__(self, path, rows, cols, *, raw=False, chunk_size=1024):
        self.path = os.fsencode(path)
        self.rows, self.cols, self.chunk_size = index(rows), index(cols), index(chunk_size)
        if min(self.rows, self.cols) < 0 or self.chunk_size <= 0:
            raise ValueError("invalid file query shape or chunk size")
        self._prefix = "raw_file_query" if raw else "file_query"

    def _call(self, operation, shape, drop_page_cache, *args):
        output = np.empty(shape, dtype=np.float64)
        stats = QueryStats()
        fn = getattr(_query_library(), f"m2s_{self._prefix}_{operation}")
        _check_native(fn(self.path, self.rows, self.cols, self.chunk_size, bool(drop_page_cache),
                         *args, output.ctypes.data, ct.byref(stats)), f"file {operation}")
        return output, stats

    def scan_cols(self, columns, *, drop_page_cache=False):
        selected = _indices(columns, self.cols)
        return self._call("scan_cols", (selected.size, self.rows), drop_page_cache,
                          selected.ctypes.data, selected.size)

    def filter_sum(self, filter_col, target_col, threshold, op=0, *, drop_page_cache=False):
        cols = _indices([filter_col, target_col], self.cols)
        op = index(op)
        if not 0 <= op <= 3:
            raise ValueError("filter opcode must be between 0 and 3")
        out, stats = self._call("filter_sum", (), drop_page_cache, int(cols[0]), int(cols[1]), threshold, op)
        return out.item(), stats


class NativeRawColumns(NativeQueryStream):
    """Pack a matrix as consecutive chunks, each stored in column order."""

    _prefix = "raw"

    def __init__(self, values, chunk_size=1024):
        values = as_float64(values)
        chunk_size = index(chunk_size)
        if values.ndim != 2 or not 0 < chunk_size <= np.iinfo(np.uintp).max:
            raise ValueError("expected a matrix and positive chunk size")
        self._lib = _query_library()
        self._source = np.empty(values.size, dtype=np.float64)
        for start in range(0, len(values), chunk_size):
            chunk = values[start:start + chunk_size]
            offset = start * values.shape[1]
            self._source[offset:offset + chunk.size].reshape(chunk.shape[::-1])[:] = chunk.T
        self._init_index(self._lib.m2s_raw_index(
            self._source.ctypes.data, *values.shape, chunk_size,
        ))

    def decode_parallel(self, threads=1):
        output, stats = self.scan_parallel(threads=threads)
        return output.T, stats

    def scan_parallel(self, columns=None, threads=1):
        columns = _indices(np.arange(self.cols) if columns is None else columns, self.cols)
        return self._call("scan_parallel", (columns.size, self.rows), columns.ctypes.data,
                          columns.size, _thread_count(threads), 0, symbol="m2s_raw_parallel_scan_sum")

    def sum_parallel(self, columns=None, threads=1):
        columns = _indices(np.arange(self.cols) if columns is None else columns, self.cols)
        return self._call("sum_parallel", columns.size, columns.ctypes.data, columns.size,
                          _thread_count(threads), 1, symbol="m2s_raw_parallel_scan_sum")


def encode_parallel(values, compressor, threads=1, *, warm_start=True):
    """Encode row-major input in contiguous worker ranges, optionally warm-started from chunk zero."""
    values = as_float64(values)
    if values.ndim != 2:
        raise ValueError("M2S expects a rows-by-channels matrix")
    lib = _query_library()
    config = _EngineConfig(*compressor._native_config(values.shape[1]))
    output, length, stats = _POINTER(), _SIZE(), QueryStats()
    _check_native(lib.m2s_encode_parallel(
        ct.byref(config), values.ctypes.data, len(values), compressor.chunk_size,
        _thread_count(threads), bool(warm_start), ct.byref(output), ct.byref(length), ct.byref(stats),
    ), "encode_parallel")
    try:
        return ct.string_at(output, length.value), stats
    finally:
        lib.m2s_free(output)


def measure_tsc_ghz():
    return _query_library().m2s_tsc_ghz()
