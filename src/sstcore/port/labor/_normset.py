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
]


from collections.abc import Iterable, Mapping
from dataclasses import fields
from functools import cache
from typing import Any, Self

from ..zero import May, is_
from ..zero._announce import _DataClass, _Stringable, _Stringables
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
        self, item: _Stringable, /, default: May[str] = None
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


class DunderSet(NormSet):  # used in portlink, not important
    icon: str = "__"

    @classmethod
    def normalize(cls, item: _Stringable, /) -> str:
        """Ensure storage in FrozenSet with '__dunder__' formatting"""
        return f"__{f'{item}'.strip('_')}__"


class FieldSet(NormSet):  # ParamSpec kwarg parser - as well in EventDTO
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
        _extract = (
            data.pop  #
            if destroy and is_.mutable_map(data)
            else data.__getitem__
        )
        _keys = tuple(data) if destroy else data
        return {
            valid_key: _extract(raw_key)
            for raw_key in _keys
            if (valid_key := _gate(raw_key))
        }

    def pull(self, *specs: May[_DataClass]) -> dict[str, Any]:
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
