#pragma once

#include "fast_sketch.hpp"

namespace m2s {
struct NativeRouter {
    using Features = std::array<double, feature_count>;
    using Context = std::array<double, 8>;
    static constexpr int tags[] = {5, 2, 3, 4, 0, 7, 8, 10, 9};
    static constexpr double cpu_prior[] = {
        .0056452843, .0026722129, .0017462453, .0062528852, .0020704068,
        .0035015206, .0016989322, .0013568613, .0026929011
    };
    struct Arm {
        double inverse[8][8]{};
        Context size{}, cpu{};
        size_t updated = 0, ridge_at = 0;
        Arm() {
            for (unsigned i = 0; i < 8; ++i) inverse[i][i] = 1.;
        }
        Context project(const Context& x) const {
            Context result{};
            for (unsigned i = 0; i < 8; ++i)
                result[i] = dot(inverse[i], x);
            return result;
        }
        void rank_one(const Context& direction, double denominator) {
            double scale = 1. / denominator;
            for (unsigned i = 0; i < 8; ++i)
                for (unsigned j = 0; j < 8; ++j)
                    inverse[i][j] -= (direction[i] * scale) * direction[j];
        }
        static double dot(const double* a, const Context& b) {
            double sum = 0.;
            for (unsigned i = 0; i < 8; ++i) sum += a[i] * b[i];
            return sum;
        }
    };
    struct ColumnCache {
        int arm = -1;
        Features features{};
        double bandwidth = 0.;
    };
    struct Selection {
        int arm;
        Context x;
        double prior;
    };
    std::array<Arm, 9> arms;
    std::vector<ColumnCache> cache;
    size_t chunk = 0;
    double gamma, alpha, bandwidth;
    bool e2e, cached;

    NativeRouter(double bandwidth, bool e2e, int mode, int cache_override)
        : gamma(mode == 1 ? 1. : mode == 2 ? .995 : .99),
          alpha(mode == 1 ? 0. : .03), bandwidth(bandwidth), e2e(e2e || mode == 4),
          cached(cache_override < 0 ? mode != 1 && mode != 2 : bool(cache_override)) {}

    void set_bandwidth_mbps(double mbps) {
        require(std::isfinite(mbps * 125000) && mbps > 0);
        bandwidth = mbps;
    }
    void reset(size_t columns) {
        cache.assign(cached ? columns : 0, {});
    }
    double decay(size_t updated) const {
        return updated == chunk ? 1. : std::pow(gamma, chunk - updated);
    }
    Selection select(const Features& f, size_t column) const {
        const double fit = f[0], exp = f[1] / 15., repeats = f[2], lz = f[3],
                     diff = f[4] / 64., entropy = f[5] / 8.;
        Context x{1., fit, exp, repeats, lz, diff, entropy, fit * (1. - diff)};
        // Zstd benefits from repeated values spread across many short runs.
        const double priors[] = {
            .99 - .68 * fit + .14 * exp,
            1.03 - .56 * fit - .14 * (1. - diff),
            .96 - .55 * lz - .22 * repeats,
            .99 - .40 * fit - .27 * lz,
            1.01 - .41 * lz - .30 * repeats,
            .88 - .48 * (1. - entropy) - .22 * repeats - .45 * std::max(0., repeats - .45),
            .95 - .34 * (1. - entropy) - .18 * repeats,
            .97 - .30 * (1. - entropy),
            .92 - .38 * (1. - entropy)
        };
        if (cached) {
            const auto& entry = cache[column];
            if (entry.arm >= 0 && bandwidth >= .7 * entry.bandwidth && bandwidth <= 1.4 * entry.bandwidth) {
                double drift = 0.;
                for (size_t i = 0; i < f.size(); ++i) drift += std::abs(f[i] - entry.features[i]);
                if (drift < .08) return {entry.arm, x, priors[entry.arm]};
            }
        }
        double best = std::numeric_limits<double>::infinity();
        int winner = 0;
        for (int i = 0; i < 9; ++i) {
            const auto& arm = arms[i];
            double discount = arm.updated ? decay(arm.updated) : 0.;
            double variance = Arm::dot(x.data(), x), size = 0., cpu = 0.;
            if (discount >= .125) {
                auto direction = arm.project(x);
                variance = Arm::dot(x.data(), direction) / discount;
                size = Arm::dot(arm.size.data(), direction);
                if (e2e) cpu = Arm::dot(arm.cpu.data(), direction);
            }
            double score = priors[i] + size - alpha * std::sqrt(std::max(0., variance));
            if (e2e) score += (bandwidth / 8.) * std::max(0., cpu_prior[i] + cpu);
            if (score < best) { best = score; winner = i; }
        }
        return {winner, x, priors[winner]};
    }
    void update(const Selection& selection, const Features& f, size_t column,
                double seconds, size_t bytes, size_t raw) {
        const auto& x = selection.x;
        int i = selection.arm;
        auto& arm = arms[i];
        double discount = arm.updated ? decay(arm.updated) : 0.;
        if (discount < .125) {
            arm = Arm{};
            arm.ridge_at = chunk;
        } else if (discount != 1.) {
            double scale = 1. / discount;
            for (unsigned j = 0; j < 8; ++j) {
                for (double& cell : arm.inverse[j]) cell *= scale;
                arm.size[j] *= discount;
                arm.cpu[j] *= discount;
            }
            double ridge = decay(arm.ridge_at);
            if (ridge < .25) {
                for (unsigned axis = 0; axis < 8; ++axis) {
                    Context direction;
                    std::copy_n(arm.inverse[axis], 8, direction.begin());
                    arm.rank_one(direction, 1. / (1. - ridge) + direction[axis]);
                }
                arm.ridge_at = chunk;
            }
        }
        auto direction = arm.project(x);
        arm.rank_one(direction, 1. + Arm::dot(x.data(), direction));
        double size = double(bytes) / raw - selection.prior;
        double cpu = seconds * 1e6 / raw - cpu_prior[i];
        for (unsigned j = 0; j < 8; ++j) {
            arm.size[j] += size * x[j];
            arm.cpu[j] += cpu * x[j];
        }
        arm.updated = chunk;
        if (cached) cache[column] = {i, f, bandwidth};
    }
};
}
