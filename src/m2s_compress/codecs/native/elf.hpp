#pragma once
#include "bit_stream.hpp"
#include <array>
#include <charconv>
#include <string>

namespace m2s::elf {
inline constexpr int initial_beta = std::numeric_limits<int>::max();
inline constexpr U sign_bit = U(1) << 63;
inline constexpr U infinity = 0x7ff0000000000000ULL;
inline constexpr int f_alpha[] = {0, 4, 7, 10, 14, 17, 20, 24, 27, 30, 34,
                                  37, 40, 44, 47, 50, 54, 57, 60, 64, 67};
inline constexpr double positive_powers[] = {
    1., 1e1, 1e2, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9, 1e10,
    1e11, 1e12, 1e13, 1e14, 1e15, 1e16, 1e17, 1e18, 1e19, 1e20
};
inline constexpr double negative_powers[] = {
    1., 1e-1, 1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8, 1e-9, 1e-10,
    1e-11, 1e-12, 1e-13, 1e-14, 1e-15, 1e-16, 1e-17, 1e-18, 1e-19, 1e-20
};
inline constexpr unsigned leading_round[] = {0, 8, 12, 16, 18, 20, 22, 24};
inline constexpr uint8_t leading_code[] = {
    0,0,0,0,0,0,0,0, 1,1,1,1, 2,2,2,2, 3,3,4,4,5,5,6,6,
    7,7,7,7,7,7,7,7, 7,7,7,7,7,7,7,7, 7,7,7,7,7,7,7,7,
    7,7,7,7,7,7,7,7, 7,7,7,7,7,7,7,7
};

template<bool negative>
inline double power10(int i) {
    require(i >= 0);
    if (i <= 20) return negative ? negative_powers[i] : positive_powers[i];
    if (i > (negative ? 323 : 308)) return negative ? 0. : std::numeric_limits<double>::infinity();
    // Java parses the decimal literal beyond its small lookup table.
    static const auto table = [] {
        std::array<double, negative ? 324 : 309> result{};
        for (size_t exponent = 21; exponent < result.size(); ++exponent) {
            const auto literal = std::string(negative ? "1e-" : "1e") + std::to_string(exponent);
            std::from_chars(literal.data(), literal.data() + literal.size(), result[exponent]);
        }
        return result;
    }();
    return table[i];
}

struct DecimalPosition {
    int sp;
    bool negative_power;
};

inline DecimalPosition decimal_position(double v) {
    const int e2 = int((bits(v) >> 52) & 0x7ff) - 1023;
    if (e2 >= -33 && e2 <= 30) {
        int sp = (e2 * 78913) >> 18;
        if (v >= 1.) {
            if (sp < 0) sp = 0;
            while (sp < 9 && v >= positive_powers[sp + 1]) ++sp;
            while (sp > 0 && v < positive_powers[sp]) --sp;
            if (sp <= 8) return {sp, false};
        } else {
            int k = -sp;
            if (k < 1) k = 1;
            if (k > 10) k = 10;
            while (k > 1 && v >= negative_powers[k - 1]) --k;
            while (k <= 10 && v < negative_powers[k]) ++k;
            if (k <= 10) return {-k, v == negative_powers[k]};
        }
    } else if (v >= 1.) {
        for (int i = 1; i <= 9; ++i) {
            if (v < positive_powers[i]) return {i - 1, false};
        }
    } else {
        for (int i = 1; i <= 10; ++i) {
            if (v >= negative_powers[i]) return {-i, v == negative_powers[i]};
        }
    }
    const double log = std::log10(v);
    const int sp = int(std::floor(log));
    return {sp, v < 1. && log == sp};
}

inline int significant_count(double v, int sp, int previous_beta) {
    int i = previous_beta == initial_beta ? 16 - sp :
        (previous_beta ? std::max(previous_beta - sp - 1, 1) : std::max(1, -sp));
    if (i < 0) return 17;
    for (; i <= 308; ++i) {
        const double scale = power10<false>(i);
        const double scaled = v * scale;
        if (!(scaled < 0x1p63)) return 17;
        auto integer = I(scaled);
        if (double(integer) != scaled) continue;
        if (scaled / scale != v) return 17;
        while (i > 0 && integer % 10 == 0) {
            --i;
            integer /= 10;
        }
        return sp + i + 1;
    }
    return 17;
}

struct AlphaBetaStar {
    int alpha, beta_star, sp;
};

inline AlphaBetaStar alpha_and_beta_star(double magnitude, int previous_beta) {
    const auto position = decimal_position(magnitude);
    const int beta = significant_count(magnitude, position.sp, previous_beta);
    return {beta - position.sp - 1, position.negative_power ? 0 : beta, position.sp};
}

inline U erase(U raw, int previous_beta, int& beta_star) {
    const U magnitude_bits = raw & ~sign_bit;
    if (magnitude_bits < (U(1) << 52) || magnitude_bits >= infinity) return raw;
    const auto magnitude = value(magnitude_bits);
    const auto parameters = alpha_and_beta_star(magnitude, previous_beta);
    const int alpha = parameters.alpha;
    const int beta = parameters.beta_star;
    if (alpha < 0 || beta < 0 || beta > 15) return raw;
    const int f = alpha <= 20 ? f_alpha[alpha] : int(std::ceil(alpha * 3.3219280948873626));
    const int exponent = int(magnitude_bits >> 52) - 1023;
    const int erase_bits = 52 - exponent - f;
    if (erase_bits <= 4 || erase_bits > 52) return raw;
    const U candidate = raw & ~mask(erase_bits);
    if (candidate == raw) return raw;

    const double erased = value(candidate & ~sign_bit);
    if (beta == 0) {
        if (parameters.sp >= 0 || magnitude != power10<true>(-parameters.sp) ||
            decimal_position(erased).sp != parameters.sp - 1) return raw;
    } else {
        // Check the decimal integer against the original word's rounding interval.
        // This guards the Java erasing heuristic at binary64 rounding boundaries.
        if (decimal_position(erased).sp != parameters.sp) return raw;
        const double scale = power10<false>(alpha);
        const double integer = std::ceil(erased * scale);
        const double error = std::fma(-magnitude, scale, integer);
        const U neighbor = error < 0 ? magnitude_bits - 1 : magnitude_bits + 1;
        const double half_gap = std::abs(value(neighbor) - magnitude) * 0.5;
        if (!(std::abs(error) < half_gap * scale)) return raw;
    }
    beta_star = beta;
    return candidate;
}

struct FastMsbReader {
    const uint8_t* data;
    size_t size;
    uint64_t bit_pos;
    uint64_t total_bits;

    explicit FastMsbReader(const BitReader& in)
        : data(in.raw_data()), size(in.raw_size()),
          bit_pos(uint64_t(in.byte_pos()) * 8 + in.bit_used()),
          total_bits(uint64_t(in.raw_size()) * 8) {}

    U get(unsigned count) {
        require(count <= 64);
        if (!count) return 0;
        require(count <= total_bits - bit_pos);
        const size_t byte_off = size_t(bit_pos >> 3);
        const unsigned shift = unsigned(bit_pos & 7);
        if (count <= 57 && byte_off + 8 <= size) {
            U word;
            std::memcpy(&word, data + byte_off, 8);
            word = __builtin_bswap64(word) << shift;
            bit_pos += count;
            return word >> (64 - count);
        }
        U word = 0;
        unsigned rem = count;
        size_t pos = byte_off;
        unsigned used = shift;
        while (rem) {
            unsigned take = std::min(rem, 8 - used);
            word = (word << take) | ((data[pos] >> (8 - used - take)) & mask(take));
            used += take;
            if (used == 8) { ++pos; used = 0; }
            rem -= take;
        }
        bit_pos += count;
        return word;
    }

    void sync(BitReader& in) const {
        in.seek(size_t(bit_pos >> 3), unsigned(bit_pos & 7));
    }
};

struct XorWindow {
    U previous = 0;
    unsigned lead = 64, trail = 64;

    void write_first(BitWriter& out, U raw) {
        const unsigned zeros = trailing(raw);
        out.put<true>(zeros, 7);
        if (zeros < 63) out.put<true>(raw >> (zeros + 1), 63 - zeros);
        previous = raw;
    }

    void write(BitWriter& out, U raw) {
        const U delta = previous ^ raw;
        if (delta == 0) {
            out.put<true>(1, 2);
            return;
        }
        const unsigned code = leading_code[leading(delta)];
        const unsigned lead_now = leading_round[code], trail_now = trailing(delta);
        if (lead == lead_now && trail_now >= trail) {
            out.put<true>(0, 2);
            out.put<true>(delta >> trail, 64 - lead - trail);
        } else {
            lead = lead_now;
            trail = trail_now;
            const unsigned center = 64 - lead - trail;
            const unsigned center_width = center <= 16 ? 4 : 6;
            out.put<true>(center <= 16 ? 2 : 3, 2);
            out.put<true>(code, 3);
            out.put<true>(center, center_width);
            if (center > 1) out.put<true>(delta >> (trail + 1), center - 1);
        }
        previous = raw;
    }

    U read_first(FastMsbReader& in) {
        const unsigned zeros = unsigned(in.get(7));
        require(zeros <= 64);
        if (zeros < 64) previous = ((in.get(63 - zeros) << 1) | 1) << zeros;
        return previous;
    }

    U read(FastMsbReader& in) {
        const unsigned flag = unsigned(in.get(2));
        if (flag == 1) return previous;
        if (flag == 0) {
            require(lead + trail < 64);
            previous ^= in.get(64 - lead - trail) << trail;
        } else {
            lead = leading_round[in.get(3)];
            const unsigned center_width = flag == 2 ? 4 : 6;
            unsigned center = unsigned(in.get(center_width));
            if (!center) center = 1U << center_width;
            require(lead + center <= 64);
            trail = 64 - lead - center;
            previous ^= ((in.get(center - 1) << 1) | 1) << trail;
        }
        return previous;
    }
};
}

namespace m2s {
inline void elf_encode(BitWriter& out, const U* input, size_t n) {
    elf::XorWindow window;
    int previous_beta = elf::initial_beta;
    for (size_t i = 0; i < n; ++i) {
        int beta = previous_beta;
        const U candidate = elf::erase(input[i], previous_beta, beta);
        if (candidate == input[i]) out.put<true>(2, 2);
        else if (beta == previous_beta) out.put<true>(0, 1);
        else {
            out.put<true>(0x30 | beta, 6);
            previous_beta = beta;
        }
        if (i) window.write(out, candidate);
        else window.write_first(out, candidate);
    }
}

inline void elf_decode(BitReader& in, U* output, size_t n) {
    elf::FastMsbReader reader(in);
    elf::XorWindow window;
    int beta = elf::initial_beta;
    for (size_t i = 0; i < n; ++i) {
        bool erased = true;
        if (reader.get(1)) {
            erased = reader.get(1) != 0;
            if (erased) beta = int(reader.get(4));
        }
        const U raw = i ? window.read(reader) : window.read_first(reader);
        if (!erased) {
            output[i] = raw;
            continue;
        }
        const U magnitude = raw & ~elf::sign_bit;
        require(beta != elf::initial_beta && magnitude && magnitude < elf::infinity);
        const double v = value(magnitude);
        const int sp = elf::decimal_position(v).sp;
        double restored;
        if (beta == 0) restored = elf::power10<true>(-sp - 1);
        else {
            const double scale = elf::power10<false>(beta - sp - 1);
            restored = std::ceil(v * scale) / scale;
        }
        output[i] = bits(restored) | (raw & elf::sign_bit);
    }
    reader.sync(in);
    in.align_msb();
}
}
