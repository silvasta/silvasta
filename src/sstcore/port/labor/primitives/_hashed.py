"""
Create immutable, identifiably container

                     DependencyLevel.sstcore.port.primitives[0.1:1]
"""

__all__: list[str] = [
    "HashedTuple",
    "HashIter",
    "is_hashiter",
    "PresetMeta",
]


from collections.abc import Hashable, Mapping
from functools import partial
from typing import Any, NamedTuple, TypeIs

from .._types import _T, _LockedClsMeta
from ._frozen import frozendict

type HashIter = tuple | frozenset | frozendict


class _HashedTupleBase(NamedTuple):
    """Assign Attrs and Unlock __new__ for subclasses"""

    name: str
    value: Hashable


def is_hashiter(target, /) -> TypeIs[HashIter]:
    """Ensure and Annotate Target to be Hashable Iterable"""
    return isinstance(target, HashIter.__value__)


class HashedTuple(_HashedTupleBase):
    """Auto-Ensure Deterministic CacheKeys for Hashable Tuple"""

    def __new__(cls, name: str, value: Any, /, *, strict=True):
        """Make value Hashable before instantiation"""
        return tuple.__new__(cls, (name, cls.hash(value, strict=strict)))

    @staticmethod
    def accepts(target, /) -> bool:
        """Ultimate check if Hash can be generated"""
        try:
            hash(target)
            return True
        except TypeError:
            return False

    @staticmethod
    def hash(target: Any, /, *, strict=True) -> Hashable:
        """
        Transform Mutable and Nested Structures and Prove Hashability

        - Convert Set to FrozenSet and List to Tuple
        - Order any Map to deterministic FrozenDict
        - Final Attempt: Enforce Freeze
          - strict=False Generate some string without Raise

        """
        if HashedTuple.accepts(target):
            return target

        _hash = partial(HashedTuple.hash, strict=strict)

        match target:
            case list() | tuple():
                return tuple(_hash(value) for value in target)

            case set() | frozenset():
                return frozenset(_hash(value) for value in target)

            case Mapping():
                return frozendict(  # works with workaround for Python 3.14
                    {_hash(key): _hash(value) for key, value in target.items()}
                )
        return HashedTuple._fallback(target, strict=strict)

    @staticmethod
    def _fallback(target: Any, /, *, strict: bool = True) -> Hashable:
        """Make Target Hashable or Raise"""
        try:
            return tuple(HashedTuple.hash(x, strict=strict) for x in target)
        except TypeError as error:
            _target: str = HashedTuple._format(target)
            if not strict:
                return _target
            raise TypeError(f"Unhashable for Cache: {_target}") from error

    @staticmethod
    def _format(target):
        """Subhook for failed target in HashedTuple.hash"""
        return f"{type(target).__name__}::{target}"

    def __str__(self):
        return f"{type(self).__name__}{{{self.name}:{self._show}}}"

    @property
    def _show(self) -> str:
        """Subhook to format infos from HashedTuple.value"""
        length: str = f"[{len(self.value)}]" if is_hashiter(self.value) else ""
        return f"{type(self.value).__name__}{length}"


class PresetMeta(_LockedClsMeta):  # IDEA: move into _hashed below HashedTuple?
    def __new__(mcls, name: str, bases: _T.Bases, namespace: _T.NameSpace):
        """
        Convert Mutable Structures and lock everything possible

        - set  -> frozenset
        - list -> tuple
        - dict -> frozendict
        """
        frozen_items: dict[str, Any] = {
            key: HashedTuple.hash(value)
            for key, value in namespace.items()
            if not key.startswith("_")  # LATER: by toggle? (AttrFilter)
        }
        namespace.update(frozen_items)
        namespace.setdefault("__slots__", ())
        return super().__new__(mcls, name, bases, namespace)
