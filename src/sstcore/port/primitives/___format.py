"""
Generalized Composable Formatting Mini-Language

                     DependencyLevel.sstcore.port.structures[0.1:1]
"""

__all__: list[str] = [
    "FormatFlag",
    "FormatFrame",
    "FormatCapable",
    "FormatMixin",
    "FormattableUnit",
    "SpecParse",
    "frame_body",
    "format_object",
    "formattable",
    # specialized / legacy entrypoints
    "tuple_format",
    "format_named_value",
    "format_explain",
]

import collections.abc as _cabc
import enum as _enum
import typing as _typing
from functools import lru_cache
from typing import Any, ClassVar

from ._zero import is_notext_iter, stringed


class FormatFlag(_enum.StrEnum):
    """Standardized Single-Character Format Flags across sstcore."""

    BARE = "b"  # Unboxed plain body (combine with 'i' -> 'icon body')
    ICON = "i"  # Icon-only box '[icon | body]' (or icon prefix with 'b')
    CLASS = "c"  # Explicit class box 'ClassName[icon | body]'
    QUIET = "q"  # Compact / minimal summary output
    TITLE = "t"  # Title / label / header only
    EXTEND = "e"  # Extended domain detail (without raw child reprs)
    VERBOSE = "v"  # Full structural detail (keep child boxes & reprs)
    NEWLINE = "n"  # Multiline layout with block indentation

    @classmethod
    def reference(cls) -> dict[str, str]:
        """Provide introspectable flag documentation."""
        return dict(_FLAG_DOCS)


_FLAG_DOCS: dict[str, str] = {
    FormatFlag.BARE: "bare/unboxed output ('bi' prefixes icon without box)",
    FormatFlag.ICON: "icon box '[icon | ...]' without class name",
    FormatFlag.CLASS: "explicit 'ClassName[icon | ...]' wrapper",
    FormatFlag.QUIET: "quiet/compact summary representation",
    FormatFlag.TITLE: "title or primary label only",
    FormatFlag.EXTEND: "extended domain context (timestamps, roots, details)",
    FormatFlag.VERBOSE: "verbose structural output (keep child boxes & reprs)",
    FormatFlag.NEWLINE: "newline-separated layout ('vn' expands recursively)",
    ";": "custom separator suffix, e.g. f'{obj:b; | }'",
}

_CONVERSION_LOOKALIKES: frozenset[str] = frozenset("ars")
STD_FLAGS: frozenset[str] = frozenset(FormatFlag)
_VALID_FLAGS: frozenset[str] = STD_FLAGS
_EXPLAIN_FLAGS: frozenset[str] = frozenset("bivnte")


class FormatFrame(_enum.StrEnum):
    """Envelope / Wrapper Modes for Formatted Objects."""

    BOX = "box"  # ClassName[icon | body]
    ICON = "icon"  # [icon | body]
    BADGE = "badge"  # icon body
    BARE = "bare"  # body


#  LINE: -- Spec Parser -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class SpecParse(_typing.NamedTuple):
    """Parsed Representation of an sstcore Format Specification."""

    bare: bool = False
    icon_only: bool = False
    verbose: bool = False
    multiline: bool = False
    title_only: bool = False
    explain_only: bool = False
    quiet: bool = False
    class_box: bool = False

    separator: str | None = None
    flags: frozenset[str] = frozenset()

    def __contains__(self, flag: object) -> bool:
        return isinstance(flag, str) and flag in self.flags

    @property
    def extended(self) -> bool:
        """Alias for 'e' flag in non-ExplainedTuple domain objects."""
        return self.explain_only

    def active_sep(self, fallback: str) -> str:
        """Resolve item separator (custom ';sep' newline or fallback)"""
        if self.separator is not None:
            return self.separator
        return "\n" if self.multiline else fallback

    def inline_sep(self, fallback: str) -> str:
        """Resolve single-line header separator (ignore multiline)"""
        return self.separator if self.separator is not None else fallback

    @property
    def child_spec(self) -> str:
        """
        Propagate spec to nested children:

          - ':n'  -> 'b'  (one compact child per line)
          - ':vn' -> 'vn' (deep recursive multiline expansion)
          - ':v'  -> 'v'  (boxed child on single line)
          - ':q'  -> 'bq' (quiet bare child)
        """
        if self.verbose:
            return "vn" if self.multiline else "v"
        return "bq" if self.quiet else "b"

    def resolve_frame(
        self, default: FormatFrame = FormatFrame.BOX
    ) -> FormatFrame:
        """Determine active framing envelope from parsed flags and class default."""
        if self.class_box:
            return FormatFrame.BOX
        if self.bare and self.icon_only:
            return FormatFrame.BADGE
        if self.bare:
            return FormatFrame.BARE
        if self.icon_only:
            return FormatFrame.ICON
        return default

    @classmethod
    @lru_cache(maxsize=256)
    def read(
        cls,
        spec: str,
        /,
        *,
        valid: frozenset[str] = STD_FLAGS,
    ) -> SpecParse:
        """Parse and validate format spec with O(1) memoization."""
        _flags, _has_sep, _sep = spec.partition(";")
        flag_set: frozenset[str] = frozenset(_flags)
        if _unknown := flag_set - valid:
            if bad_conv := _unknown & _CONVERSION_LOOKALIKES:
                ch = next(iter(sorted(bad_conv)))
                raise ValueError(
                    f"Invalid format flag {ch!r} (use '!{ch}' for conversion)"
                )
            raise ValueError(f"Unknown format: {''.join(sorted(_unknown))!r}")
        return cls(
            bare="b" in flag_set,
            icon_only="i" in flag_set,
            verbose="v" in flag_set,
            multiline="n" in flag_set,
            title_only="t" in flag_set,
            explain_only="e" in flag_set,
            quiet="q" in flag_set,
            class_box="c" in flag_set,
            separator=_sep if _has_sep else None,
            flags=flag_set,
        )

    @staticmethod
    def accepts(
        spec: str,
        /,
        *,
        valid: frozenset[str] = _EXPLAIN_FLAGS,
        exclude: frozenset[str] = frozenset("b"),
    ) -> bool:
        """Check if format_spec targets custom formatting (safe for IntFlag)."""
        if not spec:
            return False
        flags, has_sep, sep = spec.partition(";")
        return (
            bool(flags or (has_sep and sep)) and set(flags) <= valid - exclude
        )


#  LINE: -- Framing & Universal Engine -- -- - -- -- - -- -- - -- --


class FormatCapable:
    """Metaclass-free marker for fast O(1) child formatting detection."""

    _is_formattable_: ClassVar[bool] = True


class _TupleFormat(FormatCapable):
    """Backwards-compatible marker for TupleBase."""


@_typing.runtime_checkable
class FormattableUnit(_typing.Protocol):
    icon: str
    sep: str

    def joins(self) -> _cabc.Iterator[Any]: ...


def frame_body(
    target: Any,
    body: str,
    /,
    *,
    frame: FormatFrame = FormatFrame.BOX,
    multiline: bool = False,
) -> str:
    """Wrap rendered body string in the resolved FormatFrame."""
    icon: str = getattr(target, "icon", "")
    match frame:
        case FormatFrame.BARE:
            return body
        case FormatFrame.BADGE:
            return f"{icon} {body}" if (icon and body) else (icon or body)
        case FormatFrame.ICON | FormatFrame.BOX:
            header: str = (
                "" if frame is FormatFrame.ICON else type(target).__name__
            )
            prefix: str = f"{icon} | " if icon else ""
            if multiline and body:
                indented: str = "\n".join(
                    f"  {line}" if line else "" for line in body.splitlines()
                )
                return f"{header}[{prefix}\n{indented}\n]"
            return f"{header}[{prefix}{body}]"


def _format_box(self: Any, icon_only: bool, body: str) -> str:
    """Legacy helper preserved for internal callers."""
    frame = FormatFrame.ICON if icon_only else FormatFrame.BOX
    return frame_body(self, body, frame=frame, multiline=False)


def _is_child_formattable(child: Any) -> bool:
    return bool(
        getattr(child, "_is_formattable_", False)
        or (hasattr(child, "joins") and hasattr(child, "sep"))
    )


def _join_items(
    items: _cabc.Iterable[Any], parsed: SpecParse, *, fallback_sep: str
) -> str:
    child_spec: str = parsed.child_spec
    return parsed.active_sep(fallback=fallback_sep).join(
        child.__format__(child_spec)
        if _is_child_formattable(child)
        else stringed(child, verbose=parsed.verbose)
        for child in items
    )


def format_object(
    self: Any,
    spec: str = "",
    /,
    *,
    default_frame: FormatFrame = FormatFrame.BOX,
    valid_flags: frozenset[str] | None = None,
) -> str:
    """
    Universal Formatter supporting `_format_body(spec)` and `joins()`.

    `_format_body(spec)` may return either a pre-formatted `str` or an
    `Iterable` of items to be joined and recursively formatted.
    """
    allowed: frozenset[str] = valid_flags or getattr(
        self, "format_flags", STD_FLAGS
    )
    parsed: SpecParse = SpecParse.read(spec, valid=allowed)
    base_frame: FormatFrame = getattr(self, "format_frame", default_frame)
    frame: FormatFrame = parsed.resolve_frame(base_frame)
    fallback_sep: str = getattr(self, "sep", ", ")

    if (custom_body := getattr(self, "_format_body", None)) is not None:
        raw = custom_body(parsed)
        body: str = (
            raw
            if isinstance(raw, str)
            else _join_items(raw, parsed, fallback_sep=fallback_sep)
        )
    elif (joins_fn := getattr(self, "joins", None)) is not None:
        body = _join_items(joins_fn(), parsed, fallback_sep=fallback_sep)
    elif is_notext_iter(self):
        body = _join_items(self, parsed, fallback_sep=fallback_sep)
    else:
        body = stringed(self, verbose=parsed.verbose)

    return frame_body(self, body, frame=frame, multiline=parsed.multiline)


class FormatMixin(FormatCapable):
    """Drop-in Mixin bringing Standardized `__format__` to any Class."""

    icon: Any = "◈"
    sep: Any = ", "
    format_frame: ClassVar[FormatFrame] = FormatFrame.BOX
    format_flags: ClassVar[frozenset[str]] = STD_FLAGS

    @property
    def joined(self) -> str:
        """Render bare joined content (equivalent to f'{self:b}')."""
        return self.__format__("b")

    def __str__(self) -> str:
        return self.__format__("")

    def __format__(self, spec: str, /) -> str:
        return format_object(self, spec)


def formattable[C: type](
    cls: C | None = None,
    /,
    *,
    icon: str | None = None,
    sep: str | None = None,
    frame: FormatFrame = FormatFrame.BOX,
    flags: frozenset[str] = STD_FLAGS,
    str_spec: str | None = "",
    repr_spec: str | None = None,
) -> Any:
    """
    Class Decorator attaching Universal `__format__` without MRO changes.

    Ideal for service/cache classes that already carry `@view` or `@portlink`.
    """

    def wrap(target: C) -> C:
        target._is_formattable_ = True  # type: ignore[attr-defined]
        if icon is not None:
            target.icon = icon  # type: ignore[attr-defined]
        if sep is not None:
            target.sep = sep  # type: ignore[attr-defined]
        if "format_frame" not in vars(target):
            target.format_frame = frame  # type: ignore[attr-defined]
        if "format_flags" not in vars(target):
            target.format_flags = flags  # type: ignore[attr-defined]
        if "__format__" not in vars(target):
            target.__format__ = format_object  # type: ignore[method-assign]
        if str_spec is not None and "__str__" not in vars(target):
            target.__str__ = lambda self: self.__format__(str_spec)  # type: ignore[method-assign]
        if repr_spec is not None and "__repr__" not in vars(target):
            target.__repr__ = lambda self: self.__format__(repr_spec)  # type: ignore[method-assign]
        return target

    return wrap if cls is None else wrap(cls)


#  LINE: -- Specialized Entrypoints -- -- - -- -- - -- -- - -- --


def tuple_format(self: Any, spec: str, /) -> str:
    """Format TupleBase subclasses via the universal engine."""
    return format_object(self, spec, default_frame=FormatFrame.BOX)


def format_named_value(self: Any, spec: str, /) -> str:
    """Format NamedValue / Var pairs."""
    parsed: SpecParse = SpecParse.read(spec)
    val_str: str = stringed(self.value, verbose=parsed.verbose)
    body: str = f"{self.name}{self.sep}{val_str}"
    return frame_body(
        self,
        body,
        frame=parsed.resolve_frame(FormatFrame.BOX),
        multiline=parsed.multiline,
    )


def format_explain(self: Any, spec: str, /) -> str:
    """
    Format ExplainedTuple

    -defaults to BARE; supports ':i' and ':c' boxing
    """
    parsed: SpecParse = SpecParse.read(spec, valid=STD_FLAGS)
    line_sep: str = parsed.separator or " | "

    title: str = _collapse_or_multiline(
        self.title, multiline=parsed.multiline, sep=line_sep
    )
    detail: str = _collapse_or_multiline(
        self.detail, multiline=parsed.multiline, sep=line_sep
    )

    include_both: bool = (
        (parsed.verbose or (parsed.multiline and not parsed.title_only))
        and not parsed.explain_only
    ) or (parsed.title_only and parsed.explain_only)

    if parsed.explain_only and not parsed.title_only:
        body: str = detail
    elif include_both and detail:
        if parsed.multiline:
            indented: str = "\n".join(
                f"  {line}" if line else "" for line in self.detail.splitlines()
            )
            body = f"{title}\n{indented}"
        else:
            sep: str = parsed.active_sep(fallback=getattr(self, "sep", " — "))
            body = f"{title}{sep}{detail}"
    else:
        body: str = title

    return frame_body(
        self,
        body,
        frame=parsed.resolve_frame(FormatFrame.BARE),
        multiline=parsed.multiline,
    )


def _collapse_or_multiline(
    text: str, *, multiline: bool, sep: str = " | "
) -> str:
    """Collapse multiline composite text unless multiline (:n) is active."""
    if multiline or "\n" not in text:
        return text
    return sep.join(line.strip() for line in text.splitlines() if line.strip())
