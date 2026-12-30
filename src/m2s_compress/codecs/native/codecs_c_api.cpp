#include "alp_official_wrapper.hpp"
#include "upstream_xor_wrappers.hpp"
#include "elf.hpp"
#include "fast_sketch.hpp"
#include "fpzip_wrapper.hpp"
#include "mv_residual.hpp"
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

extern "C" void m2s_free(void* address) { std::free(address); }

extern "C" void m2s_extract_chunk_features(const double* chunk, size_t rows, size_t cols,
                                            double* features) {
    extract_chunk_features(chunk, rows, cols, features);
}

extern "C" int m2s_build_corr_forest(const double* chunk, size_t rows, size_t cols,
                                     double threshold, double delta, int fallback,
                                     const int32_t* previous, const double* features,
                                     int32_t* parents, int max_depth) noexcept {
    try {
        require(0 <= max_depth && max_depth <= 3);
        build_corr_forest(chunk, rows, cols, threshold, delta, fallback, previous, features, parents, max_depth);
        return 0;
    } catch (...) { return -1; }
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
        require(max_depth == 0 || max_depth == 2 || max_depth == 3);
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
