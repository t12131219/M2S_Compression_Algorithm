#pragma once

#include "query_ops.hpp"
#include <cerrno>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/mman.h>
#include <unistd.h>

namespace m2s::query {
class QueryFile {
    int fd;

public:
    explicit QueryFile(const char* path) : fd(::open(path, O_RDONLY | O_CLOEXEC)) { require(fd >= 0); }
    QueryFile(const QueryFile&) = delete;
    ~QueryFile() { ::close(fd); }

    size_t size() const {
        struct stat info{};
        require(::fstat(fd, &info) == 0 && S_ISREG(info.st_mode) && info.st_size >= 0);
        return size_t(info.st_size);
    }

    void drop_cache() const {
        require(::posix_fadvise(fd, 0, 0, POSIX_FADV_DONTNEED) == 0);
    }

    std::pair<size_t, size_t> cache_residency(size_t bytes) const {
        if (!bytes) return {};
        const long page = ::sysconf(_SC_PAGESIZE);
        require(page > 0);
        std::vector<unsigned char> resident(1 + (bytes - 1) / size_t(page));
        void* view = ::mmap(nullptr, bytes, PROT_NONE, MAP_PRIVATE, fd, 0);
        require(view != MAP_FAILED);
        const int status = ::mincore(view, bytes, resident.data());
        ::munmap(view, bytes);
        require(status == 0);
        return {std::count_if(resident.begin(), resident.end(), [](auto flags) { return flags & 1; }),
                resident.size()};
    }

    void read(void* dest, size_t bytes, size_t offset, Stats& stats) const {
        auto* out = static_cast<uint8_t*>(dest);
        while (bytes) {
            ++stats.pread_calls;
            const auto result = ::pread(fd, out, bytes, off_t(offset));
            if (result < 0 && errno == EINTR) continue;
            require(result > 0);
            const size_t count = size_t(result);
            stats.pread_bytes += count;
            stats.bytes_read += count;
            out += count;
            bytes -= count;
            offset += count;
        }
    }
};

struct FileFrame {
    const QueryFile& file;
    Stats& stats;
    size_t cols, rows, directory, payload_start, payload_bytes;
    std::vector<uint8_t>& payload;

    DirectoryEntry entry(size_t col) const {
        require(col < cols);
        DirectoryEntry entry;
        file.read(&entry, sizeof(entry), directory + col * sizeof(entry), stats);
        return validate_entry(entry, cols, payload_bytes);
    }

    ZoneEntry zone(size_t col) const {
        ZoneEntry zone;
        file.read(&zone, sizeof(zone), directory + cols * sizeof(DirectoryEntry) + col * sizeof(zone), stats);
        return zone;
    }

    void decode(DirectoryEntry entry, const U* anchor, U* out, ResidualDecodeScratch& scratch,
                AnchorDecodeEntry* anchor_cache = nullptr, uint32_t anchor_epoch = 1) const {
        payload.resize(entry.length);
        file.read(payload.data(), entry.length, payload_start + entry.offset, stats);
        decode_entry(entry, payload.data(), anchor, out, rows, scratch, anchor_cache, anchor_epoch);
    }
};

template<class Visit>
void file_frames(const QueryFile& file, size_t size, size_t rows, size_t cols, Stats& stats, Visit visit) {
    require(size >= 12 && cols < (1u << 31));
    uint8_t header[8];
    file.read(header, sizeof(header), 0, stats);
    require(std::memcmp(header, "M2S", 3) == 0 && (header[3] == 4 || header[3] == 5) &&
            Index::word(header + 4) == cols);
    const bool zone_map = header[3] == 5;
    const size_t directory_bytes = directory_size(cols, zone_map);
    std::vector<uint8_t> payload;
    size_t offset = 8, first = 0;
    while (size - offset >= 4) {
        if (size - offset == 4) {
            uint32_t end;
            file.read(&end, sizeof(end), offset, stats);
            require(!end && first == rows);
            return;
        }
        uint32_t chunk[2];
        require(sizeof(chunk) + directory_bytes <= size - offset);
        file.read(chunk, sizeof(chunk), offset, stats);
        size_t directory = offset + sizeof(chunk), start = directory + directory_bytes;
        require(chunk[0] && chunk[0] <= rows - first && chunk[1] <= size - start);
        visit(FileFrame{file, stats, cols, chunk[0], directory, start, chunk[1], payload}, first, zone_map);
        first += chunk[0];
        offset = start + chunk[1];
    }
    require(false);
}

template<class Visit>
void raw_file_frames(size_t size, size_t rows, size_t cols, size_t chunk_rows, Visit visit) {
    require(chunk_rows && (!cols || rows <= SIZE_MAX / 8 / cols) && size == rows * cols * 8);
    for (size_t first = 0; first < rows;) {
        const size_t count = std::min(chunk_rows, rows - first);
        visit(first, count);
        first += count;
    }
}

template<bool Raw>
void file_scan(const QueryFile& file, size_t size, size_t rows, size_t cols, size_t chunk_rows,
               const size_t* columns, size_t k, double* out, Stats& stats) {
    require(!cols || rows <= SIZE_MAX / 8 / cols);
    require(!k || rows <= SIZE_MAX / 8 / k);
    for (size_t j = 0; j < k; ++j) require(columns[j] < cols);
    if constexpr (Raw) {
        raw_file_frames(size, rows, cols, chunk_rows, [&](size_t first, size_t count) {
            for (size_t j = 0; j < k; ++j)
                file.read(out + j * rows + first, count * 8, (first * cols + columns[j] * count) * 8, stats);
        });
    } else {
        QueryWorkspace ws;
        file_frames(file, size, rows, cols, stats, [&](FileFrame frame, size_t first, bool) {
            if (!k) return;
            ColumnDecoder<FileFrame> cache(frame, ws, stats, true, k == 1);
            for (size_t j = 0; j < k; ++j)
                std::memcpy(out + j * rows + first, cache.get(columns[j]), frame.rows * 8);
        });
        stats.bytes_read = stats.pread_bytes;
    }
}

template<bool Raw>
void file_filter(const QueryFile& file, size_t size, size_t rows, size_t cols, size_t chunk_rows,
                 size_t predicate, size_t target, double threshold, int op, double* out, Stats& stats) {
    require(predicate < cols && target < cols && op >= 0 && op <= 3);
    require(rows <= SIZE_MAX / 8 / cols);
    std::vector<size_t> matches;
    double sum = 0;
    if constexpr (Raw) {
        struct RawFilterColumns {
            const QueryFile& file;
            Stats& stats;
            std::vector<double> values;
            size_t first_offset = 0, rows = 0;
            bool decoded(size_t) const { return false; }
            const double* get(size_t col) {
                values.resize(rows);
                file.read(values.data(), rows * 8, first_offset + col * rows * 8, stats);
                return values.data();
            }
        } cache{file, stats, {}};
        raw_file_frames(size, rows, cols, chunk_rows, [&](size_t first, size_t count) {
            cache.first_offset = first * cols * 8;
            cache.rows = count;
            filter_chunk(cache, count, predicate, target, threshold, op, matches, sum, stats, [&] {
                return cache.get(target);
            });
        });
    } else {
        QueryWorkspace ws;
        file_frames(file, size, rows, cols, stats, [&](FileFrame frame, size_t, bool zone_map) {
            if (zone_map && prune_zone(frame.zone(predicate), threshold, op)) {
                record_prune(stats);
                return;
            }
            ColumnDecoder<FileFrame> cache(frame, ws, stats, true, predicate == target);
            filter_chunk(cache, frame.rows, predicate, target, threshold, op, matches, sum, stats, [&] {
                return cache.get(target);
            });
        });
        stats.bytes_read = stats.pread_bytes;
    }
    *out = std::isnan(sum) ? std::numeric_limits<double>::quiet_NaN() : sum;
}

template<class Work>
int timed_file(const char* path, int drop_page_cache, Stats* output, Work work) noexcept {
    try {
        QueryFile file(path);
        size_t size = file.size();
        std::pair<size_t, size_t> residency{};
        if (drop_page_cache) {
            file.drop_cache();
            residency = file.cache_residency(size);
        }
        return timed(output, [&](Stats& stats) {
            stats.cache_resident_pages = residency.first;
            stats.cache_total_pages = residency.second;
            work(file, size, stats);
        });
    } catch (...) { return -1; }
}
}
