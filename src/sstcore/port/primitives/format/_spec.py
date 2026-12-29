"""
Prepare the Frame, Gate and Spec

            DependencyLevel.sstcore.port.primitives.format[0.1.0:2]
"""

__all__: list[str] = [
    "FormatSpec",
    "FormatGate",
    # presets
    "FORMAT_GATE",
    "EXPLAIN_GATE",
    "INT_FLAG_GATE",
]


from collections.abc import Callable
from functools import lru_cache
from typing import Any, Self
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ...empty import MayNot
from . import _define, _flag
from ._define import Flags, FormatFrame, FrameRule
from ._flag import SpecParts, StrFlag

_LOOKALIKES: frozenset[str] = frozenset("ars")


class GateParam(TypedDict, total=False, closed=True):  # MOVE: _define
    default_frame: FormatFrame
    frame_rules: tuple[FrameRule, ...]
    allow_sep: bool
    lookalikes: frozenset[str]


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
        cls, valid: Flags = "", /, *, exclude: Flags = "", **tkw: _U[GateParam]
    ) -> Self:
        base: Flags = valid or StrFlag.atomic_flags()
        allowed: frozenset[str] = frozenset(base) - frozenset(exclude)
        unit: Self = super().__new__(cls, allowed)
        unit.default_frame = (
            frame := tkw.get("default_frame", FormatFrame.BOX)
        )
        unit.frame_rules = (
            rules := tuple(tkw.get("frame_rules", _flag.DEFAULT_FRAME_RULES))
        )
        unit.allow_sep = (allow_sep := tkw.get("allow_sep", True))
        unit.lookalikes = (
            lookalikes := frozenset(tkw.get("lookalikes", _LOOKALIKES))
        )
        unit._identity_key = (allowed, frame, rules, allow_sep, lookalikes)
        return unit

    def __call__(self, spec: str = "", /) -> FormatSpec:
        """Memoize Specs for this Gate's validation and framing rules"""
        if type(spec) is not str:
            if isinstance(spec, FormatSpec) and spec.gate == self:
                return spec
            spec = str(spec)
        return _parse_and_cache_gate_specs(self, spec)

    def __eq__(self, other: object) -> bool:
        return (
            self._identity_key == other._identity_key
            if isinstance(other, FormatGate)
            else (
                False if isinstance(other, (set, frozenset)) else NotImplemented
            )
        )

    def __ne__(self, other: object) -> bool:
        return (
            self._identity_key != other._identity_key
            if isinstance(other, FormatGate)
            else (
                True if isinstance(other, (set, frozenset)) else NotImplemented
            )
        )

    def __hash__(self) -> int:
        return hash(self._identity_key)

    def derive(
        self, *, include: Flags = "", exclude: Flags = "", **tkw: _U[GateParam]
    ) -> Self:
        """Create independent child FormatGate derived from this gate"""
        return type(self)(
            (frozenset(self) | frozenset(include)) - frozenset(exclude),
            default_frame=tkw.get("default_frame", self.default_frame),
            frame_rules=tkw.get("frame_rules", self.frame_rules),
            allow_sep=tkw.get("allow_sep", self.allow_sep),
            lookalikes=tkw.get("lookalikes", self.lookalikes),
        )

    def accepts(self, spec: str, /, *, allow_empty: bool = False) -> bool:
        """
        Check if the Spec can apply formatting under the rules of this Gate

        - Safe for hybrids like IntFlag where ':b' or ':x' are reserved
        """
        return isinstance(spec, str) and SpecParts.split(spec).matches(
            self, allow_sep=self.allow_sep, allow_empty=allow_empty
        )


@lru_cache(maxsize=256)
def _parse_and_cache_gate_specs(gate: FormatGate, spec: str, /) -> FormatSpec:
    """Ensure cache is bound to instance not to cls"""

    parts: SpecParts = SpecParts.split(spec)
    if parts.has_sep and not gate.allow_sep:
        raise _define.FormatValueError(
            f"Separator {parts.sep!r} not allowed by {gate!r}"
        )

    if unknown := parts.flags - gate:
        if bad_convervion := unknown & gate.lookalikes:
            _ch = next(iter(sorted(bad_convervion)))
            raise _define.FormatValueError(
                f"Invalid Flag: {_ch!r} (use '!{_ch}' conversion instead)"
            )
        raise _define.FormatValueError(
            f"Unknown Flags: {''.join(sorted(unknown))!r}"
        )

    return FormatSpec.build(
        raw=spec, flags=parts.flags, sep=parts.remaining, gate=gate
    )


FORMAT_GATE: FormatGate = FormatGate()
EXPLAIN_GATE: FormatGate = FORMAT_GATE.derive(
    exclude="cq", default_frame=FormatFrame.BARE
)
INT_FLAG_GATE: FormatGate = EXPLAIN_GATE.derive(exclude="b")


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

    @classmethod
    def dunder(cls, name: str, spec: str, /) -> Callable[..., str]:
        def method(self: Any) -> str:
            return self.__format__(cls(spec))

        method.__name__ = name
        method.__qualname__ = name
        return method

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

    def resolve_frame(
        self, default: MayNot[FormatFrame] = None, /
    ) -> FormatFrame:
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
        return (
            self & StrFlag.VN
            if StrFlag.VERBOSE in self
            else (
                self & StrFlag.QUIET | StrFlag.BARE
                if StrFlag.BARE in self.gate
                else self & StrFlag.QUIET
            )
        )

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
