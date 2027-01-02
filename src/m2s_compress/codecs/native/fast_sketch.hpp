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

inline void extract_chunk_features_transposed(const U* transposed, size_t rows, size_t cols, double* out) {
    const size_t count = std::min(rows, sketch_size);
    if (!cols) return;
    const size_t pair_count = rows ? std::min(rows - 1, sketch_size) : 0;
    std::array<double, 8 * sketch_size + 1> entropy_terms;
    entropy_terms[0] = 0;
    for (size_t hits = 1; hits <= 8 * count; ++hits) {
        double p = hits / (8. * count);
        entropy_terms[hits] = p * std::log2(p);
    }
    size_t row_idx[sketch_size], pair_idx[sketch_size];
    for (size_t i = 0; i < count; ++i) row_idx[i] = sketch_row(i, rows, count);
    if (pair_count) {
        const size_t span = rows - 1;
        for (size_t i = 0; i < pair_count; ++i)
            pair_idx[i] = i * (span / pair_count) + (i * (span % pair_count) + span / 2) / pair_count;
    }
    const double pairs = std::max(size_t(1), pair_count);
    for (size_t j = 0; j < cols; ++j) {
        const U* col = transposed + j * rows;
        U samples[sketch_size];
        unsigned counts[256]{};
        for (size_t i = 0; i < count; ++i) {
            U w = col[row_idx[i]];
            samples[i] = w;
            for (unsigned byte = 0; byte < 64; byte += 8)
                ++counts[(w >> byte) & 255];
        }

        size_t best = 0;
        unsigned exponent = 0;
        for (unsigned e = 0; e < 16 && best < count; ++e) {
            size_t hits = 0;
            for (size_t i = 0; i < count; ++i) {
                I integer;
                hits += sketch_scaled(samples[i], e, integer);
            }
            if (hits > best) { best = hits; exponent = e; }
        }

        size_t repeats = 0, zeros = 0;
        U raw_diff = 0;
        unsigned decimal_diff = 0;
        bool decimal_pairs = best == count;
        for (size_t i = 0; i < pair_count; ++i) {
            const size_t k = pair_idx[i];
            U a = col[k], b = col[k + 1], pair = a ^ b;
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
        double* column = out + j;
        column[decimal_fit_rate * cols] = best / double(std::max(size_t(1), count));
        column[decimal_exp * cols] = exponent;
        column[repeat_rate * cols] = repeats / pairs;
        column[xor_lz_ratio * cols] = zeros / (64. * pairs);
        column[diff_bitwidth * cols] = diff;
        column[byte_entropy * cols] = count
            ? -((entropy[0] + entropy[1]) + (entropy[2] + entropy[3])) : 0.;
    }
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

inline void scale_words_avx2(const U* words, size_t n, unsigned exponent, DecimalPoint* dst, ResidualBounds* range = nullptr) {
    const __m256d factor = _mm256_set1_pd(powers[exponent]);
    const __m256d sign_mask = _mm256_set1_pd(-0.);
    const __m256d half = _mm256_set1_pd(.5);
    const __m256d high_bound = _mm256_set1_pd(0x1p63);
    const __m256d low_bound = _mm256_set1_pd(-0x1p63);
    const __m256d one_d = _mm256_set1_pd(1.);
    const __m256i exp_mask = _mm256_set1_epi64x(0x7ff0000000000000LL);
    const __m256i zero = _mm256_setzero_si256();
    const __m256i one = _mm256_set1_epi64x(-1);
    size_t i = 0;
    for (; i + 4 <= n; i += 4) {
        __m256i w = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(words + i));
        __m256i exp = _mm256_and_si256(w, exp_mask);
        __m256i invalid = _mm256_or_si256(_mm256_cmpeq_epi64(exp, zero), _mm256_cmpeq_epi64(exp, exp_mask));
        __m256i valid = _mm256_or_si256(_mm256_andnot_si256(invalid, one), _mm256_cmpeq_epi64(w, zero));
        __m256d raw0 = _mm256_castsi256_pd(_mm256_and_si256(w, valid));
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
        int mask = _mm256_movemask_pd(_mm256_and_pd(valid_d, _mm256_and_pd(rt, _mm256_and_pd(lo, hi))));
        alignas(32) double lanes[4];
        _mm256_store_pd(lanes, rounded);
        for (unsigned lane = 0; lane < 4; ++lane) {
            if ((mask >> lane) & 1) {
                I iv = I(lanes[lane]);
                dst[i + lane] = {iv, true};
                if (range) range->add(iv);
            } else {
                dst[i + lane] = {0, false};
            }
        }
    }
    for (; i < n; ++i) {
        dst[i] = decimal_point(words[i], exponent);
        if (range && dst[i].valid) range->add(dst[i].integer);
    }
}

inline unsigned decimal_scale_fast(const U* data, size_t count) {
    size_t best = 0;
    unsigned exponent = 0;
    const __m256d sign_mask = _mm256_set1_pd(-0.);
    const __m256d half = _mm256_set1_pd(.5);
    const __m256d high_bound = _mm256_set1_pd(0x1p63);
    const __m256d low_bound = _mm256_set1_pd(-0x1p63);
    const __m256d one_d = _mm256_set1_pd(1.);
    const __m256i exp_mask = _mm256_set1_epi64x(0x7ff0000000000000LL);
    const __m256i zero = _mm256_setzero_si256();
    const __m256i one = _mm256_set1_epi64x(-1);
    for (unsigned e = 0; e <= 15; ++e) {
        const __m256d factor = _mm256_set1_pd(powers[e]);
        size_t hits = 0, j = 0;
        for (; j + 4 <= count; j += 4) {
            __m256i w = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(data + j));
            __m256i exp = _mm256_and_si256(w, exp_mask);
            __m256i invalid = _mm256_or_si256(_mm256_cmpeq_epi64(exp, zero), _mm256_cmpeq_epi64(exp, exp_mask));
            __m256i valid = _mm256_or_si256(_mm256_andnot_si256(invalid, one), _mm256_cmpeq_epi64(w, zero));
            __m256d raw0 = _mm256_castsi256_pd(_mm256_and_si256(w, valid));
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
            int mask = _mm256_movemask_pd(_mm256_and_pd(valid_d, _mm256_and_pd(rt, _mm256_and_pd(lo, hi))));
            hits += size_t(__builtin_popcount(unsigned(mask)));
        }
        for (; j < count; ++j) {
            I integer;
            hits += scaled(data[j], e, 0, integer);
        }
        if (hits > best) { best = hits; exponent = e; }
        if (hits == count) break;
    }
    return exponent;
}

inline double residual_sketch_cost(const U* anchor, const U* target,
                                   const U* anchor_next, const U* target_next,
                                   const DecimalPoint* x, const DecimalPoint* y,
                                   const DecimalPoint* x_next, const DecimalPoint* y_next,
                                   size_t count, size_t rows, bool allow_zstd_residual,
                                   const size_t* row_idx = nullptr) {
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
        static_assert((residual_block & (residual_block - 1)) == 0, "residual_block must be a power of two");
        size_t row = row_idx ? row_idx[i] : sketch_row(i, rows, count);
        size_t start = row & ~(residual_block - 1);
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
        const bool same_block = ((row + 1) & ~(residual_block - 1)) == start;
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

struct GraphWorkspace {
    std::vector<U> sketch, adjacent, valid;
    std::vector<double> normalized, unit, baselines;
    std::vector<float> unit_f32, corr_strip;
    std::vector<DecimalPoint> decimals, next_decimals;
    std::vector<const DecimalPoint*> decimal_columns, next_columns;
    std::vector<uint8_t> decimal_ready;
    std::vector<std::vector<SketchEdge>> targets;
    std::vector<std::vector<int32_t>> incoming;
    std::vector<BestNeighbors> candidates;
};

inline __m128 hsum4_ps(__m256 c0, __m256 c1, __m256 c2, __m256 c3) {
    __m256 t0 = _mm256_hadd_ps(c0, c1);
    __m256 t1 = _mm256_hadd_ps(c2, c3);
    __m256 t2 = _mm256_hadd_ps(t0, t1);
    return _mm_add_ps(_mm256_castps256_ps128(t2), _mm256_extractf128_ps(t2, 1));
}

inline float dot64_f32(const float* a, const float* b) {
    __m256 s0 = _mm256_setzero_ps(), s1 = _mm256_setzero_ps();
    for (size_t k = 0; k < 64; k += 16) {
        s0 = _mm256_fmadd_ps(_mm256_loadu_ps(a + k), _mm256_loadu_ps(b + k), s0);
        s1 = _mm256_fmadd_ps(_mm256_loadu_ps(a + k + 8), _mm256_loadu_ps(b + k + 8), s1);
    }
    __m256 s = _mm256_add_ps(s0, s1);
    __m128 lo = _mm_add_ps(_mm256_castps256_ps128(s), _mm256_extractf128_ps(s, 1));
    lo = _mm_hadd_ps(lo, lo);
    lo = _mm_hadd_ps(lo, lo);
    return _mm_cvtss_f32(lo);
}

inline void gemm_strip_f32(const float* unit_f32, size_t cols, size_t bi, size_t i_end, float* strip) {
    constexpr size_t tile = 32;
    for (size_t bj = bi; bj < cols; bj += tile) {
        const size_t j_end = std::min(cols, bj + tile);
        size_t ii = bi;
        for (; ii + 2 <= i_end; ii += 2) {
            const float* a0 = unit_f32 + ii * sketch_size;
            const float* a1 = a0 + sketch_size;
            float* out0 = strip + (ii - bi) * cols;
            float* out1 = out0 + cols;
            size_t jj = bj;
            for (; jj + 4 <= j_end; jj += 4) {
                const float* b0 = unit_f32 + jj * sketch_size;
                const float* b1 = b0 + sketch_size;
                const float* b2 = b1 + sketch_size;
                const float* b3 = b2 + sketch_size;
                __m256 c00 = _mm256_setzero_ps(), c01 = _mm256_setzero_ps();
                __m256 c02 = _mm256_setzero_ps(), c03 = _mm256_setzero_ps();
                __m256 c10 = _mm256_setzero_ps(), c11 = _mm256_setzero_ps();
                __m256 c12 = _mm256_setzero_ps(), c13 = _mm256_setzero_ps();
                for (size_t k = 0; k < sketch_size; k += 8) {
                    __m256 va0 = _mm256_loadu_ps(a0 + k);
                    __m256 va1 = _mm256_loadu_ps(a1 + k);
                    __m256 vb0 = _mm256_loadu_ps(b0 + k);
                    c00 = _mm256_fmadd_ps(va0, vb0, c00);
                    c10 = _mm256_fmadd_ps(va1, vb0, c10);
                    __m256 vb1 = _mm256_loadu_ps(b1 + k);
                    c01 = _mm256_fmadd_ps(va0, vb1, c01);
                    c11 = _mm256_fmadd_ps(va1, vb1, c11);
                    __m256 vb2 = _mm256_loadu_ps(b2 + k);
                    c02 = _mm256_fmadd_ps(va0, vb2, c02);
                    c12 = _mm256_fmadd_ps(va1, vb2, c12);
                    __m256 vb3 = _mm256_loadu_ps(b3 + k);
                    c03 = _mm256_fmadd_ps(va0, vb3, c03);
                    c13 = _mm256_fmadd_ps(va1, vb3, c13);
                }
                _mm_storeu_ps(out0 + jj, hsum4_ps(c00, c01, c02, c03));
                _mm_storeu_ps(out1 + jj, hsum4_ps(c10, c11, c12, c13));
            }
            for (; jj < j_end; ++jj) {
                const float* b = unit_f32 + jj * sketch_size;
                out0[jj] = dot64_f32(a0, b);
                out1[jj] = dot64_f32(a1, b);
            }
        }
        for (; ii < i_end; ++ii) {
            const float* a0 = unit_f32 + ii * sketch_size;
            float* out0 = strip + (ii - bi) * cols;
            size_t jj = bj;
            for (; jj + 4 <= j_end; jj += 4) {
                const float* b0 = unit_f32 + jj * sketch_size;
                const float* b1 = b0 + sketch_size;
                const float* b2 = b1 + sketch_size;
                const float* b3 = b2 + sketch_size;
                __m256 c0 = _mm256_setzero_ps(), c1 = _mm256_setzero_ps();
                __m256 c2 = _mm256_setzero_ps(), c3 = _mm256_setzero_ps();
                for (size_t k = 0; k < sketch_size; k += 8) {
                    __m256 va = _mm256_loadu_ps(a0 + k);
                    c0 = _mm256_fmadd_ps(va, _mm256_loadu_ps(b0 + k), c0);
                    c1 = _mm256_fmadd_ps(va, _mm256_loadu_ps(b1 + k), c1);
                    c2 = _mm256_fmadd_ps(va, _mm256_loadu_ps(b2 + k), c2);
                    c3 = _mm256_fmadd_ps(va, _mm256_loadu_ps(b3 + k), c3);
                }
                _mm_storeu_ps(out0 + jj, hsum4_ps(c0, c1, c2, c3));
            }
            for (; jj < j_end; ++jj) out0[jj] = dot64_f32(a0, unit_f32 + jj * sketch_size);
        }
    }
}

inline void build_corr_forest_impl(const double* chunk, const U* transposed, size_t rows, size_t cols,
                                   double threshold, double delta, bool fallback,
                                   const int32_t* previous, const double* features, int32_t* parents,
                                   int max_depth, bool allow_zstd_residual, bool reuse_forest,
                                   size_t top_k, bool* reused, GraphWorkspace& ws,
                                   int8_t* out_exps = nullptr) {
    if (reused) *reused = false;
    if (!cols) return;
    std::fill_n(parents, cols, -1);
    if (out_exps) std::fill_n(out_exps, cols, int8_t(-1));
    if (rows < 2 || cols < 2) return;
    allow_zstd_residual = allow_zstd_residual && rows >= 64 && bool(residual_zstd());
    const size_t count = std::min(rows, sketch_size);
    const U full = mask(count);
    ws.sketch.resize(cols * count);
    if (fallback) ws.adjacent.resize(cols * count);
    ws.valid.assign(cols, 0);
    ws.normalized.resize(cols * count);
    ws.unit.resize(cols * count);

    size_t row_idx[sketch_size];
    for (size_t i = 0; i < count; ++i) row_idx[i] = sketch_row(i, rows, count);
    if (transposed) {
        for (size_t j = 0; j < cols; ++j) {
            const U* col = transposed + j * rows;
            U* sk = ws.sketch.data() + j * count;
            if (fallback) {
                U* adj = ws.adjacent.data() + j * count;
                for (size_t i = 0; i < count; ++i) {
                    const size_t k = row_idx[i];
                    sk[i] = col[k];
                    adj[i] = col[k + 1 < rows ? k + 1 : k];
                }
            } else {
                for (size_t i = 0; i < count; ++i) sk[i] = col[row_idx[i]];
            }
        }
    } else {
        for (size_t i = 0; i < count; ++i) {
            size_t k = row_idx[i];
            const double* row = chunk + k * cols;
            for (size_t j = 0; j < cols; ++j) {
                ws.sketch[j * count + i] = bits(row[j]);
                if (fallback) ws.adjacent[j * count + i] = bits(row[(k + 1 < rows ? cols : 0) + j]);
            }
        }
    }

    const bool use_gemm = (count == sketch_size && cols >= 16);
    if (fallback) {
        ws.decimals.resize(cols * count);
        ws.next_decimals.resize(cols * count);
    }
    ws.decimal_columns.assign(cols, nullptr);
    ws.next_columns.assign(cols, nullptr);
    ws.decimal_ready.assign(cols, 0);
    ws.baselines.assign(cols, 0.0);

    for (size_t j = 0; j < cols; ++j) {
        const U* raw = ws.sketch.data() + j * count;
        double* scaled_values = ws.normalized.data() + j * count;
        double* centered = ws.unit.data() + j * count;
        double scale = 0;
        U vmask = 0;
        for (size_t i = 0; i < count; ++i) {
            double v = value(raw[i]);
            if (std::isfinite(v)) {
                vmask |= U(1) << i;
                scale = std::max(scale, std::abs(v));
                scaled_values[i] = v;
            } else {
                scaled_values[i] = 0.0;
            }
        }
        ws.valid[j] = vmask;
        bool has_unit = false;
        if (scale > 0) {
            double mean = 0;
            for (size_t i = 0; i < count; ++i) {
                scaled_values[i] /= scale;
                mean += scaled_values[i];
            }
            if (vmask == full) {
                mean /= count;
                for (size_t i = 0; i < count; ++i) centered[i] = scaled_values[i] - mean;
                double norm = std::sqrt(sketch_dot(centered, centered, count));
                if (norm > 0) {
                    for (size_t i = 0; i < count; ++i) centered[i] /= norm;
                    has_unit = true;
                }
            }
        }
        if (!has_unit) std::fill_n(centered, count, 0.0);
        if (!fallback) continue;
        double fit = features[decimal_fit_rate * cols + j];
        double entropy = features[byte_entropy * cols + j];
        double uni_byte_cost = entropy * 8. * (fit >= .85 || entropy < 4.5 ? .85 : 1.);
        double baseline = std::min(features[diff_bitwidth * cols + j], uni_byte_cost);
        if (features[repeat_rate * cols + j] >= 0.70) baseline = 0;
        ws.baselines[j] = baseline;
    }

    auto ensure_decimal = [&](size_t j) {
        if (ws.decimal_ready[j]) return;
        ws.decimal_ready[j] = 1;
        double fit = features[decimal_fit_rate * cols + j];
        if (fit < 0.85) return;
        const U* raw = ws.sketch.data() + j * count;
        auto* points = ws.decimals.data() + j * count;
        auto* next_points = ws.next_decimals.data() + j * count;
        ws.decimal_columns[j] = points;
        ws.next_columns[j] = next_points;
        unsigned exponent = decimal_scale_fast(raw, count);
        if (out_exps) out_exps[j] = int8_t(exponent);
        ResidualBounds range;
        scale_words_avx2(raw, count, exponent, points, &range);
        scale_words_avx2(ws.adjacent.data() + j * count, count, exponent, next_points, nullptr);
        if (features[repeat_rate * cols + j] < 0.70 && fit == 1. && range.low <= range.high)
            ws.baselines[j] = std::min(ws.baselines[j], double(range.bit_width()));
    };

    if (ws.targets.size() < cols) ws.targets.resize(cols);
    for (size_t j = 0; j < cols; ++j) ws.targets[j].clear();
    if (ws.incoming.size() < cols) ws.incoming.resize(cols);
    for (size_t j = 0; j < cols; ++j) ws.incoming[j].clear();

    auto edge_gain = [&](size_t anchor, size_t target, double correlation) {
        if (correlation <= 0 || correlation < threshold) return 0.;
        double gain = correlation;
        if (fallback) {
            if (ws.baselines[target] <= 0) return 0.;
            ensure_decimal(target);
            double baseline = ws.baselines[target];
            if (baseline <= 0) return 0.;
            ensure_decimal(anchor);
            double margin = !previous || previous[target] == int32_t(anchor)
                ? delta : std::min(1., 1.5 * delta);
            gain = baseline - residual_sketch_cost(ws.sketch.data() + anchor * count,
                ws.sketch.data() + target * count, ws.adjacent.data() + anchor * count,
                ws.adjacent.data() + target * count, ws.decimal_columns[anchor], ws.decimal_columns[target],
                ws.next_columns[anchor], ws.next_columns[target], count, rows, allow_zstd_residual,
                row_idx);
            if (gain <= margin * baseline) return 0.;
        }
        return gain;
    };
    auto live_correlation = [&](size_t left, size_t right) {
        U shared = ws.valid[left] & ws.valid[right];
        double corr = shared == full
            ? sketch_dot(ws.unit.data() + left * count, ws.unit.data() + right * count, count)
            : shared_correlation(ws.normalized.data() + left * count,
                                 ws.normalized.data() + right * count, shared);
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
    const bool use_candidates = top_k && top_k < cols;
    if (use_candidates) {
        ws.candidates.clear();
        ws.candidates.reserve(cols);
        for (size_t j = 0; j < cols; ++j) ws.candidates.emplace_back(top_k);
    } else {
        ws.candidates.clear();
    }
    auto add_edge = [&](size_t anchor, size_t target, double correlation) {
        double gain = edge_gain(anchor, target, correlation);
        if (gain <= 0) return;
        ws.targets[anchor].push_back({int32_t(target), gain});
        if (max_depth == 1) ws.incoming[target].push_back(int32_t(anchor));
    };
    if (use_gemm) {
        ws.unit_f32.resize(cols * sketch_size);
        for (size_t j = 0; j < cols; ++j) {
            float* dst_f32 = ws.unit_f32.data() + j * sketch_size;
            if (ws.valid[j] == full) {
                const double* centered = ws.unit.data() + j * count;
                for (size_t i = 0; i < sketch_size; ++i) dst_f32[i] = float(centered[i]);
            } else {
                std::fill_n(dst_f32, sketch_size, 0.0f);
            }
        }
        constexpr size_t strip_rows = 32;
        ws.corr_strip.resize(strip_rows * cols);
        const float filter_thresh = float(std::max(0.0, threshold - 1e-4));
        for (size_t bi = 0; bi < cols; bi += strip_rows) {
            const size_t i_end = std::min(cols, bi + strip_rows);
            gemm_strip_f32(ws.unit_f32.data(), cols, bi, i_end, ws.corr_strip.data());
            for (size_t left = bi; left < i_end; ++left) {
                const float* row_corr = ws.corr_strip.data() + (left - bi) * cols;
                const bool left_full = ws.valid[left] == full;
                const bool left_zero = fallback && ws.baselines[left] <= 0;
                for (size_t right = left + 1; right < cols; ++right) {
                    if (left_zero && ws.baselines[right] <= 0) continue;
                    if (left_full && ws.valid[right] == full && std::abs(row_corr[right]) < filter_thresh) continue;
                    double weight = live_correlation(left, right);
                    if (weight <= 0 || weight < threshold) continue;
                    if (!use_candidates) {
                        add_edge(left, right, weight);
                        add_edge(right, left, weight);
                    } else {
                        ws.candidates[left].add({int32_t(right), weight});
                        ws.candidates[right].add({int32_t(left), weight});
                    }
                }
            }
        }
    } else {
        for (size_t left = 0; left < cols; ++left) {
            for (size_t right = left + 1; right < cols; ++right) {
                if (fallback && ws.baselines[left] <= 0 && ws.baselines[right] <= 0) continue;
                double weight = live_correlation(left, right);
                if (weight <= 0 || weight < threshold) continue;
                if (!use_candidates) {
                    add_edge(left, right, weight);
                    add_edge(right, left, weight);
                } else {
                    ws.candidates[left].add({int32_t(right), weight});
                    ws.candidates[right].add({int32_t(left), weight});
                }
            }
        }
    }
    for (size_t target = 0; target < ws.candidates.size(); ++target) {
        int32_t prior = previous ? previous[target] : -1;
        auto& shortlist = ws.candidates[target];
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
        std::vector<std::vector<SketchEdge>> scoped_targets(ws.targets.begin(), ws.targets.begin() + cols);
        build_deep_forest(scoped_targets, max_depth, delta, previous, parents);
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
                for (auto edge : ws.targets[anchor]) {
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
            for (auto anchor : ws.incoming[channel]) dirty[anchor] = true;
        };
        remove(best);
        for (auto edge : ws.targets[best]) {
            if (!remaining[edge.channel]) continue;
            parents[edge.channel] = int32_t(best);
            remove(edge.channel);
        }
    }
}

inline void build_corr_forest(const double* chunk, size_t rows, size_t cols,
                              double threshold, double delta, bool fallback,
                              const int32_t* previous, const double* features, int32_t* parents,
                              int max_depth, bool allow_zstd_residual = true,
                              bool reuse_forest = false, size_t top_k = neighbor_limit,
                              bool* reused = nullptr) {
    static thread_local GraphWorkspace ws;
    build_corr_forest_impl(chunk, nullptr, rows, cols, threshold, delta, fallback,
                           previous, features, parents, max_depth, allow_zstd_residual,
                           reuse_forest, top_k, reused, ws);
}

inline void build_corr_forest_transposed(const U* transposed, size_t rows, size_t cols,
                                         double threshold, double delta, bool fallback,
                                         const int32_t* previous, const double* features, int32_t* parents,
                                         int max_depth, bool allow_zstd_residual, bool reuse_forest,
                                         size_t top_k, bool* reused, GraphWorkspace& ws,
                                         int8_t* out_exps = nullptr) {
    build_corr_forest_impl(nullptr, transposed, rows, cols, threshold, delta, fallback,
                           previous, features, parents, max_depth, allow_zstd_residual,
                           reuse_forest, top_k, reused, ws, out_exps);
}
}
