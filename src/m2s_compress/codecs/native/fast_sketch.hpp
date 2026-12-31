#pragma once

#include "mv_residual.hpp"
#include <array>
#include <functional>
#include <immintrin.h>
#include <list>
#include <numeric>
#include <queue>

namespace m2s {
constexpr size_t sketch_size = 64;
constexpr size_t neighbor_limit = 16;
enum SketchFeature { decimal_fit_rate, decimal_exp, repeat_rate, xor_lz_ratio,
                    diff_bitwidth, byte_entropy, feature_count };

inline size_t sketch_row(size_t i, size_t rows, size_t count) {
    return i * (rows / count) + i * (rows % count) / count;
}

inline bool sketch_scaled(U raw, unsigned e, I& integer) {
    if (!decimal_input(raw)) return false;
    double rounded = _mm_cvtsd_f64(_mm_round_sd(
        _mm_setzero_pd(), _mm_set_sd(value(raw) * powers[e]),
        _MM_FROUND_TO_NEAREST_INT | _MM_FROUND_NO_EXC));
    if (!(rounded >= -0x1p63 && rounded < 0x1p63) || bits(rounded / powers[e]) != raw)
        return false;
    integer = I(rounded);
    return true;
}

inline void extract_chunk_features(const double* chunk, size_t rows, size_t cols, double* out) {
    const size_t count = std::min(rows, sketch_size);
    if (!cols) return;
    const size_t pair_count = rows ? std::min(rows - 1, sketch_size) : 0;
    std::array<double, 8 * sketch_size + 1> entropy_terms;
    entropy_terms[0] = 0;
    for (size_t hits = 1; hits <= 8 * count; ++hits) {
        double p = hits / (8. * count);
        entropy_terms[hits] = p * std::log2(p);
    }
    // Process nearby channels together so each selected row supplies whole cache lines.
    constexpr size_t block_size = 16;
    for (size_t start = 0; start < cols; start += block_size) {
        U samples[block_size][sketch_size], left[block_size][sketch_size], right[block_size][sketch_size];
        size_t block = std::min(block_size, cols - start);
        for (size_t i = 0; i < count; ++i) {
            const double* row = chunk + sketch_row(i, rows, count) * cols + start;
            for (size_t j = 0; j < block; ++j) samples[j][i] = bits(row[j]);
        }
        for (size_t i = 0; i < pair_count; ++i) {
            // Sample the middle of each stratum in the adjacent-pair domain.
            size_t span = rows - 1;
            size_t k = i * (span / pair_count) + (i * (span % pair_count) + span / 2) / pair_count;
            const double* row = chunk + k * cols + start;
            for (size_t j = 0; j < block; ++j) {
                left[j][i] = bits(row[j]);
                right[j][i] = bits(row[cols + j]);
            }
        }
        for (size_t j = 0; j < block; ++j) {
            unsigned counts[256]{};
            for (size_t i = 0; i < count; ++i)
                for (unsigned byte = 0; byte < 64; byte += 8)
                    ++counts[(samples[j][i] >> byte) & 255];

            size_t best = 0;
            unsigned exponent = 0;
            for (unsigned e = 0; e < 16 && best < count; ++e) {
                size_t hits = 0;
                for (size_t i = 0; i < count; ++i) {
                    I integer;
                    hits += sketch_scaled(samples[j][i], e, integer);
                }
                if (hits > best) { best = hits; exponent = e; }
            }

            size_t repeats = 0, zeros = 0;
            U raw_diff = 0;
            unsigned decimal_diff = 0;
            bool decimal_pairs = best == count;
            for (size_t i = 0; i < pair_count; ++i) {
                U a = left[j][i], b = right[j][i], pair = a ^ b;
                repeats += pair == 0;
                zeros += leading(pair);
                raw_diff = std::max(raw_diff, zigzag(ordered(b) - ordered(a)));
                if (decimal_pairs && pair) {
                    I x, y;
                    decimal_pairs = sketch_scaled(a, exponent, x) && sketch_scaled(b, exponent, y);
                    if (decimal_pairs) {
                        U magnitude = y >= x ? U(y) - U(x) : U(x) - U(y);
                        decimal_diff = std::max(decimal_diff, magnitude ? std::min(64u, width(magnitude) + 1) : 0);
                    }
                } else if (decimal_pairs) {
                    I integer;
                    decimal_pairs = sketch_scaled(a, exponent, integer);
                }
            }
            unsigned diff = decimal_pairs ? decimal_diff : width(raw_diff);
            double entropy[4]{};
            for (size_t i = 0; i < 256; i += 4)
                for (size_t lane = 0; lane < 4; ++lane)
                    entropy[lane] += entropy_terms[counts[i + lane]];
            double pairs = std::max(size_t(1), pair_count);
            double* column = out + start + j;
            column[decimal_fit_rate * cols] = best / double(std::max(size_t(1), count));
            column[decimal_exp * cols] = exponent;
            column[repeat_rate * cols] = repeats / pairs;
            column[xor_lz_ratio * cols] = zeros / (64. * pairs);
            column[diff_bitwidth * cols] = diff;
            column[byte_entropy * cols] = count
                ? -((entropy[0] + entropy[1]) + (entropy[2] + entropy[3])) : 0.;
        }
    }
}

inline double sketch_dot(const double* x, const double* y, size_t count) {
    __m256d sums[4] = {_mm256_setzero_pd(), _mm256_setzero_pd(),
                       _mm256_setzero_pd(), _mm256_setzero_pd()};
    size_t i = 0;
    for (; i + 16 <= count; i += 16) {
        for (size_t lane = 0; lane < 4; ++lane) {
            size_t offset = i + 4 * lane;
            sums[lane] = _mm256_fmadd_pd(_mm256_loadu_pd(x + offset),
                                       _mm256_loadu_pd(y + offset), sums[lane]);
        }
    }
    for (; i + 4 <= count; i += 4)
        sums[0] = _mm256_fmadd_pd(_mm256_loadu_pd(x + i), _mm256_loadu_pd(y + i), sums[0]);
    __m256d sum = _mm256_add_pd(_mm256_add_pd(sums[0], sums[1]), _mm256_add_pd(sums[2], sums[3]));
    double lanes[4];
    _mm256_storeu_pd(lanes, sum);
    double dot = (lanes[0] + lanes[1]) + (lanes[2] + lanes[3]);
    for (; i < count; ++i) dot += x[i] * y[i];
    return dot;
}

inline double shared_correlation(const double* x, const double* y, U shared) {
    size_t count = __builtin_popcountll(shared);
    if (count < 2) return 0;
    double mx = 0, my = 0;
    for (U mask = shared; mask; mask &= mask - 1) {
        unsigned i = trailing(mask);
        mx += x[i];
        my += y[i];
    }
    mx /= count;
    my /= count;
    double xx = 0, yy = 0, xy = 0;
    for (U mask = shared; mask; mask &= mask - 1) {
        unsigned i = trailing(mask);
        double dx = x[i] - mx, dy = y[i] - my;
        xx += dx * dx;
        yy += dy * dy;
        xy += dx * dy;
    }
    return xx && yy ? xy / (std::sqrt(xx) * std::sqrt(yy)) : 0;
}

struct SketchEdge { int32_t channel; double weight; };
struct BestNeighbors {
    std::vector<SketchEdge> edges;
    explicit BestNeighbors(size_t budget) : edges(budget) {}
    size_t size = 0;

    static bool better(SketchEdge a, SketchEdge b) {
        return a.weight > b.weight || (a.weight == b.weight && a.channel < b.channel);
    }
    void add(SketchEdge edge) {
        auto end = edges.begin() + size;
        if (size < edges.size()) {
            *end = edge;
            ++size;
            std::push_heap(edges.begin(), end + 1, better);
        } else if (better(edge, edges.front())) {
            std::pop_heap(edges.begin(), end, better);
            end[-1] = edge;
            std::push_heap(edges.begin(), end, better);
        }
    }
};

// Count only the occupied byte values in each lane. Estimate the cost of
// outliers by their frequency instead of charging their width to every row.
inline double shuffled_sketch_bits(const U* words, size_t count) {
    if (!count) return 64.;
    unsigned lanes = width(std::accumulate(words, words + count, U(0), std::bit_or<U>()));
    lanes = (lanes + 7) / 8;
    static const auto count_log = [] {
        std::array<double, sketch_size + 1> terms{};
        for (size_t i = 1; i < terms.size(); ++i) terms[i] = i * std::log2(double(i));
        return terms;
    }();
    double bits = 0.;
    for (unsigned lane = 0; lane < lanes; ++lane) {
        uint8_t histogram[256]{};
        uint8_t seen[sketch_size];
        size_t distinct = 0;
        for (size_t i = 0; i < count; ++i) {
            uint8_t byte = uint8_t(words[i] >> (8 * lane));
            if (!histogram[byte]++) seen[distinct++] = byte;
        }
        double total = count_log[count];
        for (size_t i = 0; i < distinct; ++i) total -= count_log[histogram[seen[i]]];
        // Correct downward bias in sparsely sampled, high-entropy lanes.
        bits += std::min(8., (total + .72 * (distinct - 1)) / count);
    }
    return bits;
}

inline double residual_sketch_cost(const U* anchor, const U* target,
                                   const U* anchor_next, const U* target_next,
                                   const DecimalPoint* x, const DecimalPoint* y,
                                   const DecimalPoint* x_next, const DecimalPoint* y_next,
                                   size_t count, size_t rows, bool allow_zstd_residual) {
    bool decimal = x && y;
    IntegerModel integer_model{};
    FloatModel float_model{};
    if (decimal)
        integer_model = mv_a_model(count, [&](size_t i) { return x[i]; }, [&](size_t i) { return y[i]; });
    else
        float_model = mv_b_model(anchor, target, count);

    // Preserve the routing decisions of the published 1,024-row layout,
    // including its final partial chunk.
    const bool legacy_granularity = rows <= 1024;
    ResidualBounds whole, whole_deltas, block, deltas;
    size_t block_start = 0, block_samples = 0, delta_block_samples = 0;
    size_t mini_blocks_seen = 0, delta_blocks_seen = 0, mini_bits = 0, delta_bits = 0;
    size_t patches = 0;
    bool whole_deltas_valid = false;
    auto finish_block = [&] {
        size_t length = std::min(residual_block, rows - block_start);
        if (legacy_granularity || block_samples >= 4) {
            mini_bits += block.cost(length);
            ++mini_blocks_seen;
        }
        if (legacy_granularity || delta_block_samples >= 4) {
            delta_bits += (delta_block_samples ? deltas : block).cost(length);
            ++delta_blocks_seen;
        }
        block = {};
        deltas = {};
        block_samples = delta_block_samples = 0;
    };
    I placeholder = 0;
    bool shuffle = !decimal && allow_zstd_residual;
    U words[sketch_size], delta_words[sketch_size];
    size_t delta_count = 0;
    for (size_t i = 0; i < count; ++i) {
        I word;
        if (decimal) {
            if (mv_a_residual(integer_model, x[i], y[i], word)) placeholder = word;
            else { ++patches; word = placeholder; }
        } else {
            word = mv_b_residual(float_model, anchor[i], target[i]);
        }
        size_t row = sketch_row(i, rows, count);
        size_t start = row / residual_block * residual_block;
        if (start != block_start) {
            finish_block();
            block_start = start;
        }
        if (shuffle) words[i] = U(word) ^ sign;
        whole.add(word);
        block.add(word);
        ++block_samples;
        auto raw = [&](I residual) { return decimal ? U(residual) : unzigzag(U(residual) ^ sign); };
        if (!i) {
            deltas.add(signed_word(zigzag(raw(word)) ^ sign));
            ++delta_block_samples;
        }
        const bool same_block = (row + 1) / residual_block == row / residual_block;
        if (row + 1 < rows && (!legacy_granularity || shuffle || same_block)) {
            I next;
            if (decimal) {
                if (!mv_a_residual(integer_model, x_next[i], y_next[i], next)) next = word;
            } else {
                next = mv_b_residual(float_model, anchor_next[i], target_next[i]);
            }
            U delta = zigzag(raw(next) - raw(word));
            const I delta_word = signed_word(delta ^ sign);
            if (!legacy_granularity) {
                whole_deltas.add(delta_word);
                whole_deltas_valid = true;
            }
            if (shuffle) delta_words[delta_count++] = delta;
            if (same_block) {
                deltas.add(delta_word);
                ++delta_block_samples;
            }
        }
    }
    finish_block();
    // Large chunks may have gaps between sampled mini-blocks.
    double total_blocks = (rows - 1) / residual_block + 1;
    double residual = std::min(double(whole.cost(rows)),
                               whole_deltas_valid ? double(whole_deltas.cost(rows)) : double(whole.cost(rows)));
    if (mini_blocks_seen)
        residual = std::min(residual, mini_bits * total_blocks / mini_blocks_seen);
    if (delta_blocks_seen)
        residual = std::min(residual, delta_bits * total_blocks / delta_blocks_seen);
    if (shuffle) {
        double rate = std::min(shuffled_sketch_bits(words, count),
                               shuffled_sketch_bits(delta_words, delta_count));
        residual = std::min(residual, rate * rows + 80.);
    }
    unsigned index_width = width(rows - 1);
    double patch_bits = decimal ? 8 + index_width + 1 +
        double(patches) / count * rows * (index_width + 64) : 0;
    return (residual + patch_bits + 128 + 8 + 8 * 9) / rows;
}

struct TreeEdge {
    int32_t parent, child;
    double weight;
    bool reverse = false;
};

inline bool heavier_edge(const TreeEdge& a, const TreeEdge& b) {
    if (a.weight != b.weight) return a.weight > b.weight;
    if (a.parent != b.parent) return a.parent < b.parent;
    return a.child < b.child;
}

inline void build_bounded_forest(const std::vector<std::vector<SketchEdge>>& targets,
                                 int max_depth, const int32_t* previous, int32_t* parents) {
    const size_t cols = targets.size();
    std::vector<int> depths(cols, -1);
    auto lower_priority = [](const TreeEdge& a, const TreeEdge& b) { return heavier_edge(b, a); };
    for (;;) {
        int32_t root = -1;
        double best_weight = 0;
        size_t best_retained = 0;
        for (size_t anchor = 0; anchor < cols; ++anchor) {
            if (depths[anchor] >= 0) continue;
            long double weight = 0;
            size_t retained = 0;
            for (auto edge : targets[anchor]) {
                if (depths[edge.channel] >= 0) continue;
                weight += edge.weight;
                retained += previous && previous[edge.channel] == int32_t(anchor);
            }
            if (double(weight) > best_weight ||
                (double(weight) == best_weight && retained > best_retained)) {
                root = int32_t(anchor);
                best_weight = double(weight);
                best_retained = retained;
            }
        }
        if (root < 0) return;

        std::priority_queue<TreeEdge, std::vector<TreeEdge>, decltype(lower_priority)> frontier(lower_priority);
        auto add_edges = [&](int32_t anchor) {
            for (auto edge : targets[anchor])
                if (depths[edge.channel] < 0) frontier.push({anchor, edge.channel, edge.weight});
        };
        depths[root] = 0;
        add_edges(root);
        while (!frontier.empty()) {
            TreeEdge edge = frontier.top();
            frontier.pop();
            if (depths[edge.child] >= 0) continue;
            parents[edge.child] = edge.parent;
            depths[edge.child] = depths[edge.parent] + 1;
            if (depths[edge.child] < max_depth) add_edges(edge.child);
        }
    }
}

inline void build_unbounded_forest(const std::vector<std::vector<SketchEdge>>& targets,
                                   double delta, const int32_t* previous, int32_t* parents) {
    const size_t cols = targets.size();
    std::vector<TreeEdge> edges;
    for (size_t anchor = 0; anchor < cols; ++anchor) {
        for (auto edge : targets[anchor]) {
            int32_t child = edge.channel;
            const auto& incoming = targets[child];
            auto peer = std::lower_bound(incoming.begin(), incoming.end(), int32_t(anchor),
                [](SketchEdge candidate, int32_t index) { return candidate.channel < index; });
            bool reverse = peer != incoming.end() && peer->channel == int32_t(anchor);
            if (reverse && int32_t(anchor) > child) continue;
            bool retained = previous && (previous[child] == int32_t(anchor) ||
                                         (reverse && previous[anchor] == child));
            edges.push_back({int32_t(anchor), child, edge.weight * (retained ? 1 + delta : 1), reverse});
        }
    }
    std::sort(edges.begin(), edges.end(), heavier_edge);

    std::vector<int32_t> components(cols);
    std::iota(components.begin(), components.end(), 0);
    std::vector<size_t> sizes(cols, 1);
    std::vector<bool> feasible(cols, true);
    std::vector<std::list<int32_t>> roots(cols);
    std::vector<std::vector<int32_t>> tree(cols);
    std::vector<double> degree(cols);
    for (size_t j = 0; j < cols; ++j) roots[j].push_back(int32_t(j));

    auto find = [&](int32_t node) {
        while (components[node] != node) {
            components[node] = components[components[node]];
            node = components[node];
        }
        return node;
    };
    auto clear_roots = [&](int32_t component) {
        for (auto node : roots[component]) feasible[node] = false;
        roots[component].clear();
    };
    for (auto edge : edges) {
        auto a = find(edge.parent), b = find(edge.child);
        if (a == b) continue;
        // A directional cost gate may forbid rerooting a component at an edge endpoint.
        bool root_on_a = feasible[edge.child];
        bool root_on_b = edge.reverse && feasible[edge.parent];
        if (!root_on_a && !root_on_b) continue;
        if (!root_on_a) clear_roots(a);
        if (!root_on_b) clear_roots(b);
        if (sizes[a] < sizes[b]) std::swap(a, b);
        components[b] = a;
        sizes[a] += sizes[b];
        roots[a].splice(roots[a].end(), roots[b]);
        tree[edge.parent].push_back(edge.child);
        tree[edge.child].push_back(edge.parent);
        degree[edge.parent] += edge.weight;
        degree[edge.child] += edge.weight;
    }
    std::vector<int32_t> pending;
    for (const auto& candidates : roots) {
        if (candidates.empty()) continue;
        auto root = *std::max_element(candidates.begin(), candidates.end(), [&](int32_t a, int32_t b) {
            return degree[a] != degree[b] ? degree[a] < degree[b] : a > b;
        });
        pending.push_back(root);
        while (!pending.empty()) {
            auto node = pending.back();
            pending.pop_back();
            for (auto child : tree[node]) {
                if (child == parents[node]) continue;
                parents[child] = node;
                pending.push_back(child);
            }
        }
    }
}

inline void build_deep_forest(const std::vector<std::vector<SketchEdge>>& targets,
                              int max_depth, double delta, const int32_t* previous, int32_t* parents) {
    if (max_depth == 0) build_unbounded_forest(targets, delta, previous, parents);
    else build_bounded_forest(targets, max_depth, previous, parents);
}

inline void build_corr_forest(const double* chunk, size_t rows, size_t cols,
                              double threshold, double delta, bool fallback,
                              const int32_t* previous, const double* features, int32_t* parents,
                              int max_depth, bool allow_zstd_residual = true,
                              bool reuse_forest = false, size_t top_k = neighbor_limit,
                              bool* reused = nullptr) {
    if (reused) *reused = false;
    if (!cols) return;
    std::fill_n(parents, cols, -1);
    if (rows < 2 || cols < 2) return;
    allow_zstd_residual = allow_zstd_residual && rows >= 64 && bool(residual_zstd());
    const size_t count = std::min(rows, sketch_size);
    const U full = mask(count);
    std::vector<U> sketch(cols * count), adjacent(fallback ? cols * count : 0), valid(cols);
    std::vector<double> normalized(cols * count), unit(cols * count);
    for (size_t i = 0; i < count; ++i) {
        size_t k = sketch_row(i, rows, count);
        const double* row = chunk + k * cols;
        for (size_t j = 0; j < cols; ++j) {
            sketch[j * count + i] = bits(row[j]);
            if (fallback) adjacent[j * count + i] = bits(row[(k + 1 < rows ? cols : 0) + j]);
        }
    }
    std::vector<DecimalPoint> decimals(fallback ? cols * count : 0);
    std::vector<DecimalPoint> next_decimals(decimals.size());
    std::vector<const DecimalPoint*> decimal_columns(cols, nullptr), next_columns(cols, nullptr);
    std::vector<double> baselines(cols);
    for (size_t j = 0; j < cols; ++j) {
        const U* raw = sketch.data() + j * count;
        double* scaled_values = normalized.data() + j * count;
        double* centered = unit.data() + j * count;
        double scale = 0;
        for (size_t i = 0; i < count; ++i) {
            double v = value(raw[i]);
            if (std::isfinite(v)) {
                valid[j] |= U(1) << i;
                scale = std::max(scale, std::abs(v));
                scaled_values[i] = v;
            }
        }
        if (scale > 0) {
            double mean = 0;
            for (size_t i = 0; i < count; ++i) {
                scaled_values[i] /= scale;
                mean += scaled_values[i];
            }
            if (valid[j] == full) {
                mean /= count;
                for (size_t i = 0; i < count; ++i) centered[i] = scaled_values[i] - mean;
                double norm = std::sqrt(sketch_dot(centered, centered, count));
                if (norm > 0)
                    for (size_t i = 0; i < count; ++i) centered[i] /= norm;
            }
        }
        if (!fallback) continue;
        double fit = features[decimal_fit_rate * cols + j];
        double entropy = features[byte_entropy * cols + j];
        double uni_byte_cost = entropy * 8. * (fit >= .85 || entropy < 4.5 ? .85 : 1.);
        double baseline = std::min(features[diff_bitwidth * cols + j], uni_byte_cost);
        if (fit >= 0.85) {
            auto* points = decimals.data() + j * count;
            auto* next_points = next_decimals.data() + j * count;
            decimal_columns[j] = points;
            next_columns[j] = next_points;
            unsigned exponent = decimal_scale(raw, count);
            ResidualBounds range;
            for (size_t i = 0; i < count; ++i) {
                points[i] = decimal_point(raw[i], exponent);
                next_points[i] = decimal_point(adjacent[j * count + i], exponent);
                if (points[i].valid) range.add(points[i].integer);
            }
            if (fit == 1. && range.low <= range.high)
                baseline = std::min(baseline, double(range.bit_width()));
        }
        if (features[repeat_rate * cols + j] >= 0.70) baseline = 0;
        baselines[j] = baseline;
    }

    std::vector<std::vector<SketchEdge>> targets(cols);
    std::vector<std::vector<int32_t>> incoming(cols);
    auto edge_gain = [&](size_t anchor, size_t target, double correlation) {
        if (correlation <= 0 || correlation < threshold) return 0.;
        double gain = correlation;
        if (fallback) {
            double baseline = baselines[target];
            if (baseline <= 0) return 0.;
            double margin = !previous || previous[target] == int32_t(anchor)
                ? delta : std::min(1., 1.5 * delta);
            gain = baseline - residual_sketch_cost(sketch.data() + anchor * count,
                sketch.data() + target * count, adjacent.data() + anchor * count,
                adjacent.data() + target * count, decimal_columns[anchor], decimal_columns[target],
                next_columns[anchor], next_columns[target], count, rows, allow_zstd_residual);
            if (gain <= margin * baseline) return 0.;
        }
        return gain;
    };
    auto live_correlation = [&](size_t left, size_t right) {
        U shared = valid[left] & valid[right];
        double corr = shared == full
            ? sketch_dot(unit.data() + left * count, unit.data() + right * count, count)
            : shared_correlation(normalized.data() + left * count,
                                 normalized.data() + right * count, shared);
        return std::min(std::abs(corr), 1.);
    };
    if (reuse_forest && previous) {
        size_t active = 0, retained = 0;
        for (size_t target = 0; target < cols; ++target) {
            int32_t anchor = previous[target];
            if (anchor < 0 || size_t(anchor) >= cols || size_t(anchor) == target) continue;
            ++active;
            if (edge_gain(anchor, target, live_correlation(anchor, target)) > 0) {
                parents[target] = anchor;
                ++retained;
            }
        }
        if (active && retained * 100 >= active * 85) {
            if (reused) *reused = true;
            return;
        }
        std::fill_n(parents, cols, -1);
    }
    std::vector<BestNeighbors> candidates;
    if (top_k && top_k < cols) {
        candidates.reserve(cols);
        for (size_t j = 0; j < cols; ++j) candidates.emplace_back(top_k);
    }
    auto add_edge = [&](size_t anchor, size_t target, double correlation) {
        double gain = edge_gain(anchor, target, correlation);
        if (gain <= 0) return;
        targets[anchor].push_back({int32_t(target), gain});
        if (max_depth == 1) incoming[target].push_back(int32_t(anchor));
    };
    for (size_t left = 0; left < cols; ++left) {
        for (size_t right = left + 1; right < cols; ++right) {
            if (fallback && baselines[left] <= 0 && baselines[right] <= 0) continue;
            double weight = live_correlation(left, right);
            if (weight <= 0 || weight < threshold) continue;
            if (candidates.empty()) {
                add_edge(left, right, weight);
                add_edge(right, left, weight);
            } else {
                candidates[left].add({int32_t(right), weight});
                candidates[right].add({int32_t(left), weight});
            }
        }
    }
    for (size_t target = 0; target < candidates.size(); ++target) {
        int32_t prior = previous ? previous[target] : -1;
        auto& shortlist = candidates[target];
        auto end = shortlist.edges.begin() + shortlist.size;
        if (prior >= 0 && size_t(prior) < cols && size_t(prior) != target &&
            std::none_of(shortlist.edges.begin(), end, [&](SketchEdge edge) { return edge.channel == prior; })) {
            double weight = live_correlation(prior, target);
            if (weight > 0 && weight >= threshold) {
                // Reserve a slot for a qualifying previous parent, keeping the same budget.
                if (shortlist.size == top_k) shortlist.edges.front() = {prior, weight};
                else {
                    *end = {prior, weight};
                    ++end;
                }
            }
        }
        for (auto it = shortlist.edges.begin(); it != end; ++it)
            add_edge(it->channel, target, it->weight);
    }

    if (max_depth != 1) {
        build_deep_forest(targets, max_depth, delta, previous, parents);
        return;
    }

    struct Star { double weight = 0; size_t retained = 0; };
    std::vector<Star> scores(cols);
    std::vector<bool> remaining(cols, true), dirty(cols, true);
    for (;;) {
        size_t best = cols;
        Star best_score;
        for (size_t anchor = 0; anchor < cols; ++anchor) {
            if (!remaining[anchor]) continue;
            if (dirty[anchor]) {
                long double weight = 0;
                size_t retained = 0;
                for (auto edge : targets[anchor]) {
                    if (!remaining[edge.channel]) continue;
                    weight += edge.weight;
                    retained += previous && previous[edge.channel] == int32_t(anchor);
                }
                scores[anchor] = {double(weight), retained};
                dirty[anchor] = false;
            }
            Star score = scores[anchor];
            if (score.weight > best_score.weight ||
                (score.weight == best_score.weight && score.retained > best_score.retained)) {
                best = anchor;
                best_score = score;
            }
        }
        if (best == cols) break;
        auto remove = [&](size_t channel) {
            remaining[channel] = false;
            for (auto anchor : incoming[channel]) dirty[anchor] = true;
        };
        remove(best);
        for (auto edge : targets[best]) {
            if (!remaining[edge.channel]) continue;
            parents[edge.channel] = int32_t(best);
            remove(edge.channel);
        }
    }
}
}
