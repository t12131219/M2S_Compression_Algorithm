#pragma once
#include "bit_stream.hpp"
#include <alp.hpp>

namespace m2s::official {
namespace ffor = fastlanes::generated::ffor::fallback::scalar;
namespace unffor = fastlanes::generated::unffor::fallback::scalar;
using Decimal = alp::encoder<double>;
using RD = alp::rd_encoder<double>;
using State = alp::state<double>;
constexpr size_t vector_size = alp::config::VECTOR_SIZE;
constexpr auto max_exp = alp::Constants<double>::MAX_EXPONENT;
enum Mode : uint8_t { Raw, DecimalFOR, RightDictionary };

constexpr U sign_bit = U(1) << 63;
constexpr U infinity = 0x7ff0000000000000ULL;
constexpr size_t sample_stride = vector_size / alp::config::SAMPLES_PER_VECTOR;

inline bool decimal_candidate(U raw) {
    const U magnitude = raw & ~sign_bit;
    return raw == 0 || (magnitude >= (U(1) << 52) && magnitude < infinity);
}

// Keep the upstream sampler's magic-number rounding away from the int64 limit.
// Its checked conversion can otherwise accept the last double below 2^63.
// Testing net powers with a small margin also covers rounding from a factor.
inline double sample_value(U raw) {
    const U magnitude_bits = raw & ~sign_bit;
    if (!decimal_candidate(raw)) return 0.;
    const double magnitude = value(magnitude_bits);
    if (magnitude > 0x1p52) return 0.;
    for (unsigned e = 4; e <= max_exp; ++e) {
        const double scaled = magnitude * alp::Constants<double>::EXP_ARR[e];
        if (scaled >= 0x1p63 * (1. - 0x1p-48) &&
            scaled <= 0x1p63 * (1. + 0x1p-48)) return 0.;
    }
    return value(raw);
}

inline bool encode_decimal(BitWriter& out, const U* input, size_t count, State& state,
                           bool reuse_pair = false, bool limit_exceptions = false,
                           size_t max_exceptions = SIZE_MAX, uint16_t* out_exceptions = nullptr,
                           uint8_t max_bit_width = 64) {
    alignas(32) double values[vector_size];
    const U padding = input[count - 1];
    if (!reuse_pair) {
        if (state.k_combinations > 1) {
            for (size_t i = 0; i < vector_size; i += sample_stride) {
                values[i] = sample_value(i < count ? input[i] : padding);
            }
            Decimal::find_best_exponent_factor_from_combinations(
                state.best_k_combinations, state.k_combinations, values, vector_size, state.fac, state.exp);
        } else {
            state.exp = state.best_k_combinations.front().first;
            state.fac = state.best_k_combinations.front().second;
        }
        // High common exponents can win upstream ties; ensure the NET scaled value
        // |v| * 10^e * 10^-f fits safely inside fast_double_round's 2^51 exact range.
        double magnitudes[alp::config::SAMPLES_PER_VECTOR];
        for (size_t i = 0; i < alp::config::SAMPLES_PER_VECTOR; ++i) {
            const U raw = input[std::min(i * sample_stride, count - 1)] & ~sign_bit;
            magnitudes[i] = raw < infinity ? value(raw) : 0.;
        }
        auto* median = magnitudes + alp::config::SAMPLES_PER_VECTOR / 2;
        std::nth_element(magnitudes, median, std::end(magnitudes));
        while (state.exp > state.fac &&
               (*median * alp::Constants<double>::EXP_ARR[state.exp] *
                alp::Constants<double>::FRAC_ARR[state.fac]) > 0x1p51) {
            --state.exp;
        }
    }
    // Check net-scaled magnitude |v| * 10^e * 10^-f <= 2^51 (and intermediate finite).
    // Note: upstream ALP decode_value / RD rely on the Makefile's -fwrapv and -fno-strict-aliasing.
    const double exp_scale = alp::Constants<double>::EXP_ARR[state.exp];
    const double fac_scale = alp::Constants<double>::FRAC_ARR[state.fac];
    const auto regular = [exp_scale, fac_scale](U raw) {
        if (!decimal_candidate(raw)) return false;
        const double mag = value(raw & ~sign_bit);
        const double intermediate = mag * exp_scale;
        return std::isfinite(intermediate) && (intermediate * fac_scale) <= 0x1p51;
    };
    size_t first = 0;
    while (first < count && !regular(input[first])) ++first;
    const double replacement = first < count ? value(input[first]) : 0.;
    uint16_t special[vector_size], special_count = 0;
    for (size_t i = 0; i < count; ++i) {
        if (regular(input[i])) values[i] = value(input[i]);
        else {
            special[special_count++] = i;
            values[i] = replacement;
        }
    }
    std::fill(values + count, values + vector_size, values[count - 1]);

    alignas(32) I integers[vector_size];
    alignas(32) U unsigned_integers[vector_size], packed[vector_size];
    alignas(32) double exceptions[vector_size];
    uint16_t positions[vector_size], upstream_count;
    // The official second-level selection has already run on clean samples.
    // Pass its selected pair to the official vector encoder after sanitizing.
    Decimal::encode_simdized(values, exceptions, positions, &upstream_count,
                            integers, state.fac, state.exp);
    uint16_t merged[vector_size];
    size_t total = 0, a = 0, b = 0;
    while ((a < upstream_count && positions[a] < count) || b < special_count) {
        const auto upstream = a < upstream_count && positions[a] < count ? positions[a] : vector_size;
        const auto extra = b < special_count ? special[b] : vector_size;
        merged[total++] = std::min(upstream, extra);
        a += upstream <= extra;
        b += extra <= upstream;
    }

    if (limit_exceptions && (total * 100 > count * 15 || total > max_exceptions)) return false;
    Decimal::analyze_ffor(integers, state.bit_width, &state.for_base);
    if (reuse_pair && state.bit_width > max_bit_width) return false;
    const size_t packed_size = state.bit_width * vector_size / 8;
    if (packed_size + 14 + total * 10 >= count * sizeof(U)) return false;
    const U base = U(state.for_base);
    if (state.bit_width) {
        std::memcpy(unsigned_integers, integers, sizeof(integers));
        ffor::ffor(unsigned_integers, packed, state.bit_width, &base);
    }

    out.put(DecimalFOR, 8);
    out.put(state.exp, 8);
    out.put(state.fac, 8);
    out.put(state.bit_width, 8);
    out.put(base, 64);
    out.put(total, 16);
    out.put_bytes(packed, packed_size);
    out.put_bytes(merged, total * sizeof(uint16_t));
    for (size_t i = 0; i < total; ++i) out.put_bytes(input + merged[i], sizeof(U));
    if (out_exceptions) *out_exceptions = uint16_t(total);
    return true;
}

inline bool encode_rd(BitWriter& out, const U* input, size_t n, State& state) {
    alignas(32) double values[vector_size];
    std::memcpy(values, input, n * sizeof(U));
    for (size_t i = n; i < vector_size; ++i) std::memcpy(values + i, input + n - 1, sizeof(U));
    alignas(32) U right[vector_size], packed_right[vector_size];
    alignas(32) uint16_t left[vector_size], packed_left[vector_size];
    uint16_t exceptions[vector_size], positions[vector_size], count;
    RD::encode(values, exceptions, positions, &count, right, left, state);
    for (size_t i = 0; i < count; ++i) left[positions[i]] = 0;
    while (count && positions[count - 1] >= n) --count;
    const size_t right_size = state.right_bit_width * vector_size / 8;
    const size_t left_size = state.left_bit_width * vector_size / 8;
    if (right_size + left_size + 6 + state.actual_dictionary_size_bytes + count * 4 >= n * sizeof(U)) {
        return false;
    }
    ffor::ffor(right, packed_right, state.right_bit_width, &state.right_for_base);
    ffor::ffor(left, packed_left, state.left_bit_width, &state.left_for_base);

    out.put(RightDictionary, 8);
    out.put(state.right_bit_width, 8);
    out.put(state.left_bit_width, 8);
    out.put(state.actual_dictionary_size, 8);
    out.put(count, 16);
    out.put_bytes(state.left_parts_dict, state.actual_dictionary_size_bytes);
    out.put_bytes(packed_right, right_size);
    out.put_bytes(packed_left, left_size);
    out.put_bytes(positions, count * sizeof(uint16_t));
    out.put_bytes(exceptions, count * sizeof(uint16_t));
    return true;
}

inline void encode(BitWriter& out, const U* input, size_t n) {
    constexpr size_t min_tail = alp::config::SAMPLES_PER_VECTOR;
    State decimal, rd;
    std::vector<double> clean;
    double sample[alp::config::N_VECTORS_PER_ROWGROUP * alp::config::SAMPLES_PER_VECTOR];
    while (n >= min_tail) {
        const size_t group = std::min(n, alp::config::ROWGROUP_SIZE);
        const size_t padded = ((group + vector_size - 1) / vector_size) * vector_size;
        clean.resize(padded);
        // Only the grid visited by the upstream first-level sampler is needed.
        for (size_t offset = 0; offset < padded;
             offset += alp::config::ROWGROUP_SAMPLES_JUMP * vector_size) {
            for (size_t i = offset; i < offset + vector_size; i += sample_stride) {
                clean[i] = sample_value(input[std::min(i, group - 1)]);
            }
        }
        Decimal::init(clean.data(), 0, padded, sample, decimal);
        bool rd_ready = false;
        size_t offset = 0;
        while (group - offset >= min_tail) {
            const size_t count = std::min(group - offset, vector_size);
            if (decimal.scheme != alp::Scheme::ALP || !encode_decimal(out, input + offset, count, decimal)) {
                // A padded RD vector cannot beat raw when the tail is this short.
                if (count * sizeof(U) > 49 * vector_size / 8) {
                    if (!rd_ready) {
                        RD::init(reinterpret_cast<const double*>(input), 0, group, sample, rd);
                        rd_ready = true;
                    }
                    if (encode_rd(out, input + offset, count, rd)) {
                        offset += count;
                        continue;
                    }
                }
                out.put(Raw, 8);
                out.put_bytes(input + offset, count * sizeof(U));
            }
            offset += count;
        }
        input += offset;
        n -= offset;
    }
    if (n) out.put_bytes(input, n * sizeof(U));
}

struct AlpColumnCache {
    State decimal{};
    bool have_pair = false;
    uint8_t init_bit_width = 64;
    uint16_t init_exceptions = 0;
    uint16_t chunks_since_init = 0;
};

inline void encode_stateful(BitWriter& out, const U* input, size_t n, AlpColumnCache& cache) {
    constexpr size_t min_tail = alp::config::SAMPLES_PER_VECTOR;
    if (n < min_tail || n > vector_size) {
        encode(out, input, n);
        return;
    }
    if (cache.have_pair && ++cache.chunks_since_init >= 32) cache.have_pair = false;
    uint16_t exc = 0;
    const size_t exc_budget = std::min<size_t>(n * 2 / 100, size_t(cache.init_exceptions) + 1);
    const uint8_t bw_budget = cache.init_bit_width;
    if (cache.have_pair &&
        encode_decimal(out, input, n, cache.decimal, true, true, exc_budget, &exc, bw_budget)) {
        return;
    }
    double clean[vector_size], sample[alp::config::SAMPLES_PER_VECTOR];
    for (size_t i = 0; i < vector_size; i += sample_stride)
        clean[i] = sample_value(input[std::min(i, n - 1)]);
    cache.decimal = State{};
    Decimal::init(clean, 0, vector_size, sample, cache.decimal);
    if (cache.decimal.scheme == alp::Scheme::ALP &&
        encode_decimal(out, input, n, cache.decimal, false, false, SIZE_MAX, &exc)) {
        cache.have_pair = (exc * 100 <= n * 2);
        cache.init_exceptions = exc;
        cache.init_bit_width = cache.decimal.bit_width;
        cache.chunks_since_init = 0;
        return;
    }
    cache.have_pair = false;
    cache.chunks_since_init = 0;
    if (n * sizeof(U) > 49 * vector_size / 8) {
        State rd;
        RD::init(reinterpret_cast<const double*>(input), 0, n, sample, rd);
        if (encode_rd(out, input, n, rd)) return;
    }
    out.put(Raw, 8);
    out.put_bytes(input, n * sizeof(U));
}

inline void encode_chunks(BitWriter& out, const U* input, size_t rows, size_t chunk_rows, bool reuse) {
    require(chunk_rows && chunk_rows <= vector_size);
    State decimal;
    bool have_pair = false;
    for (size_t chunk = 0; rows; ++chunk) {
        const size_t count = std::min(rows, chunk_rows);
        BitWriter payload;
        if (!reuse || count < alp::config::SAMPLES_PER_VECTOR) {
            encode(payload, input, count);
        } else {
            if (chunk % 100 == 0) have_pair = false;
            bool encoded = have_pair && encode_decimal(payload, input, count, decimal, true, true);
            if (!encoded) {
                double clean[vector_size], sample[alp::config::SAMPLES_PER_VECTOR];
                for (size_t i = 0; i < vector_size; i += sample_stride)
                    clean[i] = sample_value(input[std::min(i, count - 1)]);
                decimal = State{};
                Decimal::init(clean, 0, vector_size, sample, decimal);
                encoded = decimal.scheme == alp::Scheme::ALP &&
                          encode_decimal(payload, input, count, decimal, false, true);
                have_pair = encoded;
            }
            if (!encoded) {
                State rd;
                if (count * sizeof(U) > 49 * vector_size / 8) {
                    double sample[alp::config::SAMPLES_PER_VECTOR];
                    RD::init(reinterpret_cast<const double*>(input), 0, count, sample, rd);
                    encoded = encode_rd(payload, input, count, rd);
                }
                if (!encoded) {
                    payload.put(Raw, 8);
                    payload.put_bytes(input, count * sizeof(U));
                }
            }
        }
        out.put(payload.data.size(), 32);
        out.put_bytes(payload.data.data(), payload.data.size());
        input += count;
        rows -= count;
    }
}

inline void read_positions(BitReader& in, uint16_t* positions, size_t count) {
    require(count <= vector_size);
    in.get_bytes(positions, count * sizeof(uint16_t));
    for (size_t i = 0; i < count; ++i) {
        require(positions[i] < vector_size && (!i || positions[i - 1] < positions[i]));
    }
}

inline void decode_decimal(BitReader& in, U* output) {
    uint8_t exp = in.get(8), factor = in.get(8), width = in.get(8);
    U base = in.get(64);
    uint16_t count = in.get(16);
    require(exp <= max_exp && factor <= exp && width <= 54);
    alignas(32) U packed[vector_size];
    alignas(32) double decoded[vector_size], exceptions[vector_size];
    uint16_t positions[vector_size];
    in.get_bytes(packed, width * vector_size / 8);
    read_positions(in, positions, count);
    in.get_bytes(exceptions, count * sizeof(U));
    if (width) {
        generated::falp::fallback::scalar::falp(packed, decoded, width, &base, factor, exp);
    } else {
        std::fill_n(decoded, vector_size, alp::decoder<double>::decode_value(signed_word(base), factor, exp));
    }
    alp::decoder<double>::patch_exceptions(decoded, exceptions, positions, &count);
    std::memcpy(output, decoded, sizeof(decoded));
}

inline void decode_rd(BitReader& in, U* output) {
    State state;
    state.right_bit_width = in.get(8);
    state.left_bit_width = in.get(8);
    uint8_t dictionary_size = in.get(8);
    uint16_t count = in.get(16);
    require(state.right_bit_width >= 48 && state.right_bit_width <= 63 &&
            state.left_bit_width >= 1 && state.left_bit_width <= alp::config::MAX_RD_DICT_BIT_WIDTH &&
            dictionary_size >= 1 && dictionary_size <= (1 << state.left_bit_width));
    alignas(32) U packed_right[vector_size], right[vector_size];
    alignas(32) uint16_t packed_left[vector_size], left[vector_size];
    uint16_t exceptions[vector_size], positions[vector_size];
    in.get_bytes(state.left_parts_dict, dictionary_size * sizeof(uint16_t));
    in.get_bytes(packed_right, state.right_bit_width * vector_size / 8);
    in.get_bytes(packed_left, state.left_bit_width * vector_size / 8);
    read_positions(in, positions, count);
    in.get_bytes(exceptions, count * sizeof(uint16_t));
    unffor::unffor(packed_right, right, state.right_bit_width, &state.right_for_base);
    unffor::unffor(packed_left, left, state.left_bit_width, &state.left_for_base);
    RD::decode(reinterpret_cast<double*>(output), right, left, exceptions, positions, &count, state);
}

inline void decode(BitReader& in, U* output, size_t n) {
    alignas(32) U scratch[vector_size];
    while (n >= alp::config::SAMPLES_PER_VECTOR) {
        const size_t count = std::min(n, vector_size);
        U* dest = count == vector_size ? output : scratch;
        const auto mode = in.get(8);
        if (mode == Raw) in.get_bytes(dest, count * sizeof(U));
        else if (mode == DecimalFOR) decode_decimal(in, dest);
        else if (mode == RightDictionary) decode_rd(in, dest);
        else require(false);
        if (dest == scratch) std::memcpy(output, scratch, count * sizeof(U));
        n -= count;
        output += count;
    }
    if (n) in.get_bytes(output, n * sizeof(U));
}
}
