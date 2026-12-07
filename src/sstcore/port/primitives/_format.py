"""
Universal Composable Formatting Pipeline

                     DependencyLevel.sstcore.port.structures[0.1:1]
"""

__all__: list[str] = [
    "Formattable",
    "FormatBase",
    "is_formattable",
    "render",
    "join_items",
    "frame_body",
    "childspec",
    "named_value",
    "explain",
    "line_collapse",
    "explain_body",
    "FormatMixin",
    "fmt",
]

import typing as _t
from collections.abc import Callable, Iterable, Iterator
from typing import Any, ClassVar, Protocol

from . import _formatting as _f
from . import _zero as _z


@_t.runtime_checkable
class Formattable(Protocol):
    """Structural protocol for join-based formattable objects."""

    icon: str
    sep: str

    def joins(self) -> Iterator[Any]: ...


class FormatBase:
    """Metaclass-free marker for O(1) recursive child formatting detection"""

    __slots__ = ()
    _is_formattable_: ClassVar[bool] = True


def is_formattable(target: object, /) -> _t.TypeGuard[Formattable | FormatBase]:
    if isinstance(target, type):
        return False
    return bool(
        getattr(target, "_is_formattable_", False)
        or hasattr(target, "format_body")
        or (hasattr(target, "joins") and hasattr(target, "sep"))
    )


def render(
    unit: Any,
    spec: str | _f.FormatSpec = "",
    /,
    *,
    gate: _f.FormatGate | None = None,
    default_frame: _f.FormatFrame | None = None,
) -> str:
    """
    Universal __format__ pipeline powered by FormatGate and FormatSpec

    Body resolution order:
      1. unit.format_body(parsed) -> str or Iterable of items
      2. unit.joins() -> Iterable of items
      3. Non-text iterable unit -> Iterable of items
      4. stringed(unit, verbose=parsed.verbose)

    Chrome resolution order:
      1. unit.format_chrome(parsed, body)
      2. frame_body(unit, body, frame=..., multiline=parsed.newline)

    """
    active_gate: _f.FormatGate = gate or _find_format_gate(unit)
    parsed: _f.FormatSpec = active_gate(spec)
    fallback_sep: str = _find_sep_string(unit, ", ")

    if (body_hook := getattr(unit, "format_body", None)) is not None:
        raw: Any = body_hook(parsed)
        body: str = (
            raw
            if isinstance(raw, str)
            else join_items(raw, parsed, default_sep=fallback_sep)
        )

    elif (joins_fn := getattr(unit, "joins", None)) is not None:
        body: str = join_items(joins_fn(), parsed, default_sep=fallback_sep)

    elif _z.is_notext_iter(unit):
        body: str = join_items(unit, parsed, default_sep=fallback_sep)

    else:
        body: str = _z.stringed(unit, verbose=parsed.verbose)

    if (chrome_hook := getattr(unit, "format_chrome", None)) is not None:
        return chrome_hook(parsed, body)

    base_frame: _f.FormatFrame | None = (
        default_frame
        if default_frame is not None
        else getattr(unit, "format_frame", None)
    )
    return frame_body(
        unit,
        body,
        frame=parsed.resolve_frame(base_frame),
        multiline=parsed.newline,
    )


def join_items(
    items: Iterable[Any], spec: _f.FormatSpec, /, *, default_sep: str = ", "
) -> str:
    """Format and join an iterable of child items according to Spec"""
    return spec.join_sep(default_sep).join(
        childspec(item, spec) for item in items
    )


def frame_body(
    unit: Any,
    body: str,
    /,
    *,
    frame: _f.FormatFrame,
    multiline: bool = False,
) -> str:
    """Wrap rendered body string according to the resolved FormatFrame."""
    if frame is _f.FormatFrame.BARE:
        return body

    icon: str = _find_icon_string(unit)
    if frame is _f.FormatFrame.BADGE:
        return f"{icon} {body}" if (icon and body) else f"{icon}{body}"

    if multiline and body:
        indented: str = "\n".join(_indent(line) for line in body.splitlines())
        body = f"\n{indented}\n"

    prefix: str = f"{icon} | " if icon else ""
    header: str = "" if frame is _f.FormatFrame.ICON else type(unit).__name__
    return f"{header}[{prefix}{body}]"


def childspec(child: Any, spec: _f.FormatSpec, /) -> str:
    """Recursively format a nested formattable unit or stringify a scalar"""
    if is_formattable(child):
        child_spec: _f.FormatSpec = spec.child
        _child_gate = getattr(child, "format_gate", None)
        if (
            isinstance(_child_gate, _f.FormatGate)
            and _child_gate != child_spec.gate
        ):
            child_spec: _f.FormatSpec = child_spec & _child_gate
        return child.__format__(child_spec)
    return _z.stringed(child, verbose=spec.verbose)


def _find_format_gate(
    target: object, default: _f.FormatGate = _f.FORMAT_GATE, /
) -> _f.FormatGate:
    gate: Any = getattr(target, "format_gate", default)
    return gate if isinstance(gate, _f.FormatGate) else default


def _find_icon_string(target: object, /) -> str:
    return icon if isinstance(icon := getattr(target, "icon", ""), str) else ""


def _find_sep_string(target: object, default: str = ", ", /) -> str:
    return (
        sep
        if isinstance(sep := getattr(target, "sep", default), str)
        else default
    )


def _indent(line: str) -> str:
    return f"  {line}" if line else ""


def _lines(text: str) -> Iterator[str]:
    for line in text.splitlines():
        if line.strip():
            yield line


def _indent_lines(text: str) -> Iterator[str]:
    for line in _lines(text):
        yield _indent(line)


#  LINE: -- Specialized Domain Formatters -- -- - -- -- - -- -- - -- --


def named_value(unit: Any, spec: str = "", /) -> str:
    """Format NamedValue (Var::name=value) pairs with recursive child support"""
    active_gate: _f.FormatGate = _find_format_gate(unit)
    parsed: _f.FormatSpec = active_gate(spec)
    val_str: str = childspec(unit.value, parsed)
    sep: str = _find_sep_string(unit, "=")
    body: str = f"{unit.name}{sep}{val_str}"
    base_frame: _f.FormatFrame | None = getattr(unit, "format_frame", None)
    frame: _f.FormatFrame = parsed.resolve_frame(base_frame)
    return frame_body(unit, body, frame=frame, multiline=parsed.newline)


def explain(unit: Any, spec: str = "", /) -> str:
    """Format ExplainedTuple or duck-typed explanation units"""
    active_gate: _f.FormatGate = _find_format_gate(unit, _f.EXPLAIN_GATE)
    parsed: _f.FormatSpec = active_gate(spec)
    body: str = explain_body(unit, parsed)
    base_frame: _f.FormatFrame | None = getattr(unit, "format_frame", None)
    frame: _f.FormatFrame = parsed.resolve_frame(base_frame)
    return frame_body(unit, body, frame=frame, multiline=parsed.newline)


def line_collapse(text: str, *, multiline: bool, sep: str = " | ") -> str:
    """Collapse multiline text into a single line unless multiline (:n) is set"""
    return text if multiline or "\n" not in text else sep.join(_lines(text))


def explain_body(unit: Any, spec: _f.FormatSpec, /) -> str:
    """Render title/detail body for ExplainedTuple according to `spec`."""
    line_sep: str = spec.sep if spec.sep is not None else " | "
    multiline: bool = spec.newline

    title: str = line_collapse(unit.title, multiline=multiline, sep=line_sep)
    detail: str = line_collapse(unit.detail, multiline=multiline, sep=line_sep)

    title_only: bool = spec.title
    explain_only: bool = spec.extend
    include_both: bool = (
        (spec.verbose or (multiline and not title_only)) and not explain_only
    ) or (title_only and explain_only)

    if explain_only and not title_only:
        return detail
    if include_both and detail:
        if multiline:
            indented: str = "\n".join(_indent_lines(unit.detail))
            return f"{title}\n{indented}"
        sep: str = spec.join_sep(default=_find_sep_string(unit, " — "))
        return f"{title}{sep}{detail}"
    return title


#  LINE: -- Track Progress -- -- - -- -- - -- -- - -- -- - -- -- - -- --


_FORMATTABLE: dict[str, str] = {
    "": "default joins",
    "a": "ascii - Don't use!",
    "b": "bit|bare - better drop bare",
    "c": "clsname?",
    "d": "",
    "e": "explain|extend",
    "f": "unsure",
    "g": "",
    "h": "",
    "i": "icon",
    "j": "",
    "k": "",
    "l": "",
    "m": "",
    "n": "newline - line separated items",
    "o": "",
    "p": "",
    "q": "quiet?",
    "r": "repr - Don't use!",
    "s": "str - Don't use!",
    "t": "title?",
    "u": "",
    "v": "verbose - full output",
    "w": "",
    "x": "",
    "y": "",
    "z": "",
    #
    ";": "custom separator",
}  # LATER: check set or mapping for gate


#  LINE: -- Mixin & Class Decorator -- -- - -- -- - -- -- - -- -- - -- --


class FormatMixin(FormatBase):
    """Shared __format__ Mixin: subclasses implemente joins() or format_body()"""

    __slots__ = ()

    icon: Any = "◈"
    sep: Any = ", "
    format_gate: ClassVar[_f.FormatGate] = _f.FORMAT_GATE
    format_frame: ClassVar[_f.FormatFrame | None] = None

    @property
    def joined(self) -> str:
        """Render bare joined content (equivalent to `f'{self:b}'`)."""
        return self.__format__("b")

    def __str__(self) -> str:
        return self.__format__("")

    def __format__(self, spec: str, /) -> str:
        return render(self, spec)


def _bind_format_dunder(name: str, default_spec: str) -> Callable[[Any], str]:
    def _method(self: Any) -> str:
        return self.__format__(default_spec)

    _method.__name__ = name
    _method.__qualname__ = name
    return _method


@_t.overload
def fmt[C: type](cls: C, /) -> C: ...
@_t.overload
def fmt[C: type](
    cls: None = None,
    /,
    *,
    icon: str | None = None,
    sep: str | None = None,
    gate: _f.FormatGate = _f.FORMAT_GATE,
    frame: _f.FormatFrame | None = None,
    str_spec: str | None = "",
    repr_spec: str | None = None,
) -> Callable[[C], C]: ...
def fmt[C: type](
    cls: C | None = None,
    /,
    *,
    icon: str | None = None,
    sep: str | None = None,
    gate: _f.FormatGate = _f.FORMAT_GATE,
    frame: _f.FormatFrame | None = None,
    str_spec: str | None = "",
    repr_spec: str | None = None,
) -> C | Callable[[C], C]:
    """Attach universal __format__ to class without altering its MRO"""

    def inject(target: C) -> C:
        ns = vars(target)
        setattr(target, "_is_formattable_", True)  # noqa:B010
        if icon is not None:
            target.icon = icon  # ty:ignore
        if sep is not None:
            setattr(target, "sep", sep)  # noqa:B010
        if "format_gate" not in ns:
            target.format_gate = gate  # ty:ignore
        if frame is not None and "format_frame" not in ns:
            setattr(target, "format_frame", frame)  # noqa:B010
        if "__format__" not in ns:
            target.__format__ = render  # ty:ignore
        if str_spec is not None and "__str__" not in ns:
            setattr(target, "__str__", _bind_format_dunder("__str__", str_spec))  # noqa:B010
        if repr_spec is not None and "__repr__" not in ns:
            target.__repr__ = _bind_format_dunder("__repr__", repr_spec)  # ty:ignore
        return target

    return inject if cls is None else inject(cls)
