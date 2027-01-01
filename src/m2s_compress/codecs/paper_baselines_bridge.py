"""Bindings for the isolated native paper baselines.

Decode only payloads produced by these bindings. The upstream research codecs
do not implement bounds-checked parsing of arbitrary input.
"""

import ctypes as ct
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

_LIBRARY = Path(__file__).with_name("native") / "libm2s_paper_baselines.so"
_NAMES = ("fastlanes", "ndzip1d", "ndzip2d", "fpc", "spdp", "camel")
_PTR = ct.c_void_p
_SIZE = ct.c_size_t


@dataclass(frozen=True)
class Encoded:
    payload: bytes
    escape_count: int = 0
    ieee_columns: int = 0

    def __len__(self):
        return len(self.payload)


@lru_cache(maxsize=1)
def _library():
    lib = ct.CDLL(str(_LIBRARY), mode=ct.RTLD_LOCAL)
    lib.m2s_paper_error.argtypes = []
    lib.m2s_paper_error.restype = ct.c_char_p
    lib.m2s_paper_free.argtypes = [_PTR]
    lib.m2s_paper_free.restype = None
    for name in _NAMES:
        encode = getattr(lib, f"m2s_{name}_encode")
        encode.argtypes = [_PTR, _SIZE, _SIZE, _SIZE, ct.POINTER(_PTR),
                           ct.POINTER(_SIZE), ct.POINTER(_SIZE)]
        encode.restype = ct.c_int
        decode = getattr(lib, f"m2s_{name}_decode")
        decode.argtypes = [_PTR, _SIZE, _PTR, _SIZE, _SIZE, _SIZE]
        decode.restype = ct.c_int
    return lib


def _check(lib, status):
    if status:
        raise ValueError(lib.m2s_paper_error().decode("utf-8", errors="replace"))


def _validate(method, shape, vectors):
    if method not in _NAMES:
        raise ValueError(f"unknown paper baseline {method!r}")
    if len(shape) != 2 or min(shape) <= 0 or int(shape[0]) * int(shape[1]) >= 2**32:
        raise ValueError("expected a nonempty two-dimensional matrix with fewer than 2**32 values")
    if method == "fastlanes" and vectors not in (1, 64):
        raise ValueError("FastLanes supports 1 or 64 vectors per row group")


def encode(method, values, *, vectors=1):
    values = np.ascontiguousarray(values, dtype=np.float64)
    _validate(method, values.shape, vectors)
    lib = _library()
    pointer, length, extra = _PTR(), _SIZE(), _SIZE()
    function = getattr(lib, f"m2s_{method}_encode")
    try:
        _check(lib, function(values.ctypes.data, *values.shape, vectors, ct.byref(pointer),
                             ct.byref(length), ct.byref(extra)))
        return Encoded(ct.string_at(pointer, length.value),
                       escape_count=extra.value if method == "camel" else 0,
                       ieee_columns=extra.value if method == "fastlanes" else 0)
    finally:
        lib.m2s_paper_free(pointer)


def decode(method, payload, shape, *, vectors=1):
    _validate(method, shape, vectors)
    if isinstance(payload, Encoded):
        payload = payload.payload
    if not payload:
        raise ValueError("empty paper baseline stream")
    lib = _library()
    source = np.frombuffer(payload, dtype=np.uint8)
    out = np.empty(shape, dtype=np.float64)
    function = getattr(lib, f"m2s_{method}_decode")
    _check(lib, function(source.ctypes.data, source.size, out.ctypes.data, *shape, vectors))
    return out
