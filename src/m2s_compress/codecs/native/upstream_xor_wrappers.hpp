#pragma once
#include "bit_stream.hpp"
#include "chimp/chimp.hpp"
#include "chimp/chimp128.hpp"
#include "gorillas/gorillas.hpp"
#include "patas/patas.hpp"

namespace m2s::upstream_xor {
constexpr size_t block_size = 1024;
enum Codec { Gorilla, Chimp, Chimp128, Patas };

template<Codec codec>
void encode(BitWriter& out, const U* input, size_t n) {
    using namespace alp_bench;
    while (n) {
        const size_t count = std::min(n, block_size);
        uint8_t data[10 * block_size], flags[block_size / 4], leading[3 * block_size / 8];
        uint16_t packed[block_size];
        if constexpr (codec == Patas) {
            patas::PatasCompressionState<U, false> state;
            state.SetOutputBuffer(data);
            state.packed_data_buffer.SetBuffer(packed);
            for (size_t i = 0; i < count; ++i) patas::PatasCompression<U, false>::Store(input[i], state);
            const size_t bytes = state.byte_writer.BytesWritten();
            out.put(bytes, 16);
            out.put_bytes(data, bytes);
            out.put_bytes(packed, state.packed_data_buffer.index * sizeof(uint16_t));
        } else {
            using Encoder = std::conditional_t<codec == Gorilla, GorillasCompression<U, false>,
                std::conditional_t<codec == Chimp, ChimpCompression<U, false>, Chimp128Compression<U, false>>>;
            typename Encoder::State state;
            state.Reset();
            state.output.SetStream(data);
            state.flag_buffer.SetBuffer(flags);
            if constexpr (codec != Gorilla) state.leading_zero_buffer.SetBuffer(leading);
            if constexpr (codec == Chimp128) state.packed_data_buffer.SetBuffer(packed);
            for (size_t i = 0; i < count; ++i) Encoder::Store(input[i], state);
            state.Flush();
            state.output.Flush();
            const size_t bytes = state.output.BytesWritten();
            out.put(bytes, 16);
            out.put_bytes(data, bytes);
            out.put_bytes(flags, state.flag_buffer.BytesUsed());
            if constexpr (codec != Gorilla) {
                out.put_bytes(leading, 3 * state.leading_zero_buffer.BlockCount());
            }
            if constexpr (codec == Chimp128) {
                out.put_bytes(packed, state.packed_data_buffer.index * sizeof(uint16_t));
            }
        }
        input += count;
        n -= count;
    }
}

template<Codec codec>
void decode(BitReader& in, U* output, size_t n) {
    using namespace alp_bench;
    using ChimpFlag = ChimpConstants::Flags;
    using GorillaFlag = GorillasConstants::Flags;
    while (n) {
        const size_t count = std::min(n, block_size);
        const size_t bytes = in.get(16);
        // Upstream bit readers look one byte ahead, including at byte boundaries.
        uint8_t data[10 * block_size + 10];
        require(bytes >= sizeof(U) && bytes <= 10 * count);
        in.get_bytes(data, bytes);
        std::fill_n(data + bytes, 10, 0);
        if constexpr (codec == Patas) {
            // Patas stores one two-byte metadata word per value.
            uint16_t packed[block_size];
            in.get_bytes(packed, count * sizeof(uint16_t));
            ByteReader reader;
            reader.SetStream(data);
            for (size_t i = 0; i < count; ++i) {
                UnpackedData entry;
                PackedDataUtils<U>::Unpack(packed[i], entry);
                require(entry.significant_bits < 64 && entry.leading_zero < 8 &&
                        (i ? entry.index && entry.index <= i : entry.index == 0));
                const size_t used = entry.leading_zero ? entry.leading_zero :
                    (entry.significant_bits < 8 ? sizeof(U) : 0);
                require(reader.Index() + used <= bytes);
                output[i] = patas::PatasDecompression<U>::DecompressValue(
                    reader, entry.leading_zero, entry.significant_bits, i ? output[i - entry.index] : 0);
            }
            require(reader.Index() == bytes);
        } else {
            uint8_t flag_bytes[block_size / 4], flags[block_size] = {};
            in.get_bytes(flag_bytes, (count + 2) / 4);
            FlagBuffer<false> flag_buffer;
            flag_buffer.SetBuffer(flag_bytes);
            for (size_t i = 1; i < count; ++i) flags[i] = flag_buffer.Extract();
            if constexpr (codec == Gorilla) {
                GorillasDecompressionState<U> state;
                state.input.SetStream(data);
                state.Reset();
                output[0] = GorillasDecompression<U>::LoadFirst(state);
                bool has_window = false;
                for (size_t i = 1; i < count; ++i) {
                    const auto flag = static_cast<GorillaFlag>(flags[i]);
                    if (flag == GorillaFlag::LEADING_LOWER) {
                        auto probe = state.input;
                        const auto lead = probe.ReadValue<uint8_t>(5);
                        require(lead + probe.ReadValue<uint8_t>(6) < 64);
                        has_window = true;
                    } else {
                        require(flag == GorillaFlag::VALUE_IDENTICAL ||
                                (flag == GorillaFlag::LEADING_HIGHER_OR_EQUAL && has_window));
                    }
                    output[i] = GorillasDecompression<U>::Load(flag, state);
                    require(state.input.index <= bytes * 8);
                }
                require((state.input.index + 7) / 8 == bytes);
            } else {
                size_t leading_count = 0, packed_count = 0;
                for (size_t i = 1; i < count; ++i) {
                    const auto flag = static_cast<ChimpFlag>(flags[i]);
                    leading_count += flag == ChimpFlag::LEADING_ZERO_LOAD;
                    if (flag == ChimpFlag::TRAILING_EXCEEDS_THRESHOLD) {
                        if constexpr (codec == Chimp) ++leading_count;
                        else ++packed_count;
                    }
                }
                uint8_t leading_bytes[3 * block_size / 8 + 1], leading[block_size];
                const size_t leading_size = 3 * ((leading_count + 7) / 8);
                in.get_bytes(leading_bytes, leading_size);
                leading_bytes[leading_size] = 0;
                LeadingZeroBuffer<false> leading_buffer;
                leading_buffer.SetBuffer(leading_bytes);
                for (size_t i = 0; i < leading_count; ++i) {
                    leading[i] = ChimpConstants::Decompression::LEADING_REPRESENTATION[leading_buffer.Extract()];
                }
                uint32_t lead_index = 0, packed_index = 0;
                UnpackedData unpacked[block_size];
                if constexpr (codec == Chimp128) {
                    uint16_t packed[block_size];
                    in.get_bytes(packed, packed_count * sizeof(uint16_t));
                    for (size_t i = 0; i < packed_count; ++i) {
                        auto& item = unpacked[i];
                        PackedDataUtils<U>::Unpack(packed[i], item);
                        item.leading_zero = ChimpConstants::Decompression::LEADING_REPRESENTATION[item.leading_zero];
                        require(item.significant_bits && item.significant_bits + item.leading_zero <= 64);
                    }
                }
                using State = std::conditional_t<codec == Chimp, ChimpDecompressionState<U>,
                                                   Chimp128DecompressionState<U>>;
                State state;
                state.input.SetStream(data);
                state.Reset();
                bool has_window = false;
                for (size_t i = 0; i < count; ++i) {
                    const auto flag = static_cast<ChimpFlag>(flags[i]);
                    if (flag == ChimpFlag::TRAILING_EXCEEDS_THRESHOLD) {
                        if constexpr (codec == Chimp) {
                            auto probe = state.input;
                            const auto center = probe.template ReadValue<uint8_t>(6);
                            require(center && center + leading[lead_index] <= 64);
                        }
                        has_window = false;
                    } else if (flag == ChimpFlag::LEADING_ZERO_LOAD) {
                        has_window = true;
                    } else if (flag == ChimpFlag::LEADING_ZERO_EQUALITY) {
                        require(has_window);
                    } else if (i) {
                        has_window = false;
                    }
                    if constexpr (codec == Chimp) {
                        output[i] = ChimpDecompression<U>::Load(flag, leading, lead_index, state);
                    } else {
                        output[i] = Chimp128Decompression<U>::Load(
                            flag, leading, lead_index, unpacked, packed_index, state);
                    }
                    require(state.input.index <= bytes * 8);
                }
                require((state.input.index + 7) / 8 == bytes);
            }
        }
        output += count;
        n -= count;
    }
}
}
