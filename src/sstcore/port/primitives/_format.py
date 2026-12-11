"""
Universal Composable Formatting Pipeline

                     DependencyLevel.sstcore.port.structures[0.1:0]
"""

__all__: list[str] = [
    "fmt",
    "FormatMixin",
    "FormatBase",
    "Formattable",
    "is_formattable",
    "render",
    "join_items",
    "frame_body",
    "childspec",
    "named_value",
    "explain",
    "line_collapse",
    "explain_body",
    # tools
    "FlagStr",
    "SpecParts",
    "StrFlag",
    "FormatFrame",
    "FormatGate",
    "FormatSpec",
    # presets
    "DEFAULT_FRAME_RULES",
    "FORMAT_GATE",
    "EXPLAIN_GATE",
    "INT_FLAG_GATE",
]

import typing as _t
from collections.abc import Callable, Iterable, Iterator
from enum import StrEnum, auto
from functools import cache, lru_cache
from typing import Any, ClassVar, NamedTuple, Protocol, Self

from . import _zero as _z

FORMATABLE_FOR_PLANNING_AND_DOCUMENTATION: dict[str, str] = {
    "a": "Don't use! - ascii",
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
    "m": "module: PROJECT.PATH.TO:ATTR:Cls.name",  # NEXT: implement
    "n": "newline - line separated items",
    "o": "",
    "p": "",
    "q": "quiet?",
    "r": "Don't use! - repr",
    "s": "Don't use! - str",
    "t": "title?",
    "u": "",
    "v": "verbose - full output",
    "w": "",
    "x": "",
    "y": "",
    "z": "",
    #
    "": "default joins",
    ";": "custom separator",
}  # LATER: check set or mapping for gate

_CONVERSION_LOOKALIKES: frozenset[str] = frozenset("ars")

type FrameRule = tuple[str, FormatFrame]


class FormatBase:
    """Metaclass-free marker for O(1) recursive child formatting detection"""

    __slots__ = ()
    _is_formattable_: ClassVar[bool] = True


@_t.runtime_checkable
class Formattable(Protocol):
    """Structural protocol for join-based formattable objects."""

    icon: str
    sep: str

    def joins(self) -> Iterator[Any]: ...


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
    spec: str | FormatSpec = "",
    /,
    *,
    gate: FormatGate | None = None,
    default_frame: FormatFrame | None = None,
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
    active_gate: FormatGate = gate or _find_format_gate(unit)
    parsed: FormatSpec = active_gate(spec)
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

    base_frame: FormatFrame | None = (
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
    items: Iterable[Any], spec: FormatSpec, /, *, default_sep: str = ", "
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
    frame: FormatFrame,
    multiline: bool = False,
) -> str:
    """Wrap rendered body string according to the resolved FormatFrame."""
    if frame is FormatFrame.BARE:
        return body

    icon: str = _find_icon_string(unit)
    if frame is FormatFrame.BADGE:
        return f"{icon} {body}" if (icon and body) else f"{icon}{body}"

    if multiline and body:
        indented: str = "\n".join(_indent(line) for line in body.splitlines())
        body = f"\n{indented}\n"

    prefix: str = f"{icon} | " if icon else ""
    header: str = "" if frame is FormatFrame.ICON else type(unit).__name__
    return f"{header}[{prefix}{body}]"


def childspec(child: Any, spec: FormatSpec, /) -> str:
    """Recursively format a nested formattable unit or stringify a scalar"""
    if is_formattable(child):
        child_spec: FormatSpec = spec.child
        _child_gate = getattr(child, "format_gate", None)
        if (
            isinstance(_child_gate, FormatGate)
            and _child_gate != child_spec.gate
        ):
            child_spec: FormatSpec = child_spec & _child_gate
        return child.__format__(child_spec)
    return _z.stringed(child, verbose=spec.verbose)


#  LINE: -- Specialized Domain Formatters -- -- - -- -- - -- -- - -- --


def named_value(unit: Any, spec: str = "", /) -> str:
    """Format NamedValue (Var::name=value) pairs with recursive child support"""
    active_gate: FormatGate = _find_format_gate(unit)
    parsed: FormatSpec = active_gate(spec)
    val_str: str = childspec(unit.value, parsed)
    sep: str = _find_sep_string(unit, "=")
    body: str = f"{unit.name}{sep}{val_str}"
    base_frame: FormatFrame | None = getattr(unit, "format_frame", None)
    frame: FormatFrame = parsed.resolve_frame(base_frame)
    return frame_body(unit, body, frame=frame, multiline=parsed.newline)


def explain(unit: Any, spec: str = "", /) -> str:
    """Format ExplainedTuple or duck-typed explanation units"""
    active_gate: FormatGate = _find_format_gate(unit, EXPLAIN_GATE)
    parsed: FormatSpec = active_gate(spec)
    body: str = explain_body(unit, parsed)
    base_frame: FormatFrame | None = getattr(unit, "format_frame", None)
    frame: FormatFrame = parsed.resolve_frame(base_frame)
    return frame_body(unit, body, frame=frame, multiline=parsed.newline)


def line_collapse(text: str, *, multiline: bool, sep: str = " | ") -> str:
    """Collapse multiline text into a single line unless multiline (:n) is set"""
    return text if multiline or "\n" not in text else sep.join(_lines(text))


def explain_body(unit: Any, spec: FormatSpec, /) -> str:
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


class FlagStr(str):
    """Support set-algebraic flag composition for string primitives"""

    __slots__ = ("doc",)
    doc: str

    def __new__(cls, value: str, doc: str = "", /) -> Self:
        clean: str = "".join(dict.fromkeys(value))
        obj: Self = super().__new__(cls, clean)
        obj.doc = doc
        return obj

    def __or__(self, other: object) -> FlagStr:
        return (
            NotImplemented
            if isinstance(other, StrEnum) or not isinstance(other, str)
            else FlagStr(f"{self}{other}")
        )

    def __ror__(self, other: object) -> FlagStr:
        return (
            NotImplemented
            if not isinstance(other, str)
            else FlagStr(f"{other}{self}")
        )


class SpecParts(NamedTuple):
    """Split format spec into Partitions and provide Utils"""

    front: str
    sep: str
    rest: str

    @property
    def flags(self) -> frozenset[str]:
        """Provide before-split Part"""
        return frozenset(self.front)

    @property
    def remaining(self) -> str | None:
        """Provide after-split Part if separated correctly"""
        return self.rest if self.has_sep else None

    @classmethod
    def split(cls, format_spec: str, separator: str = ";", /) -> SpecParts:
        """Partition SpecString to Front::Sep::Rest"""
        return (
            cls("", "", "")
            if not isinstance(format_spec, str)
            else cls(*format_spec.partition(separator))
        )

    @property
    def has_sep(self) -> bool:
        return bool(self.sep)

    @property
    def is_valid(self) -> bool:
        return bool(self.front or (self.has_sep and self.rest))

    def matches(
        self,
        allowed: frozenset[str],
        /,
        *,
        allow_sep: bool = True,
        allow_empty: bool = False,
    ) -> bool:
        """Check if parsed spec conforms to gate rules (non-empty by default)"""
        return (
            (self.is_valid or (allow_empty and not self.has_sep))
            and (not self.has_sep or allow_sep)
            and self.flags <= allowed
        )


class StrFlag(StrEnum):
    """
    Standardized Single- and Multi-Character Format Flags across the Library

    - Carry the flags and documentation built from single-line declarations
    - Support order-independent | composition in the class body and at runtime
    """

    doc: str

    def __new__(cls, value: str, doc: str = "") -> Self:
        clean: str = "".join(dict.fromkeys(value))
        member: Self = str.__new__(cls, clean)
        member._value_ = clean
        resolved_doc: str = doc or getattr(value, "doc", "")
        member.doc = resolved_doc
        return member

    ZERO = FlagStr("", "default formatting")
    BARE = FlagStr("b", "bare/unboxed output ")
    CLASS = FlagStr("c", "clsname in front")
    EXTEND = FlagStr("e", "explain domain context")
    ICON = FlagStr("i", "icon at start of box")
    NEWLINE = FlagStr("n", "newline-separated layout")
    # NEXT: m:module apply ModulePath similar to colorize.module
    QUIET = FlagStr("q", "quiet summary representation")
    TITLE = FlagStr("t", "title or primary label only")
    VERBOSE = FlagStr("v", "verbose structural output ")

    # Compositions
    BI = BARE | ICON, "icon badge prefix ('icon body') without box"
    VN = VERBOSE | NEWLINE, "recursive multiline verbose expansion"
    BQ = BARE | QUIET, "quiet bare child representation"

    @classmethod
    @cache
    def _canonical_map(cls) -> dict[frozenset[str], Self]:
        return {frozenset(flag.value): flag for flag in cls}

    @classmethod
    def _missing_(cls, value: object) -> Self | None:
        return (
            cls._canonical_map().get(frozenset(value))
            if isinstance(value, str)
            else None
        )

    @classmethod
    def or_(cls, left: str, right: str, /) -> Self | FlagStr:
        """Define the Logic for A | B or B | A"""
        chars: frozenset[str] = frozenset(f"{left}{right}")
        return (
            FlagStr("".join(sorted(chars)))
            if (member := cls._canonical_map().get(chars)) is None
            else member
        )

    def __or__(self, other: object) -> Self | FlagStr:
        return (
            NotImplemented
            if not isinstance(other, str)
            else self.or_(self, other)
        )

    def __ror__(self, other: object) -> Self | FlagStr:
        return (
            NotImplemented
            if not isinstance(other, str)
            else self.or_(other, self)
        )

    @classmethod
    def atomic_flags(cls) -> frozenset[str]:
        """Provide all single-character atomic flags"""
        return frozenset(flag.value for flag in cls if len(flag.value) == 1)

    @classmethod
    def reference(cls) -> dict[str, str]:
        """Provide introspectable flag documentation directly from the enum."""
        return {flag.value: flag.doc for flag in cls if flag.doc} | {
            ";": "custom separator suffix, e.g. f'{obj:b; | }'"
        }


class FormatFrame(StrEnum):
    """
    Envelope Modes for Formatted Objects

    - BOX   -> ClassName[icon | body]
    - ICON  -> [icon | body]
    - BADGE -> icon body
    - BARE  -> body
    """

    BOX = auto()
    ICON = auto()
    BADGE = auto()
    BARE = auto()

    @classmethod
    def default_rules(cls) -> tuple[FrameRule, ...]:
        return DEFAULT_FRAME_RULES


def _if_none[T](backup: T, main: T | None, /) -> T:
    return backup if main is None else main


DEFAULT_FRAME_RULES: tuple[FrameRule, ...] = (
    (StrFlag.CLASS, FormatFrame.BOX),
    (StrFlag.BI, FormatFrame.BADGE),
    (StrFlag.BARE, FormatFrame.BARE),
    (StrFlag.ICON, FormatFrame.ICON),
)

#  LINE: -- FormatGate(frozenset) Entry Gate -- -- - -- -- - -- -- - -- --


class FormatGate(frozenset[str]):
    """
    Smart Gate with Validation and Parsing for FormatSpecs

    - Hold atomic single-char flags as frozenset[str] subclasses
    - Cache callable (`gate(spec) -> FormatSpec`) with O(1) memoization
    - Preserve hash/equality invariants by comparing full gate identity

    """

    __slots__ = (
        "default_frame",
        "frame_rules",
        "allow_sep",
        "lookalikes",
        "_identity_key",
    )

    default_frame: FormatFrame
    frame_rules: tuple[FrameRule, ...]
    allow_sep: bool
    lookalikes: frozenset[str]
    _identity_key: tuple[Any, ...]

    def __new__(
        cls,
        valid: frozenset[str] | str | None = None,
        /,
        *,
        exclude: frozenset[str] | str = "",
        default_frame: FormatFrame = FormatFrame.BOX,
        frame_rules: tuple[FrameRule, ...] = DEFAULT_FRAME_RULES,
        allow_sep: bool = True,
        lookalikes: frozenset[str] = _CONVERSION_LOOKALIKES,
    ) -> Self:
        _valid = StrFlag.atomic_flags() if valid is None else valid
        allowed: frozenset[str] = frozenset(_valid) - frozenset(exclude)
        unit: Self = super().__new__(cls, allowed)
        unit.default_frame = default_frame
        unit.frame_rules = tuple(frame_rules)
        unit.allow_sep = allow_sep
        unit.lookalikes = frozenset(lookalikes)
        unit._identity_key = (
            allowed,
            default_frame,
            unit.frame_rules,
            allow_sep,
            unit.lookalikes,
        )
        return unit

    def __hash__(self) -> int:
        return hash(self._identity_key)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FormatGate):
            return (
                False if isinstance(other, (set, frozenset)) else NotImplemented
            )
        return self._identity_key == other._identity_key

    def __ne__(self, other: object) -> bool:
        if not isinstance(other, FormatGate):
            return (
                True if isinstance(other, (set, frozenset)) else NotImplemented
            )
        return self._identity_key != other._identity_key

    def __call__(self, spec: str = "", /) -> FormatSpec:
        """Memoize Specs for this Gate's validation and framing rules"""
        if type(spec) is not str:
            if isinstance(spec, FormatSpec) and spec.gate == self:
                return spec
            spec = str(spec)
        return _parse_and_cache_gate_specs(self, spec)

    def accepts(self, spec: str, /, *, allow_empty: bool = False) -> bool:
        """
        Check if the Spec can apply formatting under the rules of this Gate

        - Safe for hybrids like IntFlag where ':b' or ':x' are reserved
        """
        return isinstance(spec, str) and SpecParts.split(spec).matches(
            self, allow_sep=self.allow_sep, allow_empty=allow_empty
        )

    def derive(
        self,
        *,
        include: frozenset[str] | str = "",
        exclude: frozenset[str] | str = "",
        default_frame: FormatFrame | None = None,
        frame_rules: tuple[FrameRule, ...] | None = None,
        allow_sep: bool | None = None,
        lookalikes: frozenset[str] | str | None = None,
    ) -> Self:
        """Create independent child FormatGate derived from this gate"""
        return type(self)(
            (frozenset(self) | frozenset(include)) - frozenset(exclude),
            default_frame=_if_none(self.default_frame, default_frame),
            frame_rules=_if_none(self.frame_rules, frame_rules),
            allow_sep=_if_none(self.allow_sep, allow_sep),
            lookalikes=self.lookalikes
            if lookalikes is None
            else frozenset(lookalikes),
        )


@lru_cache(maxsize=256)
def _parse_and_cache_gate_specs(gate: FormatGate, spec: str, /) -> FormatSpec:
    """Ensure cache is bound to instance not to cls"""

    parts: SpecParts = SpecParts.split(spec)
    if parts.has_sep and not gate.allow_sep:
        raise ValueError(f"Separator {parts.sep!r} not allowed by {gate!r}")

    if unknown := parts.flags - gate:
        if bad_convervion := unknown & gate.lookalikes:
            _ch = next(iter(sorted(bad_convervion)))
            raise ValueError(
                f"Invalid Flag: {_ch!r} (use '!{_ch}' conversion instead)"
            )
        raise ValueError(f"Unknown Flags: {''.join(sorted(unknown))!r}")

    return FormatSpec.build(
        raw=spec, flags=parts.flags, sep=parts.remaining, gate=gate
    )


#  LINE: -- Standard Pre-Configured Gates -- -- - -- -- - -- -- - -- --

FORMAT_GATE: FormatGate = FormatGate()
EXPLAIN_GATE: FormatGate = FORMAT_GATE.derive(
    exclude="cq", default_frame=FormatFrame.BARE
)
INT_FLAG_GATE: FormatGate = EXPLAIN_GATE.derive(exclude="b")

#  LINE: -- FormatSpec(str) Value Object -- -- - -- -- - -- -- - -- --


class FormatSpec(str):
    """
    Parsed, immutable format specification string.

    - Inherit from str to be passed directly into f"{child:{spec.child}}".
    - Overload __contains__ for order-independent flag & compound-flag checks:
    - 'StrFlag.BI in spec' or 'bi' in spec -> True if 'b' and 'i' are active
    - Support flag algebra (`&`, `|`, `-`) to return new cached FormatSpec unit

    """

    __slots__ = ("flags", "sep", "gate")

    flags: frozenset[str]
    sep: str | None
    gate: FormatGate

    def __new__(
        cls, spec: str = "", /, *, gate: FormatGate = FORMAT_GATE
    ) -> FormatSpec:
        return gate(spec)

    @classmethod
    def build(
        cls,
        raw: str,
        flags: frozenset[str],
        sep: str | None,
        gate: FormatGate,
    ) -> FormatSpec:
        unit: FormatSpec = super().__new__(cls, raw)
        unit.flags = flags
        unit.sep = sep
        unit.gate = gate
        return unit

    def __reduce__(self) -> tuple[Any, ...]:
        return (self.gate, (f"{self}",))

    def __repr__(self) -> str:
        return f"{type(self).__name__}['{self}' frame={self.frame.value!r}]"

    def __and__(self, keep: str | frozenset[str]) -> FormatSpec:
        """Project spec onto a subset of flags (drop custom separator)"""
        _order = keep if isinstance(keep, str) else sorted(keep)
        _target_gate = keep if isinstance(keep, FormatGate) else self.gate
        return _target_gate(
            "".join(ch for ch in dict.fromkeys(_order) if ch in self.flags)
        )

    def __or__(self, add: str | frozenset[str]) -> FormatSpec:
        """Return FormatSpec with additional flags enabled"""
        _extra = add if isinstance(add, str) else sorted(add)
        merged: str = "".join(dict.fromkeys((*self._front, *_extra)))
        return self.gate(f"{merged}{self._may_sep}")

    def __ror__(self, add: str | frozenset[str]) -> FormatSpec:
        return self.__or__(add)

    def __sub__(self, drop_flags: str | frozenset[str]) -> FormatSpec:
        """Return FormatSpec with specified flags removed"""
        dropped: set[str] = set(drop_flags)
        remaining: str = "".join(ch for ch in self._front if ch not in dropped)
        return self.gate(f"{remaining}{self._may_sep}")

    def __contains__(self, flag_query: object) -> bool:
        """Check if all characters in the non-empty flag query are active"""
        return (
            isinstance(flag_query, str)
            and bool(flag_query)
            and set(flag_query).issubset(self.flags)
        )

    def any(self, *flag_queries: str) -> bool:
        """Is Any of the given flag chars or combinations Active?"""
        return any(flag in self for flag in flag_queries)

    def join_sep(self, default: str = ", ", /) -> str:
        """Resolve Item Separator: ';sep' >  multiline > default"""
        return (
            self.sep
            if self.sep is not None
            else ("\n" if StrFlag.NEWLINE in self else default)
        )

    def resolve_frame(self, default: FormatFrame | None = None) -> FormatFrame:
        """Resolve active FormatFrame via gate frame_rules"""
        for trigger, frame in self.gate.frame_rules:
            if trigger in self:
                return frame
        return default if default is not None else self.gate.default_frame

    @property
    def _front(self) -> str:
        return self.partition(";")[0] if self.sep is not None else f"{self}"

    @property
    def _may_sep(self) -> str:
        return f";{self.sep}" if self.sep is not None else ""

    @property
    def frame(self) -> FormatFrame:
        """Active framing mode using the gate's default frame"""
        return self.resolve_frame()

    @property
    def child(self) -> FormatSpec:
        """
        Propagate spec to nested children using flag algebra:

          - ':v' / ':vn' -> keep 'v' and optional 'n' (`self & "vn"`)
          - otherwise    -> force 'b' and keep optional 'q' (`(self & "q") | "b"`)
        """
        if StrFlag.VERBOSE in self:
            return self & StrFlag.VN
        base: FormatSpec = self & StrFlag.QUIET
        return base | StrFlag.BARE if StrFlag.BARE in self.gate else base

    @property
    def zero(self) -> bool:
        return not self.flags

    @property
    def bare(self) -> bool:
        return StrFlag.BARE in self

    @property
    def cls(self) -> bool:
        return StrFlag.CLASS in self

    @property
    def extend(self) -> bool:
        return StrFlag.EXTEND in self

    @property
    def icon(self) -> bool:
        return StrFlag.ICON in self

    @property
    def newline(self) -> bool:
        return StrFlag.NEWLINE in self

    @property
    def quiet(self) -> bool:
        return StrFlag.QUIET in self

    @property
    def title(self) -> bool:  # ty:ignore
        return StrFlag.TITLE in self

    @property
    def verbose(self) -> bool:
        return StrFlag.VERBOSE in self

    def __getattr__(self, name: str) -> bool:
        """
        Attribute access for compound or future StrFlag members by lowercase name:

        - spec.bi, spec.vn, spec.bq
        """
        if (member := StrFlag.__members__.get(name.upper())) is None:
            raise AttributeError(f"{self!r} object has no attribute {name!r}")
        return (
            not self.flags if member is StrFlag.ZERO else member.value in self
        )


#  LINE: -- helper -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _indent(line: str) -> str:
    return f"  {line}" if line else ""


def _lines(text: str) -> Iterator[str]:
    for line in text.splitlines():
        if line.strip():
            yield line


def _indent_lines(text: str) -> Iterator[str]:
    for line in _lines(text):
        yield _indent(line)


def _find_format_gate(
    target: object, default: FormatGate = FORMAT_GATE, /
) -> FormatGate:
    gate: Any = getattr(target, "format_gate", default)
    return gate if isinstance(gate, FormatGate) else default


def _find_icon_string(target: object, /) -> str:
    return icon if isinstance(icon := getattr(target, "icon", ""), str) else ""


def _find_sep_string(target: object, default: str = ", ", /) -> str:
    return (
        sep
        if isinstance(sep := getattr(target, "sep", default), str)
        else default
    )


#  LINE: -- Mixin & Class Decorator -- -- - -- -- - -- -- - -- -- - -- --


class FormatMixin(FormatBase):
    """Shared __format__ Mixin: subclasses implemente joins() or format_body()"""

    __slots__ = ()

    icon: Any = "◈"
    sep: Any = ", "
    format_gate: ClassVar[FormatGate] = FORMAT_GATE
    format_frame: ClassVar[FormatFrame | None] = None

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
    gate: FormatGate = FORMAT_GATE,
    frame: FormatFrame | None = None,
    str_spec: str | None = "",
    repr_spec: str | None = None,
) -> Callable[[C], C]: ...


def fmt[C: type](
    cls: C | None = None,
    /,
    *,
    icon: str | None = None,
    sep: str | None = None,
    gate: FormatGate = FORMAT_GATE,
    frame: FormatFrame | None = None,
    str_spec: str | None = "",
    repr_spec: str | None = None,
) -> C | Callable[[C], C]:
    """Attach universal __format__ to class without altering its MRO"""

    def inject(target: C) -> C:
        ns = vars(target)
        try:  # NOTE: installed after some fails for Enums on _is_formattable_
            target._is_formattable_ = True  # ty:ignore CHECK:
        except Exception as error:  # IDEA: make entire pipeline here more safe?
            from loguru import logger

            logger.error(
                f"Failed to inject: target._is_formattable_ for {type(target)}::{target!r}, {error=}"
            )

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
