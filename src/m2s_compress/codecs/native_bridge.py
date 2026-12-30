"""Load the local C++ codec library and manage its buffer ownership."""

import ctypes as ct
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
    lib.m2s_extract_chunk_features.argtypes = [_POINTER, _SIZE, _SIZE, _POINTER]
    lib.m2s_extract_chunk_features.restype = None
    lib.m2s_build_star_forest.argtypes = [
        _POINTER, _SIZE, _SIZE, ct.c_double, ct.c_double, ct.c_int,
        _POINTER, _POINTER, _POINTER,
    ]
    lib.m2s_build_star_forest.restype = ct.c_int
    lib.m2s_build_corr_forest.argtypes = [*lib.m2s_build_star_forest.argtypes, ct.c_int]
    lib.m2s_build_corr_forest.restype = ct.c_int
    lib.m2s_build_forest_from_weights.argtypes = [_POINTER, _SIZE, ct.c_double, _POINTER, _POINTER, ct.c_int]
    lib.m2s_build_forest_from_weights.restype = ct.c_int
    return lib


def extract_chunk_features_native(chunk):
    chunk = as_float64(chunk)
    rows, cols = chunk.shape
    features = np.empty((6, cols), dtype=np.float64)
    _library().m2s_extract_chunk_features(chunk.ctypes.data, rows, cols, features.ctypes.data)
    return features


def normalize_max_depth(max_depth):
    depth = 0 if max_depth is None else index(max_depth)
    if depth not in (0, 1, 2, 3):
        raise ValueError("max_depth must be 1, 2, 3, 0 or None")
    return depth


def _parent_array(previous_parents, cols):
    if previous_parents is None:
        return None
    previous_parents = np.require(previous_parents, dtype=np.int32, requirements=["C", "A"])
    if previous_parents.shape != (cols,):
        raise ValueError("previous_parents must contain one entry per channel")
    return previous_parents


def build_corr_forest_native(chunk, corr_threshold=0.75, delta=0.03, *,
                             enable_fallback=True, previous_parents=None, features=None, max_depth=1):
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
    status = _library().m2s_build_corr_forest(
        chunk.ctypes.data, rows, cols, corr_threshold, delta, enable_fallback,
        previous_parents.ctypes.data if previous_parents is not None else None,
        features.ctypes.data if enable_fallback else None, parents.ctypes.data, max_depth,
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


def _encode(name, values, anchor=None):
    lib = _library()
    inputs = [values.ctypes.data]
    if anchor is not None:
        inputs.insert(0, anchor.ctypes.data)
    pointer, length = _POINTER(), _SIZE()
    if getattr(lib, f"m2s_{name}_encode")(*inputs, values.size, ct.byref(pointer), ct.byref(length)):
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


def encode_mv_a(anchor, target):
    return _encode_residual("mv_a", anchor, target)


def encode_mv_b(anchor, target):
    return _encode_residual("mv_b", anchor, target)


def _encode_residual(name, anchor, target):
    anchor, target = as_float64(anchor), as_float64(target)
    if anchor.ndim != 1 or anchor.shape != target.shape:
        raise ValueError("anchor and target must have the same one-dimensional shape")
    return _encode(name, target, anchor)


def decode_mv_a(anchor, payload):
    return _decode_residual("mv_a", anchor, payload)


def decode_mv_b(anchor, payload):
    return _decode_residual("mv_b", anchor, payload)


def _decode_residual(name, anchor, payload):
    anchor = as_float64(anchor)
    if anchor.ndim != 1:
        raise ValueError("anchor must be one-dimensional")
    return _decode(name, payload, anchor.size, anchor)
