"""
Derive from (Frozen)Set to create Smart Gates

- NormSet: normalize
- CliChannel: env_var loading

                     DependencyLevel.sstcore.port.primitives[0.1:1]
"""

__all__: list[str] = [
    "NormSet",
    "DunderSet",
    "FieldSet",
    "CliChannel",
    "ScopeChannel",
]


import os
from collections.abc import Iterable, Mapping, MutableMapping
from dataclasses import fields
from functools import cache
from inspect import ismodule
from typing import Any, ClassVar, Self, TypeGuard

from .. import _zero as _z
from .._types import _DataClass, _Stringable, _Stringables
from ..empty import MayNot
from .format import FormatFrame, FormatMixin, FormatSpec, _fmt

type _Tokens = str | Iterable[str]

type _DataClassOrType = _DataClass | type[_DataClass]


class NormSet(FormatMixin, frozenset[str]):
    """
    Normalize Inputs on FrozenSet creation and lookups

    For any new data-retrieval methods added to NormSet:
      - Route through __contains__ to trigger subclass-specific validation!

    """

    icon: str = "∈"
    sep: str = ", "
    _normstate: dict[str, Any]

    def __new__(cls, items: _Stringables = (), /, **kwargs) -> Self:
        _items = (cls.normalize(item, **kwargs) for item in items)
        unit: Self = super().__new__(cls, _items)
        unit._normstate = kwargs or {}
        return unit

    def __call__(
        self, item: _Stringable, /, default: MayNot[str] = None
    ) -> str | None:
        """Get normalized Item if it matches the Set"""
        return self._norm(item) if item in self else default

    def __contains__(self, target: Any) -> bool:
        """Does the Target fulfill the internal Conditions?"""
        return super().__contains__(self._norm(target))

    def joins(self) -> list[str]:
        """Return deterministically sorted items for the format pipeline"""
        return sorted(self)

    def _norm(self, item: _Stringable, /) -> str:
        """Inject NormState (kwargs) into classmethod normalizer"""
        return self.normalize(item, **self._normstate)

    @classmethod
    def normalize(cls, item: _Stringable, /) -> str:
        """Subhook for String Transformation"""
        return f"{item}"


class DunderSet(NormSet):
    icon: str = "__"

    @classmethod
    def normalize(cls, item: _Stringable, /) -> str:
        """Ensure storage in FrozenSet with '__dunder__' formatting"""
        return f"__{f'{item}'.strip('_')}__"


class FieldSet(NormSet):
    """
    Store canonical field names to match and extract inputs

    - Cache field sets per DataClass type
    - Support dynamic prefix matching without mutating canonical names
    - Pluck from MutableMappings and Pull from partial DataClass instances

    """

    icon: str = "◫"

    def __new__(cls, items: _Stringables = (), /, prefix: str = "") -> Self:
        return super().__new__(cls, items, prefix=prefix)

    def __contains__(self, target: Any) -> bool:
        return (
            False
            if self.prefix and not f"{target}".startswith(self.prefix)
            else super().__contains__(target)
        )

    def pluck(
        self,
        data: Mapping[str, Any],
        /,
        *,
        prefix: str = "",
        destroy: bool = True,
    ) -> dict[str, Any]:
        """Shallow Extract (and destroy) matching keys from mapping"""
        _gate = self.with_prefix(prefix) if prefix else self
        _extract = data.pop if destroy and _mutable(data) else data.__getitem__
        _keys = tuple(data) if destroy else data
        return {
            valid_key: _extract(raw_key)
            for raw_key in _keys
            if (valid_key := _gate(raw_key))
        }

    def pull(self, *specs: MayNot[_DataClass]) -> dict[str, Any]:
        """Shallow Collect matching field values from partial DataClass specs"""
        return {
            name: getattr(spec, name)
            for spec in specs
            if spec is not None
            for name in (self & self.absorb(spec))
        }

    def _is_bare(self, spec: FormatSpec, /) -> bool:
        return spec.resolve_frame(self.format_frame) is FormatFrame.BARE

    def format_body(self, spec: FormatSpec, /) -> list[str] | str:
        """Include active prefix in framed/verbose views; keep bare output canonical."""
        items: list[str] = sorted(self)
        if not self.prefix or self._is_bare(spec):
            return items
        joined: str = spec.join_sep(self.sep).join(
            _fmt.stringed(item, verbose=spec.verbose) for item in items
        )
        _tag = f"prefix={self.prefix!r}" if spec.verbose else f"{self.prefix}*"
        if not joined:
            return _tag
        return f"{_tag}\n{joined}" if spec.newline else f"{_tag} | {joined}"

    @classmethod
    def absorb(cls, target: _DataClassOrType, /, *, prefix: str = "") -> Self:
        """Retrieve cached FieldSet for a DataClass class or instance."""
        return cls._absorb(
            target if isinstance(target, type) else type(target)
        ).with_prefix(prefix)

    @classmethod
    @cache
    def _absorb(cls, target: _DataClassOrType) -> Self:
        """Cache canonical field names once per DataClass"""
        return cls(field.name for field in fields(target))

    @classmethod
    def normalize(cls, item: _Stringable, *, prefix: str = "") -> str:
        return f"{item}".removeprefix(prefix)

    @property
    def prefix(self) -> str:
        return self._normstate.get("prefix", "")

    def with_prefix(self, prefix: str = "") -> Self:
        """FieldSet with new lookup prefix without re-stripping stored keys"""
        if prefix == self.prefix:
            return self
        unit: Self = frozenset.__new__(type(self), self)
        unit._normstate = {**self._normstate, "prefix": prefix}
        return unit


def _mutable(data: object, /) -> TypeGuard[MutableMapping]:
    return isinstance(data, MutableMapping)


#  LINE: -- Channels -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class CliChannel(FormatMixin, frozenset[str]):
    """Guard the active Channels and Rules for Matching"""

    __slots__ = ()
    icon: Any = "⚡"
    sep: Any = "-"

    def __new__(
        cls,
        env_var: str = "",
        *,
        default: _Tokens = (),
        include: _Tokens | None = None,
        exclude: _Tokens = (),
        sep: str = ",",
    ) -> Self:
        """Extract CLI flags and Add or Subtract overwrites"""
        tokens: set[str] = cls._tokenize(
            os.getenv(key=env_var, default="").split(sep)
        )
        tokens |= cls._tokenize(default)
        if include is not None:
            tokens &= cls._tokenize(include)
        tokens -= cls._tokenize(exclude)
        return super().__new__(cls, tokens)

    def __contains__(self, target: object, /) -> bool:
        return (
            False
            if not isinstance(target, str)
            else super().__contains__(self.format(target))
        )

    def joins(self) -> list[str]:
        """Return deterministically sorted active tokens for formatting"""
        return sorted(self)

    @classmethod
    def _tokenize(cls, target: _Tokens, /) -> set[str]:
        return {token for raw in _iter(target) if (token := cls.format(raw))}

    @classmethod
    def format(cls, target: str, /) -> str:
        return target.strip().lower()


def _iter(source: str | Iterable[str], /) -> Iterable[str]:
    """Guard against iterating str"""
    return (source,) if isinstance(source, str) else source


class ScopeChannel(CliChannel):
    """Object/target scope matcher supporting substring rules and '*' wildcard."""

    __slots__ = ()
    icon: Any = "◎"
    WILDCARD: ClassVar[str] = "*"

    def __contains__(self, target: object, /) -> bool:
        """Does target (class, func, module, instance, or str) match an active scope?"""

        if not self or target is None:
            return False

        if not (key := self.key(target)) or self.is_guarded(key):
            return False

        if self.WILDCARD and super().__contains__(self.WILDCARD):
            return True

        return any(scope in key for scope in self)

    def is_guarded(self, _key: str, /) -> bool:
        """Subclass Hook to block internal/noisy scopes"""
        return False

    @classmethod
    def key(cls, target: Any, /) -> str:
        """Generate qualified lowercased qualified Identifier"""
        if isinstance(target, str):
            return cls.format(target)
        if ismodule(object=target):
            return cls.format(target.__name__)
        _target = target if _z.is_definition(target) else type(target)
        _module_qualname = (
            _fmt.modulename(_target, default=""),
            _fmt.qualname(_target, default=""),
        )
        return cls.format(".".join(_module_qualname))
