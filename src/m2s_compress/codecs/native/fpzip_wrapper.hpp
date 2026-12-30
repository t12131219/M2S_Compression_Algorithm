#pragma once

#include "bit_stream.hpp"
#include <cstdio>
#include <fpzip.h>
#include <memory>
#include <mutex>

namespace m2s::fpzip {
using Reader = std::unique_ptr<FPZ, decltype(&fpzip_read_close)>;
using Writer = std::unique_ptr<FPZ, decltype(&fpzip_write_close)>;

// Upstream resets a shared fpzip_errno even on successful calls.
inline std::mutex api_mutex;
constexpr size_t max_count = (1u << 29) - 2;  // Keep upstream Front dimensions in range.

inline bool read_header(FPZ* stream, size_t n) {
    return stream && fpzip_read_header(stream) && stream->type == FPZIP_TYPE_DOUBLE &&
           stream->prec == 0 && size_t(stream->nx) == n &&
           stream->ny == 1 && stream->nz == 1 && stream->nf == 1;
}

inline void fpzip_encode(BitWriter& out, const U* input, size_t n) {
    require(n <= (std::numeric_limits<size_t>::max() - 1) / sizeof(U));
    const size_t raw_size = n * sizeof(U);
    // The upstream integer predictor maps the binary64 words bijectively.
    if (n && n <= max_count) {
        std::vector<double> values(n);
        std::memcpy(values.data(), input, raw_size);
        out.data.resize(raw_size + 65);
        auto* buffer = out.data.data() + 1;
        std::lock_guard<std::mutex> lock(api_mutex);
        Writer stream(fpzip_write_to_buffer(buffer, out.data.size() - 1), fpzip_write_close);
        if (stream) {
            stream->type = FPZIP_TYPE_DOUBLE;
            stream->prec = 0;
            stream->nx = int(n);
            stream->ny = stream->nz = stream->nf = 1;
            size_t size = fpzip_write_header(stream.get()) ? fpzip_write(stream.get(), values.data()) : 0;
            if (size) {
                out.data[0] = 1;
                out.data.resize(size + 1);
                return;
            }
        }
    }
    out.data.assign(1, 0);
    if (n) out.put_bytes(input, raw_size);
}

inline void fpzip_decode(const uint8_t* input, size_t length, U* output, size_t n) {
    require(length > 0 && n <= std::numeric_limits<size_t>::max() / sizeof(U));
    const size_t raw_size = n * sizeof(U);
    if (input[0] == 0) {
        require(length - 1 == raw_size);
        if (n) std::memcpy(output, input + 1, raw_size);
        return;
    }
    require(input[0] == 1 && n > 0 && n <= max_count && length > 1);
    // The upstream memory reader takes no length. Use its bounded file reader
    // over the same in-memory bytes for payloads supplied to the decoder.
    std::unique_ptr<FILE, decltype(&fclose)> file(
        fmemopen(const_cast<uint8_t*>(input + 1), length - 1, "rb"), fclose);
    require(bool(file));
    std::vector<double> values(n);
    std::lock_guard<std::mutex> lock(api_mutex);
    Reader stream(fpzip_read_from_file(file.get()), fpzip_read_close);
    require(read_header(stream.get(), n));
    require(fpzip_read(stream.get(), values.data()) == length - 1);
    std::memcpy(output, values.data(), raw_size);
}
}
