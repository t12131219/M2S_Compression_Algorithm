#include "paper_baselines/camel_lossless.hpp"
#include "fls/connection.hpp"

#include <cassert>
#include <ndzip/ndzip.hh>
#include <ndzip/offload.hh>

#include <cerrno>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <memory>
#include <mutex>
#include <span>
#include <string>
#include <system_error>
#include <sys/mman.h>
#include <unistd.h>

extern "C" {
size_t FPC_Compress_Memory(const void*, size_t, void*, long);
size_t FPC_Decompress_Memory(const void*, size_t, void*);
size_t SPDP_Compress_Memory(const void*, size_t, void*, int);
size_t SPDP_Decompress_Memory(const void*, size_t, void*);
}

namespace fastlanes {

// The pinned Connection declares equal as a friend and leaves it undefined.
class equal {
public:
    static void adopt_table(Connection& connection, up<Table> table) {
        connection.m_table = std::move(table);
    }
};

}  // namespace fastlanes

namespace {

using Bytes = std::vector<uint8_t>;
using Input = std::span<const uint8_t>;
thread_local std::string last_error;
std::mutex spdp_mutex;

template<typename Function>
int guard(Function operation) noexcept {
    try {
        operation();
        return 0;
    } catch (const std::exception& error) {
        last_error = error.what();
    } catch (...) {
        last_error = "unknown native baseline error";
    }
    return -1;
}

void check_shape(size_t rows, size_t cols) {
    if (!rows || !cols || rows > UINT32_MAX / cols)
        throw std::invalid_argument("expected nonempty matrix with at most UINT32_MAX values");
}

void deliver(const Bytes& bytes, uint8_t** result, size_t* length) {
    auto* copy = static_cast<uint8_t*>(std::malloc(bytes.size()));
    if (!copy)
        throw std::bad_alloc();
    std::memcpy(copy, bytes.data(), bytes.size());
    *result = copy;
    *length = bytes.size();
}

class MemoryFile {
public:
    MemoryFile() : fd(memfd_create("m2s-paper.fls", MFD_CLOEXEC)) {
        if (fd < 0)
            throw std::system_error(errno, std::generic_category(), "memfd_create");
    }
    ~MemoryFile() { close(fd); }
    MemoryFile(const MemoryFile&) = delete;
    MemoryFile& operator=(const MemoryFile&) = delete;

    std::string path() const { return "/proc/self/fd/" + std::to_string(fd); }

private:
    int fd;
};

void configure(fastlanes::Connection& connection, size_t vectors) {
    if (vectors != 1 && vectors != 64)
        throw std::invalid_argument("FastLanes requires 1 or 64 vectors per row group");
    connection.set_n_vectors_per_rowgroup(vectors).inline_footer();
}

bool requires_integer_words(double value) {
    return !std::isfinite(value) || (value == 0 && std::signbit(value)) ||
           std::fpclassify(value) == FP_SUBNORMAL;
}

Bytes encode_fastlanes(const double* values, size_t rows, size_t cols, size_t vectors, size_t& ieee_columns) {
    using namespace fastlanes;
    Connection connection;
    configure(connection, vectors);
    auto table = std::make_unique<Table>(connection);
    const size_t capacity = vectors * CFG::VEC_SZ;
    for (size_t offset = 0; offset < rows; offset += capacity) {
        const size_t count = std::min(capacity, rows - offset);
        RowgroupDescriptorT descriptor;
        descriptor.m_size = cols;
        descriptor.m_n_tuples = count;
        for (size_t col = 0; col < cols; ++col) {
            auto column = std::make_unique<ColumnDescriptorT>();
            column->name = "c" + std::to_string(col);
            column->idx = col;
            column->data_type = DataType::DOUBLE;
            descriptor.m_column_descriptors.push_back(std::move(column));
        }
        auto group = std::make_unique<Rowgroup>(descriptor, connection);
        for (size_t col = 0; col < cols; ++col) {
            auto& data = std::get<up<dbl_col_t>>(group->internal_rowgroup[col])->data;
            data.resize(count);
            bool special = false;
            for (size_t row = 0; row < count; ++row) {
                data[row] = values[(offset + row) * cols + col];
                special |= requires_integer_words(data[row]);
            }
            if (special) {
                // Floating bimap equality conflates signed zeros and cannot key NaNs.
                auto raw = std::make_unique<col_i64>();
                raw->data.resize(count);
                std::memcpy(raw->data.data(), data.data(), count * sizeof(double));
                group->internal_rowgroup[col] = std::move(raw);
                auto& physical = *group->m_descriptor.m_column_descriptors[col];
                physical.data_type = DataType::INT64;
                physical.name += "_ieee754";
                ++ieee_columns;
            }
        }
        const size_t tail = count % CFG::VEC_SZ;
        if (tail)
            group->FillMissingValues(CFG::VEC_SZ - tail);
        table->m_rowgroups.push_back(std::move(group));
    }
    const MemoryFile file;
    equal::adopt_table(connection, std::move(table));
    connection.to_fls(file.path());
    Bytes result(std::filesystem::file_size(file.path()));
    std::ifstream stream(file.path(), std::ios::binary);
    if (!stream.read(reinterpret_cast<char*>(result.data()), result.size()))
        throw std::runtime_error("cannot read encoded FastLanes bytes");
    return result;
}

void decode_fastlanes(Input payload, double* values, size_t rows, size_t cols, size_t vectors) {
    using namespace fastlanes;
    const MemoryFile file;
    {
        std::ofstream stream(file.path(), std::ios::binary);
        stream.write(reinterpret_cast<const char*>(payload.data()), payload.size());
        stream.close();
        if (!stream)
            throw std::runtime_error("cannot stage FastLanes bytes");
    }
    Connection connection;
    configure(connection, vectors);
    if (!connection.verify_fls(file.path()).success)
        throw std::runtime_error("invalid FastLanes file");
    auto table = connection.read_fls(file.path())->materialize();
    size_t offset = 0;
    for (const auto& group : table->m_rowgroups) {
        const size_t count = group->RowCount();
        if (count > rows - offset || group->ColCount() != cols)
            throw std::runtime_error("FastLanes matrix shape mismatch");
        for (size_t col = 0; col < cols; ++col) {
            const auto& column = group->internal_rowgroup[col];
            const bool raw = group->m_descriptor.m_column_descriptors[col]->name.ends_with("_ieee754");
            std::visit([&]<typename Column>(const Column& stored) {
                if constexpr (std::is_same_v<Column, up<dbl_col_t>> ||
                              std::is_same_v<Column, up<col_i08>> ||
                              std::is_same_v<Column, up<col_i16>> ||
                              std::is_same_v<Column, up<col_i32>> ||
                              std::is_same_v<Column, up<col_i64>>) {
                    for (size_t row = 0; row < count; ++row) {
                        const auto value = stored->data[row];
                        values[(offset + row) * cols + col] =
                            raw ? camel_lossless::number(static_cast<uint64_t>(static_cast<int64_t>(value)))
                                : static_cast<double>(value);
                    }
                } else {
                    throw std::runtime_error("unexpected FastLanes column type");
                }
            }, column);
        }
        offset += count;
    }
    if (offset != rows)
        throw std::runtime_error("FastLanes row count mismatch");
}

class Ndzip {
public:
    explicit Ndzip(int dimensions) : dimensions(dimensions) {}

    Bytes encode(const double* values, size_t rows, size_t cols) {
        if (!offloader)
            offloader = ndzip::make_cpu_offloader<double>(dimensions, 1);
        const auto extent = shape(rows, cols);
        const auto capacity = ndzip::compressed_length_bound<double>(extent);
        auto words = std::make_unique_for_overwrite<uint64_t[]>(capacity);
        const size_t size = offloader->compress(values, extent, words.get());
        const auto* start = reinterpret_cast<const uint8_t*>(words.get());
        return Bytes(start, start + size * sizeof(uint64_t));
    }

    void decode(Input payload, double* values, size_t rows, size_t cols) {
        if (!offloader)
            offloader = ndzip::make_cpu_offloader<double>(dimensions, 1);
        const auto extent = shape(rows, cols);
        if (payload.empty() || payload.size() % sizeof(uint64_t) ||
            payload.size() / sizeof(uint64_t) > ndzip::compressed_length_bound<double>(extent))
            throw std::runtime_error("invalid ndzip stream size");
        auto aligned = std::make_unique_for_overwrite<uint64_t[]>(payload.size() / sizeof(uint64_t));
        std::memcpy(aligned.get(), payload.data(), payload.size());
        if (offloader->decompress(aligned.get(), payload.size() / sizeof(uint64_t), values, extent) * sizeof(uint64_t) != payload.size())
            throw std::runtime_error("ndzip did not consume the complete payload");
    }

private:
    ndzip::extent shape(size_t rows, size_t cols) const {
        if (dimensions == 1)
            return {static_cast<uint32_t>(rows)};
        return {static_cast<uint32_t>(rows), static_cast<uint32_t>(cols)};
    }

    int dimensions;
    std::unique_ptr<ndzip::offloader<double>> offloader;
};

enum class Codec { fastlanes, ndzip1d, ndzip2d, fpc, spdp, camel };

Bytes encode_column(Codec codec, const double* values, size_t rows, Ndzip& ndzip, size_t& extras) {
    if (codec == Codec::ndzip1d)
        return ndzip.encode(values, rows, 1);
    Bytes result;
    if (codec == Codec::camel) {
        extras += camel_lossless::encode(values, rows, result);
    } else if (codec == Codec::fpc) {
        result.resize(1 + 6 * ((rows + 32767) / 32768) + (rows + 1) / 2 + rows * 8);
        // The upstream argument is log2(table size), despite its name.
        result.resize(FPC_Compress_Memory(values, rows * 8, result.data(), 16));
    } else {
        const size_t bytes = rows * 8;
        result.resize(1 + 8 * ((bytes + (1u << 23) - 1) >> 23) + bytes * 2);
        const std::lock_guard lock(spdp_mutex);
        result.resize(SPDP_Compress_Memory(values, bytes, result.data(), 5));
    }
    return result;
}

void decode_column(Codec codec, Input payload, double* values, size_t rows, Ndzip& ndzip) {
    if (codec == Codec::ndzip1d) {
        ndzip.decode(payload, values, rows, 1);
    } else if (codec == Codec::camel) {
        camel_lossless::decode(payload.data(), payload.size(), values, rows);
    } else if (codec == Codec::fpc) {
        if (payload.empty() || payload.front() != 16 ||
            FPC_Decompress_Memory(payload.data(), payload.size(), values) != payload.size())
            throw std::runtime_error("invalid FPC stream");
    } else {
        const std::lock_guard lock(spdp_mutex);
        if (payload.empty() || payload.front() != 5 ||
            SPDP_Decompress_Memory(payload.data(), payload.size(), values) != payload.size())
            throw std::runtime_error("invalid SPDP stream");
    }
}

Bytes encode(Codec codec, const double* values, size_t rows, size_t cols, size_t option, size_t& extras) {
    check_shape(rows, cols);
    if (codec == Codec::fastlanes)
        return encode_fastlanes(values, rows, cols, option, extras);
    if (codec == Codec::ndzip2d)
        return Ndzip(2).encode(values, rows, cols);

    const size_t chunk = codec == Codec::camel ? 1000 : rows;
    Ndzip ndzip(1);
    std::vector<double> column(std::min(rows, chunk));
    Bytes result;
    for (size_t col = 0; col < cols; ++col) {
        for (size_t offset = 0; offset < rows; offset += chunk) {
            const size_t count = std::min(chunk, rows - offset);
            for (size_t row = 0; row < count; ++row)
                column[row] = values[(offset + row) * cols + col];
            const Bytes block = encode_column(codec, column.data(), count, ndzip, extras);
            const uint64_t size = block.size();
            const auto* length = reinterpret_cast<const uint8_t*>(&size);
            result.insert(result.end(), length, length + sizeof(size));
            result.insert(result.end(), block.begin(), block.end());
        }
    }
    return result;
}

void decode(Codec codec, Input payload, double* values, size_t rows, size_t cols, size_t option) {
    check_shape(rows, cols);
    if (codec == Codec::fastlanes) {
        decode_fastlanes(payload, values, rows, cols, option);
        return;
    }
    if (codec == Codec::ndzip2d) {
        Ndzip(2).decode(payload, values, rows, cols);
        return;
    }

    const size_t chunk = codec == Codec::camel ? 1000 : rows;
    Ndzip ndzip(1);
    std::vector<double> column(std::min(rows, chunk));
    for (size_t col = 0; col < cols; ++col) {
        for (size_t offset = 0; offset < rows; offset += chunk) {
            uint64_t size;
            if (payload.size() < sizeof(size))
                throw std::runtime_error("missing column frame length");
            std::memcpy(&size, payload.data(), sizeof(size));
            payload = payload.subspan(sizeof(size));
            if (size > payload.size())
                throw std::runtime_error("truncated column frame");
            const size_t count = std::min(chunk, rows - offset);
            decode_column(codec, payload.first(size), column.data(), count, ndzip);
            payload = payload.subspan(size);
            for (size_t row = 0; row < count; ++row)
                values[(offset + row) * cols + col] = column[row];
        }
    }
    if (!payload.empty())
        throw std::runtime_error("unexpected trailing bytes");
}

}  // namespace

extern "C" {

const char* m2s_paper_error() { return last_error.c_str(); }
void m2s_paper_free(void* pointer) { std::free(pointer); }

#define BASELINE(name) \
    int m2s_##name##_encode(const double* values, size_t rows, size_t cols, size_t option, \
                           uint8_t** result, size_t* length, size_t* extras) { \
        return guard([&] { \
            *extras = 0; \
            deliver(encode(Codec::name, values, rows, cols, option, *extras), result, length); \
        }); \
    } \
    int m2s_##name##_decode(const uint8_t* data, size_t length, double* values, \
                           size_t rows, size_t cols, size_t option) { \
        return guard([&] { decode(Codec::name, Input(data, length), values, rows, cols, option); }); \
    }

BASELINE(fastlanes)
BASELINE(ndzip1d)
BASELINE(ndzip2d)
BASELINE(fpc)
BASELINE(spdp)
BASELINE(camel)

#undef BASELINE
}
