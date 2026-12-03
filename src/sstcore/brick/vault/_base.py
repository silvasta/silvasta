"""
VaultCore and BaseVault - Engine and plain-Python assembled brick

                         DependencyLevel.sstcore.brick.vault[1.2:2]
"""

__all__: list[str] = [
    "VaultCore",
    "BaseVault",
]


from collections.abc import Hashable, Iterable, Iterator, Mapping
from typing import Any

from ...port.link import portlink
from ...port.register import Register, VaultPolicy, VaultRegister
from ...port.register import RegistryTypes as _RT  # noqa:N814
from ..field import PolicyField
from ._access import VaultAccess


@portlink(VaultRegister)
class VaultCore[Item, V: _RT.Vault, K: Hashable](VaultAccess[Item, V, K]):
    """Constructor-free, __iter__-free Vault engine (compatible with BaseModel)"""

    policy = PolicyField(VaultPolicy)

    def add(self, data: Item | V) -> V:
        incoming: V = self._as_vault(data)
        collisions: V = self._collisions(incoming)
        if not collisions:
            self.vault: V = self._merge(self.vault, incoming)
            return self._empty()

        match self.policy:
            case VaultPolicy.RAISE:
                self._on_collision(collisions)

            case VaultPolicy.SKIP:
                _fresh, _skipped = self._subtract(incoming, collisions)
                self.vault = self._merge(self.vault, _fresh)
                return _skipped

            case VaultPolicy.MERGE:
                self.vault, _displaced = self._subtract(self.vault, collisions)
                self.vault = self._merge(self.vault, incoming)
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
        return self._select_vault(query)

    def count(self, query: _RT.Selector[Item], /) -> int:
        return len(self.find(query))

    def __len__(self) -> int:
        return len(self.vault)

    def __contains__(self, target: Any) -> bool:
        if any(item == target for item in self._iter_items()):
            return True
        if self._is_key_candidate(target):
            return bool(self._box_key(target))
        try:
            return bool(self._collisions(self._as_vault(target)))
        except Exception:
            return False

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    @staticmethod
    def _is_key_candidate(target: Any) -> bool:
        return isinstance(target, Hashable) and (
            not callable(target) or isinstance(target, type)
        )

    def _replace_where(self, fn: _RT.Predicate[Item], item: Item) -> None:
        for hitted_index in (
            index for index, item in enumerate(self._iter_items()) if fn(item)
        ):
            self._index_put(hitted_index, item)


@portlink(Register)
class BaseVault[Item, V: _RT.Vault, K: Hashable](VaultCore[Item, V, K]):
    """Plain-Python Vault with __init__, __iter__, and string formatting"""

    def __init__(
        self,
        initial: V | Iterable[Any] | Mapping[Any, Any] | None = None,
        /,
        *,
        ident: _RT.Ident[Item] | None = None,
        policy: VaultPolicy | None = None,
    ) -> None:
        if ident is not None:
            self._item_id = ident
        if policy is not None:
            self.policy = policy
        self.vault: V = self._as_vault(initial)

    def __iter__(self) -> Iterator[Item]:
        yield from self._iter_items()

    def __str__(self) -> str:
        return f"{type(self).__name__}[{len(self.vault)}]"

    def __repr__(self) -> str:
        return f"{self}[{self.vault}]"
