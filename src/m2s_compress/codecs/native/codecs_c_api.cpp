#include "alp_official_wrapper.hpp"
#include "upstream_xor_wrappers.hpp"
#include "elf.hpp"
#include "fast_sketch.hpp"
#include "fpzip_wrapper.hpp"
#include "mv_residual.hpp"
#include "const_rle.hpp"
#include "native_chunk_engine.hpp"
#include "file_query_ops.hpp"
#include <cstdlib>

using namespace m2s;

namespace {
template<class Encode>
int encode_buffer(uint8_t** output, size_t* length, Encode encode) noexcept {
    *output = nullptr;
    *length = 0;
    try {
        BitWriter out;
        encode(out);
        if (!out.data.empty()) {
            auto* bytes = static_cast<uint8_t*>(std::malloc(out.data.size()));
            if (!bytes) return -1;
            std::memcpy(bytes, out.data.data(), out.data.size());
            *output = bytes;
            *length = out.data.size();
        }
        return 0;
    } catch (...) { return -1; }
}
template<class Decode>
int decode_buffer(const uint8_t* input, size_t length, Decode decode) noexcept {
    try {
        BitReader in(input, length);
        decode(in);
        in.finish();
        return 0;
    } catch (...) { return -1; }
}
}

#define UNIVARIATE(name, encoder, decoder) \
extern "C" int m2s_##name##_encode(const U* input, size_t n, uint8_t** out, size_t* length) { \
    return encode_buffer(out, length, [&](BitWriter& stream) { encoder(stream, input, n); }); \
} \
extern "C" int m2s_##name##_decode(const uint8_t* input, size_t length, U* out, size_t n) { \
    return decode_buffer(input, length, [&](BitReader& stream) { decoder(stream, out, n); }); \
}

#define UPSTREAM_XOR(name, codec) \
    UNIVARIATE(name, upstream_xor::encode<upstream_xor::codec>, upstream_xor::decode<upstream_xor::codec>)
UPSTREAM_XOR(gorilla, Gorilla)
UPSTREAM_XOR(chimp, Chimp)
UPSTREAM_XOR(chimp128, Chimp128)
UPSTREAM_XOR(patas, Patas)
UNIVARIATE(elf, elf_encode, elf_decode)
UNIVARIATE(alp, official::encode, official::decode)

extern "C" int m2s_alp_stateful_encode_chunks(const U* input, size_t rows, size_t chunk_rows,
        uint8_t** output, size_t* length) noexcept {
    return encode_buffer(output, length, [&](BitWriter& out) {
        official::encode_chunks(out, input, rows, chunk_rows, true);
    });
}

extern "C" int m2s_alp_independent_encode_chunks(const U* input, size_t rows, size_t chunk_rows,
        uint8_t** output, size_t* length) noexcept {
    return encode_buffer(output, length, [&](BitWriter& out) {
        official::encode_chunks(out, input, rows, chunk_rows, false);
    });
}

extern "C" int m2s_alp_stateful_decode_chunks(const uint8_t* input, size_t length, U* output,
        size_t rows, size_t chunk_rows) noexcept {
    try {
        require(chunk_rows && chunk_rows <= official::vector_size);
        while (rows) {
            require(length >= 4);
            uint32_t bytes;
            std::memcpy(&bytes, input, 4);
            require(bytes <= length - 4);
            size_t count = std::min(rows, chunk_rows);
            BitReader in(input + 4, bytes);
            official::decode(in, output, count);
            in.finish();
            output += count;
            rows -= count;
            input += 4 + bytes;
            length -= 4 + bytes;
        }
        require(!length);
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_fpzip_encode(const U* input, size_t n, uint8_t** out, size_t* length) {
    return encode_buffer(out, length, [&](BitWriter& stream) { fpzip::fpzip_encode(stream, input, n); });
}

extern "C" int m2s_fpzip_decode(const uint8_t* input, size_t length, U* out, size_t n) noexcept {
    try {
        fpzip::fpzip_decode(input, length, out, n);
        return 0;
    } catch (...) { return -1; }
}

#define MULTIVARIATE(name) \
extern "C" int m2s_##name##_encode(const U* anchor, const U* target, size_t n, \
                                    uint8_t** out, size_t* length) { \
    return encode_buffer(out, length, [&](BitWriter& stream) { \
        if (n) name##_encode(stream, anchor, target, n); \
    }); \
} \
extern "C" int m2s_##name##_decode(const uint8_t* input, size_t length, const U* anchor, \
                                    U* target, size_t n) { \
    return decode_buffer(input, length, [&](BitReader& stream) { \
        if (n) name##_decode(stream, anchor, target, n); \
    }); \
}

MULTIVARIATE(mv_a)
MULTIVARIATE(mv_b)

extern "C" int m2s_fpzip2d_encode(const U* input, size_t rows, size_t cols,
                                  uint8_t** out, size_t* length) noexcept {
    return encode_buffer(out, length, [&](BitWriter& stream) {
        fpzip::fpzip_encode(stream, input, cols, rows);
    });
}

extern "C" int m2s_fpzip2d_decode(const uint8_t* input, size_t length, U* out,
                                  size_t rows, size_t cols) noexcept {
    try {
        fpzip::fpzip_decode(input, length, out, cols, rows);
        return 0;
    } catch (...) { return -1; }
}

extern "C" void m2s_free(void* address) { std::free(address); }

extern "C" void m2s_extract_chunk_features(const double* chunk, size_t rows, size_t cols,
                                            double* features) {
    extract_chunk_features(chunk, rows, cols, features);
}

extern "C" int m2s_build_corr_forest_gated(const double* chunk, size_t rows, size_t cols,
                                     double threshold, double delta, int fallback,
                                     const int32_t* previous, const double* features,
                                     int32_t* parents, int max_depth, int allow_zstd_residual) noexcept {
    try {
        require(max_depth >= 0);
        build_corr_forest(chunk, rows, cols, threshold, delta, fallback, previous, features,
                          parents, max_depth, allow_zstd_residual != 0);
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_build_corr_forest(const double* chunk, size_t rows, size_t cols,
                                      double threshold, double delta, int fallback, const int32_t* previous,
                                      const double* features, int32_t* parents, int max_depth) noexcept {
    return m2s_build_corr_forest_gated(chunk, rows, cols, threshold, delta, fallback, previous,
                                       features, parents, max_depth, 1);
}

extern "C" int m2s_build_star_forest(const double* chunk, size_t rows, size_t cols,
                                     double threshold, double delta, int fallback,
                                     const int32_t* previous, const double* features,
                                     int32_t* parents) noexcept {
    return m2s_build_corr_forest(chunk, rows, cols, threshold, delta, fallback, previous, features, parents, 1);
}

extern "C" int m2s_build_forest_from_weights(const double* weights, size_t cols, double delta,
                                             const int32_t* previous, int32_t* parents, int max_depth) noexcept {
    try {
        require(max_depth == 0 || max_depth >= 2);
        std::fill_n(parents, cols, -1);
        std::vector<std::vector<SketchEdge>> targets(cols);
        for (size_t anchor = 0; anchor < cols; ++anchor)
            for (size_t child = 0; child < cols; ++child)
                if (child != anchor && weights[anchor * cols + child] > 0)
                    targets[anchor].push_back({int32_t(child), weights[anchor * cols + child]});
        build_deep_forest(targets, max_depth, delta, previous, parents);
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_try_const_rle_encode(const U* input, size_t n, uint8_t** out, size_t* length) noexcept {
    return try_const_rle(input, n, out, length);
}

extern "C" int m2s_const_rle_decode(const uint8_t* input, size_t length, U* out, size_t n) {
    try {
        const_rle_decode(input, length, out, n);
        return 0;
    } catch (...) { return -1; }
}

#define LEGACY_MV(name) \
extern "C" int m2s_##name##_legacy_decode(const uint8_t* input, size_t length, const U* anchor, \
                                           U* target, size_t n) { \
    return decode_buffer(input, length, [&](BitReader& stream) { \
        if (n) name##_decode(stream, anchor, target, n, true); \
    }); \
}
LEGACY_MV(mv_a)
LEGACY_MV(mv_b)

extern "C" NativeChunkEngine* m2s_engine_create(const EngineConfig* config) noexcept {
    try { return new NativeChunkEngine(*config); }
    catch (...) { return nullptr; }
}

extern "C" void m2s_engine_destroy(NativeChunkEngine* engine) noexcept { delete engine; }

extern "C" int m2s_engine_reset(NativeChunkEngine* engine) noexcept {
    try { engine->reset(); return 0; }
    catch (...) { return -1; }
}

extern "C" int m2s_engine_set_bandwidth(NativeChunkEngine* engine, double bandwidth) noexcept {
    try { engine->router.set_bandwidth_mbps(bandwidth); return 0; }
    catch (...) { return -1; }
}

extern "C" void m2s_engine_get_stats(const NativeChunkEngine* engine, EngineStats* stats) noexcept {
    *stats = engine->stats;
}

// The frame remains valid until the next encode or destruction of the handle.
extern "C" int m2s_engine_encode_chunk(NativeChunkEngine* engine, const double* chunk, size_t rows,
                                      const uint8_t** output, size_t* length, EngineStats* stats) noexcept {
    try {
        engine->encode(chunk, rows);
        *output = engine->frame.data();
        *length = engine->frame.size();
        if (stats) *stats = engine->stats;
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_encode_chunk_native(NativeChunkEngine* engine, const double* chunk, size_t rows,
                                      const uint8_t** output, size_t* length, EngineStats* stats) noexcept {
    return m2s_engine_encode_chunk(engine, chunk, rows, output, length, stats);
}

namespace {
struct DecodeWorkspace {
    std::vector<DirectoryEntry> entries;
    std::vector<uint8_t> state;
    std::vector<size_t> chain;
    std::vector<U> columns;
    ResidualDecodeScratch scratch;
    std::vector<AnchorDecodeEntry> anchors;
    uint32_t epoch = 0;
};

void decode_chunk_into(const uint8_t* input, size_t size, size_t cols, size_t rows,
                       U* output, int zone_map, DecodeWorkspace& ws) {
    ChunkFrame frame(input, size, cols, zone_map);
    require(frame.rows == rows && (!cols || rows <= SIZE_MAX / 8 / cols));
    ws.entries.resize(cols);
    ws.state.assign(cols, 0);
    ws.chain.clear();
    ws.columns.resize(rows * cols);
    if (ws.anchors.size() < cols) ws.anchors.resize(cols);
    if (++ws.epoch == 0) {
        for (auto& a : ws.anchors) a.epoch = 0;
        ws.epoch = 1;
    }
    size_t offset = 0;
    for (size_t j = 0; j < cols; ++j) {
        ws.entries[j] = frame.entry(j);
        require(ws.entries[j].offset == offset);
        offset += ws.entries[j].length;
    }
    require(offset == frame.payload_bytes);
    for (size_t j = 0; j < cols; ++j) {
        if (ws.state[j] == 2) continue;
        int32_t col = int32_t(j);
        while (col >= 0 && ws.state[col] != 2) {
            require(ws.state[col] == 0);
            ws.state[col] = 1;
            ws.chain.push_back(col);
            col = ws.entries[col].parent;
        }
        for (auto it = ws.chain.rbegin(); it != ws.chain.rend(); ++it) {
            size_t index = *it;
            auto entry = ws.entries[index];
            const U* anchor = entry.parent < 0 ? nullptr : ws.columns.data() + size_t(entry.parent) * rows;
            AnchorDecodeEntry* anchor_cache = entry.parent < 0 ? nullptr : &ws.anchors[size_t(entry.parent)];
            frame.decode(entry, anchor, ws.columns.data() + index * rows,
                         ws.scratch, anchor_cache, ws.epoch);
            ws.state[index] = 2;
        }
        ws.chain.clear();
    }
    transpose_words(ws.columns.data(), output, cols, rows);
}
}

// The returned buffer points to thread-local scratch and remains valid until
// the next m2s_engine_encode_stream call on the same thread.
extern "C" int m2s_engine_encode_stream(const EngineConfig* config, const double* input, size_t rows,
                                        size_t chunk_rows, const uint8_t** output, size_t* length,
                                        EngineStats* total_stats, EngineStats* last_stats) noexcept {
    *output = nullptr;
    *length = 0;
    try {
        require(config && chunk_rows && chunk_rows <= UINT32_MAX && config->cols < (1u << 31) &&
                (!config->cols || rows <= SIZE_MAX / 8 / config->cols));
        NativeChunkEngine engine(*config);
        static thread_local std::vector<uint8_t> stream;
        stream.clear();
        const size_t raw_bytes = rows * config->cols * 8;
        const size_t target_cap = raw_bytes <= SIZE_MAX - 4108 ? raw_bytes + 4108 : raw_bytes;
        if (stream.capacity() < target_cap) stream.reserve(target_cap);

        auto assemble_start = std::chrono::steady_clock::now();
        const uint8_t* magic = reinterpret_cast<const uint8_t*>(config->zone_map ? "M2S\x05" : "M2S\x04");
        stream.insert(stream.end(), magic, magic + 4);
        uint32_t cols_word = uint32_t(config->cols);
        const auto* cols_bytes = reinterpret_cast<const uint8_t*>(&cols_word);
        stream.insert(stream.end(), cols_bytes, cols_bytes + 4);
        double assemble_s = std::chrono::duration<double>(std::chrono::steady_clock::now() - assemble_start).count();

        EngineStats total{}, last{};
        for (size_t offset = 0; offset < rows; offset += chunk_rows) {
            const size_t count = std::min(chunk_rows, rows - offset);
            engine.encode(input + offset * config->cols, count);
            auto copy_start = std::chrono::steady_clock::now();
            stream.insert(stream.end(), engine.frame.begin(), engine.frame.end());
            assemble_s += std::chrono::duration<double>(std::chrono::steady_clock::now() - copy_start).count();
            const auto& st = engine.stats;
            total.sketch_s += st.sketch_s;
            total.mv_s += st.mv_s;
            total.route_s += st.route_s;
            total.encode_s += st.encode_s;
            total.graph_s += st.graph_s;
            total.fit_s += st.fit_s;
            total.pack_s += st.pack_s;
            for (size_t k = 0; k < 15; ++k) total.counts[k] += st.counts[k];
            total.forest_reused_chunks += st.forest_reused_chunks;
            total.forest_rebuilt_chunks += st.forest_rebuilt_chunks;
            last = st;
        }
        auto tail_start = std::chrono::steady_clock::now();
        const uint8_t zero[4]{0, 0, 0, 0};
        stream.insert(stream.end(), zero, zero + 4);
        total.encode_s += assemble_s + std::chrono::duration<double>(std::chrono::steady_clock::now() - tail_start).count();

        *output = stream.data();
        *length = stream.size();
        if (total_stats) *total_stats = total;
        if (last_stats) *last_stats = last;
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_decode_chunk_native(const uint8_t* input, size_t size, size_t cols,
                                      size_t rows, U* output, int zone_map) noexcept {
    try {
        static thread_local DecodeWorkspace ws;
        decode_chunk_into(input, size, cols, rows, output, zone_map, ws);
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_decode_column_native(const uint8_t* input, size_t size, size_t cols,
                                       size_t rows, size_t column, U* output,
                                       size_t* columns_decoded, size_t* bytes_read, int zone_map) noexcept {
    try {
        ChunkFrame frame(input, size, cols, zone_map);
        require(frame.rows == rows && column < cols);
        std::array<DirectoryEntry, 2> short_chain;
        static thread_local std::vector<DirectoryEntry> tail;
        tail.clear();
        size_t length = 0;
        size_t read = 8;
        for (int32_t j = int32_t(column); j != -1;) {
            require(length < cols);
            auto entry = frame.entry(j);
            if (length < short_chain.size()) short_chain[length] = entry;
            else tail.push_back(entry);
            ++length;
            read += sizeof(entry) + entry.length;
            j = entry.parent;
        }
        static thread_local ResidualDecodeScratch scratch;
        static thread_local std::vector<U> temporary;
        if (length > 1) temporary.resize(rows);
        U* dest = (length & 1) ? output : temporary.data();
        U* other = dest == output ? temporary.data() : output;
        const U* anchor = nullptr;
        for (size_t idx = length; idx-- > 0;) {
            const auto entry = idx < short_chain.size()
                ? short_chain[idx] : tail[idx - short_chain.size()];
            frame.decode(entry, anchor, dest, scratch);
            anchor = dest;
            std::swap(dest, other);
        }
        *bytes_read = read;
        *columns_decoded = length;
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_decode_root_v4(unsigned tag, unsigned flags, const uint8_t* input, size_t size,
                                 U* output, size_t rows) noexcept {
    try {
        require(tag <= 12 && (flags == 0 || (flags == 1 && is_lz4(tag))));
        std::vector<uint8_t> scratch;
        decode_root(tag, flags, input, size, output, rows, scratch);
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_mv_a_encode_gated(const U* anchor, const U* target, size_t n,
                                    int allow_zstd_residual, uint8_t** out, size_t* length) {
    return encode_buffer(out, length, [&](BitWriter& stream) {
        if (n) mv_a_encode(stream, anchor, target, n, allow_zstd_residual != 0);
    });
}

extern "C" int m2s_mv_b_encode_gated(const U* anchor, const U* target, size_t n,
                                    int allow_zstd_residual, uint8_t** out, size_t* length) {
    return encode_buffer(out, length, [&](BitWriter& stream) {
        if (n) mv_b_encode(stream, anchor, target, n, allow_zstd_residual != 0);
    });
}

namespace q = m2s::query;

extern "C" q::Index* m2s_query_index(const uint8_t* data, size_t size) noexcept {
    try { return new q::Index(data, size); }
    catch (...) { return nullptr; }
}

extern "C" q::Index* m2s_raw_index(const double* data, size_t rows, size_t cols, size_t chunk_rows) noexcept {
    try { return new q::Index(data, rows, cols, chunk_rows); }
    catch (...) { return nullptr; }
}

extern "C" void m2s_query_index_free(q::Index* index) noexcept { delete index; }

extern "C" void m2s_query_shape(const q::Index* index, size_t* shape) noexcept {
    shape[0] = index->rows;
    shape[1] = index->cols;
    shape[2] = index->chunks.size();
}

extern "C" int m2s_query_chunk_info(const q::Index* index, size_t chunk, size_t* info,
                                   int32_t* parents) noexcept {
    try {
        const auto& slice = index->chunks.at(chunk);
        info[0] = slice.start_row;
        info[1] = slice.rows;
        if (parents) {
            ChunkFrame frame(slice.data, slice.size, index->cols, slice.zone_map);
            for (size_t j = 0; j < index->cols; ++j) parents[j] = frame.entry(j).parent;
        }
        return 0;
    } catch (...) { return -1; }
}

// The index borrows its immutable input. Scan outputs are [requested column][row].
#define QUERY_OPERATORS(prefix, columns) \
extern "C" int m2s_##prefix##_scan_cols(const q::Index* index, const size_t* cols, size_t k, \
        size_t first, size_t end, int reuse, double* output, q::Stats* stats) noexcept { \
    return q::timed(stats, [&](q::Stats& counters) { \
        require(first <= end && end <= index->chunks.size()); \
        q::check_columns(*index, cols, k); \
        if (first == end || !k) return; \
        size_t start = index->chunks[first].start_row; \
        const auto& last = index->chunks[end - 1]; \
        q::scan<columns>(*index, cols, k, first, end, reuse, output, counters, start, \
                         last.start_row + last.rows - start); \
    }); \
} \
extern "C" int m2s_##prefix##_sum_cols(const q::Index* index, const size_t* cols, size_t k, \
        int reuse, double* output, q::Stats* stats) noexcept { \
    return q::timed(stats, [&](q::Stats& counters) { \
        q::check_columns(*index, cols, k); \
        if (!k) return; \
        std::vector<double> partials(index->chunks.size() * k); \
        q::sum_chunks<columns>(*index, cols, k, 0, index->chunks.size(), reuse, partials.data(), counters); \
        q::reduce(partials, k, output); \
    }); \
} \
extern "C" int m2s_##prefix##_filter_sum(const q::Index* index, size_t predicate, size_t target, \
        double threshold, int op, double* output, q::Stats* stats) noexcept { \
    return q::timed(stats, [&](q::Stats& counters) { \
        q::filter<columns>(*index, predicate, target, threshold, op, output, counters); \
    }); \
} \
extern "C" int m2s_##prefix##_point_batch(const q::Index* index, const size_t* rows, const size_t* cols, \
        size_t k, double* output, q::Stats* stats) noexcept { \
    return q::timed(stats, [&](q::Stats& counters) { \
        q::point<columns>(*index, rows, cols, k, output, counters); \
    }); \
} \
extern "C" int m2s_##prefix##_slice(const q::Index* index, size_t first, size_t end, size_t col, \
        double* output, q::Stats* stats) noexcept { \
    return q::timed(stats, [&](q::Stats& counters) { \
        q::slice<columns>(*index, first, end, col, output, counters); \
    }); \
}

QUERY_OPERATORS(query, q::CompressedColumns)
QUERY_OPERATORS(raw, q::RawColumns)
#undef QUERY_OPERATORS

#define FILE_QUERY_OPERATORS(prefix, raw) \
extern "C" int m2s_##prefix##_scan_cols(const char* path, size_t rows, size_t cols, size_t chunk_rows, \
        int drop_page_cache, const size_t* columns, size_t k, double* out, q::Stats* stats) noexcept { \
    return q::timed_file(path, drop_page_cache, stats, [&](const q::QueryFile& file, size_t size, q::Stats& c) { \
        q::file_scan<raw>(file, size, rows, cols, chunk_rows, columns, k, out, c); \
    }); \
} \
extern "C" int m2s_##prefix##_filter_sum(const char* path, size_t rows, size_t cols, size_t chunk_rows, \
        int drop_page_cache, size_t predicate, size_t target, double threshold, int op, \
        double* out, q::Stats* stats) noexcept { \
    return q::timed_file(path, drop_page_cache, stats, [&](const q::QueryFile& file, size_t size, q::Stats& c) { \
        q::file_filter<raw>(file, size, rows, cols, chunk_rows, predicate, target, threshold, op, out, c); \
    }); \
}
FILE_QUERY_OPERATORS(file_query, false)
FILE_QUERY_OPERATORS(raw_file_query, true)
#undef FILE_QUERY_OPERATORS

extern "C" int m2s_encode_parallel(const EngineConfig* config, const double* input, size_t rows,
        size_t chunk_rows, int threads, int warm_start, uint8_t** output, size_t* length, q::Stats* stats) noexcept {
    *output = nullptr;
    *length = 0;
    return q::timed(stats, [&](q::Stats& counters) {
        require(chunk_rows && chunk_rows <= UINT32_MAX && config->cols < (1u << 31) &&
                (!config->cols || rows <= SIZE_MAX / 8 / config->cols));
        size_t chunks = rows / chunk_rows + bool(rows % chunk_rows);
        std::vector<std::vector<uint8_t>> frames(chunks);
        // Reserve chunk zero in both modes so the worker boundaries stay fixed.
        const size_t seed_chunks = threads > 1 && chunks > 1 ? 1 : 0;
        const bool seed_workers = warm_start && seed_chunks;
        NativeChunkEngine warm(*config);
        if (seed_workers) {
            auto warm_begin = q::ticks();
            warm.encode(input, chunk_rows);
            frames[0] = std::move(warm.frame);
            counters.cycles += q::ticks() - warm_begin;
        }
        q::parallel(chunks - seed_chunks, threads, counters, [&](size_t first, size_t end, q::Stats&) {
            if (first == end) return;
            NativeChunkEngine engine(*config);
            if (seed_workers) engine.inherit(warm);
            const size_t begin = !seed_workers && first == 0 ? 0 : first + seed_chunks;
            for (size_t i = begin; i < end + seed_chunks; ++i) {
                size_t start = i * chunk_rows;
                engine.encode(input + start * config->cols, std::min(chunk_rows, rows - start), i + 1);
                frames[i] = engine.frame;
            }
        });
        size_t bytes = 12;
        for (const auto& frame : frames) {
            require(frame.size() <= SIZE_MAX - bytes);
            bytes += frame.size();
        }
        auto* stream = static_cast<uint8_t*>(std::malloc(bytes));
        require(stream);
        std::memcpy(stream, config->zone_map ? "M2S\x05" : "M2S\x04", 4);
        uint32_t cols = uint32_t(config->cols);
        std::memcpy(stream + 4, &cols, 4);
        size_t offset = 8;
        for (const auto& frame : frames) {
            std::memcpy(stream + offset, frame.data(), frame.size());
            offset += frame.size();
        }
        std::memset(stream + offset, 0, 4);
        *output = stream;
        *length = bytes;
    }, true);
}

extern "C" int m2s_stream_decode_info(const uint8_t* data, size_t size,
                                      size_t* rows, size_t* cols) noexcept {
    try {
        q::Index index(data, size);
        *rows = index.rows;
        *cols = index.cols;
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_stream_decode_native(const uint8_t* data, size_t size,
                                        U* output, size_t expected_rows, size_t expected_cols,
                                        double* decode_s) noexcept {
    try {
        auto start = q::Clock::now();
        q::Index index(data, size);
        require(index.rows == expected_rows && index.cols == expected_cols);
        static thread_local DecodeWorkspace ws;
        for (const auto& chunk : index.chunks) {
            decode_chunk_into(chunk.data, chunk.size, index.cols, chunk.rows,
                              output + chunk.start_row * index.cols, chunk.zone_map, ws);
        }
        if (decode_s) *decode_s = std::chrono::duration<double>(q::Clock::now() - start).count();
        return 0;
    } catch (...) { return -1; }
}

extern "C" int m2s_decode_parallel(const q::Index* index, int threads,
                                   double* output, q::Stats* stats) noexcept {
    return q::timed(stats, [&](q::Stats& counters) {
        q::parallel_dynamic(index->chunks.size(), threads, counters, [&](auto next_batch, q::Stats& local) {
            DecodeWorkspace ws;
            size_t first = 0, end = 0;
            while (next_batch(first, end)) {
                for (size_t i = first; i < end; ++i) {
                    const auto& chunk = index->chunks[i];
                    auto* dest = reinterpret_cast<U*>(output) + chunk.start_row * index->cols;
                    decode_chunk_into(chunk.data, chunk.size, index->cols, chunk.rows, dest, chunk.zone_map, ws);
                    local.bytes_read += chunk.size;
                    local.cols_decoded += index->cols;
                }
            }
        });
    }, true);
}

template<class Columns>
int parallel_sum(const q::Index& index, const size_t* cols, size_t k, int threads,
                 double* output, q::Stats* stats) noexcept {
    return q::timed(stats, [&](q::Stats& counters) {
        q::check_columns(index, cols, k);
        std::vector<double> partials(index.chunks.size() * k);
        q::parallel_dynamic(index.chunks.size(), threads, counters, [&](auto next_batch, q::Stats& local) {
            if (!k) return;
            q::QueryWorkspace ws;
            size_t first = 0, end = 0;
            while (next_batch(first, end)) {
                for (size_t i = first; i < end; ++i) {
                    const auto& chunk = index.chunks[i];
                    Columns cache(chunk, index.cols, ws, local, true, k == 1);
                    for (size_t j = 0; j < k; ++j) {
                        const auto* values = cache.get(cols[j]);
                        double sum = 0;
                        for (size_t r = 0; r < chunk.rows; ++r) sum += values[r];
                        partials[i * k + j] = sum;
                    }
                }
            }
        });
        q::reduce(partials, k, output);
    }, true);
}

extern "C" int m2s_sum_parallel(const q::Index* index, const size_t* cols, size_t k, int threads,
                                double* output, q::Stats* stats) noexcept {
    return parallel_sum<q::CompressedColumns>(*index, cols, k, threads, output, stats);
}

extern "C" int m2s_raw_parallel_scan_sum(const q::Index* index, const size_t* cols, size_t k, int threads,
                                         int sum, double* output, q::Stats* stats) noexcept {
    if (sum) return parallel_sum<q::RawColumns>(*index, cols, k, threads, output, stats);
    return q::timed(stats, [&](q::Stats& counters) {
        q::check_columns(*index, cols, k);
        q::parallel_dynamic(index->chunks.size(), threads, counters, [&](auto next_batch, q::Stats& local) {
            if (!k) return;
            q::QueryWorkspace ws;
            size_t first = 0, end = 0;
            while (next_batch(first, end)) {
                for (size_t i = first; i < end; ++i) {
                    const auto& chunk = index->chunks[i];
                    q::RawColumns cache(chunk, index->cols, ws, local, true, k == 1);
                    for (size_t j = 0; j < k; ++j)
                        std::memcpy(output + j * index->rows + chunk.start_row, cache.get(cols[j]), chunk.rows * 8);
                }
            }
        });
    }, true);
}

extern "C" double m2s_tsc_ghz() noexcept {
    q::Stats stats;
    q::Timer timer;
    std::this_thread::sleep_for(std::chrono::milliseconds(100));
    timer.finish(stats);
    return stats.cycles / stats.wall_s / 1e9;
}
