#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <vector>

namespace m2s {
using U = uint64_t;
using I = int64_t;
using Wide = __int128_t;

inline U bits(double value) {
    U word;
    std::memcpy(&word, &value, 8);
    return word;
}
inline double value(U word) {
    double result;
    std::memcpy(&result, &word, 8);
    return result;
}
inline I signed_word(U word) {
    I result;
    std::memcpy(&result, &word, 8);
    return result;
}
inline U mask(unsigned width) {
    return width == 64 ? ~U(0) : (U(1) << width) - 1;
}
inline unsigned leading(U word) { return word ? __builtin_clzll(word) : 64; }
inline unsigned trailing(U word) { return word ? __builtin_ctzll(word) : 64; }
inline unsigned width(U word) { return 64 - leading(word); }
inline U zigzag(U word) { return (word << 1) ^ (U(0) - (word >> 63)); }
inline U unzigzag(U word) { return (word >> 1) ^ (U(0) - (word & 1)); }
inline void require(bool valid) {
    if (!valid) throw std::runtime_error("invalid codec stream or argument");
}

class BitWriter {
    unsigned used = 0;
public:
    std::vector<uint8_t> data;
    void reset() {
        used = 0;
        data.clear();
    }
    void put_bytes(const void* source, size_t count) {
        require(!used);
        const auto* bytes = static_cast<const uint8_t*>(source);
        data.insert(data.end(), bytes, bytes + count);
    }
    // LSB-first words preserve the existing bitstream, including unaligned headers.
    template<class Next>
    void put_words(size_t n, unsigned width, Next next) {
        if (!width) return;
        const size_t start = data.size() - (used != 0);
        const size_t bits = used + n * width;
        data.resize(start + (bits + 63) / 64 * 8, 0);
        uint8_t* dest = data.data() + start;
        U current = used ? *dest : 0;
        unsigned shift = used;
        for (size_t i = 0; i < n; ++i) {
            U word = next(i);
            current |= word << shift;
            unsigned end = shift + width;
            if (end >= 64) {
                std::memcpy(dest, &current, 8);
                dest += 8;
                current = end == 64 ? 0 : word >> (64 - shift);
            }
            shift = end & 63;
        }
        if (shift) std::memcpy(dest, &current, 8);
        data.resize(start + (bits + 7) / 8);
        used = bits & 7;
    }
    template<bool msb = false>
    void put(U word, unsigned count) {
        require(count <= 64);
        while (count) {
            if (!used) data.push_back(0);
            unsigned take = std::min(count, 8 - used);
            if constexpr (msb) {
                data.back() |= ((word >> (count - take)) & mask(take)) << (8 - used - take);
            } else {
                data.back() |= (word & mask(take)) << used;
                word >>= take;
            }
            used = (used + take) & 7;
            count -= take;
        }
    }
};

class BitReader {
    const uint8_t* data;
    size_t size, pos = 0;
    unsigned used = 0;
public:
    BitReader(const uint8_t* input, size_t length) : data(input), size(length) {}
    template<bool msb = false>
    U get(unsigned count) {
        require(count <= 64);
        U word = 0;
        unsigned shift = 0;
        while (count) {
            require(pos < size);
            unsigned take = std::min(count, 8 - used);
            if constexpr (msb) {
                word = (word << take) | ((data[pos] >> (8 - used - take)) & mask(take));
            } else {
                word |= U((data[pos] >> used) & mask(take)) << shift;
            }
            used += take;
            if (used == 8) { ++pos; used = 0; }
            count -= take;
            shift += take;
        }
        return word;
    }
    template<class Emit>
    void get_words(size_t n, unsigned width, Emit emit) {
        if (!width) {
            for (size_t i = 0; i < n; ++i) emit(i, U(0));
            return;
        }
        require(!n || width <= (SIZE_MAX - used) / n);
        const size_t bits = used + n * width;
        const size_t bytes = (bits + 7) / 8;
        require(bytes <= size - pos);
        const uint8_t* start = data + pos;
        const U keep = mask(width);
        size_t i = 0;
        if (width <= 57 && bytes >= 8) {
            const size_t safe_bit_limit = (bytes - 8) * 8;
            size_t bit_pos = used;
            for (; i < n && bit_pos <= safe_bit_limit; ++i, bit_pos += width) {
                U word;
                std::memcpy(&word, start + (bit_pos >> 3), 8);
                emit(i, (word >> (bit_pos & 7)) & keep);
            }
            pos += bit_pos >> 3;
            used = bit_pos & 7;
            if (i == n) return;
            const size_t rem_bits = used + (n - i) * width;
            const size_t rem_bytes = (rem_bits + 7) / 8;
            const uint8_t* tail_start = data + pos;
            auto load_tail = [&](size_t offset) {
                U word = 0;
                if (offset < rem_bytes)
                    std::memcpy(&word, tail_start + offset, std::min(size_t(8), rem_bytes - offset));
                return word;
            };
            U current = load_tail(0);
            size_t offset = 8;
            unsigned shift = used;
            for (; i < n; ++i) {
                U word = current >> shift;
                unsigned end = shift + width;
                if (end >= 64) {
                    current = load_tail(offset);
                    offset += 8;
                    if (end > 64) word |= current << (64 - shift);
                }
                emit(i, word & keep);
                shift = end & 63;
            }
            pos += rem_bits / 8;
            used = rem_bits & 7;
            return;
        }
        auto load = [&](size_t offset) {
            U word = 0;
            if (offset < bytes) std::memcpy(&word, start + offset, std::min(size_t(8), bytes - offset));
            return word;
        };
        U current = load(0);
        size_t offset = 8;
        unsigned shift = used;
        for (; i < n; ++i) {
            U word = current >> shift;
            unsigned end = shift + width;
            if (end >= 64) {
                current = load(offset);
                offset += 8;
                if (end > 64) word |= current << (64 - shift);
            }
            emit(i, word & keep);
            shift = end & 63;
        }
        pos += bits / 8;
        used = bits & 7;
    }
    const uint8_t* raw_data() const { return data; }
    size_t raw_size() const { return size; }
    size_t byte_pos() const { return pos; }
    unsigned bit_used() const { return used; }
    void seek(size_t new_pos, unsigned new_used) {
        require(new_used < 8 && (new_pos < size || (new_pos == size && new_used == 0)));
        pos = new_pos;
        used = new_used;
    }
    const uint8_t* consume_bytes(size_t count) {
        require(!used && count <= size - pos);
        const uint8_t* ptr = data + pos;
        pos += count;
        return ptr;
    }
    size_t remaining_bytes() const { return size - pos; }
    void get_bytes(void* target, size_t count) {
        require(!used && count <= size - pos);
        if (count) std::memcpy(target, data + pos, count);
        pos += count;
    }
    void align_msb() {
        if (used) require(get<true>(8 - used) == 0);
    }
    void finish() {
        require(size - pos == (used != 0));
        if (used) require((data[pos] >> used) == 0);
    }
};

inline void pack_for(BitWriter& out, const std::vector<I>& words) {
    if (words.empty()) return;
    auto bounds = std::minmax_element(words.begin(), words.end());
    U base = U(*bounds.first);
    unsigned w = width(U(*bounds.second) - base);
    out.put(base, 64);
    out.put(w, 7);
    for (I word : words) out.put(U(word) - base, w);
}
inline void unpack_for_into(BitReader& in, size_t n, std::vector<I>& result) {
    result.resize(n);
    if (!n) return;
    U base = in.get(64);
    unsigned w = in.get(7);
    require(w <= 64);
    I* dest = result.data();
    in.get_words(n, w, [&](size_t i, U word) { dest[i] = signed_word(base + word); });
}
inline std::vector<I> unpack_for(BitReader& in, size_t n) {
    std::vector<I> result;
    unpack_for_into(in, n, result);
    return result;
}

constexpr double powers[] = {
    1., 10., 100., 1000., 10000., 100000., 1000000., 10000000.,
    100000000., 1000000000., 10000000000., 100000000000., 1000000000000.,
    10000000000000., 100000000000000., 1000000000000000.
};
inline bool decimal_input(U raw) {
    unsigned exponent = (raw >> 52) & 2047;
    return exponent != 2047 && (exponent != 0 || raw == 0);
}
inline double unscale(I integer, unsigned e, unsigned f = 0) {
    return (double(integer) * powers[f]) / powers[e];
}
inline bool scaled(U raw, unsigned e, unsigned f, I& integer) {
    if (!decimal_input(raw)) return false;
    double candidate = std::round((value(raw) * powers[e]) / powers[f]);
    if (!(candidate >= -0x1p63 && candidate < 0x1p63)) return false;
    integer = I(candidate);
    return bits(unscale(integer, e, f)) == raw;
}
struct Patch { size_t index; U raw; };
inline void pack_patches(BitWriter& out, const std::vector<Patch>& patches,
                         unsigned index_width = 16) {
    out.put(patches.size(), index_width + 1);
    for (auto patch : patches) {
        out.put(patch.index, index_width);
        out.put(patch.raw, 64);
    }
}
inline void read_patches_into(BitReader& in, size_t n, std::vector<Patch>& patches,
                              unsigned index_width = 16) {
    size_t count = in.get(index_width + 1);
    require(count <= n);
    patches.clear();
    if (patches.capacity() < count) patches.reserve(count);
    for (size_t i = 0; i < count; ++i) {
        size_t index = in.get(index_width);
        require(index < n && (patches.empty() || index > patches.back().index));
        patches.push_back({index, in.get(64)});
    }
}
inline std::vector<Patch> read_patches(BitReader& in, size_t n,
                                      unsigned index_width = 16) {
    std::vector<Patch> patches;
    read_patches_into(in, n, patches, index_width);
    return patches;
}
inline unsigned decimal_scale(const U* data, size_t n) {
    size_t best = 0;
    unsigned exponent = 0;
    size_t count = std::min(n, size_t(64));
    for (unsigned e = 0; e <= 15; ++e) {
        size_t hits = 0;
        for (size_t j = 0; j < count; ++j) {
            I integer;
            hits += scaled(data[j * n / count], e, 0, integer);
        }
        if (hits > best) { best = hits; exponent = e; }
        if (hits == count) break;
    }
    return exponent;
}
}
