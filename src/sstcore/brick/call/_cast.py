"""
brick.call._cast

-
"""

__all__: list[str] = [
    "ArgCasting",
    "find_annotated_caster",
    "resolve_caster",
    "build_plan",
    "mapping",
    "param_spec",
    "typed_dict",
    "CastTypes",
]

import typing as _t
from inspect import BoundArguments, Parameter
from typing import Annotated, Any, NotRequired, Required, reveal_type

from typing_extensions import TypedDict as _TypedDict

from ...port.zero import _T, VOID, LockedClsMeta, May, MayBe
from .. import reflect


@_t.runtime_checkable
class ArgCasting[T = Any](_t.Protocol):
    """Cast, Coerce, Resolve and/or Validate Function Input"""

    def __call__(self, target: Any, /, *, default: MayBe[T] = VOID) -> T:
        """Validate Target in ArgCast-Pipeline"""


def build_plan(target: _CT.Castable, registry: _CT.Registry, /) -> _CT.Plan:
    """Match target annotations with explicit Annotated casters or fallback to Registry."""
    return {
        name: caster
        for name, annotation in reflect.typehint.iter(target)
        if (caster := resolve_caster(annotation, registry)) is not None
    }


def resolve_caster(
    annotation: Any, registry: _CT.Registry, /
) -> May[ArgCasting]:
    """
    Resolve a single type annotation to an ArgCasting instance.

    Priority:
    1. Unwrap TypedDict Required / NotRequired wrappers if present
    2. First ArgCasting found in Annotated[T, ...] metadata
    3. Base type T of Annotated[T, ...] if T is in registry
    4. Direct annotation T if T is in registry
    """
    if annotation in registry:
        return registry[annotation]

    while isinstance(annotation, _t.TypeAliasType):
        annotation = annotation.__value__
        if annotation in registry:
            return registry[annotation]

    if _t.get_origin(annotation) in (Required, NotRequired):
        annotation = _t.get_args(annotation)[0]

    if _t.get_origin(annotation) is Annotated:
        if (caster := find_annotated_caster(annotation)) is not None:
            return caster
        annotation = _t.get_args(annotation)[0]

    return registry.get(annotation)


def find_annotated_caster(annotation: Any, /) -> May[ArgCasting]:
    """Iterate over Annotated metadata and provide first Caster"""
    for meta in _t.get_args(annotation)[1:]:
        if isinstance(meta, ArgCasting):
            return meta


def mapping(plan: _CT.Plan, data: _T.MutStrMap, /) -> None:
    """Apply Plan directly to mutable mapping in-place"""
    for key in plan.keys() & data.keys():
        data[key] = plan[key](data[key])


def param_spec(plan: _CT.Plan, bound: BoundArguments, /) -> None:
    """Cast regular Positional and Keyword Arguments in BoundArguments"""

    for name in plan.keys() & bound.arguments.keys():
        param: Parameter = bound.signature.parameters[name]

        if param.kind is Parameter.VAR_KEYWORD:
            continue

        bound.arguments[name] = (
            plan[name](bound.arguments[name])
            if param.default is Parameter.empty
            else plan[name](bound.arguments[name], default=param.default)
        )


def typed_dict(plan: _CT.Plan, bound: BoundArguments, /) -> None:
    """Cast VAR_KEYWORD (**kwargs / Unpack[TypedDict]) in BoundArguments"""

    for name, param in bound.signature.parameters.items():
        if param.kind is not Parameter.VAR_KEYWORD:
            continue

        if (kw_data := bound.arguments.get(name)) is not None:
            # 1. Cast flattened TypedDict fields (or extra kwargs casters)
            mapping(plan, kw_data)
            # 2. Apply whole-dict caster if registered for TypedDict
            if name in plan:
                bound.arguments[name] = plan[name](kw_data)
        return


class CastTypes(metaclass=LockedClsMeta):  # ok it melted a bit...
    type Plan = dict[str, ArgCasting]
    type Registry = dict[Any, ArgCasting]
    type Castable = _T.Call | type

    class Input[T](_TypedDict, total=False):
        # CHECK: why not closed, but first: where is it used??
        """Base Input for TypedKwarg Pipeline"""

        # NEXT: VOID? maybe as default value for default, but probably never as input?
        default: MayBe[T]


_CT = CastTypes


class Input[T](_TypedDict, total=False):
    """Base Input for TypedKwarg Pipeline"""
