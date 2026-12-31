"""Families used to aggregate measured codec selections in reports and figures."""

UNIVARIATE_FAMILIES = {
    "alp": ("alp",),
    "xor": ("gorilla", "chimp", "chimp128", "patas", "elf"),
    "fpzip": ("fpzip",),
    "zstd": ("zstd", "shuffle_zstd", "delta_shuffle_zstd"),
    "lz4": ("lz4", "shuffle_lz4"),
    "const_rle": ("const_rle",),
}
