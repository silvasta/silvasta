"""
Analyze the Signature of Callables (SigSpec & SigVar)

- Combine signature inspection, single-spec views and delegation
- Apply _lsp substitution rules and _algebra (set operations)

                      DependencyLevel.sstcore.brick.call.lsp[1.1:1]
"""

__all__: list[str] = [
    "SigVar",
    "Buckets",
    "SigSpec",
]


import inspect as _inspect
from collections.abc import Callable
from dataclasses import dataclass, replace
from inspect import Parameter, Signature, _empty, _ParameterKind
from typing import Any, NamedTuple, Self
from typing import Unpack as _U  # noqa: N814

from ....port._types import Types as _T  # noqa: N814
from ....port.empty import VOID, MayBe, MayNot
from ....port.inspecting import Binding, LspViolation, SigSpecting, SigVariable
from ....port.inspecting import InspectParams as _IP  # noqa: N814
from ....port.link import portlink
from ....port.primitives import UnitField
from ....port.primitives.tupled._base import _SigVar  # CHECK:
from ... import reflect
from . import _algebra, _rules

EMPTY: type[_empty] = _empty

type _Buckets = dict[_ParameterKind, list[SigVar]]
type _SigVars = tuple[SigVar, ...]


@portlink(SigVariable)
class SigVar(_SigVar):
    icon = UnitField[str]("λ")
    sep = UnitField[str](": ")

    def __new__(
        cls,
        name: str,
        kind: _ParameterKind,
        default: Any = VOID,
        annotation: Any = VOID,
    ) -> Self:
        _default: MayBe[Any] = VOID if default is EMPTY else default
        _annotation: MayBe[Any] = VOID if annotation is EMPTY else annotation
        return tuple.__new__(cls, (name, kind, _default, _annotation))

    def __str__(self) -> str:
        return f"{type(self).__name__}[{self.name}]::{self.kind}"

    @property
    def has_default(self) -> bool:
        return self.default is not VOID

    @property
    def has_annotation(self) -> bool:
        return self.annotation is not VOID

    def evolve(
        self,
        *,
        name: MayNot[str] = None,
        kind: MayNot[_ParameterKind] = None,
        default: Any = EMPTY,
        annotation: Any = EMPTY,
    ) -> Self:
        return type(self)(
            name=self.name if name is None else name,
            kind=self.kind if kind is None else kind,
            default=self.default if default is EMPTY else default,
            annotation=self.annotation if annotation is EMPTY else annotation,
        )

    @classmethod
    def detect(
        cls, param: Parameter, default: Any = EMPTY, annotation: Any = EMPTY
    ) -> Self:
        return cls(
            name=param.name,
            kind=param.kind,
            default=param.default if default is EMPTY else default,
            annotation=param.annotation if annotation is EMPTY else annotation,
        )


class Buckets(NamedTuple):
    """Define Container for all Parameter Kinds"""

    pos: _SigVars
    both: _SigVars
    args: _SigVars
    key: _SigVars
    kwargs: _SigVars

    @classmethod
    def fill(cls, sig: Signature, hints: _T.StrDict) -> Self:
        """Sort incoming Sig and Hints into Buckets stored as SigVar"""
        buckets: _Buckets = {part: [] for part in _ParameterKind}
        for param in sig.parameters.values():
            annotation: Any = reflect.types.normalize(
                hints.get(param.name, param.annotation)
            )
            arg: SigVar = SigVar.detect(param, annotation=annotation)
            buckets[arg.kind].append(arg)
        return cls(*(tuple(bucket) for bucket in buckets.values()))


@portlink(SigSpecting)
@dataclass(frozen=True, slots=True)
class SigSpec:
    pos: _SigVars = ()
    both: _SigVars = ()
    args: _SigVars = ()
    key: _SigVars = ()
    kwargs: _SigVars = ()

    result: Any = VOID

    is_async: bool = False
    is_generator: bool = False
    binding: Binding = Binding.FUNC
    tolerance: LspViolation = LspViolation.ZERO

    #  LINE: -- LSP Façade -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def allows(
        self, other: SigSpec, tolerance: MayNot[LspViolation] = None
    ) -> bool:
        limit: LspViolation = self.tolerance if tolerance is None else tolerance
        return _rules.allows(base=self, new=other, tolerance=limit)

    def diff(
        self, other: SigSpec, *, ignore: LspViolation = LspViolation.ZERO
    ) -> LspViolation:
        return _rules.evaluate(base=self, new=other, ignore=ignore)

    #  LINE: -- Calculated Attrs  -- -- - -- -- - -- -- - -- -- - -- --

    @property
    def positionals(self) -> _SigVars:
        return self.pos + self.both

    @property
    def keyword_map(self) -> dict[str, SigVar]:
        return {arg.name: arg for arg in (*self.both, *self.key)}

    @property
    def both_indices(self) -> dict[str, int]:
        return {arg.name: len(self.pos) + i for i, arg in enumerate(self.both)}

    @property
    def min_pos_only(self) -> int:
        return sum(1 for arg in self.pos if not arg.has_default)

    @property
    def min_positional(self) -> int:
        return sum(1 for arg in self.positionals if not arg.has_default)

    @property
    def max_positional(self) -> int | None:
        return None if self.args else len(self.positionals)

    @property
    def all_params(self) -> _SigVars:
        return self.pos + self.both + self.key

    @property
    def required(self) -> _SigVars:
        return tuple(p for p in self.all_params if not p.has_default)

    @property
    def has_var_positional(self) -> bool:
        return bool(self.args)

    @property
    def has_var_keyword(self) -> bool:
        return bool(self.kwargs)

    #  LINE: -- Algebraic & Comparison Operators -- -- - -- -- - -- --

    def __sub__(self, other: Self) -> Self:
        return (
            NotImplemented
            if not isinstance(other, SigSpec)
            else _algebra.subtract(left=self, right=other)
        )

    def __and__(self, other: Self) -> Self:
        return (
            NotImplemented
            if not isinstance(other, SigSpec)
            else _algebra.intersect(left=self, right=other)
        )

    def __or__(self, other: Self) -> Self:
        return (
            NotImplemented
            if not isinstance(other, SigSpec)
            else _algebra.union(left=self, right=other)
        )

    def __rshift__(self, other: Self | Callable[..., Any]) -> LspViolation:
        return (
            NotImplemented
            if (target := self._coerce(other)) is None
            else self.diff(target)
        )

    def __lshift__(self, other: Self | Callable[..., Any]) -> LspViolation:
        return (
            NotImplemented
            if (target := self._coerce(other)) is None
            else target.diff(self)
        )

    def __contains__(self, other: object) -> bool:
        return (
            False
            if (target := self._coerce(other)) is None
            else self.allows(target)
        )

    def __ge__(self, other: Self | Callable[..., Any]) -> bool:
        return (
            NotImplemented
            if (target := self._coerce(other)) is None
            else self.allows(target)
        )

    def __le__(self, other: Self | Callable[..., Any]) -> bool:
        return (
            NotImplemented
            if (target := self._coerce(other)) is None
            else target.allows(
                self,
                tolerance=target.tolerance
                if isinstance(other, SigSpec)
                else self.tolerance,
            )
        )

    def __gt__(self, other: Self | Callable[..., Any]) -> bool:
        return (
            NotImplemented
            if (target := self._coerce(other)) is None
            else (
                self.allows(other=target, tolerance=self.tolerance)
                and not target.allows(self, tolerance=self.tolerance)
            )
        )

    def __lt__(self, other: Self | Callable[..., Any]) -> bool:
        return (
            NotImplemented
            if (target := self._coerce(other)) is None
            else target.allows(
                self,
                tolerance=(
                    tol := target.tolerance
                    if isinstance(other, SigSpec)
                    else self.tolerance
                ),
            )
            and not self.allows(target, tolerance=tol)
        )

    @classmethod
    def _coerce(cls, other: object) -> MayNot[Self]:
        match other:
            case cls():
                return other
            case _ if isinstance(sig := getattr(other, "signature", None), cls):
                return sig
            case _ if callable(other):
                return cls.detect(other)
            case _:
                return None

    #  LINE: -- Transformations and Inspection -- -- - -- -- - -- --

    def bind(self, *, bind_to_self: bool = True) -> Self:
        if self.binding is not Binding.METHOD and (
            not bind_to_self or self.binding is Binding.STATIC
        ):
            return self
        if self.pos:
            return replace(self, pos=self.pos[1:])
        if self.both:
            return replace(self, both=self.both[1:])
        if self.args:
            return self
        raise TypeError(
            "Cannot bind receiver (self/cls) to signature,"
            f"got 0 positional parameters: {self}"
        )

    def evolve(self, **tkw: _U[_IP.EvolveSig]) -> Self:
        return replace(self, **tkw)

    @classmethod
    def detect(cls, target: _IP.Bindable, /, **tkw: _U[_IP.DetectSig]) -> Self:
        binding: Binding = reflect.sig.binding(target, strict=True)
        func: _T.Call = reflect.sig.unwrap(target, wrappers=True, bound=True)
        sig: Signature = _inspect.signature(func)
        hints: _T.StrDict = reflect.typehint.extract(
            func, include_extras=tkw.get("include_extras", False)
        )
        spec: Self = cls(
            *Buckets.fill(sig, hints),
            result=reflect.types.normalize(reflect.sig.returns(hints, sig)),
            is_async=reflect.is_async(func),
            is_generator=reflect.is_generator(func),
            binding=binding,
            tolerance=tkw.get("tolerance", LspViolation.ZERO),
        )
        return spec.bind(bind_to_self=tkw.get("bind_to_self", False))


def _should_bind(kind: Binding, bind_to_self: bool, /) -> bool:
    """Whether a signature should strip its leading receiver under `bind_to_self`."""
    return (
        bind_to_self and kind is not Binding.STATIC
    ) or kind is Binding.METHOD
