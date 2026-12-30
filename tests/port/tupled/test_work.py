from __future__ import annotations

import pickle
from collections.abc import Iterator, Mapping, Sequence
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest

from sstcore.port.primitives._frozen import frozendict
from sstcore.port.primitives.tupled._engine._work import (
    MergeTypeError,
    default_keyformat,
    merge_into_mapping,
    merge_into_sequence,
    resolve_keyformat,
)
from sstcore.port.raising import SstPortError

# ---------------------------------------------------------------------------
# Custom sequence / mapping helpers
# ---------------------------------------------------------------------------


class _AddableSeq(Sequence[Any]):
    """Custom Sequence supporting __add__ with another _AddableSeq."""

    def __init__(self, items: Sequence[Any]) -> None:
        self._data = tuple(items)

    def __getitem__(self, idx: int) -> Any:
        return self._data[idx]

    def __len__(self) -> int:
        return len(self._data)

    def __add__(self, other: _AddableSeq) -> _AddableSeq:
        return _AddableSeq((*self._data, *other._data))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _AddableSeq) and self._data == other._data


class _RawAddSeq(Sequence[Any]):
    """Custom Sequence whose __init__ rejects single iterable, but __add__ handles raw Sequence."""

    def __init__(self, first: Any, *rest: Any) -> None:
        if len(rest) == 0 and isinstance(first, list):
            raise TypeError("rejects list constructor")
        self._data = (first, *rest)

    def __getitem__(self, idx: int) -> Any:
        return self._data[idx]

    def __len__(self) -> int:
        return len(self._data)

    def __add__(self, other: Sequence[Any]) -> _RawAddSeq:
        return _RawAddSeq(*self._data, *other)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _RawAddSeq) and self._data == other._data


class _TupleSub(tuple):
    """tuple subclass whose inherited __add__ returns plain tuple (triggers fallback)."""


class _NoAddSeq(Sequence[Any]):
    def __init__(self, items: Sequence[Any]) -> None:
        self._data = tuple(items)

    def __getitem__(self, idx: int) -> Any:
        return self._data[idx]

    def __len__(self) -> int:
        return len(self._data)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _NoAddSeq) and self._data == other._data


class _UnrebuildableSeq(Sequence[Any]):
    def __init__(self, a: Any, b: Any) -> None:
        self._data = (a, b)

    def __getitem__(self, idx: int) -> Any:
        return self._data[idx]

    def __len__(self) -> int:
        return len(self._data)


class _OrMap(Mapping[Any, Any]):
    def __init__(self, data: Mapping[Any, Any]) -> None:
        self._data = dict(data)

    def __getitem__(self, key: Any) -> Any:
        return self._data[key]

    def __iter__(self) -> Iterator[Any]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __or__(self, other: Mapping[Any, Any]) -> _OrMap:
        return _OrMap({**self._data, **other})

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _OrMap) and self._data == other._data


class _DictSub(dict):
    """dict subclass whose inherited __or__ returns plain dict (triggers fallback)."""


class _NoOrMap(Mapping[Any, Any]):
    def __init__(self, data: Mapping[Any, Any]) -> None:
        self._data = dict(data)

    def __getitem__(self, key: Any) -> Any:
        return self._data[key]

    def __iter__(self) -> Iterator[Any]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)


class _UnrebuildableMap(Mapping[Any, Any]):
    def __init__(self, key: str, value: int) -> None:
        self._data = {key: value}

    def __getitem__(self, key: Any) -> Any:
        return self._data[key]

    def __iter__(self) -> Iterator[Any]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)


# ---------------------------------------------------------------------------
# Key formatting helpers
# ---------------------------------------------------------------------------


class TestKeyFormat:
    def test_default_keyformat_str_and_non_str(self) -> None:
        s = "already_str"
        assert default_keyformat(s) is s
        assert default_keyformat(42) == "42"
        assert default_keyformat(None) == "None"

    def test_default_keyformat_is_picklable(self) -> None:
        assert (
            pickle.loads(pickle.dumps(default_keyformat)) is default_keyformat
        )

    def test_resolve_keyformat_precedence(self) -> None:
        fmt_default = lambda x: f"def:{x}"
        fmt_direct = lambda x: f"dir:{x}"

        # 1. No keyformat attribute -> default_keyformat
        assert resolve_keyformat(object()) is default_keyformat

        # 2. keyformat._default callable takes precedence
        wrapper = SimpleNamespace(_default=fmt_default)
        assert (
            resolve_keyformat(SimpleNamespace(keyformat=wrapper)) is fmt_default
        )

        # 3. Callable keyformat without callable _default
        assert (
            resolve_keyformat(SimpleNamespace(keyformat=fmt_direct))
            is fmt_direct
        )

        # 4. Non-callable keyformat falls back to default_keyformat
        assert (
            resolve_keyformat(SimpleNamespace(keyformat=None))
            is default_keyformat
        )
        assert (
            resolve_keyformat(SimpleNamespace(keyformat=123))
            is default_keyformat
        )


# ---------------------------------------------------------------------------
# MergeTypeError
# ---------------------------------------------------------------------------


def test_merge_type_error_hierarchy() -> None:
    assert issubclass(MergeTypeError, SstPortError)
    assert issubclass(MergeTypeError, TypeError)


# ---------------------------------------------------------------------------
# merge_into_sequence
# ---------------------------------------------------------------------------


class TestMergeIntoSequence:
    def test_tuple_and_list_fast_paths(self) -> None:
        assert merge_into_sequence((1, 2), [3, 4]) == (1, 2, 3, 4)
        assert type(merge_into_sequence((1, 2), [3, 4])) is tuple

        left = [1, 2]
        result = merge_into_sequence(left, (3, 4))
        assert result == [1, 2, 3, 4]
        assert type(result) is list
        assert left == [1, 2]  # does not mutate input

    @pytest.mark.parametrize(
        "bad",
        [
            "abc",
            b"abc",
            bytearray(b"a"),
            memoryview(b"a"),
            {"a": 1},
            {1, 2},
            42,
        ],
    )
    def test_rejects_invalid_left_or_right(self, bad: object) -> None:
        with pytest.raises(MergeTypeError):
            merge_into_sequence(bad, [1])
        with pytest.raises(MergeTypeError):
            merge_into_sequence([1], bad)

    def test_custom_sequence_with_add_coerced_payload(self) -> None:
        res = merge_into_sequence(_AddableSeq([1, 2]), [3, 4])
        assert type(res) is _AddableSeq
        assert res == _AddableSeq([1, 2, 3, 4])

    def test_custom_sequence_with_add_raw_right_fallback(self) -> None:
        res = merge_into_sequence(_RawAddSeq(1, 2), [3, 4])
        assert type(res) is _RawAddSeq
        assert res == _RawAddSeq(1, 2, 3, 4)

    def test_tuple_subclass_rebuilds_subclass_not_plain_tuple(self) -> None:
        res = merge_into_sequence(_TupleSub((1, 2)), [3])
        assert type(res) is _TupleSub
        assert res == (1, 2, 3)

    def test_custom_sequence_without_add_rebuilds_from_tuple(self) -> None:
        res = merge_into_sequence(_NoAddSeq([1]), (2, 3))
        assert type(res) is _NoAddSeq
        assert res == _NoAddSeq([1, 2, 3])

    def test_unrebuildable_sequence_raises_merge_type_error(self) -> None:
        with pytest.raises(MergeTypeError) as exc_info:
            merge_into_sequence(_UnrebuildableSeq(1, 2), [3])
        assert isinstance(exc_info.value.__cause__, TypeError)

        with pytest.raises(MergeTypeError):
            merge_into_sequence(range(2), [2, 3])


# ---------------------------------------------------------------------------
# merge_into_mapping
# ---------------------------------------------------------------------------


class TestMergeIntoMapping:
    def test_dict_fast_path_preserves_type_and_right_precedence(self) -> None:
        left = {"a": 1, "b": 2}
        right = MappingProxyType({"b": 20, "c": 30})
        res = merge_into_mapping(left, right)
        assert type(res) is dict
        assert res == {"a": 1, "b": 20, "c": 30}
        assert left == {"a": 1, "b": 2}

    def test_frozendict_preserves_type(self) -> None:
        left = frozendict({"a": 1, "b": 2})
        res = merge_into_mapping(left, {"b": 9, "c": 3})
        assert isinstance(res, frozendict)
        assert dict(res) == {"a": 1, "b": 9, "c": 3}

    @pytest.mark.parametrize("bad", [[("a", 1)], "ab", 123, None])
    def test_rejects_non_mappings(self, bad: object) -> None:
        with pytest.raises(MergeTypeError):
            merge_into_mapping(bad, {"a": 1})
        with pytest.raises(MergeTypeError):
            merge_into_mapping({"a": 1}, bad)

    def test_custom_mapping_with_or(self) -> None:
        res = merge_into_mapping(_OrMap({"a": 1}), {"b": 2})
        assert type(res) is _OrMap
        assert res == _OrMap({"a": 1, "b": 2})

    def test_dict_subclass_rebuilds_subclass(self) -> None:
        res = merge_into_mapping(_DictSub(a=1), {"b": 2})
        assert type(res) is _DictSub
        assert res == {"a": 1, "b": 2}

    def test_custom_mapping_without_or_rebuilds(self) -> None:
        res = merge_into_mapping(_NoOrMap({"a": 1}), {"b": 2})
        assert type(res) is _NoOrMap
        assert dict(res) == {"a": 1, "b": 2}

    def test_unrebuildable_mapping_raises_merge_type_error(self) -> None:
        with pytest.raises(MergeTypeError) as exc_info:
            merge_into_mapping(_UnrebuildableMap("a", 1), {"b": 2})
        assert isinstance(exc_info.value.__cause__, TypeError)
