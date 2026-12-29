"""
Composable PEP 750 T-String Formatting Pipeline

            DependencyLevel.sstcore.port.primitives.format[0.1.0:0]
"""

__all__: list[str] = [
    "Conversion",
    "MetaFlag",
    "TemplatePolicy",
    "TEMPLATE_POLICY",
    "ERROR_POLICY",
    "STRICT_POLICY",
    # transforms
    "revalue",
    "map_template",
    "replace_values",
    "sanitize",
    # rendering & inspection
    "format_interpolation",
    "render_template",
    "inspect_template",
    "inspect_values",
]

from collections.abc import Callable, Iterable
from enum import StrEnum
from string.templatelib import Interpolation, Template
from typing import Any, Literal, Self, ClassVar
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ...empty import _VOID, MayBe

# NEXT: from ...raising import set_template_renderer
from ._apply import addfmt
from ._define import FormatFrame, FormatValueError, is_formattable
from ._fmt import (
    clsname,
    indented,
    modulename,
    objname,
    params,
    qualname,
    stringed,
)
from ._func import render_format_spec
from ._spec import FORMAT_GATE, FormatGate, FormatSpec

type ConversionLiteral = Literal["a", "r", "s"] | None


class Conversion(StrEnum):
    """PEP 750 Explicit Conversions (applied to raw values before formatting)."""

    STR = "s"
    REPR = "r"
    ASCII = "a"

    def apply(self, target: object, /) -> str:
        match self:
            case Conversion.STR:
                return str(target)
            case Conversion.REPR:
                return repr(target)
            case Conversion.ASCII:
                return ascii(target)


class MetaFlag(StrEnum):
    """
    Collision-free '@'-prefixed format_spec directives for any object.

    Usage in t-strings:
      - t"{fail:@c}"    -> objname ('int', 'MyClass')
      - t"{fail:@t}"    -> typed value ('int(42)', "str('bad')")
      - t"{target:@q}"  -> clean qualname
      - t"{target:@m}"  -> 'module.path:QualName'
      - t"{val:@e}"     -> 'expr=val' (or '@ev' for repr, '@et' for typed)
      - t"{tp:@p}"      -> type parameters
    """

    CLASS = "c"
    TYPED = "t"
    QUAL = "q"
    MODULE = "m"
    EXPR = "e"
    EXPR_VERBOSE = "ev"
    EXPR_TYPED = "et"
    PARAMS = "p"


class PolicyInput(TypedDict, total=False, closed=True):
    gate: FormatGate
    strict: bool
    max_str: int | None


@addfmt(icon="⛭", sep=", ", str_spec="", repr_spec="v")
class TemplatePolicy:
    """Immutable configuration governing how a Template renders to str."""

    __slots__ = ("gate", "strict", "max_str")

    gate: FormatGate
    strict: bool
    max_str: int | None

    def __init__(
        self,
        *,
        gate: FormatGate = FORMAT_GATE,
        strict: bool = False,
        max_str: int | None = None,
    ) -> None:
        self.gate = gate
        self.strict = strict
        self.max_str = max_str

    def __call__(self, template: Template, /) -> str:
        return render_template(template, policy=self)

    def derive(self, **tkw: _U[PolicyInput]) -> Self:
        return type(self)(
            gate=tkw.get("gate", self.gate),
            strict=tkw.get("strict", self.strict),
            max_str=tkw.get("max_str", self.max_str),
        )

    def format_body(self, spec: FormatSpec) -> Iterable[str]:
        yield "strict" if self.strict else "safe"
        if self.max_str is not None:
            yield f"max_str={self.max_str}"
        if spec.verbose:
            yield f"gate={''.join(sorted(self.gate))!r}"


TEMPLATE_POLICY = TemplatePolicy(strict=False, max_str=None)
ERROR_POLICY = TemplatePolicy(strict=False, max_str=240)
STRICT_POLICY = TemplatePolicy(strict=True, max_str=None)


#  LINE: -- Transforms -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def revalue(
    inter: Interpolation,
    value: Any,
    /,
    *,
    expression: MayBe[str] = _VOID,
    conversion: MayBe[ConversionLiteral] = _VOID,
    format_spec: MayBe[str] = _VOID,
) -> Interpolation:
    """Rebuild an Interpolation while preserving its original metadata."""
    return Interpolation(
        value,
        inter.expression if expression is _VOID else expression,
        inter.conversion if conversion is _VOID else conversion,
        inter.format_spec if format_spec is _VOID else format_spec,
    )


def map_template(
    template: Template, fn: Callable[[Interpolation], Interpolation], /
) -> Template:
    """Transform all Interpolations in a Template while preserving static parts."""
    return Template(
        *(
            fn(part) if isinstance(part, Interpolation) else part
            for part in template
        )
    )


def replace_values(template: Template, values: Iterable[Any], /) -> Template:
    """Substitute positional values into a Template (validating exact arity)."""
    paired = dict(zip(template.interpolations, values, strict=True))
    return map_template(template, lambda inter: revalue(inter, paired[inter]))


def sanitize(template: Template, /, *, max_str: int = 120) -> Template:
    """Truncate oversized string values inside a Template without losing metadata."""

    def _clip(inter: Interpolation) -> Interpolation:
        val = inter.value
        if isinstance(val, str) and len(val) > max_str:
            return revalue(inter, _truncate(val, max_str))
        return inter

    return map_template(template, _clip)


#  LINE: -- Rendering -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def _truncate(text: str, limit: int | None, /) -> str:
    if limit is not None and limit > 0 and len(text) > limit:
        return f"{text[: limit - 1]}…"
    return text


def _apply_format_str(
    text: str, spec: str, /, *, policy: TemplatePolicy
) -> str:
    if not spec:
        return _truncate(text, policy.max_str)
    try:
        return _truncate(format(text, spec), policy.max_str)
    except (TypeError, ValueError) as exc:
        if policy.strict:
            raise FormatValueError(
                f"Invalid format spec {spec!r} for {text!r}"
            ) from exc
        return _truncate(text, policy.max_str)


def _apply_meta(
    inter: Interpolation, raw_meta: str, /, *, policy: TemplatePolicy
) -> str:
    flag, _, tail_spec = raw_meta.partition(":")
    val = inter.value
    expr = inter.expression
    prefix = f"{expr}=" if expr else ""

    match flag:
        case MetaFlag.CLASS:
            out = objname(val)
        case MetaFlag.TYPED:
            if isinstance(val, type):
                out = f"type[{params(val)}]"
            else:
                preview = _truncate(repr(val), policy.max_str)
                out = f"{clsname(val)}({preview})"
        case MetaFlag.QUAL:
            out = qualname(val) or objname(val)
        case MetaFlag.MODULE:
            out = f"{modulename(val)}:{qualname(val) or objname(val)}"
        case MetaFlag.EXPR:
            out = f"{prefix}{stringed(val)}"
        case MetaFlag.EXPR_VERBOSE:
            out = f"{prefix}{val!r}"
        case MetaFlag.EXPR_TYPED:
            label = (
                f"{expr}: {clsname(val)} = " if expr else f"{clsname(val)}: "
            )
            out = f"{label}{val!r}"
        case MetaFlag.PARAMS:
            out = params(val)
        case _:
            if policy.strict:
                raise FormatValueError(f"Unknown meta-directive '@{flag}'")
            out = stringed(val)

    return _apply_format_str(out, tail_spec, policy=policy)


def format_interpolation(
    inter: Interpolation, /, *, policy: TemplatePolicy = TEMPLATE_POLICY
) -> str:
    """
    Evaluate a single Interpolation according to conversion, '@'-meta, and FormatGate.

    Resolution order:
      1. '@'-prefixed meta-directives ('@c', '@t', '@q', '@m', '@e', '@p')
      2. Explicit conversion ('!s', '!r', '!a') on raw value -> optional str spec
      3. Empty spec -> Formattable.__format__('') or _fmt.stringed(val)
      4. Formattable unit -> unit.__format__(spec)
      5. Custom type.__format__ (int, float, str, datetime) -> format(val, spec)
      6. FormatGate-accepted spec (':v', ':c', ':n', ':; | ') -> render_format_spec
      7. Fallback -> format(_fmt.stringed(val), spec) (e.g. alignment ':>15' on types)
    """
    val: Any = inter.value
    spec: str = inter.format_spec

    # 1. Meta-directives ('@c', '@t', ...)
    if spec.startswith("@"):
        return _apply_meta(inter, spec[1:], policy=policy)

    # 2. Explicit conversion ('!s', '!r', '!a') applies BEFORE normalization
    if inter.conversion is not None:
        converted = Conversion(inter.conversion).apply(val)
        return _apply_format_str(converted, spec, policy=policy)

    # 3. Fast path for empty format_spec
    if not spec:
        raw = val.__format__("") if is_formattable(val) else stringed(val)
        return _truncate(raw, policy.max_str)

    # 4. Native sstcore Formattable objects
    if is_formattable(val):
        try:
            return _truncate(val.__format__(spec), policy.max_str)
        except (TypeError, ValueError, FormatValueError) as exc:
            if policy.strict:
                raise
            return _truncate(stringed(val), policy.max_str)

    # 5. Builtin / custom __format__ implementations (int, float, str, datetime, ...)
    if type(val).__format__ is not object.__format__:
        try:
            return _truncate(format(val, spec), policy.max_str)
        except TypeError, ValueError:
            if not policy.gate.accepts(spec):
                return _apply_format_str(stringed(val), spec, policy=policy)

    # 6. FormatGate flags & custom separators (works on lists, tuples, types, ...)
    if policy.gate.accepts(spec):
        rendered = render_format_spec(
            val, spec, gate=policy.gate, frame=FormatFrame.BARE
        )
        return _truncate(rendered, policy.max_str)

    # 7. String alignment/width specs on normalized objects (e.g. t"{MyClass:>15}")
    return _apply_format_str(stringed(val), spec, policy=policy)


def render_template(
    template: Template, /, *, policy: TemplatePolicy = TEMPLATE_POLICY
) -> str:
    """Render a PEP 750 Template into a string using the given TemplatePolicy."""
    return "".join(
        format_interpolation(part, policy=policy)
        if isinstance(part, Interpolation)
        else part
        for part in template
    )


#  LINE: -- Inspection -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def inspect_values(values: Iterable[Any], /) -> str:
    """Return a formatted multi-line inspection summary of interpolated values."""
    blocks: list[str] = []
    for idx, val in enumerate(values):
        lines = (
            f"[{idx}] type={clsname(val)}",
            f"norm={stringed(val)!r}",
            f"repr={val!r}",
        )
        blocks.append(" | ".join(lines))
    return "\n".join(blocks)


def inspect_template(
    template: Template, /, *, policy: TemplatePolicy = TEMPLATE_POLICY
) -> str:
    """Return a structured breakdown of all static and interpolated parts."""
    lines: list[str] = [
        f"Template(parts={len(list(template))}, values={len(template.values)})"
    ]
    for part in template:
        if isinstance(part, str):
            lines.append(indented(f"STR  {part!r}"))
        else:
            conv = f"!{part.conversion}" if part.conversion else ""
            spec = f":{part.format_spec}" if part.format_spec else ""
            out = format_interpolation(part, policy=policy)
            lines.append(
                indented(
                    f"EXPR {{{part.expression}{conv}{spec}}} "
                    f"({clsname(part.value)}) -> {out!r}"
                )
            )
    return "\n".join(lines)


# Mount ERROR_POLICY into level-0 SstError automatically on format package load
# NEXT: set_template_renderer(ERROR_POLICY)


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# from string.templatelib import Interpolation, Template

type TemplateRenderer = Callable[[Template], str]


def _bootstrap_render_template(template: Template, /) -> str:
    """Level-0 stdlib fallback before primitives.format registers ERROR_POLICY."""
    parts: list[str] = []
    for item in template:
        if isinstance(item, str):
            parts.append(item)
            continue
        val: Any = item.value
        if item.conversion == "r":
            val = repr(val)
        elif item.conversion == "s":
            val = str(val)
        elif item.conversion == "a":
            val = ascii(val)
        try:
            parts.append(
                format(val, item.format_spec) if item.format_spec else str(val)
            )
        except TypeError, ValueError:
            parts.append(str(val))
    return "".join(parts)


_template_renderer: TemplateRenderer = _bootstrap_render_template


def set_template_renderer(renderer: TemplateRenderer, /) -> None:
    """Upgrade SstError t-string renderer from higher formatting layers."""
    global _template_renderer
    _template_renderer = renderer


class SstError(Exception):
    """The Root of all sst Exceptions"""

    # Opt-in per subclass if raw Template retention is desired for inspection;
    # False by default to keep exceptions picklable and release frame/buffer refs.
    keep_template: ClassVar[bool] = False
    _template: Template | None

    def __init__(self, text: str | Template = "", /, *args, **kwargs) -> None:
        """Render message (str or t-string) and capture extra args/kwargs."""
        if isinstance(text, Template):
            self._template = text if self.keep_template else None
            rendered: str = self._render_template(text)
        else:
            self._template = None
            rendered = text
        self._text: str = rendered
        self._args: tuple[Any, ...] = args
        self._kwargs: dict[str, Any] = kwargs
        super().__init__(rendered) if rendered else super().__init__(*args)

    @classmethod
    def _render_template(cls, template: Template, /) -> str:
        """Subclass hook for domain-specific TemplatePolicy overrides."""
        return _template_renderer(template)

    # ... rest of SstError unchanged ...
