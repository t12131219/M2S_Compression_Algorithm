"""IEEE-754 verification shared by the benchmark entry points."""

from m2s_compress.codecs.base import verify_lossless


def verify_chunks(values, decoded_chunks, chunk_size, context):
    expected = (values[i:i + chunk_size] for i in range(0, len(values), chunk_size))
    count = 0
    for chunk, (original, decoded) in enumerate(zip(expected, decoded_chunks, strict=True)):
        if not verify_lossless(original, decoded):
            raise RuntimeError(f"{context}: chunk {chunk} failed uint64 bit-exact verification")
        count += 1
    return count
