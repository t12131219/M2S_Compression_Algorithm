#pragma once
#include "bit_stream.hpp"

namespace m2s {
struct Regression {
    size_t count = 0;
    long double mx = 0, my = 0, variance = 0, covariance = 0;
    void add(long double x, long double y) {
        ++count;
        long double dx = x - mx, dy = y - my;
        mx += dx / count;
        my += dy / count;
        variance += dx * (x - mx);
        covariance += dx * (y - my);
    }
    long double slope() const { return variance > 0 ? covariance / variance : 0; }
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
    I p = quantize(fit.slope() * 4096, 0x1p40L);
    I b = quantize(fit.my - (static_cast<long double>(p) / 4096) * fit.mx, 0x1p62L);
    return {p, b};
}
inline bool mv_a_residual(IntegerModel model, DecimalPoint x, DecimalPoint y, I& out) {
    if (!x.valid || !y.valid) return false;
    Wide residual = Wide(y.integer) - affine_int(model.slope, x.integer, model.intercept);
    if (!fits_i64(residual)) return false;
    out = I(residual);
    return true;
}
inline void mv_a_encode(BitWriter& out, const U* anchor, const U* target, size_t n) {
    unsigned ea = decimal_scale(anchor, n), et = decimal_scale(target, n);
    auto x = [&](size_t i) { return decimal_point(anchor[i], ea); };
    auto y = [&](size_t i) { return decimal_point(target[i], et); };
    auto model = mv_a_model(n, x, y);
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
    pack_for(out, residuals);
    pack_patches(out, patches, width(n - 1));
}
inline void mv_a_decode(BitReader& in, const U* anchor, U* target, size_t n) {
    unsigned ea = in.get(4), et = in.get(4);
    I p = signed_word(in.get(64)), b = signed_word(in.get(64));
    auto residuals = unpack_for(in, n);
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
    double alpha = double(fit.slope()), beta = double(fit.my - alpha * fit.mx);
    if (!std::isfinite(alpha) || !std::isfinite(beta)) { alpha = 0; beta = 0; }
    return {alpha, beta};
}
inline I mv_b_residual(FloatModel model, U anchor, U target) {
    U diff = ordered(target) - ordered(predict(anchor, model.slope, model.intercept));
    return signed_word(zigzag(diff) ^ sign);
}
inline void mv_b_encode(BitWriter& out, const U* anchor, const U* target, size_t n) {
    auto model = mv_b_model(anchor, target, n);
    out.put(bits(model.slope), 64);
    out.put(bits(model.intercept), 64);
    std::vector<I> residuals(n);
    for (size_t i = 0; i < n; ++i) residuals[i] = mv_b_residual(model, anchor[i], target[i]);
    pack_for(out, residuals);
}
inline void mv_b_decode(BitReader& in, const U* anchor, U* target, size_t n) {
    double alpha = value(in.get(64)), beta = value(in.get(64));
    auto residuals = unpack_for(in, n);
    for (size_t i = 0; i < n; ++i) {
        U diff = unzigzag(U(residuals[i]) ^ sign);
        target[i] = unordered(ordered(predict(anchor[i], alpha, beta)) + diff);
    }
}
}
