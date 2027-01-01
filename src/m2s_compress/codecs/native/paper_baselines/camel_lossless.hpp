#pragma once

// Numeric coding port of Camel.java and CamelDecompressor.java at c4b55c2.
// The benchmark framing adds a raw escape flag and uses a known value count.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <vector>

namespace camel_lossless {

inline constexpr int DECIMAL_MAX_COUNT = 3;
inline constexpr int powers[] = {1, 10, 100, 1000};
inline constexpr int thresholds[] = {0, 5, 25, 125};
inline constexpr int widths[] = {1, 3, 5, 7};

inline uint64_t word(double value) {
    uint64_t result;
    std::memcpy(&result, &value, sizeof(result));
    return result;
}

inline double number(uint64_t bits) {
    double result;
    std::memcpy(&result, &bits, sizeof(result));
    return result;
}

class Writer {
public:
    explicit Writer(std::vector<uint8_t>& output) : output(output) {}

    void put(uint64_t value, unsigned bits) {
        while (bits) {
            if (!used)
                output.push_back(0);
            const unsigned count = std::min(bits, 8 - used);
            bits -= count;
            const auto part = (value >> bits) & ((1u << count) - 1);
            output.back() |= static_cast<uint8_t>(part << (8 - used - count));
            used = (used + count) % 8;
        }
    }

private:
    std::vector<uint8_t>& output;
    unsigned used = 0;
};

class Reader {
public:
    Reader(const uint8_t* data, size_t size) : data(data), size(size) {}

    uint64_t get(unsigned bits) {
        uint64_t value = 0;
        while (bits) {
            if (position == size)
                throw std::runtime_error("truncated Camel stream");
            const unsigned count = std::min(bits, 8 - used);
            const auto part = (data[position] >> (8 - used - count)) & ((1u << count) - 1);
            value = (value << count) | part;
            bits -= count;
            used += count;
            if (used == 8) {
                used = 0;
                ++position;
            }
        }
        return value;
    }

    bool finished() const { return position + (used != 0) == size; }

private:
    const uint8_t* data;
    size_t size;
    size_t position = 0;
    unsigned used = 0;
};

inline int64_t java_int(double value) {
    if (std::isnan(value))
        return 0;
    if (value >= INT32_MAX)
        return INT32_MAX;
    if (value <= INT32_MIN)
        return INT32_MIN;
    return static_cast<int32_t>(value);
}

struct Decimal {
    int count, mantissa;
    uint64_t center;
    bool xor_encoded;
};

inline Decimal decimal_parts(double magnitude) {
    int count = 0;
    // The Java loop can continue above three places, but then always clamps to three.
    while (count < DECIMAL_MAX_COUNT) {
        const double scaled = magnitude * powers[count];
        if (std::abs(scaled - std::round(scaled)) <= 1e-7)
            break;
        ++count;
    }
    count = std::max(count, 1);
    const int decimal = static_cast<int64_t>(std::round(magnitude * powers[count])) % powers[count];
    const bool xor_encoded = decimal >= thresholds[count];
    const int mantissa = decimal % thresholds[count];
    const double scale = powers[count];
    const auto center = (word(decimal / scale + 1) ^ word(mantissa / scale + 1)) >> (52 - count);
    return {count, mantissa, center, xor_encoded};
}

inline double restore(int64_t integer, bool positive, const Decimal& decimal) {
    const double scale = powers[decimal.count];
    double fraction = decimal.mantissa / scale;
    if (decimal.xor_encoded)
        fraction = number(word(fraction + 1) ^ (decimal.center << (52 - decimal.count))) - 1;
    fraction = std::round(fraction * scale) / scale;
    const double sign = integer < 0 || (integer == 0 && !positive) ? -1 : 1;
    return sign * ((std::abs(integer) * scale + fraction * scale) / scale);
}

inline void write_integer(Writer& writer, int64_t diff, bool positive) {
    writer.put(positive, 1);
    if (diff >= -1 && diff <= 1) {
        writer.put(diff + 1, 2);
        return;
    }
    writer.put(3, 2);
    writer.put(diff >= 0, 1);
    const auto magnitude = std::abs(diff);
    const bool wide = magnitude >= 8;
    writer.put(wide, 1);
    writer.put(magnitude, wide ? 16 : 3);
}

inline void write_decimal(Writer& writer, const Decimal& decimal) {
    writer.put(decimal.count - 1, 2);
    writer.put(decimal.xor_encoded, 1);
    if (decimal.xor_encoded)
        writer.put(decimal.center, decimal.count);
    const int m = decimal.mantissa;
    if (decimal.count == 1) {
        writer.put(m, 3);
    } else if (decimal.count == 2) {
        writer.put(m >= 8, 1);
        writer.put(m, m < 8 ? 3 : 5);
    } else {
        const unsigned code = m < 2 ? 0 : m < 8 ? 1 : m < 32 ? 2 : 3;
        writer.put(code, 2);
        writer.put(m, widths[code]);
    }
}

inline Decimal read_decimal(Reader& reader) {
    const int count = reader.get(2) + 1;
    if (count > DECIMAL_MAX_COUNT)
        throw std::runtime_error("invalid Camel decimal count");
    const bool xor_encoded = reader.get(1);
    const auto center = xor_encoded ? reader.get(count) : 0;
    unsigned width = 3;
    if (count == 2)
        width = reader.get(1) ? 5 : 3;
    if (count == 3)
        width = widths[reader.get(2)];
    return {count, static_cast<int>(reader.get(width)), center, xor_encoded};
}

inline size_t encode(const double* values, size_t rows, std::vector<uint8_t>& output) {
    Writer writer(output);
    int64_t previous = 0;
    size_t escapes = 0;
    for (size_t row = 0; row < rows; ++row) {
        const double value = values[row];
        const auto bits = word(value);
        const bool positive = !(value < 0);
        const auto integer = java_int(value);
        const auto diff = integer - previous;
        Decimal decimal{};
        double decoded = 0;
        bool escape = !std::isfinite(value) || value < INT32_MIN || value > INT32_MAX ||
                      (row && std::abs(diff) >= 65536);
        if (!escape) {
            decimal = decimal_parts(std::abs(value));
            if (row) {
                decoded = restore(integer, positive, decimal);
            } else {
                const double scale = powers[decimal.count];
                const double rounded = std::round(std::abs(value) * scale);
                const double fraction = static_cast<int64_t>(rounded) % powers[decimal.count];
                decoded = (positive ? 1 : -1) * (java_int(std::abs(value)) * scale + fraction) / scale;
            }
            escape = word(decoded) != bits;
        }
        writer.put(escape, 1);
        if (escape || row == 0) {
            writer.put(bits, 64);
            escapes += escape;
        } else {
            write_integer(writer, diff, positive);
            write_decimal(writer, decimal);
        }
        previous = integer;
    }
    writer.put(0, 1);  // Camel.close()
    return escapes;
}

inline void decode(const uint8_t* data, size_t size, double* values, size_t rows) {
    Reader reader(data, size);
    int64_t previous = 0;
    for (size_t row = 0; row < rows; ++row) {
        const bool escape = reader.get(1);
        if (escape || row == 0) {
            values[row] = number(reader.get(64));
            previous = java_int(values[row]);
            continue;
        }
        const bool positive = reader.get(1);
        const int code = reader.get(2);
        int64_t diff = code - 1;
        if (code == 3) {
            const bool increment = reader.get(1);
            const unsigned width = reader.get(1) ? 16 : 3;
            diff = static_cast<int64_t>(reader.get(width)) * (increment ? 1 : -1);
        }
        previous += diff;
        values[row] = restore(previous, positive, read_decimal(reader));
    }
    if (reader.get(1) || !reader.finished())
        throw std::runtime_error("invalid Camel stream ending");
}

}  // namespace camel_lossless
