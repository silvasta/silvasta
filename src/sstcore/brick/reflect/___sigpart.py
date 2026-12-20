"""
Storage - Maybe Delete

- _SigPart: Mirror of inspect.Parameter._ParameterKind

"""

__all__: list[str] = [
    # "",
]

from enum import auto
from inspect import Parameter, Signature, _ParameterKind
from typing import Any, Self, overload

from ...port.empty import VOID
from ...port.solid import EnumZero

#  LINE: --  -- -- - -- -- - -- -- - -- -- - -- -- - -- --


type _Buckets = dict[_SigPart, list[_SigVar]]


class _SigVar:
    kind: _SigPart

    @classmethod
    def detect(
        cls, param: Parameter, default: Any = VOID, annotation: Any = VOID
    ) -> Self:
        raise NotImplementedError(param, default, annotation)


class _SigPart(EnumZero):  # LATER: wire somehow?
    """
    Govern the 5 Parameter Kinds - f(a, /, b, b=B, *c, d=D, **e)

    - 0: Pure Positional Arguments
    - 1: Mixed Positional and Keyword Arguments
    - 2: Unbound Tuple(len[0,..N]) with Positional Arguments
    - 3: Pure Keyword Arguments
    - 4: Unbound Dict(len[0,..N]) with Keyword Arguments

    - 5: Return Value or not

    """

    POSARG = auto()
    ANYARG = auto()
    ARGS = auto()
    KEYARG = auto()
    KWARGS = auto()

    def to_inspect(self) -> _ParameterKind:
        """Provide corresponding inspect._ParameterKind"""
        return _ParameterKind(self.value)

    @overload
    @classmethod
    def map(cls, target: _SigPart, /) -> _ParameterKind: ...
    @overload
    @classmethod
    def map(cls, target: _ParameterKind, /) -> _SigPart: ...
    @classmethod
    def map(
        cls, target: _SigPart | _ParameterKind, /
    ) -> _ParameterKind | _SigPart:
        """Swap sstcore.Param or inspect._ParameterKind to counterpart"""
        match target:
            case _SigPart():
                return _ParameterKind(target.value)
            case _ParameterKind():
                return _SigPart(target.value)

    @classmethod
    def buckets(cls, hints: dict[str, Any], sig: Signature) -> _Buckets:
        """Fill Table with all SigVars mapped to _SigParts"""
        buckets: _Buckets = {part: [] for part in _SigPart}
        for param in sig.parameters.values():
            resolved: Any = hints.get(param.name, param.annotation)
            arg: _SigVar = _SigVar.detect(param, annotation=resolved)
            buckets[arg.kind].append(arg)
        return buckets
