#pragma once
#include "residual_pack.hpp"
#include <chrono>
#include <immintrin.h>

namespace m2s {
struct Regression {
    size_t count = 0;
    double x0 = 0, y0 = 0, sx = 0, sy = 0, xx = 0, xy = 0;
    void add(double x, double y) {
        if (!count++) { x0 = x; y0 = y; }
        double dx = x - x0, dy = y - y0;
        sx += dx;
        sy += dy;
        xx += dx * dx;
        xy += dx * dy;
    }
    std::pair<double, double> coefficients(double scale = 1, double limit = 0) const {
        double n = count;
        double variance = n * xx - sx * sx;
        double covariance = n * xy - sx * sy;
        if (!count || !std::isfinite(variance) || !std::isfinite(covariance))
            return {0, 0};
        double denominator = variance > 0 ? variance : 1.;
        double inv = 1. / (n * denominator);
        if (!std::isfinite(inv) || inv == 0.) return {0, y0};
        double slope = variance > 0 ? covariance * (n * inv) : 0.;
        if (!std::isfinite(slope)) return {0, y0};
        if (limit) slope = std::round(std::clamp(slope * scale, -limit, limit)) * (1. / 4096);
        double inv_n = denominator * inv;
        return {slope, (y0 - slope * x0) + (sy - slope * sx) * inv_n};
    }
};
inline I quantize(long double x, long double limit) {
    return I(std::round(std::clamp(x, -limit, limit)));
}
inline Wide affine_int(I p, I x, I b) {
    Wide product = Wide(p) * x;
    // Floor division reproduces an arithmetic right shift for negative products.
    return (product >= 0 ? product / 4096 : (product - 4095) / 4096) + b;
}
inline bool fits_i64(Wide x) {
    return x >= std::numeric_limits<I>::min() && x <= std::numeric_limits<I>::max();
}
struct DecimalPoint {
    I integer = 0;
    bool valid = false;
};
inline DecimalPoint decimal_point(U raw, unsigned exponent) {
    DecimalPoint point;
    point.valid = scaled(raw, exponent, 0, point.integer);
    return point;
}
struct IntegerModel { I slope, intercept; };
template<class Anchor, class Target>
inline IntegerModel mv_a_model(size_t n, Anchor anchor, Target target) {
    Regression fit;
    for (size_t i = 0; i < n; ++i) {
        auto x = anchor(i), y = target(i);
        if (x.valid && y.valid) fit.add(x.integer, y.integer);
    }
    auto [slope, intercept] = fit.coefficients(4096, 0x1p40);
    I p = I(slope * 4096);
    I b = std::isfinite(intercept) ? quantize(intercept, 0x1p62L) : 0;
    return {p, b};
}
inline bool mv_a_residual(IntegerModel model, DecimalPoint x, DecimalPoint y, I& out) {
    if (!x.valid || !y.valid) return false;
    Wide residual = Wide(y.integer) - affine_int(model.slope, x.integer, model.intercept);
    if (!fits_i64(residual)) return false;
    out = I(residual);
    return true;
}
struct AnchorScaleCache {
    unsigned exponent = 0;
    bool ready = false;
    std::vector<DecimalPoint> points;

    void invalidate() { ready = false; }

    void scaled_column(const U* words, size_t n, int known_exp = -1) {
        if (ready && points.size() == n) return;
        exponent = known_exp >= 0 ? unsigned(known_exp) : decimal_scale(words, n);
        if (points.size() != n) points.resize(n);
        ready = true;
        const __m256d factor = _mm256_set1_pd(powers[exponent]);
        const __m256d sign = _mm256_set1_pd(-0.);
        const __m256d half = _mm256_set1_pd(.5);
        const __m256d high_bound = _mm256_set1_pd(0x1p63);
        const __m256d low_bound = _mm256_set1_pd(-0x1p63);
        const __m256d one_d = _mm256_set1_pd(1.);
        const __m256i exp_mask = _mm256_set1_epi64x(0x7ff0000000000000LL);
        const __m256i zero = _mm256_setzero_si256();
        const __m256i one = _mm256_set1_epi64x(-1);
        size_t i = 0;
        DecimalPoint* dst = points.data();
        for (; i + 4 <= n; i += 4) {
            __m256i bits = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(words + i));
            __m256i exp = _mm256_and_si256(bits, exp_mask);
            __m256i invalid = _mm256_or_si256(_mm256_cmpeq_epi64(exp, zero), _mm256_cmpeq_epi64(exp, exp_mask));
            __m256i valid = _mm256_or_si256(_mm256_andnot_si256(invalid, one), _mm256_cmpeq_epi64(bits, zero));
            __m256d raw0 = _mm256_castsi256_pd(_mm256_and_si256(bits, valid));
            __m256d in_range = _mm256_cmp_pd(_mm256_andnot_pd(sign, raw0), high_bound, _CMP_LE_OQ);
            __m256d valid_d = _mm256_and_pd(_mm256_castsi256_pd(valid), in_range);
            __m256d raw = _mm256_and_pd(raw0, in_range);
            __m256d scaled = _mm256_mul_pd(raw, factor);
            __m256d truncated = _mm256_round_pd(scaled, _MM_FROUND_TO_ZERO | _MM_FROUND_NO_EXC);
            __m256d fraction = _mm256_andnot_pd(sign, _mm256_sub_pd(scaled, truncated));
            __m256d round_up = _mm256_cmp_pd(fraction, half, _CMP_GE_OQ);
            __m256d increment = _mm256_or_pd(_mm256_and_pd(scaled, sign), one_d);
            __m256d rounded = _mm256_add_pd(truncated, _mm256_and_pd(increment, round_up));
            __m256d low = _mm256_cmp_pd(rounded, low_bound, _CMP_GE_OQ);
            __m256d high = _mm256_cmp_pd(rounded, high_bound, _CMP_LT_OQ);
            __m256d roundtrip = _mm256_cmp_pd(raw, _mm256_div_pd(rounded, factor), _CMP_EQ_OQ);
            int mask = _mm256_movemask_pd(_mm256_and_pd(valid_d,
                                                         _mm256_and_pd(roundtrip, _mm256_and_pd(low, high))));
            alignas(32) double lanes[4];
            _mm256_store_pd(lanes, rounded);
            for (unsigned lane = 0; lane < 4; ++lane) {
                if ((mask >> lane) & 1) dst[i + lane] = {I(lanes[lane]), true};
                else dst[i + lane] = {0, false};
            }
        }
        for (; i < n; ++i) dst[i] = decimal_point(words[i], exponent);
    }
};
struct ResidualTiming {
    using Clock = std::chrono::steady_clock;
    double fit_s = 0., pack_s = 0.;

    static double elapsed(Clock::time_point start) {
        return std::chrono::duration<double>(Clock::now() - start).count();
    }
};
inline void mv_a_encode(BitWriter& out, const U* anchor, const U* target, size_t n,
                        bool allow_zstd_residual = true, AnchorScaleCache* anchor_cache = nullptr,
                        AnchorScaleCache* target_cache = nullptr, ResidualTiming* timing = nullptr,
                        ResidualEncodeScratch* encode_scratch = nullptr,
                        int anchor_exp = -1, int target_exp = -1) {
    auto start = timing ? ResidualTiming::Clock::now() : ResidualTiming::Clock::time_point{};
    AnchorScaleCache local_anchor, local_target;
    auto& a = anchor_cache ? *anchor_cache : local_anchor;
    auto& t = target_cache ? *target_cache : local_target;
    a.scaled_column(anchor, n, anchor_exp);
    t.scaled_column(target, n, target_exp);
    unsigned ea = a.exponent, et = t.exponent;
    auto x = [&](size_t i) { return a.points[i]; };
    auto y = [&](size_t i) { return t.points[i]; };
    auto model = mv_a_model(n, x, y);
    if (timing) timing->fit_s += ResidualTiming::elapsed(start);
    out.put(ea, 4);
    out.put(et, 4);
    out.put(U(model.slope), 64);
    out.put(U(model.intercept), 64);
    ResidualEncodeScratch local_scratch;
    auto& scratch = encode_scratch ? *encode_scratch : local_scratch;
    scratch.residuals.resize(n);
    scratch.patches.clear();
    I* res = scratch.residuals.data();
    I placeholder = 0;
    for (size_t i = 0; i < n; ++i) {
        if (mv_a_residual(model, x(i), y(i), res[i])) {
            placeholder = res[i];
            continue;
        }
        scratch.patches.push_back({i, target[i]});
    }
    for (auto patch : scratch.patches) res[patch.index] = placeholder;
    unsigned index_width = width(n - 1);
    size_t patch_bits = index_width + 1 + scratch.patches.size() * (index_width + 64);
    if (timing) start = ResidualTiming::Clock::now();
    pack_residuals_with_scratch(out, res, n, false, scratch, patch_bits, allow_zstd_residual);
    pack_patches(out, scratch.patches, index_width);
    if (timing) timing->pack_s += ResidualTiming::elapsed(start);
}
struct AnchorDecodeEntry {
    uint32_t epoch = 0;
    uint8_t exponent = 0xFF;
    bool all_valid = false;
    double max_abs_x = 0.0;
    std::vector<double> x_f64;

    void prepare(const U* anchor, size_t n, unsigned ea, uint32_t cur_epoch) {
        if (epoch == cur_epoch && exponent == ea && x_f64.size() == n) return;
        epoch = cur_epoch;
        exponent = uint8_t(ea);
        x_f64.resize(n);
        const __m256d factor = _mm256_set1_pd(powers[ea]);
        const __m256d sign_mask = _mm256_set1_pd(-0.);
        const __m256d half = _mm256_set1_pd(.5);
        const __m256d one_d = _mm256_set1_pd(1.);
        const __m256d low_bound = _mm256_set1_pd(-0x1p63);
        const __m256d high_bound = _mm256_set1_pd(0x1p63);
        const __m256i exp_mask = _mm256_set1_epi64x(0x7ff0000000000000LL);
        const __m256i zero = _mm256_setzero_si256();
        const __m256i all_ones = _mm256_set1_epi64x(-1);
        __m256d max_v = _mm256_setzero_pd();
        int ok = 0xF;
        size_t i = 0;
        double* dst = x_f64.data();
        for (; i + 4 <= n; i += 4) {
            __m256i w = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(anchor + i));
            __m256i exp = _mm256_and_si256(w, exp_mask);
            __m256i invalid = _mm256_or_si256(_mm256_cmpeq_epi64(exp, zero), _mm256_cmpeq_epi64(exp, exp_mask));
            __m256i valid = _mm256_or_si256(_mm256_andnot_si256(invalid, all_ones), _mm256_cmpeq_epi64(w, zero));
            __m256d raw0 = _mm256_castsi256_pd(_mm256_and_si256(w, valid));
            // Exclude |raw| > 2^63 before scaling so raw * 10^ea never overflows to Inf (no FE_OVERFLOW/FE_INVALID).
            __m256d in_range = _mm256_cmp_pd(_mm256_andnot_pd(sign_mask, raw0), high_bound, _CMP_LE_OQ);
            __m256d valid_d = _mm256_and_pd(_mm256_castsi256_pd(valid), in_range);
            __m256d raw = _mm256_and_pd(raw0, in_range);
            __m256d sc = _mm256_mul_pd(raw, factor);
            __m256d trunc = _mm256_round_pd(sc, _MM_FROUND_TO_ZERO | _MM_FROUND_NO_EXC);
            __m256d frac = _mm256_andnot_pd(sign_mask, _mm256_sub_pd(sc, trunc));
            __m256d up = _mm256_cmp_pd(frac, half, _CMP_GE_OQ);
            __m256d inc = _mm256_or_pd(_mm256_and_pd(sc, sign_mask), one_d);
            __m256d rounded = _mm256_add_pd(trunc, _mm256_and_pd(inc, up));
            __m256d lo = _mm256_cmp_pd(rounded, low_bound, _CMP_GE_OQ);
            __m256d hi = _mm256_cmp_pd(rounded, high_bound, _CMP_LT_OQ);
            __m256d rt = _mm256_cmp_pd(raw, _mm256_div_pd(rounded, factor), _CMP_EQ_OQ);
            ok &= _mm256_movemask_pd(_mm256_and_pd(valid_d, _mm256_and_pd(rt, _mm256_and_pd(lo, hi))));
            _mm256_storeu_pd(dst + i, rounded);
            max_v = _mm256_max_pd(max_v, _mm256_andnot_pd(sign_mask, rounded));
        }
        alignas(32) double lanes[4];
        _mm256_store_pd(lanes, max_v);
        double max_abs = std::max(std::max(lanes[0], lanes[1]), std::max(lanes[2], lanes[3]));
        bool valid_all = (ok == 0xF);
        for (; i < n; ++i) {
            I xi = 0;
            if (!scaled(anchor[i], ea, 0, xi)) {
                valid_all = false;
                dst[i] = 0.0;
            } else {
                double xd = double(xi);
                dst[i] = xd;
                max_abs = std::max(max_abs, std::abs(xd));
            }
        }
        all_valid = valid_all;
        max_abs_x = max_abs;
    }
};

inline bool residuals_fit_50bit(const I* residuals, size_t n) {
    const __m256i bias = _mm256_set1_epi64x(1LL << 50);
    __m256i acc = _mm256_setzero_si256();
    size_t i = 0;
    for (; i + 4 <= n; i += 4) {
        __m256i v = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(residuals + i));
        acc = _mm256_or_si256(acc, _mm256_add_epi64(v, bias));
    }
    alignas(32) U lanes[4];
    _mm256_store_si256(reinterpret_cast<__m256i*>(lanes), acc);
    U combined = lanes[0] | lanes[1] | lanes[2] | lanes[3];
    for (; i < n; ++i) combined |= U(residuals[i]) + (U(1) << 50);
    return (combined >> 51) == 0;
}

inline void mv_a_decode_with_scratch(BitReader& in, const U* anchor, U* target, size_t n,
                                     ResidualDecodeScratch& scratch,
                                     AnchorDecodeEntry* anchor_cache = nullptr,
                                     uint32_t anchor_epoch = 1, bool legacy = false) {
    unsigned ea = in.get(4), et = in.get(4);
    I p = signed_word(in.get(64)), b = signed_word(in.get(64));
    if (legacy) unpack_for_into(in, n, scratch.residuals);
    else unpack_residuals_into(in, n, false, scratch);
    read_patches_into(in, n, scratch.patches, width(n - 1));
    const I* res = scratch.residuals.data();
    const auto& patches = scratch.patches;

    const bool p_b_safe = p != std::numeric_limits<I>::min() && b != std::numeric_limits<I>::min();
    const U abs_p = p_b_safe ? U(p < 0 ? -p : p) : U(1) << 63;
    const U abs_b = p_b_safe ? U(b < 0 ? -b : b) : U(1) << 63;

    AnchorDecodeEntry local_entry;
    AnchorDecodeEntry* entry = nullptr;
    if (p_b_safe && abs_b <= (U(1) << 50) && n >= 4) {
        entry = anchor_cache ? anchor_cache : &local_entry;
        entry->prepare(anchor, n, ea, anchor_cache ? anchor_epoch : 1u);
    }
    if (entry && entry->all_valid && entry->max_abs_x <= 0x1p52 &&
        Wide(abs_p) * Wide(U(entry->max_abs_x)) <= (Wide(1) << 53) &&
        residuals_fit_50bit(res, n)) {
        const double* x_f64 = entry->x_f64.data();
        const __m256d p_v = _mm256_set1_pd(double(p));
        const __m256d inv_4096 = _mm256_set1_pd(1.0 / 4096.0);
        const __m256d b_v = _mm256_set1_pd(double(b));
        const __m256i magic_i = _mm256_set1_epi64x(0x4338000000000000LL);
        const __m256d magic_d = _mm256_set1_pd(6755399441055744.0);
        const __m256d zero_d = _mm256_setzero_pd();
        const __m256d sign_mask = _mm256_set1_pd(-0.0);
        auto canonicalize_zero = [&](__m256d v) {
            return _mm256_andnot_pd(_mm256_and_pd(_mm256_cmp_pd(v, zero_d, _CMP_EQ_OQ), sign_mask), v);
        };
        size_t i = 0;
        if (et == 0) {
            for (; i + 4 <= n; i += 4) {
                __m256d xv = _mm256_loadu_pd(x_f64 + i);
                __m256d pred = _mm256_add_pd(_mm256_floor_pd(_mm256_mul_pd(_mm256_mul_pd(p_v, xv), inv_4096)), b_v);
                __m256i rv = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(res + i));
                __m256d r_f64 = _mm256_sub_pd(_mm256_castsi256_pd(_mm256_add_epi64(rv, magic_i)), magic_d);
                __m256d y_f64 = canonicalize_zero(_mm256_add_pd(pred, r_f64));
                _mm256_storeu_pd(reinterpret_cast<double*>(target + i), y_f64);
            }
        } else {
            const __m256d denom_v = _mm256_set1_pd(powers[et]);
            for (; i + 4 <= n; i += 4) {
                __m256d xv = _mm256_loadu_pd(x_f64 + i);
                __m256d pred = _mm256_add_pd(_mm256_floor_pd(_mm256_mul_pd(_mm256_mul_pd(p_v, xv), inv_4096)), b_v);
                __m256i rv = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(res + i));
                __m256d r_f64 = _mm256_sub_pd(_mm256_castsi256_pd(_mm256_add_epi64(rv, magic_i)), magic_d);
                __m256d y_f64 = _mm256_div_pd(canonicalize_zero(_mm256_add_pd(pred, r_f64)), denom_v);
                _mm256_storeu_pd(reinterpret_cast<double*>(target + i), y_f64);
            }
        }
        for (; i < n; ++i) {
            double y_f64 = (std::floor((double(p) * x_f64[i]) * (1.0 / 4096.0)) + double(b)) + double(res[i]);
            if (y_f64 == 0.0) y_f64 = 0.0;
            target[i] = bits(et == 0 ? y_f64 : y_f64 / powers[et]);
        }
        for (const auto& pt : patches) target[pt.index] = pt.raw;
        return;
    }

    size_t patch = 0;
    for (size_t i = 0; i < n; ++i) {
        if (patch < patches.size() && i == patches[patch].index) {
            target[i] = patches[patch++].raw;
            continue;
        }
        I x;
        require(scaled(anchor[i], ea, 0, x));
        Wide y = affine_int(p, x, b) + res[i];
        require(fits_i64(y));
        target[i] = bits(unscale(I(y), et));
    }
}

inline void mv_a_decode(BitReader& in, const U* anchor, U* target, size_t n, bool legacy = false) {
    ResidualDecodeScratch scratch;
    mv_a_decode_with_scratch(in, anchor, target, n, scratch, nullptr, 1, legacy);
}

constexpr U sign = U(1) << 63;
inline U ordered(U raw) { return raw & sign ? ~raw : raw ^ sign; }
inline U unordered(U word) { return word & sign ? word ^ sign : ~word; }
// Disable FMA contraction so Path B prediction matches bit-for-bit across architectures/builds.
#pragma STDC FP_CONTRACT OFF
inline U predict(U anchor, double alpha, double beta) {
    double estimate = alpha * value(anchor) + beta;
    // NaN prediction payloads are unspecified by IEEE-754. Keep the
    // predictor portable while preserving the target's payload in the residual.
    return std::isnan(estimate) ? U(0x7ff8000000000000) : bits(estimate);
}
struct FloatModel { double slope, intercept; };
inline FloatModel mv_b_model(const U* anchor, const U* target, size_t n) {
    Regression fit;
    for (size_t i = 0; i < n; ++i) {
        double x = value(anchor[i]), y = value(target[i]);
        if (std::isfinite(x) && std::isfinite(y)) fit.add(x, y);
    }
    auto [alpha, beta] = fit.coefficients();
    if (!std::isfinite(alpha) || !std::isfinite(beta)) { alpha = 0; beta = 0; }
    return {alpha, beta};
}
inline I mv_b_residual(FloatModel model, U anchor, U target) {
    U diff = ordered(target) - ordered(predict(anchor, model.slope, model.intercept));
    return signed_word(zigzag(diff) ^ sign);
}
inline void mv_b_encode(BitWriter& out, const U* anchor, const U* target, size_t n,
                        bool allow_zstd_residual = true, ResidualTiming* timing = nullptr,
                        ResidualEncodeScratch* encode_scratch = nullptr) {
    auto start = timing ? ResidualTiming::Clock::now() : ResidualTiming::Clock::time_point{};
    auto model = mv_b_model(anchor, target, n);
    if (timing) timing->fit_s += ResidualTiming::elapsed(start);
    out.put(bits(model.slope), 64);
    out.put(bits(model.intercept), 64);
    ResidualEncodeScratch local_scratch;
    auto& scratch = encode_scratch ? *encode_scratch : local_scratch;
    scratch.residuals.resize(n);
    I* res = scratch.residuals.data();
    const __m256d alpha = _mm256_set1_pd(model.slope), beta = _mm256_set1_pd(model.intercept);
    const __m256d nan = _mm256_castsi256_pd(_mm256_set1_epi64x(0x7ff8000000000000LL));
    const __m256i sign_bits = _mm256_set1_epi64x(INT64_MIN);
    const __m256i zero = _mm256_setzero_si256();
    auto order = [&](const __m256i words) {
        auto negative = _mm256_cmpgt_epi64(zero, words);
        return _mm256_xor_si256(words, _mm256_or_si256(negative, sign_bits));
    };
    size_t i = 0;
    for (; i + 4 <= n; i += 4) {
        auto x = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(anchor + i));
        auto y = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(target + i));
        auto prediction = _mm256_add_pd(_mm256_mul_pd(alpha, _mm256_castsi256_pd(x)), beta);
        prediction = _mm256_blendv_pd(prediction, nan, _mm256_cmp_pd(prediction, prediction, _CMP_UNORD_Q));
        auto diff = _mm256_sub_epi64(order(y), order(_mm256_castpd_si256(prediction)));
        auto zigzag = _mm256_xor_si256(_mm256_slli_epi64(diff, 1), _mm256_cmpgt_epi64(zero, diff));
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(res + i), _mm256_xor_si256(zigzag, sign_bits));
    }
    for (; i < n; ++i) res[i] = mv_b_residual(model, anchor[i], target[i]);
    if (timing) start = ResidualTiming::Clock::now();
    pack_residuals_with_scratch(out, res, n, true, scratch, 0, allow_zstd_residual);
    if (timing) timing->pack_s += ResidualTiming::elapsed(start);
}
inline void mv_b_decode_with_scratch(BitReader& in, const U* anchor, U* target, size_t n,
                                     ResidualDecodeScratch& scratch, bool legacy = false) {
    double alpha = value(in.get(64)), beta = value(in.get(64));
    if (legacy) unpack_for_into(in, n, scratch.residuals);
    else unpack_residuals_into(in, n, true, scratch);
    const I* res = scratch.residuals.data();
    const __m256d alpha_v = _mm256_set1_pd(alpha), beta_v = _mm256_set1_pd(beta);
    const __m256d nan_v = _mm256_castsi256_pd(_mm256_set1_epi64x(0x7ff8000000000000LL));
    const __m256i sign_bits = _mm256_set1_epi64x(INT64_MIN);
    const __m256i zero = _mm256_setzero_si256();
    const __m256i one = _mm256_set1_epi64x(1);
    const __m256i all_ones = _mm256_set1_epi64x(-1);
    size_t i = 0;
    for (; i + 4 <= n; i += 4) {
        __m256i x = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(anchor + i));
        __m256i r = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(res + i));
        __m256i u = _mm256_xor_si256(r, sign_bits);
        __m256i lsb = _mm256_and_si256(u, one);
        __m256i diff = _mm256_xor_si256(_mm256_srli_epi64(u, 1), _mm256_sub_epi64(zero, lsb));
        __m256d pred = _mm256_add_pd(_mm256_mul_pd(alpha_v, _mm256_castsi256_pd(x)), beta_v);
        pred = _mm256_blendv_pd(pred, nan_v, _mm256_cmp_pd(pred, pred, _CMP_UNORD_Q));
        __m256i pred_i = _mm256_castpd_si256(pred);
        __m256i pred_neg = _mm256_cmpgt_epi64(zero, pred_i);
        __m256i pred_ord = _mm256_xor_si256(pred_i, _mm256_or_si256(pred_neg, sign_bits));
        __m256i ord_y = _mm256_add_epi64(pred_ord, diff);
        __m256i ord_neg = _mm256_cmpgt_epi64(zero, ord_y);
        __m256i raw_y = _mm256_xor_si256(ord_y, _mm256_or_si256(_mm256_andnot_si256(ord_neg, all_ones), sign_bits));
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(target + i), raw_y);
    }
    for (; i < n; ++i) {
        U diff = unzigzag(U(res[i]) ^ sign);
        target[i] = unordered(ordered(predict(anchor[i], alpha, beta)) + diff);
    }
}
inline void mv_b_decode(BitReader& in, const U* anchor, U* target, size_t n, bool legacy = false) {
    ResidualDecodeScratch scratch;
    mv_b_decode_with_scratch(in, anchor, target, n, scratch, legacy);
}
}
