"""
Prepare the parsing?

...
"""

__all__: list[str] = [
    "SpecParts",
    "FlagStr",
    "StrFlag",
    "FormatFrame",
    "FrameRule",
    "DEFAULT_FRAME_RULES",
]


from enum import StrEnum, auto
from functools import cache
from typing import NamedTuple, Self

type FrameRule = tuple[str, FormatFrame]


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
    # TODO: m:module apply ModulePath similar to colorize.module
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


DEFAULT_FRAME_RULES: tuple[FrameRule, ...] = (
    (StrFlag.CLASS, FormatFrame.BOX),
    (StrFlag.BI, FormatFrame.BADGE),
    (StrFlag.BARE, FormatFrame.BARE),
    (StrFlag.ICON, FormatFrame.ICON),
)
