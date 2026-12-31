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
    std::vector<DecimalPoint> points;

    void scaled_column(const U* words, size_t n) {
        if (!points.empty()) return;
        exponent = decimal_scale(words, n);
        points.resize(n);
        const __m256d factor = _mm256_set1_pd(powers[exponent]);
        const __m256d sign = _mm256_set1_pd(-0.);
        const __m256d half = _mm256_set1_pd(.5);
        const __m256i exp_mask = _mm256_set1_epi64x(0x7ff0000000000000LL);
        const __m256i zero = _mm256_setzero_si256();
        const __m256i one = _mm256_set1_epi64x(-1);
        size_t i = 0;
        for (; i + 4 <= n; i += 4) {
            __m256i bits = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(words + i));
            __m256i exp = _mm256_and_si256(bits, exp_mask);
            __m256i invalid = _mm256_or_si256(_mm256_cmpeq_epi64(exp, zero), _mm256_cmpeq_epi64(exp, exp_mask));
            __m256i valid = _mm256_or_si256(_mm256_andnot_si256(invalid, one), _mm256_cmpeq_epi64(bits, zero));
            __m256d raw = _mm256_castsi256_pd(_mm256_and_si256(bits, valid));
            __m256d scaled = _mm256_mul_pd(raw, factor);
            __m256d truncated = _mm256_round_pd(scaled, _MM_FROUND_TO_ZERO | _MM_FROUND_NO_EXC);
            __m256d fraction = _mm256_andnot_pd(sign, _mm256_sub_pd(scaled, truncated));
            __m256d round_up = _mm256_cmp_pd(fraction, half, _CMP_GE_OQ);
            __m256d increment = _mm256_or_pd(_mm256_and_pd(scaled, sign), _mm256_set1_pd(1.));
            __m256d rounded = _mm256_add_pd(truncated, _mm256_and_pd(increment, round_up));
            __m256d low = _mm256_cmp_pd(rounded, _mm256_set1_pd(-0x1p63), _CMP_GE_OQ);
            __m256d high = _mm256_cmp_pd(rounded, _mm256_set1_pd(0x1p63), _CMP_LT_OQ);
            __m256d roundtrip = _mm256_cmp_pd(raw, _mm256_div_pd(rounded, factor), _CMP_EQ_OQ);
            int mask = _mm256_movemask_pd(_mm256_and_pd(_mm256_castsi256_pd(valid),
                                                         _mm256_and_pd(roundtrip, _mm256_and_pd(low, high))));
            alignas(32) double lanes[4];
            _mm256_store_pd(lanes, rounded);
            for (unsigned lane = 0; lane < 4; ++lane)
                if ((mask >> lane) & 1) points[i + lane] = {I(lanes[lane]), true};
        }
        for (; i < n; ++i) points[i] = decimal_point(words[i], exponent);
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
                        AnchorScaleCache* target_cache = nullptr, ResidualTiming* timing = nullptr) {
    auto start = timing ? ResidualTiming::Clock::now() : ResidualTiming::Clock::time_point{};
    AnchorScaleCache local_anchor, local_target;
    auto& a = anchor_cache ? *anchor_cache : local_anchor;
    auto& t = target_cache ? *target_cache : local_target;
    a.scaled_column(anchor, n);
    t.scaled_column(target, n);
    unsigned ea = a.exponent, et = t.exponent;
    auto x = [&](size_t i) { return a.points[i]; };
    auto y = [&](size_t i) { return t.points[i]; };
    auto model = mv_a_model(n, x, y);
    if (timing) timing->fit_s += ResidualTiming::elapsed(start);
    out.put(ea, 4);
    out.put(et, 4);
    out.put(U(model.slope), 64);
    out.put(U(model.intercept), 64);
    std::vector<I> residuals(n);
    std::vector<Patch> patches;
    I placeholder = 0;
    for (size_t i = 0; i < n; ++i) {
        if (mv_a_residual(model, x(i), y(i), residuals[i])) {
            placeholder = residuals[i];
            continue;
        }
        patches.push_back({i, target[i]});
    }
    for (auto patch : patches) residuals[patch.index] = placeholder;
    unsigned index_width = width(n - 1);
    size_t patch_bits = index_width + 1 + patches.size() * (index_width + 64);
    if (timing) start = ResidualTiming::Clock::now();
    pack_residuals(out, residuals, false, patch_bits, allow_zstd_residual);
    pack_patches(out, patches, index_width);
    if (timing) timing->pack_s += ResidualTiming::elapsed(start);
}
inline void mv_a_decode(BitReader& in, const U* anchor, U* target, size_t n, bool legacy = false) {
    unsigned ea = in.get(4), et = in.get(4);
    I p = signed_word(in.get(64)), b = signed_word(in.get(64));
    auto residuals = legacy ? unpack_for(in, n) : unpack_residuals(in, n, false);
    auto patches = read_patches(in, n, width(n - 1));
    size_t patch = 0;
    for (size_t i = 0; i < n; ++i) {
        if (patch < patches.size() && i == patches[patch].index) {
            target[i] = patches[patch++].raw;
            continue;
        }
        I x;
        require(scaled(anchor[i], ea, 0, x));
        Wide y = affine_int(p, x, b) + residuals[i];
        require(fits_i64(y));
        target[i] = bits(unscale(I(y), et));
    }
}

constexpr U sign = U(1) << 63;
inline U ordered(U raw) { return raw & sign ? ~raw : raw ^ sign; }
inline U unordered(U word) { return word & sign ? word ^ sign : ~word; }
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
                        bool allow_zstd_residual = true, ResidualTiming* timing = nullptr) {
    auto start = timing ? ResidualTiming::Clock::now() : ResidualTiming::Clock::time_point{};
    auto model = mv_b_model(anchor, target, n);
    if (timing) timing->fit_s += ResidualTiming::elapsed(start);
    out.put(bits(model.slope), 64);
    out.put(bits(model.intercept), 64);
    std::vector<I> residuals(n);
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
        _mm256_storeu_si256(reinterpret_cast<__m256i*>(residuals.data() + i), _mm256_xor_si256(zigzag, sign_bits));
    }
    for (; i < n; ++i) residuals[i] = mv_b_residual(model, anchor[i], target[i]);
    if (timing) start = ResidualTiming::Clock::now();
    pack_residuals(out, residuals, true, 0, allow_zstd_residual);
    if (timing) timing->pack_s += ResidualTiming::elapsed(start);
}
inline void mv_b_decode(BitReader& in, const U* anchor, U* target, size_t n, bool legacy = false) {
    double alpha = value(in.get(64)), beta = value(in.get(64));
    auto residuals = legacy ? unpack_for(in, n) : unpack_residuals(in, n, true);
    for (size_t i = 0; i < n; ++i) {
        U diff = unzigzag(U(residuals[i]) ^ sign);
        target[i] = unordered(ordered(predict(anchor[i], alpha, beta)) + diff);
    }
}
}
