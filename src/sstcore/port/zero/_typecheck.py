"""
Pure, Zero-Dependency Predicates and Type Guards

                           DependencyLevel.sstcore.port.zero[0.0:1]
"""

__all__: list[str] = [
    "void",
    "absent",
    "nonething",
    # collections & strings
    "textlike",
    "mapping",
    "mutable_map",
    "string_map",
    "sequence",
    "notext_iter",
    "notext_seq",
    # identifiers & definitions
    "private",
    "dunder",
    "definition",
    "nullary",
    # annotation & type syntax
    "type_param",
    "concrete_type",
    "namedtuple",
    "namedtuple_cls",
    "typed_dict",
    "without_extra_items",
    "closed_tkw",
    # immitations
    "richable",
    "dataclass",
    "basemodel",
]

import collections.abc as _cabc
import inspect as _inspect
import typing as _typing
from dataclasses import MISSING
from types import ModuleType
from typing import Any as _Any

import typing_extensions as _typing_extensions

from . import _announce as def_
from ._nonething import EMPTY, VOID, May
from ._types import Types

#  LINE: -- Sentinel / Presence -- -- - -- -- - -- -- - -- -- - -- --


def void(target: object, /) -> _typing.TypeIs[VOID]:
    """Is the Target the VOID sentinel?"""
    return target is VOID


def absent(target: object, /) -> _typing.TypeIs[VOID | None]:
    """Is the Target VOID or None?"""
    return target is VOID or target is None


_NONETHING = VOID | Ellipsis | EMPTY | MISSING  # TODO: is this useful? tuple?


def nonething(target: object, /) -> bool:
    """Is the Target one of the listed Sentinels?"""
    return (
        target is VOID
        or target is Ellipsis
        or target is EMPTY
        or target is MISSING
    )


#  LINE: -- _typing.TypeIs -- -- - -- -- - -- -- - -- -- - -- -- - -- --


type _TextLike = str | bytes | bytearray | memoryview
_TEXTLIKE = (str, bytes, bytearray, memoryview)
_NON_SEQ_ITER = (*_TEXTLIKE, _cabc.Mapping)


def textlike(target: object, /) -> _typing.TypeIs[_TextLike]:
    """Is the Target like a char Iterable?"""
    return isinstance(target, _TEXTLIKE)


def string(target: object, /) -> _typing.TypeIs[str]:
    """Is the Target a String?"""
    return isinstance(target, str)


def mapping(target: object, /) -> _typing.TypeIs[Types.Map]:
    """Is the Target a Mapping?"""
    return isinstance(target, _cabc.Mapping)


def string_map(target: object, /) -> _typing.TypeIs[Types.StrMap]:
    """Is the Target a Mapping with string only Keys?"""
    return mapping(target) and all(string(k) for k in target)


def mutable_map(data: object, /) -> _typing.TypeIs[_cabc.MutableMapping]:
    """Is the Target a Mutable Mapping?"""
    return isinstance(data, _cabc.MutableMapping)


def sequence(target: object, /) -> _typing.TypeIs[Types.Seq]:
    """Is the Target a Sequence?"""
    return isinstance(target, _cabc.Sequence)


def iterable(target: object, /) -> _typing.TypeIs[Types.Iter]:
    """Is the Target Iterable?"""
    return isinstance(target, _cabc.Iterable)


#  LINE: -- _typing.TypeGuard -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def non_seq_iter(target: object, /) -> _typing.TypeGuard[Types.Iter]:
    """Is the Target a text or mapping iterable?"""
    return isinstance(target, _NON_SEQ_ITER)


def notext_iter(target: object, /) -> _typing.TypeGuard[Types.Iter]:
    """Is the Target not text or mapping but still iterable?"""
    return iterable(target) and not non_seq_iter(target)


def notext_seq(target: object, /) -> _typing.TypeGuard[Types.Seq]:
    """Is the Target not text or mapping but still sequential?"""
    return sequence(target) and not non_seq_iter(target)


#  LINE: -- Identifiers & Definitions -- -- - -- -- - -- -- - -- --


def private(attr: str, /) -> bool:
    """Is it a _private attribute?"""
    return attr.startswith("_")


def dunder(attr: str, /) -> bool:
    """Is it a __dunder__ attribute?"""
    return len(attr) > 4 and attr.startswith("__") and attr.endswith("__")


def definition(target: _Any, /) -> bool:
    """Is the Target a Runtime Code Definition?"""
    return (
        _inspect.isclass(target)
        or _inspect.isfunction(target)
        or _inspect.ismethod(target)
        or _inspect.isbuiltin(target)
    )


def nullary(func: May[Types.Call], /) -> bool:
    # NEXT: most likely call this from .safe
    """Is this Function callable without any Input?"""
    if func is None:
        return False
    try:  # TODO: safe sig?
        _params = _inspect.signature(func).parameters.values()
    except TypeError, ValueError:
        return False
    # return not any( TODO: compare with SigSpec
    #     param.kind
    #     in (_i.Parameter.POSITIONAL_ONLY, _i.Parameter.POSITIONAL_OR_KEYWORD)
    #     and param.default is _i.Parameter.empty
    #     for param in _params
    # )
    return not any(
        param.kind
        not in (
            _inspect.Parameter.VAR_POSITIONAL,
            _inspect.Parameter.VAR_KEYWORD,
        )
        and param.default is EMPTY
        for param in _params
    )


#  LINE: -- Annotation -- -- - -- -- - -- -- - -- --


_TypeParamTypes = (_typing.TypeVar, _typing.ParamSpec, _typing.TypeVarTuple)


def type_param(target: object, /) -> _typing.TypeIs[Types.TypeParam]:
    """Is the Target a typing Param definition?"""
    return isinstance(target, _TypeParamTypes)


# LATER: narrow? just stack TypeIs? or invert, -> TypeParam|NONETHING
def concrete_type(target: object, /) -> bool:
    """Is the (nested) Target Not VOID or Ellipsis?"""
    if nonething(target) or type_param(target):
        return False
    if isinstance(target, (tuple, list)):
        return all(concrete_type(item) for item in target)
    return True


def namedtuple(target: object, /) -> _typing.TypeIs[_typing.NamedTuple]:
    """Is the target an instance of a NamedTuple class?"""
    return namedtuple_cls(type(target))


def namedtuple_cls(
    target: object, /
) -> _typing.TypeIs[type[_typing.NamedTuple]]:
    """Is the target an instance of the NamedTuple meta?"""
    # NOTE: get_origin allows generic aliases at runtime
    # cls: object = _t.get_origin(target) or target
    cls = target  # TODO: decide what to do
    return (
        isinstance(cls, type)
        and issubclass(cls, tuple)
        and isinstance(fields := getattr(cls, "_fields", None), tuple)
        and all(isinstance(f, str) for f in fields)
        and callable(getattr(cls, "_asdict", None))
    )


def typed_dict(target: object, /) -> _typing.TypeIs[def_.NamedDict]:
    """Is the Target a TypedDict Definition?"""
    return _typing_extensions.is_typeddict(target)


def _noextra(lib: ModuleType, /) -> Types.Yield[_Any]:
    # AI: does this work? why is extra_items=None not valid?
    if extra_type := getattr(lib, "NoExtraItems", None) is not None:
        yield extra_type


_NO_EXTRA_SENTINELS: tuple[_Any, ...] = tuple(  # AI: looks less puffed up
    {s for s in (_noextra(_typing), _noextra(_typing_extensions))}
)


def without_extra_items(value: object, /) -> bool:  # TODO: try shorter
    """Has the  TypedDict no extra_items declared?"""
    return any(value is sentinel for sentinel in _NO_EXTRA_SENTINELS)


def closed_tkw(tdcls: def_.NamedDict, /) -> bool:
    """Is the TypedDict closed? (3.15 or 3.14 and typing_extensions)"""
    return bool(getattr(tdcls, "__closed__", False))


#  LINE: -- announced -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def richable(target: _typing.Any, /) -> _typing.TypeIs[def_.Richable]:
    """Static and Dynamic Check that narrows Type to Rich Renderable"""
    return isinstance(target, (def_.RichView, def_.RichConsolable, str))


def dataclass(target: object, /) -> _typing.TypeGuard[def_.DataClass]:
    """Static and Dynamic Check that narrows to minimal DataClass"""
    return isinstance(target, def_.DataClass)


def basemodel(target: _typing.Any, /) -> _typing.TypeIs[def_.PydanticModel]:
    """Static and Dynamic Check that narrows to minimal pydantic.BaseModel"""
    return isinstance(target, (def_.PydanticModel))
