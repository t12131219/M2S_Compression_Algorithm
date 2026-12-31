#pragma once

#include "native_chunk_engine.hpp"
#include <cmath>
#include <exception>
#include <thread>
#include <type_traits>
#include <x86intrin.h>

namespace m2s::query {
using Clock = std::chrono::steady_clock;

struct Stats {
    double wall_s = 0;
    uint64_t cycles = 0, bytes_read = 0, cols_decoded = 0, chunks_skipped = 0, rows_matched = 0;
    uint64_t chunks_pruned_zonemap = 0, chunks_without_target_request = 0;
    uint64_t chunks_target_already_decoded_as_ancestor = 0, pread_bytes = 0, pread_calls = 0;
    uint64_t chunks_target_payload_actually_avoided() const {
        return chunks_without_target_request - chunks_target_already_decoded_as_ancestor;
    }
    uint64_t cache_resident_pages = 0, cache_total_pages = 0;
    void add(const Stats& other) {
        cycles += other.cycles;
        bytes_read += other.bytes_read;
        cols_decoded += other.cols_decoded;
        chunks_skipped += other.chunks_skipped;
        rows_matched += other.rows_matched;
        chunks_pruned_zonemap += other.chunks_pruned_zonemap;
        chunks_without_target_request += other.chunks_without_target_request;
        chunks_target_already_decoded_as_ancestor += other.chunks_target_already_decoded_as_ancestor;
        pread_bytes += other.pread_bytes;
        pread_calls += other.pread_calls;
    }
};

inline uint64_t ticks() {
    _mm_lfence();
    const auto value = __rdtsc();
    _mm_lfence();
    return value;
}

struct Timer {
    Clock::time_point start = Clock::now();
    uint64_t cycles = ticks();
    void finish(Stats& stats) const {
        stats.cycles = ticks() - cycles;
        stats.wall_s = std::chrono::duration<double>(Clock::now() - start).count();
    }
};

struct Slice {
    size_t rows, start_row;
    const uint8_t* data;
    size_t size;
    bool zone_map = false;
};

struct Index {
    size_t cols = 0, rows = 0;
    std::vector<Slice> chunks;

    Index(const uint8_t* data, size_t size) {
        require(size >= 12 && std::memcmp(data, "M2S", 3) == 0 && (data[3] == 4 || data[3] == 5));
        bool zone_map = data[3] == 5;
        cols = word(data + 4);
        require(cols < (1u << 31));
        size_t directory = directory_size(cols, zone_map);
        size_t offset = 8;
        while (size - offset >= 4) {
            size_t count = word(data + offset);
            if (!count) {
                require(size - offset == 4);
                return;
            }
            require(size - offset >= 8 + directory);
            size_t payload = word(data + offset + 4);
            require(payload <= size - offset - 8 - directory && count <= SIZE_MAX - rows);
            size_t length = 8 + directory + payload;
            chunks.push_back({count, rows, data + offset, length, zone_map});
            rows += count;
            offset += length;
        }
        require(false);
    }

    Index(const double* data, size_t count, size_t columns, size_t chunk_rows)
        : cols(columns), rows(count) {
        require(chunk_rows && (!cols || rows <= SIZE_MAX / sizeof(double) / cols));
        for (size_t first = 0; first < rows;) {
            size_t n = std::min(chunk_rows, rows - first);
            chunks.push_back({n, first, reinterpret_cast<const uint8_t*>(data + first * cols), n * cols * 8});
            first += n;
        }
    }

    size_t locate(size_t row) const {
        require(row < rows);
        return size_t(std::upper_bound(chunks.begin(), chunks.end(), row,
            [](size_t r, const Slice& slice) { return r < slice.start_row; }) - chunks.begin() - 1);
    }

    static uint32_t word(const uint8_t* data) {
        uint32_t value;
        std::memcpy(&value, data, sizeof(value));
        return value;
    }
};

template<class Frame>
class ColumnDecoder {
    const Frame frame;
    std::vector<std::vector<U>> values;
    std::vector<uint8_t> state, scratch;
    std::vector<std::pair<size_t, DirectoryEntry>> chain;
    Stats& stats;
    bool reuse, sparse;
    std::vector<U> buffers[2];

    const double* get_sparse(size_t col) {
        std::array<DirectoryEntry, 2> short_chain;
        std::vector<DirectoryEntry> tail;
        size_t length = 0;
        for (int32_t j = int32_t(col); j >= 0;) {
            require(length < frame.cols);
            auto entry = frame.entry(j);
            if (length < short_chain.size()) short_chain[length] = entry;
            else tail.push_back(entry);
            ++length;
            j = entry.parent;
        }
        buffers[0].resize(frame.rows);
        if (length > 1) buffers[1].resize(frame.rows);
        const U* anchor = nullptr;
        while (length) {
            --length;
            const auto entry = length < short_chain.size()
                ? short_chain[length] : tail[length - short_chain.size()];
            auto& out = buffers[length % 2];
            frame.decode(entry, anchor, out.data(), scratch);
            anchor = out.data();
            stats.bytes_read += sizeof(entry) + entry.length;
            ++stats.cols_decoded;
        }
        return reinterpret_cast<const double*>(buffers[0].data());
    }

public:
    ColumnDecoder(Frame source, Stats& counters, bool share, bool single)
        : frame(source), values(single ? 0 : frame.cols), state(values.size()),
          stats(counters), reuse(share), sparse(single) {}

    bool decoded(size_t col) const { return !sparse && state[col] == 2; }

    const double* get(size_t col) {
        require(col < frame.cols);
        if (sparse) return get_sparse(col);
        for (int32_t j = int32_t(col); j >= 0 && state[j] != 2;) {
            require(state[j] == 0);
            state[j] = 1;
            auto entry = frame.entry(j);
            chain.emplace_back(j, entry);
            j = entry.parent;
        }
        for (auto it = chain.rbegin(); it != chain.rend(); ++it) {
            const auto& [j, entry] = *it;
            auto& out = values[j];
            out.resize(frame.rows);
            const U* anchor = entry.parent < 0 ? nullptr : values[entry.parent].data();
            frame.decode(entry, anchor, out.data(), scratch);
            state[j] = reuse ? 2 : 0;
            stats.bytes_read += sizeof(entry) + entry.length;
            ++stats.cols_decoded;
        }
        chain.clear();
        return reinterpret_cast<const double*>(values[col].data());
    }
};

class CompressedColumns : public ColumnDecoder<ChunkFrame> {
public:
    CompressedColumns(const Slice& slice, size_t cols, Stats& counters, bool share, bool single = false)
        : ColumnDecoder(ChunkFrame(slice.data, slice.size, cols, slice.zone_map), counters, share, single) {
        counters.bytes_read += 8;
    }
};

struct RawColumns {
    const Slice& slice;
    Stats& stats;
    RawColumns(const Slice& slice, size_t, Stats& stats, bool, bool = false) : slice(slice), stats(stats) {}
    bool decoded(size_t) const { return false; }
    const double* data(size_t col) const {
        return reinterpret_cast<const double*>(slice.data) + col * slice.rows;
    }
    const double* get(size_t col) const {
        stats.bytes_read += slice.rows * 8;
        return data(col);
    }
};

inline void check_columns(const Index& index, const size_t* cols, size_t k) {
    for (size_t j = 0; j < k; ++j) require(cols[j] < index.cols);
}

template<class Columns>
void scan(const Index& index, const size_t* cols, size_t k, size_t first, size_t end,
          bool reuse, double* output, Stats& stats, size_t start_row, size_t stride) {
    for (size_t i = first; i < end; ++i) {
        const auto& chunk = index.chunks[i];
        Columns cache(chunk, index.cols, stats, reuse, k == 1);
        for (size_t j = 0; j < k; ++j)
            std::memcpy(output + j * stride + (chunk.start_row - start_row), cache.get(cols[j]), chunk.rows * 8);
    }
}

template<class Columns>
void sum_chunks(const Index& index, const size_t* cols, size_t k, size_t first, size_t end,
                bool reuse, double* partials, Stats& stats) {
    for (size_t i = first; i < end; ++i) {
        const auto& chunk = index.chunks[i];
        Columns cache(chunk, index.cols, stats, reuse, k == 1);
        for (size_t j = 0; j < k; ++j) {
            const auto* values = cache.get(cols[j]);
            double sum = 0;
            for (size_t r = 0; r < chunk.rows; ++r) sum += values[r];
            partials[i * k + j] = sum;
        }
    }
}

inline void reduce(const std::vector<double>& partials, size_t k, double* output) {
    if (!k) return;
    std::fill_n(output, k, 0.);
    for (size_t i = 0; i < partials.size(); i += k)
        for (size_t j = 0; j < k; ++j) output[j] += partials[i + j];
    // Arithmetic may select either NaN operand's payload. Make aggregate
    // results independent of register allocation in the raw and codec loops.
    for (size_t j = 0; j < k; ++j)
        if (std::isnan(output[j])) output[j] = std::numeric_limits<double>::quiet_NaN();
}

inline bool prune_zone(ZoneEntry zone, double threshold, int op) {
    const double lo = zone.min_lo, hi = zone.max_hi;
    return !std::isnan(lo) && !std::isnan(hi) &&
           (op == 0 ? hi <= threshold : op == 1 ? hi < threshold : op == 2 ? lo >= threshold : lo > threshold);
}

inline void record_prune(Stats& stats) {
    ++stats.chunks_pruned_zonemap;
    ++stats.chunks_skipped;
}

template<class Columns, class Targets>
void filter_chunk(Columns& cache, size_t rows, size_t predicate, size_t target, double threshold,
                  int op, std::vector<size_t>& matches, double& sum, Stats& stats, Targets targets) {
    const auto* values = cache.get(predicate);
    matches.clear();
    for (size_t r = 0; r < rows; ++r) {
        const double x = values[r];
        if (op == 0 ? x > threshold : op == 1 ? x >= threshold : op == 2 ? x < threshold : x <= threshold)
            matches.push_back(r);
    }
    if (matches.empty()) {
        ++stats.chunks_skipped;
        ++stats.chunks_without_target_request;
        stats.chunks_target_already_decoded_as_ancestor += predicate == target || cache.decoded(target);
        return;
    }
    stats.rows_matched += matches.size();
    const double* selected = predicate == target ? values : targets();
    for (size_t row : matches) sum += selected[row];
}

template<class Columns>
void filter(const Index& index, size_t predicate, size_t target, double threshold,
            int op, double* output, Stats& stats) {
    require(predicate < index.cols && target < index.cols && op >= 0 && op <= 3);
    std::vector<size_t> matches;
    double sum = 0;
    for (const auto& chunk : index.chunks) {
        if (chunk.zone_map) {
            ZoneEntry zone;
            const auto* table = chunk.data + 8 + index.cols * sizeof(DirectoryEntry);
            std::memcpy(&zone, table + predicate * sizeof(zone), sizeof(zone));
            stats.bytes_read += sizeof(zone);
            if (prune_zone(zone, threshold, op)) {
                record_prune(stats);
                continue;
            }
        }
        Columns cache(chunk, index.cols, stats, true, predicate == target);
        filter_chunk(cache, chunk.rows, predicate, target, threshold, op, matches, sum, stats, [&] {
            if constexpr (std::is_same_v<Columns, RawColumns>) {
                stats.bytes_read += matches.size() * sizeof(double);
                return cache.data(target);
            } else {
                return cache.get(target);
            }
        });
    }
    *output = std::isnan(sum) ? std::numeric_limits<double>::quiet_NaN() : sum;
}

template<class Columns>
void point(const Index& index, const size_t* rows, const size_t* cols, size_t k,
           double* output, Stats& stats) {
    check_columns(index, cols, k);
    for (size_t j = 0; j < k; ++j) {
        const auto& chunk = index.chunks[index.locate(rows[j])];
        if constexpr (std::is_same_v<Columns, RawColumns>) {
            std::memcpy(output + j, chunk.data + (cols[j] * chunk.rows + rows[j] - chunk.start_row) * 8, 8);
            stats.bytes_read += 8;
        } else {
            Columns cache(chunk, index.cols, stats, true, true);
            std::memcpy(output + j, cache.get(cols[j]) + (rows[j] - chunk.start_row), 8);
        }
    }
}

template<class Columns>
void slice(const Index& index, size_t first, size_t end, size_t col, double* output, Stats& stats) {
    require(first <= end && end <= index.rows && col < index.cols);
    if (first == end) return;
    const auto last_chunk = index.locate(end - 1);
    for (size_t i = index.locate(first); i <= last_chunk; ++i) {
        const auto& chunk = index.chunks[i];
        size_t lo = std::max(first, chunk.start_row), hi = std::min(end, chunk.start_row + chunk.rows);
        if constexpr (std::is_same_v<Columns, RawColumns>) {
            std::memcpy(output + (lo - first), chunk.data + (col * chunk.rows + lo - chunk.start_row) * 8,
                        (hi - lo) * 8);
            stats.bytes_read += (hi - lo) * 8;
        } else {
            Columns cache(chunk, index.cols, stats, true, true);
            std::memcpy(output + (lo - first), cache.get(col) + (lo - chunk.start_row), (hi - lo) * 8);
        }
    }
}

template<class Work>
void parallel(size_t chunks, int threads, Stats& stats, Work work) {
    require(threads >= 1 && threads <= 16);
    Stats local[16];
    std::exception_ptr errors[16];
    auto worker = [&](size_t i) {
        size_t first = chunks * i / threads, end = chunks * (i + 1) / threads;
        auto start = ticks();
        try { work(first, end, local[i]); }
        catch (...) { errors[i] = std::current_exception(); }
        local[i].cycles = ticks() - start;
    };
    if (threads == 1) {
        worker(0);
        if (errors[0]) std::rethrow_exception(errors[0]);
        stats.add(local[0]);
        return;
    }
    std::vector<std::thread> workers;
    workers.reserve(threads);
    try {
        for (int i = 0; i < threads; ++i) workers.emplace_back(worker, i);
    } catch (...) {
        for (auto& thread : workers) thread.join();
        throw;
    }
    for (auto& thread : workers) thread.join();
    for (int i = 0; i < threads; ++i) {
        if (errors[i]) std::rethrow_exception(errors[i]);
        stats.add(local[i]);
    }
}

template<class Work>
int timed(Stats* output, Work work, bool worker_cycles = false) noexcept {
    try {
        Stats stats;
        Timer timer;
        work(stats);
        const uint64_t cycles = stats.cycles;
        timer.finish(stats);
        if (worker_cycles) stats.cycles = cycles;
        *output = stats;
        return 0;
    } catch (...) { return -1; }
}
}
