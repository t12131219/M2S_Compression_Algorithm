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
from .codecs.native_bridge import (
    NativeChunkEngine, decode_chunk_native, decode_column_native, decode_const_rle,
    decode_root_v4, decode_stream_native, encode_stream_native, normalize_max_depth,
    try_const_rle_encode,
)
from .multivariate.correlation_graph import build_correlation_graph
from .multivariate.residual_transform import PATH_A, decode_residual, encode_residual, select_path
from .router.adaptive_router import HybridBanditRouter
from .router.features import extract_chunk_features, strided_sketch

_MAGIC = b"M2S\x04"
_ZONE_MAGIC = b"M2S\x05"
_PREVIOUS_MAGIC = b"M2S\x03"
_LEGACY_MAGIC = b"M2S\x02"
_HEADER = struct.Struct("<4sI")
_ROWS = struct.Struct("<I")
_COLUMN = struct.Struct("<BiI")
_DIRECTORY = struct.Struct("<BBHiII")
_CHUNK = struct.Struct("<II")
_CODEC_IDS = ("gorilla", "chimp", "chimp128", "patas", "elf", "alp", "fpzip", "zstd",
              "lz4", "shuffle_zstd", "shuffle_lz4", "delta_shuffle_zstd")
_CODEC_TAGS = {name: tag for tag, name in enumerate(_CODEC_IDS)}
_CONST_RLE_TAG = len(_CODEC_IDS)
_ROUTER_PRESETS = {
    "default": {},
    "greedy": {"alpha_ucb": 0., "gamma": 1., "enable_column_cache": False},
    "slow_decay": {"gamma": 0.995, "enable_column_cache": False},
    "column_cache": {},
    "dual_cost": {"objective": "e2e"},
}
_TIMERS = ("sketch_s", "mv_s", "route_s", "encode_s", "graph_s", "fit_s", "pack_s", "decode_s")



class _BufferReader:
    """Seek around a bytes-like v4 stream without allocating a copy."""
    def __init__(self, buffer):
        self.buffer = buffer
        self.position = 0

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        self.position = len(self.buffer) + offset if whence == io.SEEK_END else offset
        return self.position

    def read(self, size):
        data = self.buffer[self.position:self.position + size]
        self.position += len(data)
        return data


def _read_exact(source, size):
    data = source.read(size)
    if len(data) != size:
        raise ValueError("truncated M2S stream")
    return data


def _validate_column(tag, parent, columns, legacy):
    if parent == -1:
        if tag >= len(_CODEC_IDS) + (not legacy):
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
                 path_a_only=False, router=None, enable_const_rle=True,
                 enable_column_cache=None, router_mode="default", enable_mv_bypass=None,
                 enable_zone_map=False, reuse_forest=True, top_k=16):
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
        if router_mode not in _ROUTER_PRESETS:
            raise ValueError(f"unknown router mode {router_mode!r}")
        options = {"objective": objective, **_ROUTER_PRESETS[router_mode]}
        if enable_column_cache is not None:
            options["enable_column_cache"] = enable_column_cache
        self.router = (HybridBanditRouter(bandwidth_mbps=bandwidth_mbps, **options)
                       if router is None else router)
        self.enable_mv_bypass = (enable_mv and objective == "e2e"
                                 if enable_mv_bypass is None else bool(enable_mv_bypass))
        self._use_native = router is None
        self.enable_zone_map = bool(enable_zone_map)
        if not isinstance(top_k, int) or not 0 <= top_k < 2**31:
            raise ValueError("top_k must be a nonnegative int32")
        if not isinstance(reuse_forest, int) or reuse_forest not in (0, 1, 2):
            raise ValueError("reuse_forest must be 0, 1 or 2")
        if router is not None and top_k != 16:
            raise ValueError("configurable top_k requires a built-in router")
        self.top_k, self.reuse_forest = top_k, reuse_forest
        self._active_engines = set()
        self._router_mode = tuple(_ROUTER_PRESETS).index(router_mode)
        self._cache_override = -1 if enable_column_cache is None else int(enable_column_cache)
        self.enable_const_rle = enable_const_rle and enable_router
        self._bandit = isinstance(self.router, HybridBanditRouter)
        self._begin_chunk = getattr(self.router, "begin_chunk", None)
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
        self.stats.update(mv_edge_activation_ratio=0., codec_selection_counts=Counter(),
                          forest_reused_chunks=0, forest_rebuilt_chunks=0)
        self.last_chunk_stats = None
        self._edges = self._slots = 0
        self._mode_costs = [None, None]
        self._gate_chunk = 0

    def set_bandwidth_mbps(self, bandwidth_mbps: float) -> None:
        """Set the router bandwidth for the next chunk in an active stream."""
        self.router.set_bandwidth_mbps(bandwidth_mbps)
        for engine in self._active_engines:
            engine.set_bandwidth(bandwidth_mbps)

    def _codec(self, name):
        if name not in self._codecs:
            self._codecs[name] = get_codec(name)
        return self._codecs[name]

    def _should_bypass(self, mean, bandwidth):
        mv, uni = self._mode_costs
        if mv is None:
            return False
        if uni is None:
            return bandwidth >= 20. or mv[1] * (bandwidth / 8.) > .02

        def cost(mode):
            size, cpu, *_ = mode
            return size + (bandwidth / 8.) * cpu

        bypass = cost(uni) < cost(mv)
        _, _, last_chunk, last_mean, last_bandwidth = mv if bypass else uni
        age = self._gate_chunk - last_chunk
        ratio = bandwidth / last_bandwidth
        bandwidth_shift = ratio < .5 if bypass else ratio > 2.
        drift = np.abs(mean - last_mean).sum()
        return not bypass if age >= 12 and (bandwidth_shift or drift > .15 or age >= 24) else bypass

    def _encode_chunk(self, chunk, previous_parents):
        rows, columns = chunk.shape
        start = perf_counter()
        if self._begin_chunk is not None:
            self._begin_chunk()
        chunk_t = np.ascontiguousarray(chunk.T)
        frozen = self.static_graph and previous_parents is not None
        router = self.router
        e2e = getattr(router, "objective", "cr") == "e2e"
        bandwidth = getattr(router, "bandwidth_bytes_per_sec", 0.) / 125_000
        allow_zstd = not e2e or bandwidth <= 50.
        gated = self.enable_mv and self.enable_mv_bypass and e2e and columns >= 2
        before = sum(self.stats[name] for name in _TIMERS[:4]) if gated else 0.
        need_features = gated or self.enable_router or (self.enable_mv and (not frozen or not self.path_a_only))
        features = extract_chunk_features(chunk) if need_features else None
        sketch = strided_sketch(chunk) if self._sketch_keyword is not None else None
        self.stats["sketch_s"] += perf_counter() - start
        start = perf_counter()
        fit_rates = features[0] if features is not None and self.enable_mv else None
        bypass = False
        if gated:
            self._gate_chunk += 1
            mean = features.mean(axis=1)
            bypass = self._should_bypass(mean, bandwidth)
        if bypass:
            parents = np.full(columns, -1, dtype=np.int32)
        elif frozen:
            parents = previous_parents
        elif self.enable_mv:
            parents = build_correlation_graph(
                chunk, self.corr_threshold, self.delta, features=features,
                previous_parents=previous_parents, enable_fallback=self.enable_fallback,
                max_depth=self.max_depth, allow_zstd_residual=allow_zstd,
            )
            self.stats["graph_s"] += perf_counter() - start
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
        directory, payloads = [], []
        payload_bytes = 0

        def append(tag, parent, payload):
            nonlocal payload_bytes
            start = perf_counter()
            directory.append(_DIRECTORY.pack(tag, 0, 0, parent, payload_bytes, len(payload)))
            payloads.append(payload)
            payload_bytes += len(payload)
            self.stats["encode_s"] += perf_counter() - start

        counts = Counter()
        route = self.enable_router
        fixed = None if route else self._codec(self.fixed_codec)
        for j, (parent, values) in enumerate(zip(parents, chunk_t)):
            if parent >= 0:
                start = perf_counter()
                path = PATH_A if self.path_a_only else select_path(fit_rates[parent], fit_rates[j])
                tag, payload = encode_residual(chunk_t[parent], values, path, allow_zstd_residual=allow_zstd)
                self.stats["mv_s"] += perf_counter() - start
                counts["mv_a" if path == 1 else "mv_b"] += 1
            else:
                if self.enable_const_rle:
                    start = perf_counter()
                    payload = try_const_rle_encode(values)
                    self.stats["encode_s"] += perf_counter() - start
                    if payload is not None:
                        counts["const_rle"] += 1
                        append(_CONST_RLE_TAG, -1, payload)
                        continue
                if route:
                    start = perf_counter()
                    channel_features = tuple(features[:, j].tolist())
                    if self._bandit:
                        name = router.select(channel_features, column=j)
                    elif self._sketch_keyword is None:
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
                    if self._bandit:
                        router.update(name, channel_features, elapsed, len(payload), values.nbytes, column=j)
                    else:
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
                if tag < 7:
                    payload = payload[8:]  # Row count is already in the v4 chunk header.
                counts[name] += 1
            append(tag, parent, payload)
        self.stats["codec_selection_counts"].update(counts)
        self.last_chunk_stats = {
            "codec_selection_counts": counts,
            "mv_edge_activation_ratio": edges / max(1, slots),
            "mv_bypassed": int(bypass),
        }
        start = perf_counter()
        frame = b"".join([_CHUNK.pack(rows, payload_bytes), *directory, *payloads])
        self.stats["encode_s"] += perf_counter() - start
        if gated:
            elapsed = sum(self.stats[name] for name in _TIMERS[:4]) - before
            size, cpu = len(frame) / chunk.nbytes, elapsed * 1e6 / chunk.nbytes
            previous_cost = self._mode_costs[bypass]
            if previous_cost is not None:
                old_size, old_cpu, _, old_mean, _ = previous_cost
                beta = .75 if np.abs(mean - old_mean).sum() > .25 else .35
                size = old_size + beta * (size - old_size)
                cpu = old_cpu + beta * (cpu - old_cpu)
            self._mode_costs[bypass] = size, cpu, self._gate_chunk, mean, bandwidth
        return frame, previous_parents if bypass else parents

    def _native_frame(self, engine, chunk):
        frame, stats = engine.encode(chunk)
        for name in _TIMERS[:-1]:
            self.stats[name] += getattr(stats, name)
        for name in ("forest_reused_chunks", "forest_rebuilt_chunks"):
            self.stats[name] += getattr(stats, name)
        names = (*_CODEC_IDS, "const_rle", "mv_a", "mv_b")
        counts = Counter({name: count for name, count in zip(names, stats.counts) if count})
        self.stats["codec_selection_counts"].update(counts)
        self._edges += counts["mv_a"] + counts["mv_b"]
        self._slots += max(0, chunk.shape[1] - 1)
        self.stats["mv_edge_activation_ratio"] = self._edges / max(1, self._slots)
        self.last_chunk_stats = {
            "codec_selection_counts": counts,
            "mv_edge_activation_ratio": stats.mv_edge_activation_ratio,
            "mv_bypassed": stats.mv_bypassed,
        }
        return frame

    def _native_config(self, columns):
        if not self._use_native:
            raise ValueError("native encoding requires a built-in router")
        return (
            columns, self.router.bandwidth_bytes_per_sec / 125_000, self.corr_threshold,
            self.delta, self.max_depth, _CODEC_TAGS[self.fixed_codec], self.enable_mv,
            self.enable_fallback, self.enable_router, self.static_graph, self.path_a_only,
            self.enable_const_rle, self.router.objective == "e2e", self._router_mode,
            self._cache_override, self.enable_mv_bypass, self.enable_zone_map, self.reuse_forest, self.top_k,
        )

    def iter_encode(self, chunks, columns):
        """Yield the header, chunk frames, and end marker.

        After each chunk frame, last_chunk_stats describes that frame.
        """
        if not 0 <= columns < 2**31:
            raise ValueError("invalid column count")
        self._reset_stats()
        if self._bandit and self.router.column_cache is not None:
            self.router.column_cache.entries.clear()
        engine = None
        if self._use_native:
            engine = NativeChunkEngine(*self._native_config(columns))
            self._active_engines.add(engine)
        try:
            yield _HEADER.pack(_ZONE_MAGIC if self.enable_zone_map else _MAGIC, columns)
            previous = None
            for chunk in chunks:
                chunk = as_float64(chunk)
                if chunk.ndim != 2 or chunk.shape[1] != columns:
                    raise ValueError("all chunks must have the declared column count")
                for offset in range(0, len(chunk), self.chunk_size):
                    part = chunk[offset:offset + self.chunk_size]
                    if engine is not None:
                        yield self._native_frame(engine, part)
                    else:
                        frame, previous = self._encode_chunk(part, previous)
                        if self.enable_zone_map:
                            end = _CHUNK.size + columns * _DIRECTORY.size
                            zones = np.empty((columns, 2), dtype="<f4")
                            for j, column in enumerate(part.T):
                                if np.isnan(column).any() or not np.isfinite(column).any():
                                    zones[j] = np.nan
                                    continue
                                lo, hi = column.min(), column.max()
                                with np.errstate(over="ignore", under="ignore"):
                                    a, b = np.float32(lo), np.float32(hi)
                                    zones[j] = (np.nextafter(a, np.float32(-np.inf)) if a > lo else a,
                                                np.nextafter(b, np.float32(np.inf)) if b < hi else b)
                            frame = frame[:end] + zones.tobytes() + frame[end:]
                        yield frame
            yield _ROWS.pack(0)
        finally:
            if engine is not None:
                self._active_engines.discard(engine)
                engine.close()

    def encode(self, values):
        values = as_float64(values)
        if values.ndim != 2:
            raise ValueError("M2S expects a rows-by-channels matrix")
        columns = values.shape[1]
        if self._use_native:
            if not 0 <= columns < 2**31:
                raise ValueError("invalid column count")
            self._reset_stats()
            if self._bandit and self.router.column_cache is not None:
                self.router.column_cache.entries.clear()
            stream, total_stats, last_stats = encode_stream_native(
                self._native_config(columns), values, self.chunk_size,
            )
            for name in _TIMERS[:-1]:
                self.stats[name] = getattr(total_stats, name)
            self.stats["forest_reused_chunks"] = total_stats.forest_reused_chunks
            self.stats["forest_rebuilt_chunks"] = total_stats.forest_rebuilt_chunks
            names = (*_CODEC_IDS, "const_rle", "mv_a", "mv_b")
            counts = Counter({name: count for name, count in zip(names, total_stats.counts) if count})
            self.stats["codec_selection_counts"].update(counts)
            num_chunks = (len(values) + self.chunk_size - 1) // self.chunk_size if len(values) else 0
            self._edges = counts["mv_a"] + counts["mv_b"]
            self._slots = num_chunks * max(0, columns - 1)
            self.stats["mv_edge_activation_ratio"] = self._edges / max(1, self._slots)
            if num_chunks:
                last_counts = Counter({name: count for name, count in zip(names, last_stats.counts) if count})
                self.last_chunk_stats = {
                    "codec_selection_counts": last_counts,
                    "mv_edge_activation_ratio": last_stats.mv_edge_activation_ratio,
                    "mv_bypassed": last_stats.mv_bypassed,
                }
            return stream
        return b"".join(self.iter_encode((values,), columns))

    @staticmethod
    def _read_header(source):
        magic, columns = _HEADER.unpack(_read_exact(source, _HEADER.size))
        if magic not in (_ZONE_MAGIC, _MAGIC, _PREVIOUS_MAGIC, _LEGACY_MAGIC) or columns >= 2**31:
            raise ValueError("invalid M2S stream header")
        return columns, magic[-1]

    def _iter_frames(self, source, columns, version):
        legacy = version == 2
        self.stats["decode_s"] = 0.
        while True:
            start = perf_counter()
            rows, = _ROWS.unpack(_read_exact(source, _ROWS.size))
            if rows == 0:
                if source.read(1):
                    raise ValueError("trailing bytes after M2S stream")
                self.stats["decode_s"] += perf_counter() - start
                return
            if version >= 4:
                size_bytes = _read_exact(source, _ROWS.size)
                size, = _ROWS.unpack(size_bytes)
                frame = _ROWS.pack(rows) + size_bytes + _read_exact(source, columns * (_DIRECTORY.size + (8 if version == 5 else 0)) + size)
                chunk = decode_chunk_native(frame, rows, columns, zone_map=version == 5)
                self.stats["decode_s"] += perf_counter() - start
                yield chunk
                continue
            frames = []
            parents = []
            for _ in range(columns):
                tag, parent, size = _COLUMN.unpack(_read_exact(source, _COLUMN.size))
                _validate_column(tag, parent, columns, legacy)
                parents.append(parent)
                frames.append((tag, _read_exact(source, size)))
            order = _forest_order(parents)
            chunk_t = np.empty((columns, rows), dtype=np.float64)
            for j in order:
                tag, payload = frames[j]
                parent = parents[j]
                if parent == -1:
                    chunk_t[j] = self._decode_root(tag, payload, rows)
                else:
                    chunk_t[j] = decode_residual(chunk_t[parent], payload, tag, legacy=legacy)
            chunk = np.ascontiguousarray(chunk_t.T)
            self.stats["decode_s"] += perf_counter() - start
            yield chunk

    def _decode_root(self, tag, payload, rows):
        if tag == _CONST_RLE_TAG:
            return decode_const_rle(payload, rows)
        return self._codec(_CODEC_IDS[tag]).decode(payload, rows)

    def iter_decode(self, payload):
        """Yield decoded chunks from bytes or a binary input file."""
        source = payload if hasattr(payload, "read") else io.BytesIO(payload)
        yield from self._iter_frames(source, *self._read_header(source))

    def decode(self, payload):
        if not hasattr(payload, "read"):
            view = memoryview(payload)
            if len(view) >= 4 and view[:4].tobytes() in (_MAGIC, _ZONE_MAGIC):
                output, decode_s = decode_stream_native(payload)
                self.stats["decode_s"] = decode_s
                return output
        source = payload if hasattr(payload, "read") else io.BytesIO(payload)
        columns, version = self._read_header(source)
        chunks = list(self._iter_frames(source, columns, version))
        return np.concatenate(chunks, axis=0) if chunks else np.empty((0, columns), dtype=np.float64)

    def decode_column_with_stats(self, payload, col_idx):
        """Decode one column from bytes or a seekable stream at its current position.

        Byte counts include framing and payloads for the column and its ancestors.
        Skipped payloads only advance the stream offset.
        """
        start = perf_counter()
        memory = None if hasattr(payload, "read") else memoryview(payload)
        if memory is None:
            source = payload
        elif memory[:4] == _MAGIC:
            source = _BufferReader(memory)
        else:
            source = io.BytesIO(payload)
        stream_start = source.tell()
        end = source.seek(0, io.SEEK_END)
        source.seek(stream_start)
        columns, version = self._read_header(source)
        legacy = version == 2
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

            if version >= 4:
                size, = _ROWS.unpack(_read_exact(source, _ROWS.size))
                directory = source.tell()
                payload_start = directory + columns * (_DIRECTORY.size + (8 if version == 5 else 0))
                next_chunk = payload_start + size
                if next_chunk > end:
                    raise ValueError("truncated M2S v4 chunk")
                if memory is not None:
                    values, decoded, read = decode_column_native(
                        memory[directory - _CHUNK.size:next_chunk], rows, columns, col_idx, zone_map=version == 5,
                    )
                    bytes_read += read - _ROWS.size
                else:
                    values, decoded, read = self._read_v4_column(
                        source, directory, payload_start, size, rows, columns, col_idx,
                    )
                    bytes_read += read + _ROWS.size
                chunks.append(values)
                columns_decoded += decoded
                source.seek(next_chunk)
                continue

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
                _validate_column(tag, parent, columns, legacy)
                chain.append(frame)
                column = parent
            for tag, parent, offset, size in reversed(chain):
                source.seek(offset)
                column_payload = _read_exact(source, size)
                if parent == -1:
                    values = self._decode_root(tag, column_payload, rows)
                else:
                    values = decode_residual(values, column_payload, tag, legacy=legacy)
                bytes_read += size
            chunks.append(values)
            columns_decoded += len(chain)
            source.seek(next_chunk)

        if len(chunks) == 1:
            values = chunks[0]
        else:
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

    @staticmethod
    def _read_v4_column(source, directory, payload_start, size, rows, columns, column):
        chain = []
        seen = set()
        while column != -1:
            if column in seen:
                raise ValueError("cyclic M2S residual reference")
            seen.add(column)
            source.seek(directory + column * _DIRECTORY.size)
            tag, flags, reserved, parent, offset, length = _DIRECTORY.unpack(
                _read_exact(source, _DIRECTORY.size),
            )
            _validate_column(tag, parent, columns, False)
            if reserved or (flags and (flags != 1 or parent != -1 or tag not in (8, 10))):
                raise ValueError("invalid M2S v4 directory flags")
            if offset + length > size:
                raise ValueError("invalid M2S v4 payload extent")
            chain.append((tag, flags, parent, offset, length))
            column = parent
        bytes_read = len(chain) * _DIRECTORY.size
        for tag, flags, parent, offset, length in reversed(chain):
            source.seek(payload_start + offset)
            data = _read_exact(source, length)
            bytes_read += length
            if parent == -1:
                values = decode_root_v4(tag, flags, data, rows)
            else:
                values = decode_residual(values, data, tag)
        return values, len(chain), bytes_read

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
