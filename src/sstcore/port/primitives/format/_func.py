"""
Universal Composable Formatting Pipeline

                     DependencyLevel.sstcore.port.structures[0.1:0]
"""

__all__: list[str] = [
    "format_named_value",
    "format_explain",
    "format_explain_body",
    "render_format_spec",
]

from collections.abc import Iterable
from typing import Any
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ...empty import MayNot
from . import _define, _fmt, _spec
from ._define import FormatFrame
from ._spec import FORMAT_GATE, FormatGate, FormatSpec


def format_named_value(unit: Any, spec: str = "", /) -> str:
    """Format NamedValue (Var::name=value) pairs with recursive child support"""
    active_gate: FormatGate = _find_format_gate(unit)
    parsed: FormatSpec = active_gate(spec)
    val_str: str = _childspec(unit.value, parsed)
    sep: str = _find_sep_string(unit, "=")
    body: str = f"{unit.name}{sep}{val_str}"
    base_frame: MayNot[FormatFrame] = getattr(unit, "format_frame", None)
    frame: FormatFrame = parsed.resolve_frame(base_frame)
    return _frame_body(unit, body, frame=frame, multiline=parsed.newline)


def format_explain(unit: Any, spec: str = "", /) -> str:
    """Format ExplainedTuple or duck-typed explanation units"""
    active_gate: FormatGate = _find_format_gate(unit, _spec.EXPLAIN_GATE)
    parsed: FormatSpec = active_gate(spec)
    body: str = format_explain_body(unit, parsed)
    base_frame: MayNot[FormatFrame] = getattr(unit, "format_frame", None)
    frame: FormatFrame = parsed.resolve_frame(base_frame)
    return _frame_body(unit, body, frame=frame, multiline=parsed.newline)


def format_explain_body(unit: Any, spec: FormatSpec, /) -> str:
    """Render title/detail body for ExplainedTuple according to `spec`."""
    line_sep: str = spec.sep if spec.sep is not None else " | "
    multiline: bool = spec.newline

    title: str = _line_collapse(unit.title, multiline=multiline, sep=line_sep)
    detail: str = _line_collapse(unit.detail, multiline=multiline, sep=line_sep)

    title_only: bool = spec.title
    explain_only: bool = spec.extend
    include_both: bool = (
        (spec.verbose or (multiline and not title_only)) and not explain_only
    ) or (title_only and explain_only)

    if explain_only and not title_only:
        return detail
    if include_both and detail:
        if multiline:
            indented: str = "\n".join(_fmt.indent(unit.detail))
            return f"{title}\n{indented}"
        sep: str = spec.join_sep(_find_sep_string(unit, " — "))
        return f"{title}{sep}{detail}"
    return title


#  LINE: -- Helper -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _find_sep_string(target: object, default: str = ", ", /) -> str:
    return (
        sep
        if isinstance(sep := getattr(target, "sep", default), str)
        else default
    )


def _find_icon_string(target: object, /) -> str:
    return icon if isinstance(icon := getattr(target, "icon", ""), str) else ""


def _line_collapse(text: str, /, *, multiline: bool, sep: str = " | ") -> str:
    """Collapse multiline text into a single line unless multiline (:n) is set"""
    return text if multiline or "\n" not in text else sep.join(_fmt.lines(text))


def _find_format_gate(
    target: object, default: FormatGate = FORMAT_GATE, /
) -> FormatGate:
    gate: Any = getattr(target, "format_gate", default)
    return gate if isinstance(gate, FormatGate) else default


def _childspec(child: Any, spec: FormatSpec, /) -> str:
    """Recursively format a nested formattable unit or stringify a scalar"""
    if _define.is_formattable(child):
        child_spec: FormatSpec = spec.child
        _child_gate = getattr(child, "format_gate", None)
        if (
            isinstance(_child_gate, FormatGate)
            and _child_gate != child_spec.gate
        ):
            child_spec: FormatSpec = child_spec & _child_gate
        return child.__format__(child_spec)
    return _fmt.stringed(child, verbose=spec.verbose)


def _join_items(
    items: Iterable[Any], spec: FormatSpec, /, *, default_sep: str = ", "
) -> str:
    """Format and join an iterable of child items according to Spec"""
    return spec.join_sep(default_sep).join(
        _childspec(item, spec) for item in items
    )


def _frame_body(
    unit: Any, body: str, /, *, frame: FormatFrame, multiline: bool = False
) -> str:
    """Wrap rendered body string according to the resolved FormatFrame."""
    if frame is FormatFrame.BARE:
        return body

    icon: str = _find_icon_string(unit)
    if frame is FormatFrame.BADGE:
        return f"{icon} {body}" if (icon and body) else f"{icon}{body}"

    if multiline and body:
        indented: str = "\n".join(
            _fmt.indented(line) for line in body.splitlines()
        )
        body = f"\n{indented}\n"

    prefix: str = f"{icon} | " if icon else ""
    header: str = "" if frame is FormatFrame.ICON else type(unit).__name__
    return f"{header}[{prefix}{body}]"


class _RenderInput(TypedDict, total=False):
    gate: FormatGate
    frame: FormatFrame


class RenderInput(_RenderInput, total=False, closed=True): ...


def render_format_spec(
    unit: Any, spec: str = "", /, **tkw: _U[RenderInput]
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
      2. _frame_body(unit, body, frame=..., multiline=parsed.newline)

    """
    _gate: FormatGate = tkw.get("gate", _find_format_gate(unit))
    _spec: FormatSpec = _gate(spec)
    _sep: str = _find_sep_string(unit, ", ")

    if (body_hook := getattr(unit, "format_body", None)) is not None:
        raw: Any = body_hook(_spec)
        body: str = (
            raw
            if isinstance(raw, str)
            else _join_items(raw, _spec, default_sep=_sep)
        )

    elif (joins_fn := getattr(unit, "joins", None)) is not None:
        body: str = _join_items(joins_fn(), _spec, default_sep=_sep)

    elif _define.is_notext_iter(unit):
        body: str = _join_items(unit, _spec, default_sep=_sep)

    else:
        body: str = _fmt.stringed(unit, verbose=_spec.verbose)

    if (chrome_hook := getattr(unit, "format_chrome", None)) is not None:
        return chrome_hook(_spec, body)

    _frame: MayNot[FormatFrame] = tkw.get(
        "frame", getattr(unit, "format_frame", None)
    )
    return _frame_body(
        unit,
        body,
        frame=_spec.resolve_frame(default=_frame),
        multiline=_spec.newline,
    )
