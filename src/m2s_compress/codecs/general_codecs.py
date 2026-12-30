"""General-purpose compression and optional binary64 byte shuffling."""

import lz4.frame
import numpy as np
import zstandard

from .base import Codec, as_float64
from .native_bridge import (
    ALPCodec, Chimp128Codec, ChimpCodec, ElfCodec, FPZIPCodec, GorillaCodec, PatasCodec,
)


class _ByteCodec(Codec):
    shuffle = False

    def encode(self, values):
        words = as_float64(values).astype("<f8", copy=False).view(np.uint8).reshape(-1, 8)
        return self._compress(words.T.tobytes() if self.shuffle else words.tobytes())

    def _unpack(self, payload, count):
        raw = self._decompress(bytes(payload))
        if len(raw) % 8 or (count is not None and len(raw) != count * 8):
            raise ValueError("unexpected decompressed byte count")
        if self.shuffle:
            raw = np.frombuffer(raw, dtype=np.uint8).reshape(8, -1).T.copy()
        return raw

    def decode(self, payload, count=None):
        return np.frombuffer(self._unpack(payload, count), dtype="<f8").astype(np.float64, copy=True)


class ZstdCodec(_ByteCodec):
    name = "zstd"

    def __init__(self, level=3):
        self._encoder = zstandard.ZstdCompressor(level=level)
        self._decoder = zstandard.ZstdDecompressor()

    def _compress(self, data):
        return self._encoder.compress(data)

    def _decompress(self, data):
        return self._decoder.decompress(data, allow_extra_data=False)


class LZ4Codec(_ByteCodec):
    name = "lz4"

    def _compress(self, data):
        return lz4.frame.compress(data)

    def _decompress(self, data):
        raw, consumed = lz4.frame.decompress(data, return_bytes_read=True)
        if consumed != len(data):
            raise ValueError("trailing bytes in LZ4 frame")
        return raw


class ByteShuffleZstdCodec(ZstdCodec):
    name = "shuffle_zstd"
    shuffle = True


class DeltaShuffleZstdCodec(ByteShuffleZstdCodec):
    name = "delta_shuffle_zstd"
    _sign = np.uint64(1 << 63)

    def encode(self, values):
        raw = as_float64(values).view(np.uint64).reshape(-1)
        ordered = np.where((raw & self._sign) == 0, raw ^ self._sign, ~raw)
        deltas = np.diff(ordered, prepend=np.uint64(0))
        lanes = deltas.astype("<u8", copy=False).view(np.uint8).reshape(-1, 8)
        return self._compress(lanes.T.tobytes())

    def decode(self, payload, count=None):
        deltas = np.frombuffer(self._unpack(payload, count), dtype="<u8")
        ordered = np.cumsum(deltas, dtype=np.uint64)
        return np.where((ordered & self._sign) != 0, ordered ^ self._sign, ~ordered).view(np.float64)


class ByteShuffleLZ4Codec(LZ4Codec):
    name = "shuffle_lz4"
    shuffle = True


CODEC_REGISTRY = {
    cls.name: cls for cls in (
        GorillaCodec, ChimpCodec, Chimp128Codec, PatasCodec, ElfCodec, ALPCodec, FPZIPCodec,
        ZstdCodec, LZ4Codec, ByteShuffleZstdCodec, ByteShuffleLZ4Codec, DeltaShuffleZstdCodec,
    )
}


def get_codec(name):
    return CODEC_REGISTRY[name]()
