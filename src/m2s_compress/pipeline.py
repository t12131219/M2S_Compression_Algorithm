"""Versioned, chunk-framed M2S stream format."""

from collections import Counter
import io
from inspect import Parameter, signature
from operator import index
import struct
from time import perf_counter

import numpy as np

from .codecs.base import as_float64
from .codecs.general_codecs import get_codec
from .codecs.native_bridge import normalize_max_depth
from .multivariate.correlation_graph import build_correlation_graph
from .multivariate.residual_transform import PATH_A, decode_residual, encode_residual, select_path
from .router.adaptive_router import HybridBanditRouter
from .router.features import extract_chunk_features, strided_sketch

_MAGIC = b"M2S\x02"
_HEADER = struct.Struct("<4sI")
_ROWS = struct.Struct("<I")
_COLUMN = struct.Struct("<BiI")
_CODEC_IDS = ("gorilla", "chimp", "chimp128", "patas", "elf", "alp", "fpzip", "zstd",
              "lz4", "shuffle_zstd", "shuffle_lz4", "delta_shuffle_zstd")
_CODEC_TAGS = {name: tag for tag, name in enumerate(_CODEC_IDS)}
_TIMERS = ("sketch_s", "mv_s", "route_s", "encode_s", "decode_s")


def _read_exact(source, size):
    data = source.read(size)
    if len(data) != size:
        raise ValueError("truncated M2S stream")
    return data


def _validate_column(tag, parent, columns):
    if parent == -1:
        if tag >= len(_CODEC_IDS):
            raise ValueError("unknown M2S codec ID")
    elif not (0 <= parent < columns and tag in (1, 2)):
        raise ValueError("invalid M2S residual reference")


def _forest_order(parents):
    """Return columns in breadth-first order, raising for cyclic references."""
    children = [[] for _ in parents]
    order = []
    for column, parent in enumerate(parents):
        if parent == -1:
            order.append(column)
        else:
            children[parent].append(column)
    for column in order:
        order.extend(children[column])
    if len(order) != len(parents):
        raise ValueError("cyclic M2S residual reference")
    return order


class M2SCompressor:
    """Encode matrices or streams of chunks and decode without encoder configuration."""

    def __init__(self, *, enable_mv=True, enable_fallback=True, enable_router=True,
                 fixed_codec="alp", bandwidth_mbps=10., objective="cr", chunk_size=1024,
                 corr_threshold=0.75, delta=0.03, max_depth=1, static_graph=False,
                 path_a_only=False, router=None):
        if not isinstance(chunk_size, int) or not 0 < chunk_size < 2**32:
            raise ValueError("chunk_size must be a positive uint32")
        if fixed_codec not in _CODEC_IDS:
            raise ValueError(f"unknown codec {fixed_codec!r}")
        if not 0 <= corr_threshold <= 1 or not 0 <= delta < 1:
            raise ValueError("invalid correlation threshold or fallback margin")
        self.enable_mv, self.enable_fallback = enable_mv, enable_fallback
        self.enable_router, self.fixed_codec = enable_router, fixed_codec
        self.chunk_size, self.corr_threshold, self.delta = chunk_size, corr_threshold, delta
        self.max_depth = normalize_max_depth(max_depth)
        self.static_graph, self.path_a_only = static_graph, path_a_only
        self.router = (HybridBanditRouter(objective=objective, bandwidth_mbps=bandwidth_mbps)
                       if router is None else router)
        self._sketch_keyword = None
        if enable_router and router is not None:
            parameters = signature(router.select).parameters
            for keyword in ("values_sketch", "sketch"):
                if keyword in parameters and parameters[keyword].kind in (
                    Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY,
                ):
                    self._sketch_keyword = keyword
                    break
            else:
                if any(p.kind == Parameter.VAR_KEYWORD for p in parameters.values()):
                    self._sketch_keyword = "sketch"
        self._codecs = {}
        self._reset_stats()

    def _reset_stats(self):
        self.stats = dict.fromkeys(_TIMERS, 0.)
        self.stats.update(mv_edge_activation_ratio=0., codec_selection_counts=Counter())
        self.last_chunk_stats = None
        self._edges = self._slots = 0

    def set_bandwidth_mbps(self, bandwidth_mbps: float) -> None:
        """Set the router bandwidth for the next chunk in an active stream."""
        self.router.set_bandwidth_mbps(bandwidth_mbps)

    def _codec(self, name):
        if name not in self._codecs:
            self._codecs[name] = get_codec(name)
        return self._codecs[name]

    def _encode_chunk(self, chunk, previous_parents):
        rows, columns = chunk.shape
        start = perf_counter()
        chunk_t = np.ascontiguousarray(chunk.T)
        frozen = self.static_graph and previous_parents is not None
        need_features = self.enable_router or (self.enable_mv and (not frozen or not self.path_a_only))
        features = extract_chunk_features(chunk) if need_features else None
        sketch = strided_sketch(chunk) if self._sketch_keyword is not None else None
        self.stats["sketch_s"] += perf_counter() - start
        start = perf_counter()
        fit_rates = features[0] if features is not None and self.enable_mv else None
        if frozen:
            parents = previous_parents
        elif self.enable_mv:
            parents = build_correlation_graph(
                chunk, self.corr_threshold, self.delta, features=features,
                previous_parents=previous_parents, enable_fallback=self.enable_fallback,
                max_depth=self.max_depth,
            )
            if self.path_a_only:
                for j, parent in enumerate(parents):
                    if parent >= 0 and select_path(fit_rates[parent], fit_rates[j]) != PATH_A:
                        parents[j] = -1
        else:
            parents = np.full(columns, -1, dtype=np.int32)
        self.stats["mv_s"] += perf_counter() - start
        edges = int(np.count_nonzero(parents >= 0))
        slots = max(0, columns - 1)
        self._edges += edges
        self._slots += slots
        self.stats["mv_edge_activation_ratio"] = self._edges / max(1, self._slots)
        frames = [_ROWS.pack(rows)]
        counts = Counter()
        route = self.enable_router
        fixed = None if route else self._codec(self.fixed_codec)
        router = self.router
        for j, (parent, values) in enumerate(zip(parents, chunk_t)):
            if parent >= 0:
                start = perf_counter()
                path = PATH_A if self.path_a_only else select_path(fit_rates[parent], fit_rates[j])
                tag, payload = encode_residual(chunk_t[parent], values, path)
                self.stats["mv_s"] += perf_counter() - start
                counts["mv_a" if path == 1 else "mv_b"] += 1
            else:
                if route:
                    start = perf_counter()
                    channel_features = tuple(features[:, j].tolist())
                    if self._sketch_keyword is None:
                        name = router.select(channel_features)
                    else:
                        name = router.select(channel_features, **{self._sketch_keyword: sketch[:, j]})
                    codec = self._codec(name)
                    self.stats["route_s"] += perf_counter() - start
                else:
                    name, codec = self.fixed_codec, fixed
                start = perf_counter()
                payload = codec.encode(values)
                elapsed = perf_counter() - start
                self.stats["encode_s"] += elapsed
                if route:
                    start = perf_counter()
                    router.update(name, channel_features, elapsed, len(payload), values.nbytes)
                    shadow = router.shadow_candidate(name)
                    self.stats["route_s"] += perf_counter() - start
                    if shadow is not None:
                        start = perf_counter()
                        probe = self._codec(shadow).encode(values)
                        elapsed = perf_counter() - start
                        self.stats["encode_s"] += elapsed
                        start = perf_counter()
                        router.update(shadow, channel_features, elapsed, len(probe), values.nbytes)
                        self.stats["route_s"] += perf_counter() - start
                tag = _CODEC_TAGS[name]
                counts[name] += 1
            frames.extend((_COLUMN.pack(tag, parent, len(payload)), payload))
        self.stats["codec_selection_counts"].update(counts)
        self.last_chunk_stats = {
            "codec_selection_counts": counts,
            "mv_edge_activation_ratio": edges / max(1, slots),
        }
        return b"".join(frames), parents

    def iter_encode(self, chunks, columns):
        """Yield the header, chunk frames, and end marker.

        After each chunk frame, last_chunk_stats describes that frame.
        """
        if not 0 <= columns < 2**31:
            raise ValueError("invalid column count")
        self._reset_stats()
        yield _HEADER.pack(_MAGIC, columns)
        previous = None
        for chunk in chunks:
            chunk = as_float64(chunk)
            if chunk.ndim != 2 or chunk.shape[1] != columns:
                raise ValueError("all chunks must have the declared column count")
            for offset in range(0, len(chunk), self.chunk_size):
                frame, previous = self._encode_chunk(chunk[offset:offset + self.chunk_size], previous)
                yield frame
        yield _ROWS.pack(0)

    def encode(self, values):
        values = as_float64(values)
        if values.ndim != 2:
            raise ValueError("M2S expects a rows-by-channels matrix")
        return b"".join(self.iter_encode((values,), values.shape[1]))

    @staticmethod
    def _read_header(source):
        magic, columns = _HEADER.unpack(_read_exact(source, _HEADER.size))
        if magic != _MAGIC or columns >= 2**31:
            raise ValueError("invalid M2S stream header")
        return columns

    def _iter_frames(self, source, columns):
        self.stats["decode_s"] = 0.
        while True:
            start = perf_counter()
            rows, = _ROWS.unpack(_read_exact(source, _ROWS.size))
            if rows == 0:
                if source.read(1):
                    raise ValueError("trailing bytes after M2S stream")
                self.stats["decode_s"] += perf_counter() - start
                return
            frames = []
            parents = []
            for _ in range(columns):
                tag, parent, size = _COLUMN.unpack(_read_exact(source, _COLUMN.size))
                _validate_column(tag, parent, columns)
                parents.append(parent)
                frames.append((tag, _read_exact(source, size)))
            order = _forest_order(parents)
            chunk_t = np.empty((columns, rows), dtype=np.float64)
            for j in order:
                tag, payload = frames[j]
                parent = parents[j]
                if parent == -1:
                    chunk_t[j] = self._codec(_CODEC_IDS[tag]).decode(payload, rows)
                else:
                    chunk_t[j] = decode_residual(chunk_t[parent], payload, tag)
            chunk = np.ascontiguousarray(chunk_t.T)
            self.stats["decode_s"] += perf_counter() - start
            yield chunk

    def iter_decode(self, payload):
        """Yield decoded chunks from bytes or a binary input file."""
        source = payload if hasattr(payload, "read") else io.BytesIO(payload)
        yield from self._iter_frames(source, self._read_header(source))

    def decode(self, payload):
        source = payload if hasattr(payload, "read") else io.BytesIO(payload)
        columns = self._read_header(source)
        chunks = list(self._iter_frames(source, columns))
        return np.concatenate(chunks, axis=0) if chunks else np.empty((0, columns), dtype=np.float64)

    def decode_column_with_stats(self, payload, col_idx):
        """Decode one column from bytes or a seekable stream at its current position.

        Byte counts include framing and payloads for the column and its ancestors.
        Skipped payloads only advance the stream offset.
        """
        start = perf_counter()
        source = payload if hasattr(payload, "read") else io.BytesIO(payload)
        stream_start = source.tell()
        end = source.seek(0, io.SEEK_END)
        source.seek(stream_start)
        columns = self._read_header(source)
        col_idx = index(col_idx)
        if not 0 <= col_idx < columns:
            raise IndexError("M2S column index out of range")

        bytes_read = _HEADER.size
        chunks = []
        columns_decoded = 0

        while True:
            rows, = _ROWS.unpack(_read_exact(source, _ROWS.size))
            bytes_read += _ROWS.size
            if rows == 0:
                if source.tell() != end:
                    raise ValueError("trailing bytes after M2S stream")
                break

            frames = []
            for _ in range(columns):
                tag, parent, size = _COLUMN.unpack(_read_exact(source, _COLUMN.size))
                offset = source.tell()
                if offset + size > end:
                    raise ValueError("truncated M2S stream")
                frames.append((tag, parent, offset, size))
                source.seek(size, io.SEEK_CUR)
            next_chunk = source.tell()
            bytes_read += columns * _COLUMN.size
            chain = []
            seen = set()
            column = col_idx
            while column != -1:
                if column in seen:
                    raise ValueError("cyclic M2S residual reference")
                seen.add(column)
                frame = frames[column]
                tag, parent, _, _ = frame
                _validate_column(tag, parent, columns)
                chain.append(frame)
                column = parent
            for tag, parent, offset, size in reversed(chain):
                source.seek(offset)
                column_payload = _read_exact(source, size)
                if parent == -1:
                    values = self._codec(_CODEC_IDS[tag]).decode(column_payload, rows)
                else:
                    values = decode_residual(values, column_payload, tag)
                bytes_read += size
            chunks.append(values)
            columns_decoded += len(chain)
            source.seek(next_chunk)

        values = np.concatenate(chunks) if chunks else np.empty(0, dtype=np.float64)
        total_bytes = end - stream_start
        return values, {
            "chunks": len(chunks),
            "columns_decoded": columns_decoded,
            "read_amplification_factor": columns_decoded / len(chunks) if chunks else 0.0,
            "bytes_read": bytes_read,
            "total_bytes": total_bytes,
            "byte_read_ratio": bytes_read / total_bytes,
            "decode_s": perf_counter() - start,
        }

    def decode_column(self, payload, col_idx):
        """Return a bit-exact float64 array for the requested column."""
        return self.decode_column_with_stats(payload, col_idx)[0]

    compress = encode
    decompress = decode


def make_c3_static_mcc(chunk_size=1024):
    """Create the C3 static multicolumn compression baseline."""
    return M2SCompressor(
        enable_mv=True, enable_fallback=False, enable_router=False, fixed_codec="alp",
        max_depth=1, static_graph=True, path_a_only=True, chunk_size=chunk_size,
    )
