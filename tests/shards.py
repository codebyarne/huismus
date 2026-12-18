"""Splitting the tests over several CI runners (.github/workflows/ci.yml).

HUISMUS_SHARD=2/4 runs the second of four parts. Which part a test is in
follows from its name alone, so every runner, and every pytest-xdist worker
on it, picks the same tests, and together the parts are all tests exactly
once. Without the variable every test runs, as in the local gate."""

import zlib


def parse(value: str) -> tuple[int, int]:
    """ "2/4" → (2, 4). A value that isn't a part of a whole fails clearly:
    a typo must not quietly run no tests."""
    part, _, total = value.partition("/")
    shard, shards = int(part), int(total)
    if not 1 <= shard <= shards:
        raise ValueError(f"HUISMUS_SHARD={value!r}: expected k/n with 1 <= k <= n")
    return shard, shards


def in_shard(nodeid: str, shard: int, shards: int) -> bool:
    # crc32, not hash(): Python salts hash() per process.
    return zlib.crc32(nodeid.encode()) % shards == shard - 1
