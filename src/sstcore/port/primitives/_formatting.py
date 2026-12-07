"""
Generalize Composable Formatting Mini-Language

                     DependencyLevel.sstcore.port.primitives[0.1:0]
"""

__all__: list[str] = [
    "FlagStr",
    "SpecParts",
    "StrFlag",
    "FormatFrame",
    "DEFAULT_FRAME_RULES",
    "FormatSpec",
    "FormatGate",
    "FORMAT_GATE",
    "EXPLAIN_GATE",
    "INT_FLAG_GATE",
]

from enum import StrEnum, auto
from functools import cache, lru_cache
from typing import Any, NamedTuple, Self

_CONVERSION_LOOKALIKES: frozenset[str] = frozenset("ars")

type FrameRule = tuple[str, FormatFrame]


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


def _if_none[T](backup: T, main: T | None, /) -> T:
    return backup if main is None else main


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
        return _parse_and_cache_specs_for_gate(self, spec)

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
def _parse_and_cache_specs_for_gate(
    gate: FormatGate, spec: str, /
) -> FormatSpec:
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

    def join_sep(self, default: str = ", ") -> str:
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
