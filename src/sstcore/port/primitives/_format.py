"""
TupleFormatting

                     DependencyLevel.sstcore.port.structures[0.1:1]
"""

from src.sstcore.port.primitives._formatting import FormatFrame

__all__: list[str] = [
    "tuple_format",
    "format_explain",
    #
    "fmt",  # format decorator
]

import collections.abc as _cabc
import typing as _typing
from typing import Any, ClassVar

from ._zero import is_notext_iter, stringed

_VALID_FLAGS: frozenset[str] = frozenset("bivn")
_EXPLAIN_FLAGS: frozenset[str] = frozenset("bivnte")


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


FLAGS_COMMON: frozenset[str] = frozenset("bivn")
FLAGS_EXPLAIN: frozenset[str] = frozenset("bivnte")


_VALID_FLAGS: frozenset[str] = frozenset("bivn")
_EXPLAIN_FLAGS: frozenset[str] = frozenset("bivnte")


@_typing.runtime_checkable
class Formattable(_typing.Protocol):
    icon: str
    sep: str

    def joins(self) -> _cabc.Iterator[Any]: ...


class Formatted:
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
    parsed = _SpecParse.read(spec, valid=allowed)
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


@_typing.runtime_checkable
class FormattableUnit(_typing.Protocol):
    icon: str
    sep: str

    def joins(self) -> _cabc.Iterator[Any]: ...


class FormatCapable:
    """Metaclass-free marker for fast O(1) child formatting detection."""

    _is_formattable_: ClassVar[bool] = True


class _TupleFormat(FormatCapable):
    # CHECK: FormatCapable useful? class _TupleFormat:
    """Announce Format for TupleBase"""


STD_FLAGS = None


def fmt[C: type](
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
    """Attach Universal __format__ to Classes without MRO changes"""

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


class FormatMixin(FormatCapable):
    """Shared __format__ pipeline. Subclasses customize the body hook only."""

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

    def _format_body(self, parsed: _SpecParse, /) -> str:
        """Default body: children joined per spec, nested units recurse."""
        return parsed.active_sep(fallback=self.sep).join(
            child.__format__(parsed.child_spec)
            if isinstance(child, FormattableUnit)
            else stringed(child, verbose=parsed.verbose)
            for child in self.joins()
        )


def format_unit(unit: Any, spec: str, /) -> str:
    """Escape hatch: apply the pipeline to any object honoring the contract."""
    return unit.__format__(spec)


def tuple_format1(self, spec: str, /) -> str:
    """TupleBase entry. Behavior matches the historical mini-language."""
    return render(self, spec)


def tuple_format2(self: Any, spec: str, /) -> str:
    """Format TupleBase subclasses via the universal engine."""
    return format_object(self, spec, default_frame=FormatFrame.BOX)


frame_body = None


def format_named_value(self: Any, spec: str, /) -> str:
    """Format NamedValue / Var pairs."""
    parsed: _SpecParse = _SpecParse.read(spec)
    val_str: str = stringed(self.value, verbose=parsed.verbose)
    body: str = f"{self.name}{self.sep}{val_str}"
    return frame_body(
        self,
        body,
        frame=parsed.resolve_frame(FormatFrame.BOX),
        multiline=parsed.multiline,
    )


def _collapse_or_multiline(
    text: str, *, multiline: bool, sep: str = " | "
) -> str:
    """Collapse multiline composite text unless multiline (:n) is active."""
    if multiline or "\n" not in text:
        return text
    return sep.join(line.strip() for line in text.splitlines() if line.strip())


def format_explain1(self: Any, spec: str, /) -> str:
    """
    Format ExplainedTuple

    -defaults to BARE; supports ':i' and ':c' boxing
    """
    parsed: _SpecParse = _SpecParse.read(spec, valid=STD_FLAGS)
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


#  LINE: -- Format -- -- - -- -- - -- -- - -- -- - -- -- - -- --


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
    parsed: _SpecParse = _SpecParse.read(spec, valid=allowed)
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


def tuple_format(self, spec: str, /) -> str:
    """
    Composable Format Mini-Language:

      'b' : bare (only joined content, no ClassName[icon|...] wrapper)
      'i' : icon-only wrapper ([icon|...] without ClassName)
      'v' : verbose (preserve child ClassName wrappers & raw reprs)
      'n' : newline separated (multiline pretty output)
      ';X': use 'X' as custom separator (e.g., f"{obj:b; | }")

    """
    parsed: _SpecParse = _SpecParse.read(spec)
    body: str = parsed.active_sep(fallback=self.sep).join(
        child.__format__(parsed.child_spec)
        if isinstance(child, _TupleFormat)
        else stringed(child, verbose=parsed.verbose)
        for child in self.joins()
    )
    if parsed.multiline and body:
        indented: str = "\n".join(f"  {line}" for line in body.splitlines())
        body = f"\n{indented}\n"

    return body if parsed.bare else _format_box(self, parsed.icon_only, body)


def _maybe_next_tuple_format(self: Any, spec: str, /) -> str:
    # CHECK: new approach
    valid_flags: frozenset[str] = getattr(self, "format_flags", _VALID_FLAGS)
    parsed: _SpecParse = _SpecParse.read(spec, valid=valid_flags)

    def _format_child(child: Any, parsed: _SpecParse) -> str:
        """Format nested formattable units with child_spec, or fallback to stringed."""
        if isinstance(child, FormattableUnit):
            return child.__format__(parsed.child_spec)
        return stringed(child, verbose=parsed.verbose)

    body: str = (
        custom_body(parsed)
        if (custom_body := getattr(self, "_format_body", None))
        else parsed.active_sep(fallback=self.sep).join(
            _format_child(child, parsed) for child in self.joins()
        )
    )

    if parsed.multiline and body and not parsed.bare:
        indented: str = "\n".join(f"  {line}" for line in body.splitlines())
        body = f"\n{indented}\n"

    return body if parsed.bare else _format_box(self, parsed.icon_only, body)


@_typing.runtime_checkable
class _FormattableUnit(_typing.Protocol):
    icon: str
    sep: str

    def joins(self) -> _cabc.Iterator[Any]: ...


def format_explain2(self: Any, spec: str, /) -> str:
    """
    Composable Format Mini-Language for ExplainTuple:

      '' / 't' : title (collapsed to single-line unless 'n' is set)
      'e'      : extended detail only
      'v'      : verbose (title + detail)
      'n'      : multiline output (title followed by indented detail)
      'i'      : wrap in icon box ([ⓘ | ...])
      'b'      : bare (unboxed, also compatible with TupleControl child_spec)
      ';X'     : custom separator between parts
    """
    parsed: _SpecParse = _SpecParse.read(spec, valid=_EXPLAIN_FLAGS)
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
                f"  {line}" for line in self.detail.splitlines()
            )
            body = f"{title}\n{indented}"
        else:
            sep: str = parsed.active_sep(fallback=getattr(self, "sep", " — "))
            body = f"{title}{sep}{detail}"
    else:
        body = title

    if parsed.icon_only:
        if parsed.multiline and body:
            indented_box = "\n".join(f"  {line}" for line in body.splitlines())
            body = f"\n{indented_box}\n"
        return _format_box(self, icon_only=True, body=body)

    return body


def format_box(unit: Any, icon_only: bool, body: str) -> str:
    icon = getattr(unit, "icon", "")
    prefix = f"{icon} | " if icon else ""
    header = "" if icon_only else type(unit).__name__
    return f"{header}[{prefix}{body}]"


def format_explain(self: Any, spec: str, /) -> str:
    parsed = _SpecParse.read(spec, valid=_EXPLAIN_FLAGS)
    return explain_chrome(self, parsed, explain_body(self, parsed))


def explain_body(self: Any, parsed: _SpecParse) -> str:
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


def explain_chrome(self: Any, parsed: _SpecParse, body: str) -> str:
    """Explanation types are bare unless icon chrome was requested."""
    if not parsed.icon_only:
        return body
    if parsed.multiline and body:
        indented = "\n".join(f"  {line}" for line in body.splitlines())
        body = f"\n{indented}\n"
    return format_box(self, icon_only=True, body=body)


#  LINE: -- Helper -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _split_spec(spec) -> tuple[str, str]:
    return (
        (spec.split(";", 1) + [""])[:2]  #
        if ";" in spec
        else (spec, "")
    )


def _collapse_or_multiline(
    text: str, *, multiline: bool, sep: str = " | "
) -> str:
    """Collapse multiline composite text into single-line unless multiline (:n) is active."""
    if multiline or "\n" not in text:
        return text
    return sep.join(line.strip() for line in text.splitlines() if line.strip())


def _format_box(self, icon_only: bool, body: str) -> str:
    prefix: str = f"{self.icon} | " if self.icon else ""
    header: str = "" if icon_only else type(self).__name__
    return f"{header}[{prefix}{body}]"


def _is_child_formattable(child: Any) -> bool:
    return bool(
        getattr(child, "_is_formattable_", False)
        or (hasattr(child, "joins") and hasattr(child, "sep"))
    )


def _join_items(
    items: _cabc.Iterable[Any], parsed: _SpecParse, *, fallback_sep: str
) -> str:
    child_spec: str = parsed.child_spec
    return parsed.active_sep(fallback=fallback_sep).join(
        child.__format__(child_spec)
        if _is_child_formattable(child)
        else stringed(child, verbose=parsed.verbose)
        for child in items
    )


def _collapse_or_multiline(
    text: str, *, multiline: bool, sep: str = " | "
) -> str:
    if multiline or "\n" not in text:
        return text
    return sep.join(line.strip() for line in text.splitlines() if line.strip())


def _default_body(unit: Any, parsed: _SpecParse) -> str:
    joins = getattr(unit, "joins", None)
    if joins is None:
        raise TypeError(
            f"{type(unit).__name__} needs joins() or format_body() to format"
        )
    sep = parsed.active_sep(fallback=getattr(unit, "sep", ", "))
    return sep.join(_format_child(child, parsed) for child in joins())


def _format_child(child: object, parsed: _SpecParse) -> str:
    if isinstance(child, (_TupleFormat, Formattable)):
        return format(child, parsed.child_spec)
    return stringed(child, verbose=parsed.verbose)


def _default_chrome(unit: Any, parsed: _SpecParse, body: str) -> str:
    """Bare returns body. Otherwise Class[icon | body]. Multiline indents."""
    if parsed.multiline and body:
        indented = "\n".join(f"  {line}" for line in body.splitlines())
        body = f"\n{indented}\n"
    return body if parsed.bare else format_box(unit, parsed.icon_only, body)


class _SpecParse(_typing.NamedTuple):  # REMOVE:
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
    ) -> _SpecParse:
        return cls._read(spec, valid)

    @staticmethod
    def _read(spec: str, valid: frozenset[str]) -> _SpecParse:
        flags, has_sep, sep = spec.partition(";")
        flag_set = frozenset(flags)
        if unknown := flag_set - valid:
            raise ValueError(
                f"Unknown format code {''.join(sorted(unknown))!r}"
            )
        return _SpecParse(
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


_FORMAT: dict[str, str] = {  # NOTE: keep until filled?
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
