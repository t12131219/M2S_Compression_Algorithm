#pragma once

#include "mv_residual.hpp"
#include <array>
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

inline void extract_chunk_features(const double* chunk, size_t rows, size_t cols, double* out) {
    const size_t count = std::min(rows, sketch_size);
    if (!cols) return;
    std::array<double, 8 * sketch_size + 1> entropy_terms;
    entropy_terms[0] = 0;
    for (size_t hits = 1; hits <= 8 * count; ++hits) {
        double p = hits / (8. * count);
        entropy_terms[hits] = p * std::log2(p);
    }
    // Process nearby channels together so each selected row supplies whole cache lines.
    constexpr size_t block_size = 16;
    for (size_t start = 0; start < cols; start += block_size) {
        U samples[block_size][sketch_size];
        size_t block = std::min(block_size, cols - start);
        for (size_t i = 0; i < count; ++i) {
            const double* row = chunk + sketch_row(i, rows, count) * cols + start;
            for (size_t j = 0; j < block; ++j) samples[j][i] = bits(row[j]);
        }
        for (size_t j = 0; j < block; ++j) {
            const U* sample = samples[j];
            unsigned counts[256]{};
            size_t repeats = 0, zeros = 0;
            U raw_diff = 0;
            for (size_t i = 0; i < count; ++i) {
                U raw = sample[i];
                for (unsigned byte = 0; byte < 64; byte += 8) ++counts[(raw >> byte) & 255];
                if (i) {
                    U pair = raw ^ sample[i - 1];
                    repeats += pair == 0;
                    zeros += leading(pair);
                    raw_diff = std::max(raw_diff, zigzag(ordered(raw) - ordered(sample[i - 1])));
                }
            }

            size_t best = 0;
            unsigned exponent = 0;
            I integers[sketch_size];
            for (unsigned e = 0; e < 16 && best < count; ++e) {
                size_t hits = 0;
                for (size_t i = 0; i < count; ++i) {
                    U raw = sample[i];
                    if (!decimal_input(raw)) continue;
                    double rounded = _mm_cvtsd_f64(_mm_round_sd(
                        _mm_setzero_pd(), _mm_set_sd(value(raw) * powers[e]),
                        _MM_FROUND_TO_NEAREST_INT | _MM_FROUND_NO_EXC));
                    // Scaled -0 compares by bits, just as in NumPy.
                    if (rounded >= -0x1p63 && rounded < 0x1p63 &&
                        bits(rounded / powers[e]) == raw) {
                        ++hits;
                        integers[i] = I(rounded);
                    }
                }
                if (hits > best) { best = hits; exponent = e; }
            }

            unsigned diff = width(raw_diff);
            if (best == count) {
                I max_abs = std::numeric_limits<I>::min();
                for (size_t i = 1; i < count; ++i) {
                    U difference = U(integers[i]) - U(integers[i - 1]);
                    I abs_diff = signed_word(difference & sign ? U(0) - difference : difference);
                    max_abs = std::max(max_abs, abs_diff);
                }
                // NumPy's int64 absolute value wraps at INT64_MIN.
                diff = count < 2 ? 0 : max_abs < 0 ? 64 : width(U(max_abs) << 1);
            }
            double entropy[4]{};
            for (size_t i = 0; i < 256; i += 4)
                for (size_t lane = 0; lane < 4; ++lane)
                    entropy[lane] += entropy_terms[counts[i + lane]];
            double pairs = count > 1 ? count - 1 : 1;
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
    std::array<SketchEdge, neighbor_limit> edges;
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

inline double residual_sketch_cost(const U* anchor, const U* target,
                                   const DecimalPoint* x, const DecimalPoint* y,
                                   size_t count, size_t rows) {
    constexpr size_t common_header = 128 + 64 + 7;
    size_t header = common_header, patch_bits = 0;
    I low = std::numeric_limits<I>::max(), high = std::numeric_limits<I>::min();
    auto include = [&](I residual) {
        low = std::min(low, residual);
        high = std::max(high, residual);
    };
    if (x && y) {
        unsigned index_width = width(count - 1);
        header += 8 + index_width + 1;
        auto model = mv_a_model(count, [&](size_t i) { return x[i]; },
                                      [&](size_t i) { return y[i]; });
        size_t patches = 0;
        for (size_t i = 0; i < count; ++i) {
            I residual;
            if (mv_a_residual(model, x[i], y[i], residual)) include(residual);
            else ++patches;
        }
        // The encoder substitutes the last valid residual for patches, or 0 if all patched.
        if (patches == count) include(0);
        patch_bits = patches * (index_width + 64);
    } else {
        auto model = mv_b_model(anchor, target, count);
        for (size_t i = 0; i < count; ++i) include(mv_b_residual(model, anchor[i], target[i]));
    }
    size_t payload_bits = header + count * width(U(high) - U(low)) + patch_bits;
    size_t padded_bits = (payload_bits + 7) & ~size_t(7);
    return double(padded_bits - header) / count + double(header + 8 * 9) / rows;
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
                              int max_depth) {
    if (!cols) return;
    std::fill_n(parents, cols, -1);
    if (rows < 2 || cols < 2) return;
    const size_t count = std::min(rows, sketch_size);
    const U full = mask(count);
    std::vector<U> sketch(cols * count), valid(cols);
    std::vector<double> normalized(cols * count), unit(cols * count);
    for (size_t i = 0; i < count; ++i) {
        const double* row = chunk + sketch_row(i, rows, count) * cols;
        for (size_t j = 0; j < cols; ++j) sketch[j * count + i] = bits(row[j]);
    }
    std::vector<DecimalPoint> decimals(fallback ? cols * count : 0);
    std::vector<const DecimalPoint*> decimal_columns(cols, nullptr);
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
        if (fallback && features[decimal_fit_rate * cols + j] >= 0.85) {
            auto* points = decimals.data() + j * count;
            decimal_columns[j] = points;
            unsigned exponent = decimal_scale(raw, count);
            for (size_t i = 0; i < count; ++i) points[i] = decimal_point(raw[i], exponent);
        }
    }

    // Each target shortlists its best potential parents, independently of edge direction.
    std::vector<BestNeighbors> candidates(max_depth == 1 ? cols : 0);
    std::vector<std::vector<SketchEdge>> all_candidates(max_depth == 1 ? 0 : cols);
    for (size_t left = 0; left < cols; ++left) {
        for (size_t right = left + 1; right < cols; ++right) {
            U shared = valid[left] & valid[right];
            double corr = shared == full
                ? sketch_dot(unit.data() + left * count, unit.data() + right * count, count)
                : shared_correlation(normalized.data() + left * count,
                                     normalized.data() + right * count, shared);
            double weight = std::min(std::abs(corr), 1.);
            if (weight > 0 && weight >= threshold) {
                if (max_depth == 1) {
                    candidates[left].add({int32_t(right), weight});
                    candidates[right].add({int32_t(left), weight});
                } else {
                    all_candidates[left].push_back({int32_t(right), weight});
                    all_candidates[right].push_back({int32_t(left), weight});
                }
            }
        }
    }

    std::vector<std::vector<SketchEdge>> targets(cols);
    for (size_t target = 0; target < cols; ++target) {
        auto* shortlist = max_depth == 1 ? &candidates[target] : nullptr;
        auto* edges = shortlist ? shortlist->edges.data() : all_candidates[target].data();
        size_t count_edges = shortlist ? shortlist->size : all_candidates[target].size();
        double baseline = fallback ? std::min(features[diff_bitwidth * cols + target],
                                              features[byte_entropy * cols + target] * 8. * 0.85) : 0;
        size_t accepted = 0;
        for (size_t i = 0; i < count_edges; ++i) {
            auto edge = edges[i];
            int32_t anchor = edge.channel;
            if (fallback) {
                double margin = !previous || previous[target] == anchor ? delta : std::min(1., 1.5 * delta);
                if (!baseline || residual_sketch_cost(sketch.data() + anchor * count,
                    sketch.data() + target * count, decimal_columns[anchor],
                    decimal_columns[target], count, rows) >= baseline * (1. - margin)) continue;
            }
            targets[anchor].push_back({int32_t(target), edge.weight});
            if (shortlist) edges[accepted++] = edge;
        }
        if (shortlist) shortlist->size = accepted;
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
            const auto& incoming = candidates[channel];
            for (size_t i = 0; i < incoming.size; ++i) dirty[incoming.edges[i].channel] = true;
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
