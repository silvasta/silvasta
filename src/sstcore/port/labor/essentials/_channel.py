"""
Gate for interactive EnvVar evaluation

                     DependencyLevel.sstcore.port.primitives[0.1:1]
"""

__all__: list[str] = [
    "CliChannel",
    "ScopeChannel",
]


import os
from collections.abc import Iterable
from inspect import ismodule
from typing import Any, ClassVar, Self

from ...zero import is_
from ..format import FormatMixin, _fmt

type _Tokens = str | Iterable[str]


class CliChannel(FormatMixin, frozenset[str]):  # LinkChannel - required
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
    # CHECK: where else?
    """Guard against iterating str"""
    return (source,) if isinstance(source, str) else source


class ScopeChannel(CliChannel):  # LinkChannel - required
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
        _target = target if is_.definition(target) else type(target)
        _module_qualname = (
            _fmt.modulename(_target, default=""),
            _fmt.qualname(_target, default=""),
        )
        return cls.format(".".join(_module_qualname))
