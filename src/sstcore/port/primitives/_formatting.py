"""
Generalize Composable Formatting Mini-Language

                     DependencyLevel.sstcore.port.primitives[0.1:1]
"""

__all__: list[str] = [
    "StrFlag",
    "FormatFrame",
    "FormatSpec",
    "FormatGate",
    "STD_GATE",
    "EXPLAIN_GATE",
    "INTFLAG_GATE",
]

from enum import Enum, EnumType, StrEnum, _EnumDict, nonmember
from functools import lru_cache
from typing import Any, NamedTuple, Self, TypeGuard, reveal_type

_CONVERSION_LOOKALIKES: frozenset[str] = frozenset("ars")

type FrameRule = tuple[str, FormatFrame]

#  LINE: -- Composable Flag Enum -- -- - -- -- - -- -- - -- -- - -- --


class FlagStr(str):
    """Support set-algebraic flag composition for string primitives"""

    __slots__ = ("doc",)
    doc: str

    def __new__(cls, value: str, doc: str = "", /) -> Self:
        clean: str = "".join(dict.fromkeys(value))
        obj: Self = super().__new__(cls, clean)
        obj.doc = doc
        return obj

    def __or__(self, other: str) -> FlagStr:
        return FlagStr(f"{self}{other}")

    def __ror__(self, other: str) -> FlagStr:
        return FlagStr(f"{other}{self}")


class SpecParts(NamedTuple):
    """Combine Simple Spec Split with Utils"""

    front: str
    sep: str
    rest: str

    @property
    def has_sep(self) -> bool:
        return bool(self.sep)

    @property
    def is_valid(self) -> bool:
        """Is there 1 leading part or front +  separator and remaining?"""
        return bool(self.front or (self.has_sep and self.rest))

    @property
    def flags(self) -> frozenset[str]:
        """Provide frozen before-split Set"""
        return frozenset(self.front)

    @property
    def remaining(self) -> str | None:
        """Provide after-split Part if separated correctly"""
        return self.rest if self.has_sep else None

    @classmethod
    def split(cls, spec: str, sep: str = ";", /) -> SpecParts:
        """Partition SpecString to Front::Sep::Rest"""
        return cls(*spec.partition(sep))  # CHECK: maybe some protection?


class StrFlagMeta(EnumType):
    """Metaclass enabling `BI = BARE | ICON` inside the StrEnum class body."""

    @classmethod
    def __prepare__(
        metacls,  # noqa:N804
        cls: str,
        bases: tuple[type, ...],
        **kwds: Any,
    ) -> _EnumDict:
        # TODO: __doc__
        _ = metacls
        enum_dict: _EnumDict = super().__prepare__(cls, bases, **kwds)
        enum_dict.__class__ = StrFlagEnumDict
        return enum_dict


class StrFlagEnumDict(_EnumDict):
    """Convert (format_spec, doc) into FlagStr during Enum class body setup"""

    def __setitem__(self, key: str, value: Any) -> None:
        # TODO: __doc__
        if _is_public_not_calling_or_method(key, value):
            if _is_string_but_not_flag_string(value):
                value = FlagStr(value)
            elif _is_double_str_tuple(value):
                value = FlagStr(value[0], value[1])
        super().__setitem__(key, value)

    def ___setitem__(self, key: str, value: Any) -> None:
        # TODO: __doc__
        super().__setitem__(
            key,
            FlagStr(value)
            if _is_public_not_calling_or_method(key, value)  # CHECK:
            and _is_string_but_not_flag_string(value)
            else FlagStr(value[0], value[1])
            if _is_public_not_calling_or_method(key, value)  # CHECK:
            and _is_double_str_tuple(value)
            else value,
        )


def _is_double_str_tuple(value: object) -> TypeGuard[tuple[str, str]]:
    return (
        isinstance(value, tuple)
        and len(value) == 2
        and isinstance(value[0], str)
        and isinstance(value[1], str)
    )


def _is_string_but_not_flag_string(value: object) -> bool:
    return isinstance(value, str) and not isinstance(value, FlagStr)


def _is_public_not_calling_or_method(key: str, value: object) -> bool:
    return (
        not key.startswith("_")
        and not callable(value)
        and not isinstance(value, (classmethod, staticmethod, property))
    )


class StrFlag(StrEnum, metaclass=StrFlagMeta):
    """
    Standardized Single- and Multi-Character Format Flags across sstcore.

    Single-line declaration includes both the flag character(s) and documentation.
    Supports bitwise-style `|` composition both inside the class body and at runtime.
    """

    doc: str

    def __new__(cls, value: str, doc: str = "") -> Self:
        clean: str = "".join(dict.fromkeys(value))
        member: Self = str.__new__(cls, clean)
        member._value_ = clean
        resolved_doc: str = doc or getattr(value, "doc", "")
        member.doc = resolved_doc
        return member

    ZERO = "", "default formatting"
    BARE = "b", "bare/unboxed output ('bi' prefixes icon without box)"
    CLASS = "c", "explicit 'ClassName[icon | ...]' wrapper"
    EXTEND = "e", "extended domain context (timestamps, roots, details)"
    ICON = "i", "icon box '[icon | ...]' without class name"
    NEWLINE = "n", "newline-separated layout ('vn' expands recursively)"
    QUIET = "q", "quiet/compact summary representation"
    TITLE = "t", "title or primary label only"
    VERBOSE = "v", "verbose structural output (keep child boxes & reprs)"

    # AI_TASK: I need tests  to confirm the setup below works

    # Compound aliases work natively in the class body!
    BI = BARE | ICON, "icon badge prefix ('icon body') without box"
    VN = VERBOSE | NEWLINE, "recursive multiline verbose expansion"
    BQ = BARE | QUIET, "quiet bare child representation"

    def __or__(self, other: str) -> StrFlag | FlagStr:
        return self._or_locic(self, other)

    @classmethod
    def _or_locic(cls, left: str, right: str, /) -> StrFlag | FlagStr:
        combined: str = "".join(dict.fromkeys(f"{left}{right}"))
        member: Enum | None = cls._value2member_map_.get(combined)
        return member if isinstance(member, StrFlag) else FlagStr(combined)

    def __ror__(self, other: str) -> StrFlag | FlagStr:
        return self._or_locic(other, self)

    @classmethod
    def atomic_flags(cls) -> frozenset[str]:
        """Provide all single-character atomic flags"""
        return frozenset(flag.value for flag in cls if len(flag.value) == 1)

    @classmethod
    def reference(cls) -> dict[str, str]:
        """Provide introspectable flag documentation directly from the enum."""
        docs: dict[str, str] = {
            flag.value: flag.doc for flag in cls if flag.doc
        }
        docs[";"] = "custom separator suffix, e.g. f'{obj:b; | }'"
        return docs


class FormatFrame(StrEnum):
    """Envelope / Wrapper Modes for Formatted Objects."""

    BOX = "box"  # ClassName[icon | body]
    ICON = "icon"  # [icon | body]
    BADGE = "badge"  # icon body
    BARE = "bare"  # body

    DEFAULT_RULES = nonmember(
        (
            (StrFlag.CLASS, BOX),
            (StrFlag.BI, BADGE),
            (StrFlag.BARE, BARE),
            (StrFlag.ICON, ICON),
        )
    )

    @classmethod
    def default_rules(cls) -> tuple[FrameRule, ...]:
        return (
            (StrFlag.CLASS, cls.BOX),
            (StrFlag.BI, cls.BADGE),
            (StrFlag.BARE, cls.BARE),
            (StrFlag.ICON, cls.ICON),
        )


reveal_type(FormatFrame.DEFAULT_RULES)
reveal_type(FormatFrame.default_rules())


#  LINE: -- FormatGate(frozenset) Entry Gate -- -- - -- -- - -- -- - -- --


class FormatGate(frozenset[str]):
    """
    Smart validation and parsing gate for format specification strings

    - Subclass frozenset[str] and hold allowed atomic single-char flags
    - Callable (gate(spec) -> FormatSpec) with `O(1)` memoization
    - Avoid frozenset subclass hash/equality trap by
      including gate config in __hash__ and __eq__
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
        valid,  # FIX:
        # valid: frozenset[str] | str = StrFlag.atomic_flags(),
        /,
        *,
        exclude: frozenset[str] | str = "",
        default_frame: FormatFrame = FormatFrame.BOX,
        frame_rules: tuple[FrameRule, ...] = FormatFrame.DEFAULT_RULES,  # FIX:
        allow_sep: bool = True,
        lookalikes: frozenset[str] = _CONVERSION_LOOKALIKES,
    ) -> Self:
        allowed: frozenset[str] = frozenset(valid) - frozenset(exclude)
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
        return (
            self._identity_key == other._identity_key
            if isinstance(other, FormatGate)
            else super().__eq__(other)
        )

    def derive(
        self,
        *,
        include: frozenset[str] | str = "",
        exclude: frozenset[str] | str = "",
        default_frame: FormatFrame | None = None,
        frame_rules: tuple[FrameRule, ...] | None = None,
        allow_sep: bool | None = None,
    ) -> Self:
        """Create ChildGate that is independent of the ParentGate"""
        return type(self)(
            (frozenset(self) | frozenset(include)) - frozenset(exclude),
            default_frame=default_frame or self.default_frame,
            frame_rules=frame_rules
            if frame_rules is not None
            else self.frame_rules,
            allow_sep=self.allow_sep if allow_sep is None else allow_sep,
            lookalikes=self.lookalikes,
        )

    def accepts(self, spec: str, /) -> bool:
        """
        Check if the Spec can apply formatting under the rules of this Gate

        - Safe for hybrids like IntFlag where ':b' or ':x' are reserved
        """
        return (
            (parts := SpecParts.split(spec)).is_valid
            and (not parts.has_sep or self.allow_sep)
            and parts.flags.issubset(super().__iter__())
        )

    def __call__(self, spec: str = "", /) -> FormatSpec:
        """Validate and parse a format spec string into a cached FormatSpec"""
        return (
            spec
            if isinstance(spec, FormatSpec) and spec.gate == self
            else self.parse(spec)
        )

    def parse(self, spec: str, /) -> FormatSpec:
        """Memoize Specs for this Gate's validation and framing rules"""
        return _cached_spec_parse(self, f"{spec}")  # CHECK:  cast here?


@lru_cache(maxsize=256)
def _cached_spec_parse(gate: FormatGate, spec: str, /) -> FormatSpec:
    """Ensure cache is bound to instance not to cls"""

    parts: SpecParts = SpecParts.split(spec)
    if parts.has_sep and not gate.allow_sep:
        raise ValueError(f"Separator {parts.sep!r} not allowed by {gate!r}")

    if unknown := parts.flags - gate:
        if bad_convervion := unknown & gate.lookalikes:
            _ch = next(iter(sorted(bad_convervion)))
            raise ValueError(f"Invalid Flag: {_ch!r} ( 󰉃 {gate.lookalikes})")
        raise ValueError(f"Unknown Flags: {''.join(sorted(unknown))!r}")

    return FormatSpec._build(
        raw=spec, flags=parts.flags, sep=parts.remaining, gate=gate
    )


#  LINE: -- Standard Pre-Configured Gates -- -- - -- -- - -- -- - -- --

STD_GATE: FormatGate = FormatGate()
EXPLAIN_GATE: FormatGate = STD_GATE.derive(exclude="cq")
INTFLAG_GATE: FormatGate = EXPLAIN_GATE.derive(exclude="b")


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
    sep: str | None  # CHECK: why None? why not ""?
    gate: FormatGate

    def __new__(
        cls, spec: str = "", /, *, gate: FormatGate = STD_GATE
    ) -> FormatSpec:  # CHECK: helpful for FormatGate.parse and _cached_spec_parse, but proper?
        return gate.parse(spec)

    @classmethod
    def _build(
        cls, raw: str, flags: frozenset[str], sep: str | None, gate: FormatGate
    ) -> Self:  # AI: -> FormatSpec: why not?
        unit: Self = super().__new__(cls, raw)
        unit.flags = flags
        unit.sep = sep
        unit.gate = gate
        return unit

    def __contains__(self, flag_query: object) -> bool:
        """Check if one or more flags are ALL active in self.flags"""
        return (
            isinstance(flag_query, str)
            and bool(flag_query)
            and set(flag_query).issubset(self.flags)
        )

    def any(self, *flag_queries: str) -> bool:
        """Is Any of the given flag chars or combinations is active?"""
        return any(flag in self for flag in flag_queries)

    def __and__(self, keep_flags: str | frozenset[str]) -> FormatSpec:
        """Project spec onto a subset of flags (drops custom separator)"""
        kept: str = "".join(char for char in keep_flags if char in self.flags)
        return self.gate.parse(kept)

    def __or__(self, add_flags: str | frozenset[str]) -> FormatSpec:
        """Return FormatSpec with additional flags enabled"""
        merged: str = "".join(dict.fromkeys((*self.flags, *add_flags)))
        return self.gate.parse(f"{merged}{self._may_sep}")

    @property
    def _may_sep(self) -> str:
        return f";{self.sep}" if self.sep is not None else ""

    def __sub__(self, drop_flags: str | frozenset[str]) -> FormatSpec:
        """Return FormatSpec with specified flags removed"""
        remaining: str = "".join(
            char for char in self.flags if char not in set(drop_flags)
        )
        return self.gate.parse(f"{remaining}{self._may_sep}")

    def resolve_frame(self, default: FormatFrame | None = None) -> FormatFrame:
        """Resolve active FormatFrame declaratively via the gate's rule table."""
        for trigger, frame in self.gate.frame_rules:
            if trigger in self:
                return frame
        return default if default is not None else self.gate.default_frame

    @property
    def frame(self) -> FormatFrame:
        """Active framing mode using the gate's default frame"""
        return self.resolve_frame()

    @property
    def child(self) -> FormatSpec:
        """
        Propagate spec to nested children using pure flag algebra:

          - ':v' / ':vn' -> keep 'v' and optional 'n' (`self & "vn"`)
          - otherwise    -> force 'b' and keep optional 'q' (`(self & "q") | "b"`)
        """
        return (
            self & StrFlag.VN
            if StrFlag.VERBOSE in self
            else (self & StrFlag.QUIET) | StrFlag.BARE
        )

    def join_sep(self, default: str = ", ") -> str:
        """Resolve Item Separator: ';sep' >  multiline > default"""
        return (
            self.sep
            if self.sep is not None
            else ("\n" if StrFlag.NEWLINE in self else default)
        )

    def __repr__(self) -> str:
        return f"{type(self).__name__}['{self}' frame={self.frame.value!r}]"

    def __getattr__(self, name: str) -> bool:
        """
        Zero-boilerplate attribute access for every StrFlag member by lowercase name:

        `spec.bare`, `spec.icon`, `spec.verbose`, `spec.newline`, `spec.bi`, etc.
        """
        if (member := StrFlag.__members__.get(name.upper())) is None:
            raise AttributeError(f"{self!r} has no attribute {name!r}")
        return member.value in self
