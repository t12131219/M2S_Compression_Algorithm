#pragma once

#include "alp_official_wrapper.hpp"
#include "const_rle.hpp"
#include "elf.hpp"
#include "fpzip_wrapper.hpp"
#include "native_router.hpp"
#include "upstream_xor_wrappers.hpp"
#include <chrono>
#include <memory>
#include <unordered_set>

namespace m2s {
struct Lz4Api {
    void* library = dlopen("liblz4.so.1", RTLD_NOW | RTLD_LOCAL);
    template<class T> T load(const char* symbol) const {
        return library ? reinterpret_cast<T>(dlsym(library, symbol)) : nullptr;
    }
    int (*compress)(const char*, char*, int, int) = load<decltype(compress)>("LZ4_compress_default");
    int (*decompress)(const char*, char*, int, int) = load<decltype(decompress)>("LZ4_decompress_safe");
    int (*bound)(int) = load<decltype(bound)>("LZ4_compressBound");
    size_t (*create_frame)(void**, unsigned) = load<decltype(create_frame)>("LZ4F_createDecompressionContext");
    size_t (*free_frame)(void*) = load<decltype(free_frame)>("LZ4F_freeDecompressionContext");
    size_t (*frame_decode)(void*, void*, size_t*, const void*, size_t*, const void*)
        = load<decltype(frame_decode)>("LZ4F_decompress");
    unsigned (*frame_error)(size_t) = load<decltype(frame_error)>("LZ4F_isError");
};

inline const Lz4Api& lz4_api() {
    static const Lz4Api api;
    return api;
}

inline void decode_lz4_frame(const uint8_t* data, size_t size, uint8_t* out, size_t bytes) {
    const auto& api = lz4_api();
    require(api.create_frame && api.free_frame && api.frame_decode && api.frame_error);
    void* raw = nullptr;
    size_t status = api.create_frame(&raw, 100);
    std::unique_ptr<void, decltype(api.free_frame)> context(raw, api.free_frame);
    require(!api.frame_error(status));
    size_t read = size, written = bytes;
    status = api.frame_decode(raw, out, &written, data, &read, nullptr);
    require(status == 0 && written == bytes && read == size);
}

inline bool is_lz4(unsigned tag) { return tag == 8 || tag == 10; }
inline bool is_shuffled(unsigned tag) { return tag >= 9; }
inline void encode_root(BitWriter& out, unsigned tag, const U* words, size_t n,
                        std::vector<uint8_t>& scratch, official::AlpColumnCache* alp_cache = nullptr) {
    switch (tag) {
    case 0: return upstream_xor::encode<upstream_xor::Gorilla>(out, words, n);
    case 1: return upstream_xor::encode<upstream_xor::Chimp>(out, words, n);
    case 2: return upstream_xor::encode<upstream_xor::Chimp128>(out, words, n);
    case 3: return upstream_xor::encode<upstream_xor::Patas>(out, words, n);
    case 4: return elf_encode(out, words, n);
    case 5: return alp_cache ? official::encode_stateful(out, words, n, *alp_cache)
                             : official::encode(out, words, n);
    case 6: return fpzip::fpzip_encode(out, words, n);
    }
    const auto* input = reinterpret_cast<const uint8_t*>(words);
    size_t bytes = 8 * n;
    if (is_shuffled(tag)) {
        scratch.resize(bytes);
        if (tag == 11) {
            U previous = 0;
            for (size_t i = 0; i < n; ++i) {
                U next = ordered(words[i]), delta = next - previous;
                for (unsigned lane = 0; lane < 8; ++lane)
                    scratch[lane * n + i] = uint8_t(delta >> (lane * 8));
                previous = next;
            }
        } else {
            for (unsigned lane = 0; lane < 8; ++lane)
                for (size_t i = 0; i < n; ++i)
                    scratch[lane * n + i] = input[i * 8 + lane];
        }
        input = scratch.data();
    }
    if (is_lz4(tag)) {
        const auto& api = lz4_api();
        require(api.compress && api.bound && bytes <= INT32_MAX);
        int capacity = api.bound(int(bytes));
        require(capacity > 0);
        // One mode byte documents an LZ4 block whose raw size is rows * 8.
        out.data.resize(1 + size_t(capacity));
        out.data[0] = 0;
        int size = api.compress(reinterpret_cast<const char*>(input),
                                reinterpret_cast<char*>(out.data.data() + 1), int(bytes), capacity);
        require(size > 0);
        out.data.resize(1 + size_t(size));
        return;
    }
    const auto& api = residual_zstd();
    require(bool(api));
    auto& context = residual_zstd_contexts().encoder;
    if (!context) context = api.create_c();
    require(context != nullptr);
    out.data.resize(api.bound(bytes));
    size_t size = api.compress(context, out.data.data(), out.data.size(), input, bytes, 3);
    require(!api.is_error(size));
    out.data.resize(size);
}

inline void decode_root(unsigned tag, unsigned flags, const uint8_t* input, size_t size,
                        U* words, size_t n, std::vector<uint8_t>& scratch) {
    if (tag == 12) return const_rle_decode(input, size, words, n);
    if (tag == 6) return fpzip::fpzip_decode(input, size, words, n);
    if (tag < 6) {
        BitReader in(input, size);
        switch (tag) {
        case 0: upstream_xor::decode<upstream_xor::Gorilla>(in, words, n); break;
        case 1: upstream_xor::decode<upstream_xor::Chimp>(in, words, n); break;
        case 2: upstream_xor::decode<upstream_xor::Chimp128>(in, words, n); break;
        case 3: upstream_xor::decode<upstream_xor::Patas>(in, words, n); break;
        case 4: elf_decode(in, words, n); break;
        case 5: official::decode(in, words, n); break;
        }
        in.finish();
        return;
    }
    size_t bytes = n * 8;
    auto* dest = reinterpret_cast<uint8_t*>(words);
    if (is_shuffled(tag)) {
        scratch.resize(bytes);
        dest = scratch.data();
    }
    if (is_lz4(tag)) {
        if (flags == 0) decode_lz4_frame(input, size, dest, bytes);
        else {
            const auto& api = lz4_api();
            require(api.decompress && size > 1 && input[0] == 0 && size - 1 <= INT32_MAX && bytes <= INT32_MAX);
            require(api.decompress(reinterpret_cast<const char*>(input + 1),
                                   reinterpret_cast<char*>(dest), int(size - 1), int(bytes)) == int(bytes));
        }
    } else {
        const auto& api = residual_zstd();
        require(bool(api));
        auto& context = residual_zstd_contexts().decoder;
        if (!context) context = api.create_d();
        require(context && api.decompress(context, dest, bytes, input, size) == bytes);
    }
    if (is_shuffled(tag)) {
        unshuffle8(scratch.data(), words, n);
        if (tag == 11) {
            U previous = 0;
            for (size_t i = 0; i < n; ++i) {
                previous += words[i];
                words[i] = unordered(previous);
            }
        }
    }
}

struct DirectoryEntry {
    uint8_t tag, flags;
    uint16_t reserved;
    int32_t parent;
    uint32_t offset, length;
};
static_assert(sizeof(DirectoryEntry) == 16 && offsetof(DirectoryEntry, offset) == 8);

struct ZoneEntry { float min_lo, max_hi; };
static_assert(sizeof(ZoneEntry) == 8);

inline size_t directory_size(size_t cols, bool zone_map) {
    return cols * (sizeof(DirectoryEntry) + (zone_map ? sizeof(ZoneEntry) : 0));
}

inline ZoneEntry make_zone(const U* words, size_t rows) {
    double min = INFINITY, max = -INFINITY;
    bool finite = false, negative_inf = false, positive_inf = false;
    for (size_t r = 0; r < rows; ++r) {
        const double v = value(words[r]);
        if (std::isnan(v)) return {NAN, NAN};
        if (std::isfinite(v)) {
            min = std::min(min, v);
            max = std::max(max, v);
            finite = true;
        } else {
            negative_inf |= v < 0;
            positive_inf |= v > 0;
        }
    }
    if (!finite) return {NAN, NAN};
    // Infinities satisfy ordered predicates and must also be enclosed.
    if (negative_inf) min = -INFINITY;
    if (positive_inf) max = INFINITY;
    float lo = float(min), hi = float(max);
    if (double(lo) > min) lo = std::nextafterf(lo, -INFINITY);
    if (double(hi) < max) hi = std::nextafterf(hi, INFINITY);
    return {lo, hi};
}

inline DirectoryEntry validate_entry(DirectoryEntry entry, size_t cols, size_t payload_bytes) {
    require(!entry.reserved && entry.offset <= payload_bytes && entry.length <= payload_bytes - entry.offset);
    if (entry.parent == -1)
        require(entry.tag <= 12 && (entry.flags == 0 || (entry.flags == 1 && is_lz4(entry.tag))));
    else
        require(entry.parent >= 0 && size_t(entry.parent) < cols && !entry.flags &&
                (entry.tag == 1 || entry.tag == 2));
    return entry;
}

inline void decode_entry(DirectoryEntry entry, const uint8_t* input, const U* anchor,
                         U* out, size_t rows, ResidualDecodeScratch& scratch,
                         AnchorDecodeEntry* anchor_cache = nullptr, uint32_t anchor_epoch = 1) {
    if (entry.parent == -1) return decode_root(entry.tag, entry.flags, input, entry.length, out, rows, scratch.root_scratch);
    BitReader in(input, entry.length);
    if (entry.tag == 1) mv_a_decode_with_scratch(in, anchor, out, rows, scratch, anchor_cache, anchor_epoch);
    else mv_b_decode_with_scratch(in, anchor, out, rows, scratch);
    in.finish();
}

inline void decode_entry(DirectoryEntry entry, const uint8_t* input, const U* anchor,
                         U* out, size_t rows, std::vector<uint8_t>& scratch) {
    if (entry.parent == -1) return decode_root(entry.tag, entry.flags, input, entry.length, out, rows, scratch);
    ResidualDecodeScratch local;
    BitReader in(input, entry.length);
    if (entry.tag == 1) mv_a_decode_with_scratch(in, anchor, out, rows, local);
    else mv_b_decode_with_scratch(in, anchor, out, rows, local);
    in.finish();
}

struct ChunkFrame {
    const uint8_t* data;
    size_t cols, rows, payload_start, payload_bytes;

    ChunkFrame(const uint8_t* data, size_t size, size_t cols, bool zone_map = false)
        : data(data), cols(cols) {
        require(size >= 8 && cols < (1u << 31) && directory_size(cols, zone_map) <= size - 8);
        uint32_t header[2];
        std::memcpy(header, data, sizeof(header));
        rows = header[0];
        payload_bytes = header[1];
        payload_start = 8 + directory_size(cols, zone_map);
        require(rows && payload_bytes == size - payload_start);
    }
    DirectoryEntry entry(size_t j) const {
        require(j < cols);
        DirectoryEntry entry;
        std::memcpy(&entry, data + 8 + j * sizeof(entry), sizeof(entry));
        return validate_entry(entry, cols, payload_bytes);
    }
    void decode(DirectoryEntry entry, const U* anchor, U* out, ResidualDecodeScratch& scratch,
                AnchorDecodeEntry* anchor_cache = nullptr, uint32_t anchor_epoch = 1) const {
        decode_entry(entry, data + payload_start + entry.offset, anchor, out, rows,
                     scratch, anchor_cache, anchor_epoch);
    }
    void decode(DirectoryEntry entry, const U* anchor, U* out, std::vector<uint8_t>& scratch) const {
        decode_entry(entry, data + payload_start + entry.offset, anchor, out, rows, scratch);
    }
};

struct EngineConfig {
    size_t cols;
    double bandwidth, threshold, delta;
    int depth, fixed_tag, mv, fallback, routing, static_graph, path_a_only, const_rle, e2e, mode, cache, mv_bypass, zone_map, reuse_forest = 1, top_k = 16;
};
struct EngineStats {
    double sketch_s, mv_s, route_s, encode_s, mv_edge_activation_ratio;
    double graph_s, fit_s, pack_s;
    uint64_t counts[15], forest_reused_chunks, forest_rebuilt_chunks;
    int mv_bypassed;
};

inline void transpose_words(const U* input, U* output, size_t rows, size_t cols) {
    size_t row = 0;
    for (; row + 4 <= rows; row += 4) {
        size_t col = 0;
        for (; col + 4 <= cols; col += 4) {
            __m256i a = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(input + row * cols + col));
            __m256i b = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(input + (row + 1) * cols + col));
            __m256i c = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(input + (row + 2) * cols + col));
            __m256i d = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(input + (row + 3) * cols + col));
            __m256i ab0 = _mm256_unpacklo_epi64(a, b), ab1 = _mm256_unpackhi_epi64(a, b);
            __m256i cd0 = _mm256_unpacklo_epi64(c, d), cd1 = _mm256_unpackhi_epi64(c, d);
            auto* dest = output + col * rows + row;
            _mm256_storeu_si256(reinterpret_cast<__m256i*>(dest), _mm256_permute2x128_si256(ab0, cd0, 0x20));
            _mm256_storeu_si256(reinterpret_cast<__m256i*>(dest + rows), _mm256_permute2x128_si256(ab1, cd1, 0x20));
            _mm256_storeu_si256(reinterpret_cast<__m256i*>(dest + 2 * rows), _mm256_permute2x128_si256(ab0, cd0, 0x31));
            _mm256_storeu_si256(reinterpret_cast<__m256i*>(dest + 3 * rows), _mm256_permute2x128_si256(ab1, cd1, 0x31));
        }
        for (; col < cols; ++col)
            for (size_t i = row; i < row + 4; ++i) output[col * rows + i] = input[i * cols + col];
    }
    for (; row < rows; ++row)
        for (size_t col = 0; col < cols; ++col) output[col * rows + row] = input[row * cols + col];
}

struct ChunkModeCost {
    using Features = std::array<double, feature_count>;
    double size_ratio = 0, cpu_us_per_byte = 0, bandwidth = 0;
    size_t observations = 0, last_chunk = 0;
    Features last_mean_features{};

    double drift(const Features& features) const {
        double distance = 0;
        for (size_t k = 0; k < features.size(); ++k)
            distance += std::abs(features[k] - last_mean_features[k]);
        return distance;
    }

    void observe(size_t chunk, double live_bandwidth, const Features& features,
                 size_t raw, size_t compressed, double seconds) {
        double beta = !observations ? 1. : drift(features) > .25 ? .75 : .35;
        size_ratio += beta * (double(compressed) / raw - size_ratio);
        cpu_us_per_byte += beta * (seconds * 1e6 / raw - cpu_us_per_byte);
        ++observations;
        last_chunk = chunk;
        last_mean_features = features;
        bandwidth = live_bandwidth;
    }

    double cost(double live_bandwidth) const {
        return size_ratio + (live_bandwidth / 8.) * cpu_us_per_byte;
    }
};

struct NativeChunkEngine {
    using Clock = std::chrono::steady_clock;
    static double elapsed(Clock::time_point start) {
        return std::chrono::duration<double>(Clock::now() - start).count();
    }
    EngineConfig config;
    NativeRouter router;
    EngineStats stats{};
    ChunkModeCost mv_mode, bypass_mode;
    ChunkModeCost::Features graph_mean{};
    size_t last_graph_chunk = 0;
    std::vector<U> transposed;
    std::vector<double> features;
    std::vector<int32_t> parents, previous;
    std::vector<int8_t> cached_exps;
    std::vector<AnchorScaleCache> scaled;
    std::vector<official::AlpColumnCache> alp_cache;
    std::vector<uint8_t> frame, scratch;
    BitWriter col_out;
    ResidualEncodeScratch encode_scratch;
    GraphWorkspace graph_ws;
    explicit NativeChunkEngine(EngineConfig config)
        : config(config), router(config.bandwidth, config.e2e, config.mode, config.cache) {
        require(config.cols < (1u << 31) && config.fixed_tag >= 0 && config.fixed_tag < 12 && config.depth >= 0);
        router.set_bandwidth_mbps(config.bandwidth);
        router.reset(config.cols);
        alp_cache.resize(config.cols);
    }
    bool should_bypass(const ChunkModeCost::Features& mean) const {
        const double bandwidth = router.bandwidth;
        if (!mv_mode.observations) return false;
        if (!bypass_mode.observations)
            return bandwidth >= 20. || mv_mode.cpu_us_per_byte * (bandwidth / 8.) > .02;
        bool bypass = bypass_mode.cost(bandwidth) < mv_mode.cost(bandwidth);
        const auto& alternate = bypass ? mv_mode : bypass_mode;
        size_t age = router.chunk - alternate.last_chunk;
        double ratio = bandwidth / alternate.bandwidth;
        bool bandwidth_shift = bypass ? ratio < .5 : ratio > 2.;
        if (age >= 12 && (bandwidth_shift || alternate.drift(mean) > .15 || age >= 24))
            return !bypass;
        return bypass;
    }
    void reset() {
        mv_mode = bypass_mode = {};
        previous.clear();
        last_graph_chunk = 0;
        stats = {};
        router = NativeRouter(router.bandwidth, config.e2e, config.mode, config.cache);
        router.reset(config.cols);
        alp_cache.assign(config.cols, official::AlpColumnCache{});
    }
    void inherit(const NativeChunkEngine& warm) {
        router = warm.router;
        previous = warm.previous;
        graph_mean = warm.graph_mean;
        last_graph_chunk = warm.last_graph_chunk;
        mv_mode = warm.mv_mode;
        bypass_mode = warm.bypass_mode;
        alp_cache = warm.alp_cache;
    }
    void encode(const double* input, size_t rows, size_t chunk_index = 0) {
        size_t cols = config.cols;
        require(rows && rows <= UINT32_MAX && (!cols || rows <= SIZE_MAX / 8 / cols));
        stats = {};
        ++router.chunk;
        if (!chunk_index) chunk_index = router.chunk;
        auto start = Clock::now();
        transposed.resize(cols * rows);
        transpose_words(reinterpret_cast<const U*>(input), transposed.data(), rows, cols);
        bool frozen = config.static_graph && config.reuse_forest == 1 && !previous.empty();
        bool gated = config.mv && config.mv_bypass && config.e2e && cols >= 2;
        if (gated || config.routing || (config.mv && (!frozen || !config.path_a_only))) {
            features.resize(cols * feature_count);
            extract_chunk_features_transposed(transposed.data(), rows, cols, features.data());
        }
        stats.sketch_s = elapsed(start);
        start = Clock::now();
        parents.assign(cols, -1);
        cached_exps.assign(cols, int8_t(-1));
        ChunkModeCost::Features mean{};
        const bool reuse_forest = config.reuse_forest == 1 && config.mv && cols >= 32 && !frozen;
        if (gated || reuse_forest) {
            for (size_t k = 0; k < mean.size(); ++k) {
                for (size_t j = 0; j < cols; ++j) mean[k] += features[k * cols + j];
                mean[k] /= cols;
            }
            if (gated) stats.mv_bypassed = should_bypass(mean);
        }
        const bool zstd_residual = !router.e2e || router.bandwidth <= 50.;
        if (!stats.mv_bypassed && frozen) {
            parents = previous;
            stats.forest_reused_chunks = 1;
        }
        else if (config.mv && !stats.mv_bypassed) {
            auto graph_start = Clock::now();
            static constexpr std::array<double, feature_count> norm_scale{1., 15., 1., 1., 64., 8.};
            double drift = 0;
            if (reuse_forest)
                for (size_t k = 0; k < mean.size(); ++k)
                    drift += std::abs(mean[k] - graph_mean[k]) / norm_scale[k];
            const bool verify = reuse_forest && last_graph_chunk && last_graph_chunk + 1 == chunk_index &&
                                chunk_index % 8 != 1 && drift < .12;
            bool reused = false;
            build_corr_forest_transposed(transposed.data(), rows, cols, config.threshold, config.delta, config.fallback,
                                         !config.reuse_forest || previous.empty() ? nullptr : previous.data(),
                                         features.data(), parents.data(), config.depth, zstd_residual, verify,
                                         config.top_k, &reused, graph_ws, cached_exps.data());
            stats.forest_reused_chunks = reused;
            stats.forest_rebuilt_chunks = !reused;
            if (!reused) graph_mean = mean;
            last_graph_chunk = chunk_index;
            stats.graph_s = elapsed(graph_start);
        }
        ResidualTiming timing;
        if (config.mv && !stats.mv_bypassed) {
            if (scaled.size() != cols) scaled.resize(cols);
            for (auto& entry : scaled) entry.invalidate();
        }
        stats.mv_s = elapsed(start);

        start = Clock::now();
        size_t payload_start = 8 + directory_size(cols, config.zone_map);
        frame.resize(payload_start);
        stats.encode_s += elapsed(start);
        size_t edges = 0;
        for (size_t j = 0; j < cols; ++j) {
            col_out.reset();
            const U* words = transposed.data() + j * rows;
            int32_t parent = parents[j];
            bool path_a = parent >= 0 && ((frozen && config.path_a_only) ||
                                         std::min(features[j], features[parent]) >= .85);
            if (config.path_a_only && !path_a) parent = parents[j] = -1;
            uint8_t tag, flags = 0;
            size_t counter;
            if (parent >= 0) {
                start = Clock::now();
                const U* anchor = transposed.data() + size_t(parent) * rows;
                if (path_a) mv_a_encode(col_out, anchor, words, rows, zstd_residual,
                                        &scaled[parent], &scaled[j], &timing, &encode_scratch,
                                        cached_exps[parent], cached_exps[j]);
                else mv_b_encode(col_out, anchor, words, rows, zstd_residual, &timing, &encode_scratch);
                tag = path_a ? 1 : 2;
                counter = 12 + tag;
                ++edges;
                stats.mv_s += elapsed(start);
            } else {
                start = Clock::now();
                int status = config.const_rle ? try_const_rle_into(words, rows, col_out.data) : 1;
                require(status >= 0);
                if (status == 0) {
                    tag = counter = 12;
                    stats.encode_s += elapsed(start);
                } else {
                    tag = config.fixed_tag;
                    NativeRouter::Features f{};
                    NativeRouter::Selection selection{};
                    stats.encode_s += elapsed(start);
                    if (config.routing) {
                        start = Clock::now();
                        for (size_t k = 0; k < f.size(); ++k) f[k] = features[k * cols + j];
                        selection = router.select(f, j);
                        tag = NativeRouter::tags[selection.arm];
                        stats.route_s += elapsed(start);
                    }
                    start = Clock::now();
                    encode_root(col_out, tag, words, rows, scratch, &alp_cache[j]);
                    double seconds = elapsed(start);
                    stats.encode_s += seconds;
                    if (config.routing) {
                        start = Clock::now();
                        router.update(selection, f, j, seconds, col_out.data.size(), rows * 8);
                        stats.route_s += elapsed(start);
                    }
                    flags = is_lz4(tag);
                    counter = tag;
                }
            }
            start = Clock::now();
            if (config.zone_map) {
                ZoneEntry zone = make_zone(words, rows);
                auto* dest = frame.data() + 8 + cols * sizeof(DirectoryEntry) + j * sizeof(zone);
                std::memcpy(dest, &zone, sizeof(zone));
            }
            size_t offset = frame.size() - payload_start;
            require(col_out.data.size() <= UINT32_MAX - offset);
            DirectoryEntry entry{tag, flags, 0, parent, uint32_t(offset), uint32_t(col_out.data.size())};
            std::memcpy(frame.data() + 8 + j * sizeof(entry), &entry, sizeof(entry));
            frame.insert(frame.end(), col_out.data.begin(), col_out.data.end());
            ++stats.counts[counter];
            stats.encode_s += elapsed(start);
        }
        start = Clock::now();
        const uint32_t header[] = {uint32_t(rows), uint32_t(frame.size() - payload_start)};
        std::memcpy(frame.data(), header, sizeof(header));
        if (!stats.mv_bypassed) previous.swap(parents);
        stats.encode_s += elapsed(start);
        if (gated) {
            auto& selected = stats.mv_bypassed ? bypass_mode : mv_mode;
            selected.observe(router.chunk, router.bandwidth, mean, rows * cols * 8, frame.size(),
                             stats.sketch_s + stats.mv_s + stats.route_s + stats.encode_s);
        }
        stats.fit_s = timing.fit_s;
        stats.pack_s = timing.pack_s;
        stats.mv_edge_activation_ratio = double(edges) / std::max(size_t(1), cols ? cols - 1 : 0);
    }
};
}
