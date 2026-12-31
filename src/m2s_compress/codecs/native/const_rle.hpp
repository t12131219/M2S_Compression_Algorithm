#pragma once
#include "bit_stream.hpp"
#include <cstdlib>

namespace m2s {
inline int try_const_rle(const U* input, size_t n, uint8_t** output, size_t* length) {
    *output = nullptr;
    *length = 0;
    if (!n) return 1;
    size_t first = 1;
    while (first < n && input[first] == input[0]) ++first;
    if (first == n) {
        auto* data = static_cast<uint8_t*>(std::malloc(9));
        if (!data) return -1;
        data[0] = 0;
        std::memcpy(data + 1, input, 8);
        *output = data;
        *length = 9;
        return 0;
    }
    if (n < 16) return 1;
    // One mode byte and ten bytes per run. Abort as soon as the budget is exhausted.
    const size_t limit = std::max<size_t>(1, n / 20);
    size_t runs = 0;
    auto scan = [&](auto emit) {
        size_t start = 0, end = first;
        while (true) {
            size_t remaining = end - start;
            while (remaining) {
                uint16_t count = std::min(remaining, size_t(UINT16_MAX));
                if (!emit(count, input[start])) return false;
                remaining -= count;
            }
            if (end == n) return true;
            start = end++;
            while (end < n && input[end] == input[start]) ++end;
        }
    };
    if (!scan([&](uint16_t, U) { return ++runs <= limit; })) return 1;
    auto* data = static_cast<uint8_t*>(std::malloc(1 + 10 * runs));
    if (!data) return -1;
    data[0] = 1;
    uint8_t* position = data + 1;
    scan([&](uint16_t count, U word) {
        std::memcpy(position, &count, 2);
        std::memcpy(position + 2, &word, 8);
        position += 10;
        return true;
    });
    *output = data;
    *length = 1 + 10 * runs;
    return 0;
}

inline void const_rle_decode(const uint8_t* input, size_t length, U* output, size_t n) {
    require(length && n);
    if (input[0] == 0) {
        require(length == 9);
        U word;
        std::memcpy(&word, input + 1, 8);
        std::fill_n(output, n, word);
        return;
    }
    require(input[0] == 1 && (length - 1) % 10 == 0);
    for (size_t offset = 1; offset < length; offset += 10) {
        uint16_t count;
        U word;
        std::memcpy(&count, input + offset, 2);
        std::memcpy(&word, input + offset + 2, 8);
        require(count && count <= n);
        std::fill_n(output, count, word);
        output += count;
        n -= count;
    }
    require(n == 0);
}
}
