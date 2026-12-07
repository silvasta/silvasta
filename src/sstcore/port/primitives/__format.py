"""
Library format spec.

  b  bare          i  icon chrome     v  verbose
  n  multiline     t  title           e  explain/detail
  ;X custom separator

Pipeline: SpecParse.read → format_body | joins → format_chrome | box.
Nested units are formatted with child_spec ('b'/'v', plus 'n').
Do not assign a, r, s.
"""

__all__ = [
    "tuple_format",
    "format_named_value",
    "format_explain",
    "format_box",
    "render",
    "Formatted",
    "Formattable",
    "SpecParse",
]

import collections.abc as _cabc
import typing as _typing
from functools import cache
from typing import Any, ClassVar

from ._zero import stringed

_VALID_FLAGS: frozenset[str] = frozenset("bivn")
_EXPLAIN_FLAGS: frozenset[str] = frozenset("bivnte")


class _TupleFormat:
    """Marker for nested tuple units. Prefer Formattable for new types."""


@_typing.runtime_checkable
class Formattable(_typing.Protocol):
    icon: str
    sep: str

    def joins(self) -> _cabc.Iterator[Any]: ...


class Formatted:
    """Fast opt-in: inherit, then provide icon, sep, and joins()."""

    format_flags: ClassVar[frozenset[str]] = _VALID_FLAGS

    def __format__(self, spec: str, /) -> str:
        return render(self, spec)


def render(
    unit: Any,
    spec: str,
    /,
    *,
    valid: frozenset[str] | None = None,
) -> str:
    """Standard ``__format__`` implementation."""
    allowed = (
        valid
        if valid is not None
        else getattr(type(unit), "format_flags", _VALID_FLAGS)
    )
    parsed = SpecParse.read(spec, valid=allowed)
    body_hook = getattr(unit, "format_body", None)
    body = (
        body_hook(parsed)
        if body_hook is not None
        else _default_body(unit, parsed)
    )
    chrome_hook = getattr(unit, "format_chrome", None)
    if chrome_hook is not None:
        return chrome_hook(parsed, body)
    return _default_chrome(unit, parsed, body)


def tuple_format(self, spec: str, /) -> str:
    """TupleBase entry. Behavior matches the historical mini-language."""
    return render(self, spec)


def _default_body(unit: Any, parsed: SpecParse) -> str:
    joins = getattr(unit, "joins", None)
    if joins is None:
        raise TypeError(
            f"{type(unit).__name__} needs joins() or format_body() to format"
        )
    sep = parsed.active_sep(fallback=getattr(unit, "sep", ", "))
    return sep.join(_format_child(child, parsed) for child in joins())


def _format_child(child: object, parsed: SpecParse) -> str:
    if isinstance(child, (_TupleFormat, Formattable)):
        return format(child, parsed.child_spec)
    return stringed(child, verbose=parsed.verbose)


def _default_chrome(unit: Any, parsed: SpecParse, body: str) -> str:
    """Bare returns body. Otherwise Class[icon | body]. Multiline indents."""
    if parsed.multiline and body:
        indented = "\n".join(f"  {line}" for line in body.splitlines())
        body = f"\n{indented}\n"
    return body if parsed.bare else format_box(unit, parsed.icon_only, body)


def format_box(unit: Any, icon_only: bool, body: str) -> str:
    icon = getattr(unit, "icon", "")
    prefix = f"{icon} | " if icon else ""
    header = "" if icon_only else type(unit).__name__
    return f"{header}[{prefix}{body}]"


def format_named_value(self, spec: str) -> str:
    """NamedValue / Var. Same chrome rule as before, shared parser and box."""
    parsed = SpecParse.read(spec)
    body = (
        f"{self.name}{self.sep}{stringed(self.value, verbose=parsed.verbose)}"
    )
    if parsed.bare and not parsed.verbose:
        return body
    return format_box(self, parsed.icon_only, body)


def format_explain(self: Any, spec: str, /) -> str:
    parsed = SpecParse.read(spec, valid=_EXPLAIN_FLAGS)
    return explain_chrome(self, parsed, explain_body(self, parsed))


def explain_body(self: Any, parsed: SpecParse) -> str:
    line_sep = parsed.separator or " | "
    title = _collapse_or_multiline(
        self.title, multiline=parsed.multiline, sep=line_sep
    )
    detail = _collapse_or_multiline(
        self.detail, multiline=parsed.multiline, sep=line_sep
    )
    include_both = (
        (parsed.verbose or (parsed.multiline and not parsed.title_only))
        and not parsed.explain_only
    ) or (parsed.title_only and parsed.explain_only)

    if parsed.explain_only and not parsed.title_only:
        return detail
    if include_both and detail:
        if parsed.multiline:
            indented = "\n".join(
                f"  {line}" for line in self.detail.splitlines()
            )
            return f"{title}\n{indented}"
        sep = parsed.active_sep(fallback=getattr(self, "sep", " — "))
        return f"{title}{sep}{detail}"
    return title


def explain_chrome(self: Any, parsed: SpecParse, body: str) -> str:
    """Explanation types are bare unless icon chrome was requested."""
    if not parsed.icon_only:
        return body
    if parsed.multiline and body:
        indented = "\n".join(f"  {line}" for line in body.splitlines())
        body = f"\n{indented}\n"
    return format_box(self, icon_only=True, body=body)


def _collapse_or_multiline(
    text: str, *, multiline: bool, sep: str = " | "
) -> str:
    if multiline or "\n" not in text:
        return text
    return sep.join(line.strip() for line in text.splitlines() if line.strip())


class SpecParse(_typing.NamedTuple):
    bare: bool
    icon_only: bool
    verbose: bool
    multiline: bool
    title_only: bool = False
    explain_only: bool = False
    separator: str | None = None
    flags: frozenset[str] = frozenset()

    def __contains__(self, flag: object) -> bool:
        return isinstance(flag, str) and flag in self.flags

    def active_sep(self, fallback: str) -> str:
        if self.separator is not None:
            return self.separator
        return "\n" if self.multiline else fallback

    @property
    def child_spec(self) -> str:
        base = "v" if self.verbose else "b"
        return f"{base}n" if self.multiline else base

    @classmethod
    def read(
        cls,
        spec: str,
        /,
        *,
        valid: frozenset[str] = _VALID_FLAGS,
    ) -> SpecParse:
        return cls._read(spec, valid)

    @staticmethod
    @cache
    def _read(spec: str, valid: frozenset[str]) -> SpecParse:
        flags, has_sep, sep = spec.partition(";")
        flag_set = frozenset(flags)
        if unknown := flag_set - valid:
            raise ValueError(
                f"Unknown format code {''.join(sorted(unknown))!r}"
            )
        return SpecParse(
            bare="b" in flag_set,
            icon_only="i" in flag_set,
            verbose="v" in flag_set,
            multiline="n" in flag_set,
            title_only="t" in flag_set,
            explain_only="e" in flag_set,
            flags=flag_set,
            separator=sep if has_sep else None,
        )

    @staticmethod
    def accepts(
        spec: str,
        /,
        *,
        valid: frozenset[str] = _EXPLAIN_FLAGS,
        exclude: frozenset[str] = frozenset("b"),
    ) -> bool:
        if not spec:
            return False
        flags, has_sep, sep = spec.partition(";")
        return (
            bool(flags or (has_sep and sep)) and set(flags) <= valid - exclude
        )
