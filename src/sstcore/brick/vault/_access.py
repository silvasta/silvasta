"""
The Operators to Set and Get items from the Vault

                         DependencyLevel.sstcore.brick.vault[1.2:1]
"""

__all__: list[str] = [
    "VaultAccess",
    "VaultReader",
    "VaultWriter",
]

from collections.abc import Hashable
from typing import Any, overload

from ...port.register import RegistryTypes as _RT  # noqa:N814
from ._contract import VaultContract


class VaultReader[Item, V: _RT.Vault, K: Hashable](VaultContract[Item, V, K]):
    """Pick the Items from the Vault"""

    @overload
    def __getitem__(self, query: int) -> Item: ...
    @overload
    def __getitem__(
        self, query: slice | _RT.Predicate[Item] | tuple[Any, ...]
    ) -> V: ...
    @overload
    def __getitem__(self, query: K) -> Item: ...

    def __getitem__(self, query: _RT.Selector[Item]) -> Item | V:
        return self._dispatch_get(query)

    def _dispatch_get(self, query: Any) -> Item | V:
        match query:
            case int() as idx if not isinstance(idx, bool):
                return self._index_item(idx)

            case slice() as sl:
                return self._slice(sl)

            case tuple() as keys:
                return self._gather(keys)

            case fn if callable(fn) and not isinstance(fn, type):
                return self._where(fn)

            case Hashable() as key:
                return self._key_item(key)

            case _:
                raise TypeError(f"Unsupported: {type(query).__name__}")

    def _select_vault(self, query: Any) -> V:
        """Dispatch any selector and always return a boxed Vault container V"""
        match query:
            case int() as idx if not isinstance(idx, bool):
                return self._box_index(idx)  # changed (to _dispatch_get)
            case slice() as sl:
                return self._slice(sl)
            case tuple() as keys:
                return self._gather(keys)
            case fn if callable(fn) and not isinstance(fn, type):
                return self._where(fn)
            case Hashable() as key:
                return self._box_key(key)  # change (to _dispatch_get)
            case _:
                raise TypeError(f"Unsupported: {type(query).__name__}")

    def _gather(self, keys: tuple[Any, ...]) -> V:
        result: V = self._empty()
        for k in keys:
            result: V = self._merge(result, self._select_vault(k))
        return result


class VaultWriter[Item, V: _RT.Vault, K: Hashable](VaultContract[Item, V, K]):
    """Place the Items in the Vault"""

    def __setitem__(self, query: _RT.Selector[Item], value: Any) -> None:
        self._dispatch_set(query, value)

    def _dispatch_set(self, query: Any, value: Any) -> None:
        match query:
            case int() as idx if not isinstance(idx, bool):
                self._index_put(idx, self._normalize(value))

            case slice() as sl:
                self._slice_put(sl, value)

            case tuple() as keys:
                self._scatter(keys, value)

            case fn if callable(fn) and not isinstance(fn, type):
                self._replace_where(fn, self._normalize(value))

            case Hashable() as key:
                self._key_put(key, self._normalize(value))

            case _:
                raise TypeError(f"Unsupported: {type(query).__name__}")

    def _scatter(self, keys: tuple[Any, ...], value: Any) -> None:
        values: list[Any] = list(value)
        if len(keys) != len(values):
            raise ValueError(
                f"Cannot unpack {len(values)} values into {len(keys)} selectors"
            )
        for key, item in zip(keys, values, strict=True):
            self[key] = item


class VaultAccess[Item, V: _RT.Vault, K: Hashable](
    VaultWriter[Item, V, K], VaultReader[Item, V, K]
):
    """Combined read/write selector operators (dunder-safe for BaseModel MRO)"""
