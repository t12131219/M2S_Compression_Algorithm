#pragma once
#include "bit_stream.hpp"
#include <array>
#include <dlfcn.h>
#include <immintrin.h>

namespace m2s {
constexpr size_t residual_block = 128;
constexpr U residual_sign = U(1) << 63;

inline void unshuffle8(const uint8_t* src, U* dst, size_t n) {
    auto* raw = reinterpret_cast<uint8_t*>(dst);
    const uint8_t* p0 = src;
    const uint8_t* p1 = src + n;
    const uint8_t* p2 = src + 2 * n;
    const uint8_t* p3 = src + 3 * n;
    const uint8_t* p4 = src + 4 * n;
    const uint8_t* p5 = src + 5 * n;
    const uint8_t* p6 = src + 6 * n;
    const uint8_t* p7 = src + 7 * n;
    size_t i = 0;
    for (; i + 16 <= n; i += 16) {
        __m128i b0 = _mm_loadu_si128(reinterpret_cast<const __m128i*>(p0 + i));
        __m128i b1 = _mm_loadu_si128(reinterpret_cast<const __m128i*>(p1 + i));
        __m128i b2 = _mm_loadu_si128(reinterpret_cast<const __m128i*>(p2 + i));
        __m128i b3 = _mm_loadu_si128(reinterpret_cast<const __m128i*>(p3 + i));
        __m128i b4 = _mm_loadu_si128(reinterpret_cast<const __m128i*>(p4 + i));
        __m128i b5 = _mm_loadu_si128(reinterpret_cast<const __m128i*>(p5 + i));
        __m128i b6 = _mm_loadu_si128(reinterpret_cast<const __m128i*>(p6 + i));
        __m128i b7 = _mm_loadu_si128(reinterpret_cast<const __m128i*>(p7 + i));

        __m128i w01_lo = _mm_unpacklo_epi8(b0, b1), w01_hi = _mm_unpackhi_epi8(b0, b1);
        __m128i w23_lo = _mm_unpacklo_epi8(b2, b3), w23_hi = _mm_unpackhi_epi8(b2, b3);
        __m128i w45_lo = _mm_unpacklo_epi8(b4, b5), w45_hi = _mm_unpackhi_epi8(b4, b5);
        __m128i w67_lo = _mm_unpacklo_epi8(b6, b7), w67_hi = _mm_unpackhi_epi8(b6, b7);

        __m128i d03_0 = _mm_unpacklo_epi16(w01_lo, w23_lo), d03_1 = _mm_unpackhi_epi16(w01_lo, w23_lo);
        __m128i d03_2 = _mm_unpacklo_epi16(w01_hi, w23_hi), d03_3 = _mm_unpackhi_epi16(w01_hi, w23_hi);
        __m128i d47_0 = _mm_unpacklo_epi16(w45_lo, w67_lo), d47_1 = _mm_unpackhi_epi16(w45_lo, w67_lo);
        __m128i d47_2 = _mm_unpacklo_epi16(w45_hi, w67_hi), d47_3 = _mm_unpackhi_epi16(w45_hi, w67_hi);

        uint8_t* out = raw + i * 8;
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + 0),   _mm_unpacklo_epi32(d03_0, d47_0));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + 16),  _mm_unpackhi_epi32(d03_0, d47_0));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + 32),  _mm_unpacklo_epi32(d03_1, d47_1));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + 48),  _mm_unpackhi_epi32(d03_1, d47_1));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + 64),  _mm_unpacklo_epi32(d03_2, d47_2));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + 80),  _mm_unpackhi_epi32(d03_2, d47_2));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + 96),  _mm_unpacklo_epi32(d03_3, d47_3));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + 112), _mm_unpackhi_epi32(d03_3, d47_3));
    }
    for (; i < n; ++i) {
        dst[i] = U(p0[i]) | (U(p1[i]) << 8) | (U(p2[i]) << 16) | (U(p3[i]) << 24) |
                 (U(p4[i]) << 32) | (U(p5[i]) << 40) | (U(p6[i]) << 48) | (U(p7[i]) << 56);
    }
}

struct ResidualDecodeScratch {
    std::vector<I> residuals;
    std::vector<Patch> patches;
    std::vector<uint8_t> shuffled;
    std::vector<uint8_t> root_scratch;
};

struct ResidualBounds {
    I low = std::numeric_limits<I>::max(), high = std::numeric_limits<I>::min();
    void add(I word) {
        low = std::min(low, word);
        high = std::max(high, word);
    }
    unsigned bit_width() const { return width(U(high) - U(low)); }
    size_t cost(size_t count) const { return 71 + count * bit_width(); }
};

struct ResidualEncodeScratch {
    std::vector<I> residuals;
    std::vector<Patch> patches;
    std::vector<ResidualBounds> blocks;
    std::vector<ResidualBounds> deltas;
    std::vector<U> words;
    std::vector<uint8_t> shuffled;
    std::vector<uint8_t> compressed;
    std::vector<uint8_t> best;
};

struct ResidualPlan {
    std::array<size_t, 3> costs{};
    ResidualBounds whole;
    std::vector<ResidualBounds> blocks, deltas;

    ResidualPlan(const I* residuals, size_t n, bool modular = false, bool store = true) {
        U previous = 0;
        for (size_t offset = 0; offset < n; offset += residual_block) {
            ResidualBounds block, delta;
            size_t count = std::min(residual_block, n - offset);
            for (size_t i = offset; i < offset + count; ++i) {
                I word = residuals[i];
                U raw = modular ? unzigzag(U(word) ^ residual_sign) : U(word);
                whole.add(word);
                block.add(word);
                delta.add(signed_word(zigzag(raw - previous) ^ residual_sign));
                previous = raw;
            }
            costs[1] += block.cost(count);
            costs[2] += delta.cost(count);
            if (store) {
                blocks.push_back(block);
                deltas.push_back(delta);
            }
        }
        costs[0] = whole.cost(n);
    }

    unsigned best() const {
        return unsigned(std::min_element(costs.begin(), costs.end()) - costs.begin());
    }
};

struct ResidualZstd {
    using Context = void*;
    void* library = dlopen("libzstd.so.1", RTLD_NOW | RTLD_LOCAL);
    Context (*create_c)() = load<decltype(create_c)>("ZSTD_createCCtx");
    Context (*create_d)() = load<decltype(create_d)>("ZSTD_createDCtx");
    size_t (*free_c)(Context) = load<decltype(free_c)>("ZSTD_freeCCtx");
    size_t (*free_d)(Context) = load<decltype(free_d)>("ZSTD_freeDCtx");
    size_t (*compress)(Context, void*, size_t, const void*, size_t, int)
        = load<decltype(compress)>("ZSTD_compressCCtx");
    size_t (*decompress)(Context, void*, size_t, const void*, size_t)
        = load<decltype(decompress)>("ZSTD_decompressDCtx");
    size_t (*bound)(size_t) = load<decltype(bound)>("ZSTD_compressBound");
    unsigned (*is_error)(size_t) = load<decltype(is_error)>("ZSTD_isError");

    template<class T> T load(const char* symbol) const {
        return library ? reinterpret_cast<T>(dlsym(library, symbol)) : nullptr;
    }
    explicit operator bool() const {
        return create_c && create_d && free_c && free_d && compress && decompress && bound && is_error;
    }
};

inline const ResidualZstd& residual_zstd() {
    static const ResidualZstd api;
    return api;
}

struct ResidualZstdContexts {
    void* encoder = nullptr;
    void* decoder = nullptr;
    ~ResidualZstdContexts() {
        const auto& api = residual_zstd();
        if (encoder) api.free_c(encoder);
        if (decoder) api.free_d(decoder);
    }
};

inline ResidualZstdContexts& residual_zstd_contexts() {
    thread_local ResidualZstdContexts contexts;
    return contexts;
}

inline double residual_sketch_entropy_bits(const U* words, size_t n, unsigned lanes, double& repeat_rate) {
    if (!n) {
        repeat_rate = 0.0;
        return 0.0;
    }
    constexpr size_t S = 64;
    const size_t count = std::min(n, S);
    U samples[S];
    size_t repeats = 0;
    for (size_t i = 0; i < count; ++i) {
        const size_t idx = i * (n / count) + (i * (n % count)) / count;
        samples[i] = words[idx];
        if (idx + 1 < n && words[idx] == words[idx + 1]) ++repeats;
    }
    repeat_rate = double(repeats) / double(std::max<size_t>(1, count));
    static const auto count_log = [] {
        std::array<double, S + 1> terms{};
        for (size_t i = 1; i < terms.size(); ++i) terms[i] = double(i) * std::log2(double(i));
        return terms;
    }();
    double bits = 0.0;
    for (unsigned lane = 0; lane < lanes; ++lane) {
        uint8_t hist[256]{};
        uint8_t seen[S];
        size_t distinct = 0;
        const unsigned shift = 8 * lane;
        for (size_t i = 0; i < count; ++i) {
            uint8_t b = uint8_t(samples[i] >> shift);
            if (!hist[b]++) seen[distinct++] = b;
        }
        double total = count_log[count];
        for (size_t i = 0; i < distinct; ++i) total -= count_log[hist[seen[i]]];
        bits += std::min(8.0, (total + 0.72 * double(distinct - 1)) / double(count));
    }
    return bits;
}

inline void pack_residuals_with_scratch(BitWriter& out, const I* residuals, size_t n, bool modular,
                                        ResidualEncodeScratch& scratch,
                                        size_t trailing_bits = 0, bool allow_zstd_residual = true) {
    std::array<size_t, 3> costs{};
    ResidualBounds whole;
    scratch.blocks.clear();
    scratch.deltas.clear();
    U prev_plan = 0;
    for (size_t offset = 0; offset < n; offset += residual_block) {
        ResidualBounds block, delta;
        size_t count = std::min(residual_block, n - offset);
        for (size_t i = offset; i < offset + count; ++i) {
            I word = residuals[i];
            U raw = modular ? unzigzag(U(word) ^ residual_sign) : U(word);
            whole.add(word);
            block.add(word);
            delta.add(signed_word(zigzag(raw - prev_plan) ^ residual_sign));
            prev_plan = raw;
        }
        costs[1] += block.cost(count);
        costs[2] += delta.cost(count);
        scratch.blocks.push_back(block);
        scratch.deltas.push_back(delta);
    }
    costs[0] = whole.cost(n);
    unsigned mode = unsigned(std::min_element(costs.begin(), costs.end()) - costs.begin());
    if (allow_zstd_residual && n >= 64 && (modular || costs[mode] > 6 * n) && residual_zstd()) {
        const auto& api = residual_zstd();
        auto& ctx = residual_zstd_contexts().encoder;
        if (!ctx) ctx = api.create_c();
        if (ctx) {
            scratch.words.resize(n);
            scratch.best.clear();
            unsigned best_mode = 0, best_lanes = 0;
            size_t best_bytes = (costs[mode] + trailing_bits + 7) / 8;
            for (unsigned candidate = 3; candidate <= (modular ? 4u : 3u); ++candidate) {
                U previous = 0, max_zigzag = 0;
                for (size_t i = 0; i < n; ++i) {
                    U word = U(residuals[i]);
                    U raw = modular ? unzigzag(word ^ residual_sign) : word;
                    scratch.words[i] = candidate == 4 ? zigzag(raw - previous) : zigzag(raw);
                    max_zigzag |= scratch.words[i];
                    previous = raw;
                }
                unsigned bits_needed = width(max_zigzag);
                unsigned lanes = bits_needed <= 8 ? 1 : bits_needed <= 16 ? 2 : bits_needed <= 32 ? 4 : 8;
                double repeat_rate = 0.0;
                double est_bits = residual_sketch_entropy_bits(scratch.words.data(), n, lanes, repeat_rate);
                double est_bytes = est_bits * double(n) / 8.0 + 9.0 + double((trailing_bits + 7) / 8);
                if (repeat_rate < 0.15 && est_bytes > double(best_bytes) * 1.35) continue;
                scratch.shuffled.resize(n * lanes);
                scratch.compressed.resize(api.bound(n * lanes));
                const U* wptr = scratch.words.data();
                uint8_t* shuf = scratch.shuffled.data();
                for (unsigned lane = 0; lane < lanes; ++lane) {
                    uint8_t* dst = shuf + lane * n;
                    const unsigned shift = 8 * lane;
                    for (size_t i = 0; i < n; ++i) dst[i] = uint8_t(wptr[i] >> shift);
                }
                size_t size = api.compress(ctx, scratch.compressed.data(), scratch.compressed.size(),
                                           shuf, scratch.shuffled.size(), 3);
                size_t bytes = size + 9 + (trailing_bits + 7) / 8;
                if (!api.is_error(size) && bytes < best_bytes) {
                    scratch.best.assign(scratch.compressed.begin(), scratch.compressed.begin() + size);
                    best_bytes = bytes;
                    best_mode = candidate;
                    best_lanes = lanes;
                }
            }
            if (best_mode) {
                out.put(best_mode, 8);
                out.put(best_lanes, 8);
                out.put(scratch.best.size(), 64);
                out.put_bytes(scratch.best.data(), scratch.best.size());
                return;
            }
        }
    }

    out.data.reserve(out.data.size() + (costs[mode] + trailing_bits + 7) / 8 + 16);
    out.put(mode, 8);
    U previous = 0;
    size_t block_size = mode ? residual_block : n;
    for (size_t offset = 0; offset < n; offset += block_size) {
        size_t block = offset / block_size;
        const auto& bounds = mode == 0 ? whole : mode == 1 ? scratch.blocks[block] : scratch.deltas[block];
        U base = U(bounds.low);
        unsigned w = bounds.bit_width();
        out.put(base, 64);
        out.put(w, 7);
        out.put_words(std::min(n - offset, block_size), w, [&](size_t i) {
            U word = U(residuals[offset + i]);
            if (mode == 2) {
                U raw = modular ? unzigzag(word ^ residual_sign) : word;
                word = zigzag(raw - previous) ^ residual_sign;
                previous = raw;
            }
            return word - base;
        });
    }
}

inline void pack_residuals(BitWriter& out, const std::vector<I>& residuals, bool modular,
                           size_t trailing_bits = 0, bool allow_zstd_residual = true) {
    ResidualEncodeScratch scratch;
    pack_residuals_with_scratch(out, residuals.data(), residuals.size(), modular,
                                scratch, trailing_bits, allow_zstd_residual);
}

inline void unpack_residuals_into(BitReader& in, size_t n, bool modular, ResidualDecodeScratch& scratch) {
    unsigned mode = in.get(8);
    require(mode <= (modular ? 4 : 3));
    if (mode == 0) {
        unpack_for_into(in, n, scratch.residuals);
        return;
    }
    scratch.residuals.resize(n);
    I* dest = scratch.residuals.data();
    if (mode >= 3) {
        const auto& api = residual_zstd();
        require(bool(api));
        unsigned lanes = in.get(8);
        require(lanes == 1 || lanes == 2 || lanes == 4 || lanes == 8);
        size_t size = in.get(64);
        require(size && size <= in.remaining_bytes() && n <= SIZE_MAX / lanes);
        const uint8_t* compressed = in.consume_bytes(size);
        scratch.shuffled.resize(n * lanes);
        uint8_t* shuf = scratch.shuffled.data();
        auto& ctx = residual_zstd_contexts().decoder;
        if (!ctx) ctx = api.create_d();
        require(ctx && api.decompress(ctx, shuf, scratch.shuffled.size(), compressed, size) == scratch.shuffled.size());
        auto decode_lane = [&](auto read_word) {
            if (mode == 4) {
                U previous = 0;
                for (size_t i = 0; i < n; ++i) {
                    previous += unzigzag(read_word(i));
                    U word = zigzag(previous);
                    dest[i] = signed_word(modular ? word ^ residual_sign : unzigzag(word));
                }
            } else if (modular) {
                for (size_t i = 0; i < n; ++i) dest[i] = signed_word(read_word(i) ^ residual_sign);
            } else {
                for (size_t i = 0; i < n; ++i) dest[i] = signed_word(unzigzag(read_word(i)));
            }
        };
        if (lanes == 1) {
            decode_lane([&](size_t i) { return U(shuf[i]); });
        } else if (lanes == 2) {
            const uint8_t *p0 = shuf, *p1 = shuf + n;
            decode_lane([&](size_t i) { return U(p0[i]) | (U(p1[i]) << 8); });
        } else if (lanes == 4) {
            const uint8_t *p0 = shuf, *p1 = shuf + n, *p2 = shuf + 2 * n, *p3 = shuf + 3 * n;
            decode_lane([&](size_t i) {
                return U(p0[i]) | (U(p1[i]) << 8) | (U(p2[i]) << 16) | (U(p3[i]) << 24);
            });
        } else {
            unshuffle8(shuf, reinterpret_cast<U*>(dest), n);
            if (mode == 4) {
                U previous = 0;
                for (size_t i = 0; i < n; ++i) {
                    previous += unzigzag(U(dest[i]));
                    U word = zigzag(previous);
                    dest[i] = signed_word(modular ? word ^ residual_sign : unzigzag(word));
                }
            } else if (modular) {
                for (size_t i = 0; i < n; ++i) dest[i] = signed_word(U(dest[i]) ^ residual_sign);
            } else {
                for (size_t i = 0; i < n; ++i) dest[i] = signed_word(unzigzag(U(dest[i])));
            }
        }
        return;
    }
    if (mode == 1) {
        for (size_t offset = 0; offset < n; offset += residual_block) {
            U base = in.get(64);
            unsigned w = in.get(7);
            require(w <= 64);
            I* out = dest + offset;
            in.get_words(std::min(n - offset, residual_block), w, [&](size_t i, U packed) {
                out[i] = signed_word(base + packed);
            });
        }
        return;
    }
    U previous = 0;
    for (size_t offset = 0; offset < n; offset += residual_block) {
        U base = in.get(64);
        unsigned w = in.get(7);
        require(w <= 64);
        I* out = dest + offset;
        if (modular) {
            in.get_words(std::min(n - offset, residual_block), w, [&](size_t i, U packed) {
                previous += unzigzag((base + packed) ^ residual_sign);
                out[i] = signed_word(zigzag(previous) ^ residual_sign);
            });
        } else {
            in.get_words(std::min(n - offset, residual_block), w, [&](size_t i, U packed) {
                previous += unzigzag((base + packed) ^ residual_sign);
                out[i] = signed_word(previous);
            });
        }
    }
}

inline std::vector<I> unpack_residuals(BitReader& in, size_t n, bool modular) {
    ResidualDecodeScratch scratch;
    unpack_residuals_into(in, n, modular, scratch);
    return std::move(scratch.residuals);
}
}
