#pragma once

#include "bit_stream.hpp"
#include <cstdio>
#include <fpzip.h>
#include <memory>

namespace m2s::fpzip {
using Reader = std::unique_ptr<FPZ, decltype(&fpzip_read_close)>;
using Writer = std::unique_ptr<FPZ, decltype(&fpzip_write_close)>;

constexpr size_t max_count = (1u << 29) - 2;  // Keep upstream Front dimensions in range.

inline bool read_header(FPZ* stream, size_t cols, size_t rows) {
    return stream && fpzip_read_header(stream) && stream->type == FPZIP_TYPE_DOUBLE &&
           stream->prec == 0 && size_t(stream->nx) == cols &&
           size_t(stream->ny) == rows && stream->nz == 1 && stream->nf == 1;
}

inline void fpzip_encode(BitWriter& out, const U* input, size_t cols, size_t rows = 1) {
    require(!cols || rows <= (SIZE_MAX - 65) / sizeof(U) / cols);
    const size_t n = rows * cols;
    const size_t raw_size = n * sizeof(U);
    // The upstream integer predictor maps the binary64 words bijectively.
    if (n && n <= max_count) {
        std::vector<double> values(n);
        std::memcpy(values.data(), input, raw_size);
        out.data.resize(raw_size + 65);
        auto* buffer = out.data.data() + 1;
        Writer stream(fpzip_write_to_buffer(buffer, out.data.size() - 1), fpzip_write_close);
        if (stream) {
            stream->type = FPZIP_TYPE_DOUBLE;
            stream->prec = 0;
            stream->nx = int(cols);
            stream->ny = int(rows);
            stream->nz = stream->nf = 1;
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

inline void fpzip_decode(const uint8_t* input, size_t length, U* output, size_t cols, size_t rows = 1) {
    require(length > 0 && (!cols || rows <= SIZE_MAX / sizeof(U) / cols));
    const size_t n = rows * cols;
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
    Reader stream(fpzip_read_from_file(file.get()), fpzip_read_close);
    require(read_header(stream.get(), cols, rows));
    require(fpzip_read(stream.get(), values.data()) == length - 1);
    std::memcpy(output, values.data(), raw_size);
}
}
