"""
Render string.templatelib templates.

DependencyLevel.sstcore.port.primitives.format[0.1.0:0]

Coercion and conversion happen at render time. Interpolations are never
rebuilt just to stringify a value: expression, conversion and format_spec
stay on the original template.

This module does not parse library flags. ``format(value, spec)`` already
dispatches to FormatMixin / the stdlib. ``a`` / ``r`` / ``s`` stay conversions.
"""

__all__ = [
    "RenderMode",
    "copy_interpolation",
    "explain",
    "freeze",
    "identify",
    "map_template",
    "message_from",
    "render",
    "render_plain",
    "replace_values",
    "sanitize",
]

from collections.abc import Callable
from enum import StrEnum
from string.templatelib import Interpolation, Template
from typing import Any

from . import _fmt
from ._define import FormatValueError

_LEAVE = (str, bytes, bytearray, int, float, complex, bool, type(None))
_MISSING = object()
_ELLIPSIS = "…"


class RenderMode(StrEnum):
    """How a hole is turned into text when conversion is None."""

    RAW = "raw"  # PEP 750: conversion, then format(value, spec)
    IDENTIFY = "identify"  # error default: names, unless spec/conversion says otherwise
    PLAIN = "plain"  # names first; spec only if the coerced value accepts it


def copy_interpolation(
    item: Interpolation, value: Any = _MISSING, /
) -> Interpolation:
    """New Interpolation, same expression / conversion / format_spec."""
    return Interpolation(
        item.value if value is _MISSING else value,
        item.expression,
        item.conversion,
        item.format_spec,
    )


def map_template(
    template: Template, fn: Callable[[Interpolation], Interpolation], /
) -> Template:
    return Template(
        *(
            fn(part) if isinstance(part, Interpolation) else part
            for part in template
        )
    )


def replace_values(template: Template, values: tuple[Any, ...], /) -> Template:
    found = template.interpolations
    if len(values) != len(found):
        raise FormatValueError(
            f"Expected {len(found)} interpolation values, got {len(values)}"
        )
    seq = iter(values)
    return map_template(
        template, lambda item: copy_interpolation(item, next(seq))
    )


def identify(value: object, /) -> object:
    """
    Name a hole for an error message. Scalars are returned unchanged so

    ``{n:02d}`` still reaches ``int.__format__``.

    Instances become ``objname`` (the type name when the instance has none).
    Use ``!s`` / ``!r`` when the real ``str`` / ``repr`` is what you want.
    """
    if value is None or isinstance(value, _LEAVE):
        return value
    if isinstance(value, type) or callable(value):
        return _fmt.qualname(value) or _fmt.objname(value)
    return _fmt.objname(value)


def render(
    template: Template,
    /,
    *,
    mode: RenderMode = RenderMode.IDENTIFY,
    limit: int = 120,
) -> str:
    return "".join(
        _render_part(part, mode=mode, limit=limit)
        if isinstance(part, Interpolation)
        else part
        for part in template
    )


def render_plain(template: Template, /, *, limit: int = 120) -> str:
    """Identify, and never call a custom ``__format__`` on the raw value."""
    return render(template, mode=RenderMode.PLAIN, limit=limit)


def message_from(
    source: str | Template,
    /,
    *,
    mode: RenderMode = RenderMode.IDENTIFY,
    limit: int = 120,
) -> str:
    """Single install point for exception constructors. Strings pass through."""
    if isinstance(source, str):
        return source
    if isinstance(source, Template):
        return render(source, mode=mode, limit=limit)
    raise FormatValueError(
        f"Expected str or Template, got {_fmt.objname(source)}"
    )


def freeze(
    template: Template,
    /,
    *,
    mode: RenderMode = RenderMode.IDENTIFY,
    limit: int = 120,
) -> Template:
    """
    Snapshot holes to strings. Expressions are kept. A later ``raw`` render

    is stable and the result can be pickled without the original objects.
    """

    def wrap(item: Interpolation) -> Interpolation:
        text = _render_part(item, mode=mode, limit=limit)
        return Interpolation(text, item.expression, None, "")

    return map_template(template, wrap)


def sanitize(template: Template, /, max_str: int = 120) -> Template:
    """Truncate string *values* only. Rendering still applies conversion."""

    def wrap(item: Interpolation) -> Interpolation:
        value = item.value
        if isinstance(value, str) and len(value) > max_str:
            value = value[: max_str - 1] + _ELLIPSIS
        return copy_interpolation(item, value)

    return map_template(template, wrap)


def explain(template: Template, /) -> str:
    """One line per part. Does not render, does not reprint every value per hole."""
    lines = [f"Template holes={len(template.interpolations)}"]
    for index, part in enumerate(template):
        if isinstance(part, str):
            lines.append(f"[{index}] str {part!r}")
            continue
        lines.append(
            f"[{index}] expr={part.expression!r} conv={part.conversion!r} "
            f"spec={part.format_spec!r} "
            f"type={type(part.value).__name__} value={part.value!r}"
        )
    return "\n".join(lines)


# -- parts -----------------------------------------------------------------


def _render_part(
    item: Interpolation, /, *, mode: RenderMode, limit: int
) -> str:
    spec = item.format_spec
    if item.conversion is not None:
        text = _convert(item.value, item.conversion)
        if spec:
            text = _try_format(text, spec) or text
        return _cap(text, limit)

    if mode is RenderMode.RAW:
        return _cap(_format_or_text(item.value, spec), limit)

    if mode is RenderMode.IDENTIFY and spec:
        formatted = _try_format(item.value, spec)
        if formatted is not None:
            return _cap(formatted, limit)

    coerced = identify(item.value)
    if mode is RenderMode.PLAIN or coerced is item.value:
        return _cap(
            _format_or_text(
                coerced, spec if mode is not RenderMode.PLAIN else spec
            ),
            limit,
        )

    if spec:
        formatted = _try_format(coerced, spec)
        if formatted is not None:
            return _cap(formatted, limit)
    return _cap(_as_text(coerced), limit)


def _format_or_text(value: object, spec: str, /) -> str:
    if spec:
        formatted = _try_format(value, spec)
        if formatted is not None:
            return formatted
    return _as_text(value)


def _try_format(value: object, spec: str, /) -> str | None:
    try:
        return format(value, spec)
    except TypeError, ValueError:
        return None


def _convert(value: object, conversion: str, /) -> str:
    if conversion == "s":
        return str(value)
    if conversion == "r":
        return repr(value)
    if conversion == "a":
        return ascii(value)
    raise FormatValueError(
        f"Invalid conversion {conversion!r} (use 's', 'r' or 'a')"
    )


def _as_text(value: object, /) -> str:
    return value if isinstance(value, str) else str(value)


def _cap(text: str, limit: int, /) -> str:
    if limit > 0 and len(text) > limit:
        return text[: limit - 1] + _ELLIPSIS
    return text


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _render_part(
    item: Interpolation, /, *, mode: RenderMode, limit: int
) -> str:
    value = item.value
    spec = item.format_spec

    if item.conversion is not None:
        text = _convert(value, item.conversion)
        if spec:
            text = _try_format(text, spec) or text
        return _cap(text, limit)

    if mode is RenderMode.RAW:
        return _cap(_format_or_text(value, spec), limit)

    if mode is RenderMode.IDENTIFY and spec:
        formatted = _try_format(value, spec)
        if formatted is not None:
            return _cap(formatted, limit)

    named = identify(value)
    if spec and named is not value:
        formatted = _try_format(named, spec)
        if formatted is not None:
            return _cap(formatted, limit)
    if spec and named is value:
        return _cap(_format_or_text(named, spec), limit)
    return _cap(_as_text(named), limit)


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# class TupleTypeError(TupleError, TypeError):
#     @classmethod
#     def unmixed(cls, target: object, /) -> Self:
#         return cls(
#             message_from(t"Mix {target}(TupleBase) into a NamedTuple first!")
#         )
#
#     @classmethod
#     def expect(cls, owner: type, fail: object, /, what: str) -> Self:
#         return cls(message_from(t"{owner}() expects {what}, got {fail}"))
#
#     @classmethod
#     def conflict(cls, owner: type, why: str, /) -> Self:
#         return cls(message_from(t"{owner}() {why}"))
#
#     @classmethod
#     def pair(cls, target: object, key: object, /) -> Self:
#         # !r is the opt-out. identify will not rename key.
#         return cls(message_from(t"{target}: unsupported key {key!r}"))
#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --
#
#
# #
