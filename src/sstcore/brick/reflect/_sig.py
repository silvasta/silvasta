"""
Callable Signature Inspection

-
"""

__all__: list[str] = [
    "find",
    "types",
    "params",
    "returns",
    "Binding",
    "is_async",
    "is_generator",
]

# NOTE: _private imports due to export as entire module
import enum as _e
import functools as _functools
import inspect as _inspect
import typing as _t
from collections.abc import Callable as _Callable
from types import UnionType as _UnionType
from typing import Any as _Any

from ...port._types import Types as _T  # noqa:N814
from ...port.color import Color as Color
from ...port.empty import VOID as _VOID
from ...port.empty import MayNot as _MayNot
from ...port.solid import EnumError, EnumZero
from . import _typehint


def is_async(call: _Callable, /, *, unwrap=False):
    return _inspect.iscoroutinefunction(
        _unwrapped := _inspect.unwrap(call) if unwrap else call
    ) or _inspect.isasyncgenfunction(_unwrapped)


def is_generator(call: _Callable, /, *, unwrap=False):
    return _inspect.isgeneratorfunction(
        _unwrapped := _inspect.unwrap(call) if unwrap else call
    ) or _inspect.isasyncgenfunction(_unwrapped)


def find(func: _Callable, /) -> _MayNot[_inspect.Signature]:
    try:
        return _inspect.signature(func)
    except TypeError, ValueError:
        return None


def types(func: _Callable[..., _Any]) -> tuple[_Any, _Any]:
    """Extract Params and Result of Callable[**P, R]"""

    sig: _MayNot[_inspect.Signature] = find(func)

    if sig is None:
        return _VOID, _VOID

    hints: _MayNot[_T.StrDict] = _typehint.find(func)
    returned: _Any = returns(hints, sig)
    sig_params: list[_Any] = params(hints, sig)

    return tuple(sig_params), returned


def params(hints: _MayNot[_T.StrDict], sig: _inspect.Signature) -> list[_Any]:
    return [
        hints[name]
        if hints is not None and name in hints
        else param.annotation
        if param.annotation is not _inspect.Signature.empty
        else _Any
        for name, param in sig.parameters.items()
    ]


def returns(hints: _MayNot[_T.StrDict], sig: _inspect.Signature) -> _Any:
    return (
        hints["return"]
        if hints is not None and "return" in hints
        else (
            _VOID
            if (returned := sig.return_annotation) is _inspect.Signature.empty
            else returned
        )
    )


# NEXT: compare with _typehint,_tkw
def normalize(annotation: _Any, /) -> _Any:
    """Normalize Generic Annotation"""
    if isinstance(annotation, (_t.ParamSpecArgs, _t.ParamSpecKwargs)):
        return _VOID
    if isinstance(annotation, _t.TypeVar):
        if annotation.__bound__ is None and not annotation.__constraints__:
            return _VOID
        return annotation.__bound__ or annotation
    if isinstance(annotation, _UnionType):
        args: tuple = tuple(normalize(a) for a in _t.get_args(annotation))
        if _VOID in args:
            return _VOID
    return annotation


def wrap(  # NEXT: this for Inferno??!!
    func: _Callable,
    sig: _inspect.Signature,
    optional: set[str],
    params: list[_inspect.Parameter],
) -> _Callable:
    """...???"""  # IMPORTANT: how to expose this??

    @_functools.wraps(wrapped=func)
    def wrapper(*args, **kwargs) -> _Any:
        """Drop optional TKW keys at default None unless explicitly needed"""
        cleaned: _T.StrDict = {  # CHECK: what is going on here?
            k: v for k, v in kwargs.items() if not (k in optional and v is None)
        }
        return func(*args, **cleaned)

    wrapper.__signature__ = _inspect.Signature(  # ty: ignore
        parameters=params,
        return_annotation=sig.return_annotation,
    )
    return wrapper


# NEXT: moved here from ._typehint, what to adapt?
def unpack(
    func: _Callable,
) -> _Callable:
    # NOTE: renamed to unpack, use like: reflect.sig.unpack(..)
    """Return a wrapper with `**kwargs: Unpack[TypedDict]` expanded in `__signature__`."""
    sig: _inspect.Signature = _inspect.signature(func)
    hints: _T.StrDict = _t.get_type_hints(func, include_extras=True)

    new_params: list[_inspect.Parameter] = []
    optional: set[str] = set()
    changed = False

    for param in sig.parameters.values():
        if _typehint.is_tkw(
            param, annot := hints.get(param.name, param.annotation)
        ):
            changed = True
            for name, hint, is_required in _typehint._iter_td(  # ty:ignore FIX:
                _t.get_args(annot)[0]
            ):
                if is_required:
                    default = _inspect.Parameter.empty
                else:
                    default = None
                    optional.add(name)
                new_params.append(_kw_param(name, default, hint))
        else:
            new_params.append(param)

    return func if not changed else wrap(func, sig, optional, new_params)


def _kw_param(
    name: str, default: _Any, annotation: _Any, /
) -> _inspect.Parameter:
    return _inspect.Parameter(
        name,
        kind=_inspect.Parameter.KEYWORD_ONLY,
        default=default,
        annotation=annotation,
    )


class Binding(EnumZero):  # IDEA: BindingKind(Enum) but Binding(...) like DTO
    FUNC = _e.auto()
    METHOD = _e.auto()
    PROP = _e.auto()
    CLASS = _e.auto()
    STATIC = _e.auto()

    # TODO: Map to Memeber
    type Call = _Callable | staticmethod | classmethod | property

    @property
    def color(self) -> Color:
        return {  # MOVE: to EnumField, latest when Binding -> Port
            Binding.FUNC: Color.ORANGE,
            Binding.METHOD: Color.AZURE,
            Binding.PROP: Color.YELLOW,
            Binding.CLASS: Color.FOREST,
            Binding.STATIC: Color.BLUE,
        }[self]

    def should_bind(self, bind_to_self, /) -> bool:
        # CHECK: used in SigSpec but: how to resolve?
        return (bind_to_self and self is not self.STATIC) or self is self.METHOD

    def func(self, target: Call, /) -> _Callable:
        """Unwrap descriptor to its underlying raw function"""
        # LATER: return type per Binding, property.,..
        # - overload that removes ty:ignore below
        match self:
            case self.CLASS | self.STATIC:
                return target.__func__  # ty:ignore
            case self.PROP:
                if target.fget is None:  # ty:ignore
                    raise ValueError(f"Property {target!r} has no getter")
                return target.fget  # ty:ignore
            case _:
                return target  # ty:ignore

    def bind(self, target: Call, owner: object, /) -> _Callable:
        """Bind Target to Owner (instance or class) via descriptor protocol"""
        match self:
            case Binding.FUNC:
                return self.func(target)
            case self.CLASS:
                cls: type = owner if isinstance(owner, type) else type(owner)
                return self.func(target).__get__(cls, type(cls))  # ty:ignore FIX:
            case self.METHOD:
                if getattr(target, "__self__", None) is not None:
                    return target  # ty:ignore  # already bound
                return target.__get__(owner, type(owner))  # ty:ignore
            case Binding.PROP:
                return self.func.fget.__get__(owner, type(owner))  # ty:ignore
        raise EnumError(self, "Failed Dispatch in Match")

    def binds(self, owner: object, /) -> bool:
        # CHECK: this looks like repetition
        """Is the target a reasonable bind parameter?"""
        match self:
            case self.STATIC | self.FUNC:
                return False
            case self.CLASS:
                return True  # binds cleanly to both a class and its instance
            case self.PROP | self.METHOD:
                return not isinstance(owner, type)
        raise EnumError(self, "Failed Dispatch in Match")

    @classmethod
    def unwrap(cls, target: object, /) -> object:
        """Find the corresponding Binding for target and find Func"""
        binding: _MayNot[Binding] = cls.match(target)
        return binding.func(target) if callable(binding) else target

    @classmethod
    def detect(cls, target: Call, /) -> Binding:
        """Ensure already existing Binding is provided for Callable"""
        if (binding := cls.match(target)) is not None:
            return binding
        if callable(target) and not isinstance(target, type):
            return cls.FUNC
        raise EnumError(cls, "Failed Binding Detection")

    @classmethod
    def match(
        cls, target: object, /, *, in_class: bool = False
    ) -> _MayNot[Binding]:
        """Match the Callables to their corresponding Bindings"""
        match target:
            case staticmethod():
                return cls.STATIC
            case classmethod():
                return cls.CLASS
            case property():
                return cls.PROP
            case _ if getattr(target, "__self__", None) is not None:
                return cls.METHOD
            case _ if callable(target) and not isinstance(target, type):
                return cls.METHOD if in_class else cls.FUNC
            case _:
                return None
