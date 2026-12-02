"""
BaseVault - Final assembled brick ready to be built

                         DependencyLevel.sstcore.brick.vault[1.2:2]
"""

__all__: list[str] = [
    "BaseVault",
]


from collections.abc import Hashable, Iterable, Iterator, Mapping
from typing import Any

from ...brick.field import StrategyField
from ...port.link import portlink
from ...port.register import Register, VaultPolicy
from ...port.register import RegistryTypes as _RT  # noqa:N814
from ..field import PolicyField
from ._access import VaultAccess


def ident[I](item: I) -> Any:
    return item


@portlink(Register)
class BaseVault[Item, V: _RT.Vault, K: Hashable](VaultAccess[Item, V, K]):
    """Establish the port definition for further specification"""

    policy: PolicyField[VaultPolicy] = PolicyField(VaultPolicy)
    ident: StrategyField[[Item], K] = StrategyField(ident, bind_to_self=False)

    def __init__(
        self,
        initial: V | Iterable | Mapping | None = None,
        /,
        *,
        ident: _RT.Ident[Item] | None = None,
        policy: VaultPolicy | None = None,
    ) -> None:
        if ident is not None:
            self.ident: _RT.Ident[Item] = ident
        if policy is not None:
            self.policy: VaultPolicy = policy
        self.vault: V = self._as_vault(initial)

    def add(
        self,
        data: Item | V,
    ) -> V:
        incoming: V = self._as_vault(data)
        collisions: V = self._collisions(incoming)
        if not collisions:
            self.vault: V = self._merge(self.vault, incoming)
            return self._empty()

        match self.policy:
            case VaultPolicy.RAISE:
                raise ValueError("vault collision")

            case VaultPolicy.SKIP:
                _fresh, _skipped = self._subtract(incoming, collisions)
                self.vault: V = self._merge(self.vault, _fresh)
                return _skipped

            case VaultPolicy.MERGE:
                self.vault, _displaced = self._subtract(self.vault, collisions)
                self.vault: V = self._merge(self.vault, incoming)
                return _displaced
            case _:
                raise TypeError(f"Unsupported policy: {self.policy!r}")

    def clear(self, query: _RT.Selector[Item] | None = None, /) -> V:
        if query is None:
            displaced, self.vault = self.vault, self._empty()
            return displaced
        displaced: V = self.find(query)
        self.vault, _ = self._subtract(self.vault, displaced)
        return displaced

    def find(self, query: _RT.Selector[Item], /) -> V:
        q: Any = query
        match q:
            case int() as idx if not isinstance(idx, bool):
                return self._box_index(idx)
            case slice() | tuple() as many:
                return self[many]
            case fn if callable(fn) and not isinstance(fn, type):
                return self._where(fn)
            case Hashable() as key:
                return self._box_key(key)
            case _:
                raise TypeError(f"Unsupported: {type(query).__name__}")

    def count(self, query: _RT.Selector[Item], /) -> int:
        return len(self.find(query))

    def __len__(self) -> int:
        return len(self.vault)

    def __iter__(self) -> Iterator[Item]:
        yield from self._iter_items()

    def __contains__(self, target: Any) -> bool:
        if any(item == target for item in self._iter_items()):
            return True
        if (  # MOVE: make this as function with explaining name
            isinstance(target, Hashable)
            and not callable(target)
            or isinstance(target, type)
        ):
            return bool(self._box_key(target))
        try:
            return bool(self._collisions(self._as_vault(target)))
        except Exception:
            return False

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def _replace_where(self, fn: _RT.Predicate[Item], item: Item) -> None:
        hits: list[int] = [i for i, current in enumerate(self) if fn(current)]
        for i in hits:
            self._index_put(i, item)
