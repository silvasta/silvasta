"""
Sequential Registry - Tuple, List, ...

                         DependencyLevel.sstcore.brick.vault[1.2:3]
"""

__all__: list[str] = [
    "SequentialCore",
    "Sequential",
    "ListVaultCore",
    "ListVault",
    "TupleVaultCore",
    "TupleVault",
]


from collections import Counter
from collections.abc import Hashable, Iterable, Iterator, Mapping, Sequence
from typing import Any

from ...port.link import portlink
from ...port.register import ListRegister, Register, RegisterCore, TupleRegister
from ...port.register import RegistryTypes as _RT  # noqa:N814
from ._base import BaseVault, VaultCore


@portlink(RegisterCore)
class SequentialCore[Item, V: Sequence[Any], K: Hashable](
    VaultCore[Item, V, K]
):
    """Implement the Contract"""

    def _ctor(self, items: Iterable[Item], /) -> V:
        raise NotImplementedError(items)

    def _empty(self) -> V:
        return self._ctor(())

    def _is_atom(self, data: Any) -> bool:
        return isinstance(data, (str, bytes, bytearray, Mapping)) or hasattr(
            data, "__pydantic_fields__"
        )

    def _as_vault(self, data: Any) -> V:
        if data is None:
            return self._empty()
        if self._is_atom(data) or not isinstance(data, Iterable):
            return self._ctor((self._normalize(data),))
        return self._ctor(self._normalize(x) for x in data)

    def _merge(self, vault: V, incoming: V) -> V:
        return self._ctor([*vault, *incoming])

    def _subtract(self, vault: V, targets: V) -> tuple[V, V]:
        """O(N + M) subtraction for large Path batches"""
        wanted: Counter[K] = Counter(self._item_id(x) for x in targets)
        keep: list[Item] = []
        removed: list[Item] = []
        for item in vault:
            iid: K = self._item_id(item)
            if wanted[iid] > 0:
                removed.append(item)
                wanted[iid] -= 1
            else:
                keep.append(item)
        return self._ctor(keep), self._ctor(removed)

    def _collisions(self, incoming: V) -> V:
        ids: set[K] = {self._item_id(x) for x in incoming}
        return self._ctor(x for x in self.vault if self._item_id(x) in ids)

    def _iter_items(self) -> Iterator[Item]:
        yield from self.vault

    def _index_item(self, idx: int) -> Item:
        return self.vault[self._normalize_index(idx)]

    def _index_put(self, idx: int, item: Item) -> None:
        items: list[Item] = list(self.vault)
        items[self._normalize_index(idx)] = item
        self.vault: V = self._ctor(items)

    def _key_item(self, key: K) -> Item:
        found: list[Item] = [
            x for x in self._iter_items() if self._item_id(x) == key
        ]
        if len(found) != 1:
            raise KeyError(key)
        return found[0]

    def _box_key(self, key: K) -> V:
        return self._ctor(
            x for x in self._iter_items() if self._item_id(x) == key
        )

    def _box_index(self, idx: int) -> V:
        return self._ctor((self._index_item(idx),))

    def _key_put(self, key: K, item: Item) -> None:
        hits: list[int] = [
            i for i, x in enumerate(self.vault) if self._item_id(x) == key
        ]
        if len(hits) != 1:
            raise KeyError(key)
        self._index_put(hits[0], item)

    def _slice(self, s: slice) -> V:
        return self._ctor(self.vault[s])

    def _slice_put(self, s: slice, value: Any) -> None:
        items: list[Item] = list(self._iter_items())
        items[s] = list(self._as_vault(value))
        self.vault: V = self._ctor(items)

    def _where(self, fn: _RT.Predicate[Item]) -> V:
        return self._ctor(x for x in self._iter_items() if fn(x))

    def _iter_keys(self) -> Iterator[K]:
        for item in self.vault:
            yield self._item_id(item)


@portlink(Register)
class Sequential[Item, V: Sequence[Any], K: Hashable](
    SequentialCore[Item, V, K],
    BaseVault[Item, V, K],
):
    """Plain-Python Sequential Vault"""


@portlink(RegisterCore)
class ListVaultCore[Item, K: Hashable = Any](
    SequentialCore[Item, list[Item], K]
):
    def _ctor(self, items: Iterable[Item], /) -> list[Item]:
        return list(items)


@portlink(ListRegister)
class ListVault[Item, K: Hashable = Any](
    ListVaultCore[Item, K],
    Sequential[Item, list[Item], K],
):
    """Plain-Python List-backed Vault"""


@portlink(RegisterCore)
class TupleVaultCore[Item, K: Hashable = Any](
    SequentialCore[Item, _RT.Tuple[Item], K]
):
    def _ctor(self, items: Iterable[Item], /) -> _RT.Tuple[Item]:
        return tuple(items)


@portlink(TupleRegister)
class TupleVault[Item, K: Hashable = Any](
    TupleVaultCore[Item, K],
    Sequential[Item, _RT.Tuple[Item], K],
):
    """Plain-Python Tuple-backed Vault"""
