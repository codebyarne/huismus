import pytest

from tests.shards import in_shard, parse


def test_every_test_is_in_exactly_one_part():
    names = [
        f"tests/e2e/test_x.py::test_{n}[chromium-{w}]" for n in range(500) for w in (390, 1440)
    ]
    for shards in (1, 3, 4):
        parts = [
            {name for name in names if in_shard(name, k, shards)} for k in range(1, shards + 1)
        ]
        assert sum(len(part) for part in parts) == len(names)
        assert set().union(*parts) == set(names)
        # Roughly even: no part more than half again its fair share.
        assert max(len(part) for part in parts) < 1.5 * len(names) / shards


def test_a_part_is_k_of_n():
    assert parse("2/4") == (2, 4)
    for wrong in ("0/4", "5/4", "4", "a/b", ""):
        with pytest.raises(ValueError):
            parse(wrong)
