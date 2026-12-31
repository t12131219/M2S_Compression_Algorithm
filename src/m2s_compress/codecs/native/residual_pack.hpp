#pragma once
#include "bit_stream.hpp"
#include <array>
#include <dlfcn.h>

namespace m2s {
constexpr size_t residual_block = 128;
constexpr U residual_sign = U(1) << 63;

struct ResidualBounds {
    I low = std::numeric_limits<I>::max(), high = std::numeric_limits<I>::min();
    void add(I word) {
        low = std::min(low, word);
        high = std::max(high, word);
    }
    unsigned bit_width() const { return width(U(high) - U(low)); }
    size_t cost(size_t count) const { return 71 + count * bit_width(); }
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

inline void pack_residuals(BitWriter& out, const std::vector<I>& residuals, bool modular,
                           size_t trailing_bits = 0, bool allow_zstd_residual = true) {
    const size_t n = residuals.size();
    ResidualPlan plan(residuals.data(), n, modular);
    unsigned mode = plan.best();
    if (allow_zstd_residual && n >= 64 && (modular || plan.costs[mode] > 6 * n) && residual_zstd()) {
        const auto& api = residual_zstd();
        auto& ctx = residual_zstd_contexts().encoder;
        if (!ctx) ctx = api.create_c();
        if (ctx) {
            std::vector<U> words(n);
            std::vector<uint8_t> shuffled, compressed, best;
            unsigned best_mode = 0, best_lanes = 0;
            size_t best_bytes = (plan.costs[mode] + trailing_bits + 7) / 8;
            for (unsigned candidate = 3; candidate <= (modular ? 4u : 3u); ++candidate) {
                U previous = 0, max_zigzag = 0;
                for (size_t i = 0; i < n; ++i) {
                    U word = U(residuals[i]);
                    U raw = modular ? unzigzag(word ^ residual_sign) : word;
                    words[i] = candidate == 4 ? zigzag(raw - previous) : zigzag(raw);
                    max_zigzag |= words[i];
                    previous = raw;
                }
                unsigned bits_needed = width(max_zigzag);
                unsigned lanes = bits_needed <= 8 ? 1 : bits_needed <= 16 ? 2 : bits_needed <= 32 ? 4 : 8;
                shuffled.resize(n * lanes);
                compressed.resize(api.bound(n * lanes));
                for (unsigned lane = 0; lane < lanes; ++lane)
                    for (size_t i = 0; i < n; ++i)
                        shuffled[lane * n + i] = uint8_t(words[i] >> (8 * lane));
                size_t size = api.compress(ctx, compressed.data(), compressed.size(),
                                           shuffled.data(), shuffled.size(), 3);
                size_t bytes = size + 9 + (trailing_bits + 7) / 8;
                if (!api.is_error(size) && bytes < best_bytes) {
                    best.assign(compressed.begin(), compressed.begin() + size);
                    best_bytes = bytes;
                    best_mode = candidate;
                    best_lanes = lanes;
                }
            }
            if (best_mode) {
                out.put(best_mode, 8);
                out.put(best_lanes, 8);
                out.put(best.size(), 64);
                out.put_bytes(best.data(), best.size());
                return;
            }
        }
    }

    out.data.reserve(out.data.size() + (plan.costs[mode] + trailing_bits + 7) / 8 + 16);
    out.put(mode, 8);
    U previous = 0;
    size_t block_size = mode ? residual_block : n;
    for (size_t offset = 0; offset < n; offset += block_size) {
        size_t block = offset / block_size;
        const auto& bounds = mode == 0 ? plan.whole : mode == 1 ? plan.blocks[block] : plan.deltas[block];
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

inline std::vector<I> unpack_residuals(BitReader& in, size_t n, bool modular) {
    unsigned mode = in.get(8);
    require(mode <= (modular ? 4 : 3));
    if (mode == 0) return unpack_for(in, n);
    std::vector<I> result(n);
    if (mode >= 3) {
        const auto& api = residual_zstd();
        require(bool(api));
        unsigned lanes = in.get(8);
        require(lanes == 1 || lanes == 2 || lanes == 4 || lanes == 8);
        size_t size = in.get(64);
        require(size && size <= in.remaining_bytes() && n <= SIZE_MAX / lanes);
        std::vector<uint8_t> compressed(size), shuffled(n * lanes);
        in.get_bytes(compressed.data(), size);
        auto& ctx = residual_zstd_contexts().decoder;
        if (!ctx) ctx = api.create_d();
        require(ctx && api.decompress(ctx, shuffled.data(), shuffled.size(), compressed.data(), size) == shuffled.size());
        U previous = 0;
        for (size_t i = 0; i < n; ++i) {
            U word = 0;
            for (unsigned lane = 0; lane < lanes; ++lane)
                word |= U(shuffled[lane * n + i]) << (8 * lane);
            if (mode == 4) {
                previous += unzigzag(word);
                word = zigzag(previous);
            }
            result[i] = signed_word(modular ? word ^ residual_sign : unzigzag(word));
        }
        return result;
    }
    U previous = 0;
    for (size_t offset = 0; offset < n; offset += residual_block) {
        U base = in.get(64);
        unsigned w = in.get(7);
        require(w <= 64);
        in.get_words(std::min(n - offset, residual_block), w, [&](size_t i, U packed) {
            U word = base + packed;
            if (mode == 2) {
                previous += unzigzag(word ^ residual_sign);
                word = modular ? zigzag(previous) ^ residual_sign : previous;
            }
            result[offset + i] = signed_word(word);
        });
    }
    return result;
}
}
