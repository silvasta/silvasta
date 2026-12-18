"""
Exchange Callables on Classes

- StrategyField: strict signature-checked callable field
- MorphingField: signature-agnostic callable field
- BoundStrategy: opt-in inspector and controller view for a StrategyField on a unit

                                                 DependencyLevel[3]
"""

__all__: list[str] = [
    "StrategyField",
    "MorphingField",
    "BoundStrategy",
]

from collections.abc import Callable
from typing import Any, Concatenate, Literal, Self, overload
from typing import Unpack as _U  # noqa:N814

from ...port import attach
from ...port.empty import MayNot
from ...port.inspecting import LspViolation
from ...port.link import portlink
from .. import reflect
from ..call.lsp import SigSpec
from . import _store
from ._decorate import CallableField

_FI = attach.FieldInputs


@portlink(attach.CallingDescriptor)
class StrategyField[**In, Out](CallableField[In, Out]):
    """
    Base Engine for Dynamic Callable Fields

    - unit.field: return the direct Callable[In, Out] (or mounted Functor)
    - Owner.field.switch(fn) toggle the strategy for the entire class
    - unit.field = fn or Owner.field.switch(fn, unit) overrides for one instance
    - Owner.field.bound(unit): return a BoundStrategy inspector/controller
    """

    @overload
    def __init__(
        self,
        func: _FI.SelfBound[In, Out],
        *args,
        bind_to_self: Literal[True] = True,
        tolerance: LspViolation = LspViolation.ZERO,
        abstract: bool = False,
        **kwargs,
    ) -> None: ...
    @overload
    def __init__(
        self,
        func: Callable[In, Out],
        *args,
        bind_to_self: Literal[False],
        tolerance: LspViolation = LspViolation.ZERO,
        abstract: bool = False,
        **kwargs,
    ) -> None: ...
    @overload
    def __init__(
        self,
        func: None = None,
        *args,
        bind_to_self: bool = True,
        tolerance: LspViolation = LspViolation.ZERO,
        abstract: bool = False,
        **kwargs,
    ) -> None: ...
    def __init__(
        self,
        func: _FI.MayBind[In, Out] | None = None,
        *args,
        bind_to_self: bool = True,
        tolerance: LspViolation = LspViolation.ZERO,
        abstract: bool = False,
        **kwargs,
    ):
        """Overload for Method or Function"""

        self.abstract: bool = abstract
        self.tolerance: LspViolation = tolerance
        self.signature: MayNot[SigSpec] = None
        super().__init__(func, *args, bind_to_self=bind_to_self, **kwargs)

    def clone(
        self,
        func: MayNot[_FI.MayBind[In, Out]] = None,
        **tkw: _U[_FI.Strategy],
    ) -> Self:
        store: _FI.FieldStoreAny = (
            type(self._store)
            if isinstance(self._store, _store.WeakStore)
            else self._store
        )
        abstract_fallback: bool = self.abstract if func is None else False
        cloned: Self = type(self)(
            func=None,
            bind_to_self=self._evaluate_bind(to_self=tkw.get("bind_to_self")),
            tolerance=tkw.get("tolerance", self.tolerance),
            abstract=tkw.get("abstract", abstract_fallback),
            default=tkw.get("default", self.default),
            frozen=tkw.get("frozen", self.frozen),
            store=tkw.get("store", store),
        )
        if (target := (self.target_func if func is None else func)) is not None:
            cloned.bind_target_func(func=target)
        return cloned

    def bound(self, unit: object) -> BoundStrategy[In, Out]:
        """Return an explicit BoundStrategy controller/inspector for `unit`."""
        return BoundStrategy(self, unit)

    def bind_target_func(
        self, func: Callable[Concatenate[Any, In], Out] | Callable[In, Out]
    ) -> None:
        super().bind_target_func(func)
        self.signature: MayNot[SigSpec] = (
            None if self.abstract else self._create_sig(func)
        )

    def _create_sig(
        self,
        func: Callable,
        /,
        *,
        bind_to_self: MayNot[bool] = None,
        tolerance: MayNot[LspViolation] = None,
    ) -> SigSpec:
        return SigSpec.detect(
            func,
            bind_to_self=self._evaluate_bind(bind_to_self),
            tolerance=self.tolerance if tolerance is None else tolerance,
        )

    def _evaluate_bind(
        self, to_self: MayNot[bool], unit: MayNot[object] = None
    ) -> bool:
        return (
            (self.bind_to_self if unit is None else False)
            if to_self is None
            else to_self
        )

    @portlink.tap.watch
    def _guard_signature(
        self,
        unit: object | None,
        value: Callable[..., Any],
        *,
        bind_to_self: MayNot[bool] = None,
    ) -> None:
        _bind = self._evaluate_bind(bind_to_self, unit)
        candidate: SigSpec = self._create_sig(value, bind_to_self=_bind)
        if self.signature is not None and not self.signature.allows(candidate):
            raise self.raiser.Signature(
                self, unit, value=value, sig1=self.signature, sig2=candidate
            )

    def validate(self, unit: object, value: Callable, /) -> Callable[In, Out]:
        """Callable check, then LSP check against the class-level baseline."""
        value: _FI.MayBind[In, Out] = super().validate(unit, value)
        self._guard_signature(unit, value)
        return value

    def switch(
        self,
        func: Callable[..., Any],
        unit: object | None = None,
        *,
        bind_to_self: MayNot[bool] = None,
    ) -> Self:
        """Swap class-level baseline (``unit is None``) or instance strategy."""
        if unit is None:
            self.bind_to_self = self._evaluate_bind(bind_to_self, unit=None)
            _func = self.validate(unit, func)
            self.bind_target_func(_func)
        else:
            self.write(unit, func)
        return self


@portlink(attach.MorphingDescriptor)
class MorphingField[**In, Out](StrategyField[In, Out]):
    """Allows swapping methods with arbitrary new signatures via .morph()"""

    def _guard_signature(
        self,
        unit: object | None,
        value: Callable[..., Any],
        *,
        bind_to_self: MayNot[bool] = None,
    ) -> None:
        _ = unit, value, bind_to_self

    def morph(
        self, func: Callable[..., Any], unit: object | None = None
    ) -> Self:
        """Exchange the callable on the class or instance, ignoring LSP"""
        return self.switch(func, unit)


class BoundStrategy[**In, Out]:
    """Obtain via OwnerClass.field.bound(unit)"""

    def __init__(self, field: StrategyField[In, Out], unit: Any):
        self.field: StrategyField[In, Out] = field
        self.unit: Any = unit
        self.__name__: str = reflect.funcname(self.func)

    def __call__(self, *args: In.args, **kwargs: In.kwargs) -> Out:
        return self.field.read(self.unit)(*args, **kwargs)

    def switch(self, new_func: Callable[..., Any]) -> Self:
        """Swap instance function while ensuring LSP-consistency."""
        self.field.switch(new_func, self.unit)
        return self

    def reset(self) -> Self:
        """Restore the instance strategy back to the class-level baseline."""
        self.field.remove(self.unit)
        return self

    @property
    def is_overridden(self) -> bool:
        """Does the instance hold a custom strategy override?"""
        return self.field._has_val(self.unit)

    @property
    def is_bound(self) -> bool:
        """Is the Unit passed as leading 'self' argument?"""
        if self.field._has_val(self.unit):
            return False
        return self.field.bind_to_self

    @property
    def func(self) -> Callable[..., Out]:
        """Currently active underlying Callable"""

        if self.field._has_val(self.unit):
            return self.field._get_val(self.unit)

        if self.field.target_func is not None:
            return self.field.target_func

        raise self.field.raiser.Function(
            self.field, self.unit, "Missing Target Function"
        )

    @property
    def signature(self) -> SigSpec:
        """Active SigSpec of the currently mounted callable."""
        if (
            not self.is_overridden
            and self.func is self.field.target_func
            and self.field.signature is not None
        ):
            return self.field.signature
        return SigSpec.detect(
            self.func,
            bind_to_self=self.is_bound,
            tolerance=self.field.tolerance,
        )

    @property
    def violation(self) -> LspViolation:
        """LSP violation flags of the active callable relative to the field baseline."""
        if self.field.signature is None:
            return LspViolation.ZERO
        return self.field.signature >> self.signature
