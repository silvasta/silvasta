"""
Support multiple Topics from DependencyLevel Zero

                                  DependencyLevel.sstcore.port[0:0]
"""

__all__: list[str] = [
    "portlink1",
    "is_private",
    "is_dunder",
    "is_definition",
]

import inspect
from collections.abc import Callable, Mapping
from string.templatelib import Interpolation, Template
from typing import Any

from ._types import _T


def portlink1[C, P](_protocol: type[P], /) -> _T.Call[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""
        return cls

    return wrapper


def is_private(attr: str, /) -> bool:
    return attr.startswith("_")


def is_dunder(attr: str, /) -> bool:
    return len(attr) > 4 and attr.startswith("__") and attr.endswith("__")


def is_definition(target: Any, /) -> bool:  # TODO: explain __doc__
    return any(
        (
            inspect.isclass(target),
            inspect.isfunction(target),
            inspect.ismethod(target),
            inspect.isbuiltin(target),
        )
    )


# src/sstcore/port/_zero/_tstr.py
"""Minimal Template machinery — usable by raising and primitives.format alike."""


type Hook = Callable[[Any], Any]
type Hooks = Mapping[type, Hook]

__all__ = [
    "swap",
    "map_template",
    "replace_values",
    "convert",
    "render",
    "resolve",
]


def swap(inter: Interpolation, /, **patch: Any) -> Interpolation:
    """Rebuild an Interpolation with patched fields.

    Keeps expression, conversion and format_spec unless explicitly patched —
    unlike a bare Interpolation(value=...), which silently drops them.
    """
    return Interpolation(
        patch.get("value", inter.value),
        patch.get("expression", inter.expression),
        patch.get("conversion", inter.conversion),
        patch.get("format_spec", inter.format_spec),
    )


def map_template(
    template: Template, fn: Callable[[Interpolation], Interpolation | str], /
) -> Template:
    return Template(
        *(fn(p) if isinstance(p, Interpolation) else p for p in template)
    )


def replace_values(template: Template, values: tuple[Any, ...], /) -> Template:
    it = iter(values)
    return map_template(template, lambda i: swap(i, value=next(it)))


_CONVERTERS: Mapping[str, Hook] = {"s": str, "r": repr, "a": ascii}


def convert(value: Any, conversion: str | None, /) -> Any:
    """f-string conversion semantics: apply !s/!r/!a before any format spec."""
    return _CONVERTERS[conversion](value) if conversion else value


_SCALARS = (str, bytes, bytearray, int, float, complex, type(None), bool)


def resolve(
    value: Any, hooks: Hooks = {}, /, *, fallback: Hook | None = None
) -> Any:
    """Resolve one interpolation value to something renderable.

    Order: scalars untouched -> explicit hooks (MRO-ordered) -> types/callables
    by name -> fallback (e.g. objname for errors) -> value itself.
    Formattable units are left alone so their own __format__ handles the spec.
    """
    if isinstance(value, _SCALARS):
        return value
    for cls in type(value).__mro__:
        if (hook := hooks.get(cls)) is not None:
            return hook(value)
    if isinstance(value, type):
        return objname(value)
    if callable(value):
        return funcname(value)
    return fallback(value) if fallback is not None else value


def render(
    template: Template, hooks: Hooks = {}, /, *, fallback: Hook | None = None
) -> str:
    """Render a Template: hook -> conversion -> format(value, spec)."""
    parts: list[str] = []
    for item in template:
        if isinstance(item, str):
            parts.append(item)
            continue
        value = resolve(item.value, hooks, fallback=fallback)
        parts.append(format(convert(value, item.conversion), item.format_spec))
    return "".join(parts)
