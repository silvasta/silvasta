"""
Template-String (PEP 750) Normalization, Directives, and Rendering

            DependencyLevel.sstcore.port.primitives.format[0.1:0]
"""

__all__: list[str] = [
    "Conversion",
    "RenderedPart",
    "TemplatePolicy",
    "DirectiveFn",
    "NormalizerFn",
    # presets
    "DEFAULT_DIRECTIVES",
    "PLAIN_POLICY",
    "ERROR_POLICY",
    # functions
    "error_normalize",
    "render_template",
    "render_error_template",
    "map_template",
    "replace_values",
    "sanitize_template",
    "extract_context",
    "inspect_template",
]

from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from string.templatelib import Interpolation, Template
from types import MappingProxyType
from typing import Any, Literal, NamedTuple, Self

from . import _define, _fmt
from ._flag import SpecParts

type ConversionCode = Literal["a", "r", "s"] | None
type NormalizerFn = Callable[[Any], str]
type DirectiveFn = Callable[[Any, Interpolation, str | None], str]


class Conversion(StrEnum):
    """PEP 750 interpolation conversion flags (`!s`, `!r`, `!a`, or none)."""

    NONE = ""
    STRING = "s"
    REPR = "r"
    ASCII = "a"

    @classmethod
    def from_raw(cls, code: ConversionCode, /) -> Conversion:
        return cls.NONE if not code else cls(code)

    def apply(self, target: Any, /) -> Any:
        """Apply conversion without prematurely stringifying `NONE`."""
        match self:
            case Conversion.STRING:
                return str(target)
            case Conversion.REPR:
                return repr(target)
            case Conversion.ASCII:
                return ascii(target)
            case Conversion.NONE:
                return target


class RenderedPart(NamedTuple):
    """Single rendered piece of a Template, preserving interpolation provenance."""

    text: str
    interpolation: Interpolation | None = None

    @property
    def is_interpolation(self) -> bool:
        return self.interpolation is not None


#  LINE: -- Normalization & Directives -- -- - -- -- - -- -- - -- --


def _has_default_object_repr(target: object, /) -> bool:
    cls = type(target)
    return cls.__str__ is object.__str__ and cls.__repr__ is object.__repr__


def error_normalize(target: object, /) -> str:
    """
    Smart default value formatter for human-readable error messages:

      - Formattable sstcore objects -> their own __str__ / FormatMixin
      - Classes                     -> qualname / clsname
      - Functions / callables       -> qualname / funcname
      - Plain instances w/o __str__ -> objname (no noisy 0x... addresses)
      - Everything else (scalars, containers, dataclasses...) -> str(target)
    """
    if _define.is_formattable(target):
        return str(target)
    if isinstance(target, type):
        return _fmt.qualname(target) or _fmt.clsname(target)
    if callable(target) and hasattr(target, "__name__"):
        return _fmt.qualname(target) or _fmt.funcname(target)
    if _has_default_object_repr(target):
        return _fmt.objname(target)
    return str(target)


def _clip(text: str, max_len: int, /, *, ellipsis: str = "…") -> str:
    if len(text) <= max_len:
        return text
    if max_len <= len(ellipsis):
        return text[:max_len]
    return text[: max_len - len(ellipsis)] + ellipsis


def _dir_obj(value: Any, _inter: Interpolation, _arg: str | None) -> str:
    return _fmt.objname(value)


def _dir_cls(value: Any, _inter: Interpolation, _arg: str | None) -> str:
    return _fmt.clsname(value)


def _dir_func(value: Any, _inter: Interpolation, _arg: str | None) -> str:
    return _fmt.funcname(value)


def _dir_qual(value: Any, _inter: Interpolation, _arg: str | None) -> str:
    return _fmt.qualname(value) or _fmt.objname(value)


def _dir_mod(value: Any, _inter: Interpolation, _arg: str | None) -> str:
    return _fmt.modulename(value)


def _dir_type(value: Any, _inter: Interpolation, _arg: str | None) -> str:
    return _fmt.types(value)


def _dir_expr(_value: Any, inter: Interpolation, _arg: str | None) -> str:
    return inter.expression


def _dir_kv(value: Any, inter: Interpolation, arg: str | None) -> str:
    sep = arg if arg is not None else "="
    rendered = repr(value) if inter.conversion is None else str(value)
    return (
        f"{inter.expression}{sep}{rendered}" if inter.expression else rendered
    )


def _dir_join(value: Any, _inter: Interpolation, arg: str | None) -> str:
    sep = arg if arg is not None else ", "
    if _define.is_notext_iter(value):
        return sep.join(error_normalize(item) for item in value)
    return error_normalize(value)


def _dir_clip(value: Any, _inter: Interpolation, arg: str | None) -> str:
    limit = max(1, int(arg)) if arg else 60
    return _clip(str(value), limit)


def _dir_full(value: Any, inter: Interpolation, arg: str | None) -> str:
    if arg:
        return format(value, arg)
    if inter.conversion is None:
        return error_normalize(value)
    return str(value)


_BASE_DIRECTIVES: dict[str, DirectiveFn] = {
    "o": _dir_obj,
    "obj": _dir_obj,
    "c": _dir_cls,
    "cls": _dir_cls,
    "f": _dir_func,
    "func": _dir_func,
    "q": _dir_qual,
    "qual": _dir_qual,
    "m": _dir_mod,
    "mod": _dir_mod,
    "t": _dir_type,
    "type": _dir_type,
    "e": _dir_expr,
    "expr": _dir_expr,
    "kv": _dir_kv,
    "j": _dir_join,
    "join": _dir_join,
    "clip": _dir_clip,
    "full": _dir_full,
}

DEFAULT_DIRECTIVES: Mapping[str, DirectiveFn] = MappingProxyType(
    _BASE_DIRECTIVES
)


#  LINE: -- Policy & Renderer -- -- - -- -- - -- -- - -- -- - -- --


@dataclass(frozen=True, slots=True)
class TemplatePolicy:
    """
    Immutable, derivable policy governing how PEP 750 Templates are rendered.

    Resolution order per Interpolation:
      1. Apply PEP 750 conversion (`!s`, `!r`, `!a`) if present.
      2. If `format_spec` starts with `directive_prefix` (default `@`),
         dispatch via `directives` (supporting `;arg` via `SpecParts.split`).
      3. Else if `format_spec` is non-empty, delegate to `format(value, spec)`
         (supports both stdlib mini-language and `FormatMixin`/`@addfmt` specs).
      4. Else use `normalizer(value)` (when no explicit conversion) or `str(value)`.
      5. Clip rendered text to `max_len` unless bypassed (`@full`).
    """

    normalizer: NormalizerFn | None = None
    directives: Mapping[str, DirectiveFn] = DEFAULT_DIRECTIVES
    directive_prefix: str = "@"
    max_len: int | None = None
    ellipsis: str = "…"
    safe: bool = False

    def derive(
        self,
        *,
        normalizer: NormalizerFn | None = ...,  # ty:ignore FIX:
        directives: Mapping[str, DirectiveFn] | None = None,
        add_directives: Mapping[str, DirectiveFn] | None = None,
        directive_prefix: str | None = None,
        max_len: int | None = ...,  # ty:ignore FIX:
        ellipsis: str | None = None,
        safe: bool | None = None,
    ) -> Self:
        """Create an independent child TemplatePolicy derived from this one."""
        base_dirs = dict(self.directives if directives is None else directives)
        if add_directives:
            base_dirs.update(add_directives)

        return type(self)(
            normalizer=(self.normalizer if normalizer is ... else normalizer),
            directives=MappingProxyType(base_dirs),
            directive_prefix=(
                self.directive_prefix
                if directive_prefix is None
                else directive_prefix
            ),
            max_len=self.max_len if max_len is ... else max_len,
            ellipsis=self.ellipsis if ellipsis is None else ellipsis,
            safe=self.safe if safe is None else safe,
        )

    def _apply_default(self, value: Any, inter: Interpolation, /) -> str:
        if self.normalizer is not None and inter.conversion is None:
            return self.normalizer(value)
        return str(value)

    def _apply_directive(
        self, value: Any, inter: Interpolation, body: str, /
    ) -> tuple[str, bool]:
        parts: SpecParts = SpecParts.split(body, ";")
        name: str = parts.front
        if (fn := self.directives.get(name)) is None:
            raise _define.FormatValueError(
                f"Unknown t-string directive: {self.directive_prefix}{name!r}"
            )
        rendered: str = fn(value, inter, parts.remaining)
        bypass_clip: bool = name == "full"
        return rendered, bypass_clip

    def format_interpolation(self, inter: Interpolation, /) -> str:
        """Render a single Interpolation according to this policy."""
        try:
            value: Any = Conversion.from_raw(inter.conversion).apply(
                inter.value
            )
            spec: str = inter.format_spec
            bypass_clip: bool = False

            if self.directive_prefix and spec.startswith(self.directive_prefix):
                body = spec[len(self.directive_prefix) :]
                rendered, bypass_clip = self._apply_directive(
                    value, inter, body
                )
            elif spec:
                rendered = format(value, spec)
            else:
                rendered = self._apply_default(value, inter)

        except Exception:
            if not self.safe:
                raise
            try:
                rendered = self._apply_default(inter.value, inter)
            except Exception:
                rendered = f"<{type(inter.value).__name__} unformattable>"
            bypass_clip = False

        if self.max_len is not None and not bypass_clip:
            return _clip(rendered, self.max_len, ellipsis=self.ellipsis)
        return rendered

    def iter_parts(self, template: Template, /) -> Iterator[RenderedPart]:
        """Yield RenderedPart items, preserving static vs. interpolated boundaries."""
        for item in template:
            if isinstance(item, Interpolation):
                yield RenderedPart(self.format_interpolation(item), item)
            else:
                yield RenderedPart(item, None)

    def render(self, template: Template, /) -> str:
        """Render the full Template into a plain string."""
        return "".join(part.text for part in self.iter_parts(template))

    def __call__(self, template: Template, /) -> str:
        return self.render(template)


PLAIN_POLICY: TemplatePolicy = TemplatePolicy(
    normalizer=None,
    directives=MappingProxyType({}),
    directive_prefix="",
    max_len=None,
    safe=False,
)

ERROR_POLICY: TemplatePolicy = TemplatePolicy(
    normalizer=error_normalize,
    directives=DEFAULT_DIRECTIVES,
    directive_prefix="@",
    max_len=120,
    ellipsis="…",
    safe=True,
)


def render_template(
    template: Template, /, *, policy: TemplatePolicy = PLAIN_POLICY
) -> str:
    """Render a Template using the given policy (strict PEP 750 by default)."""
    return policy.render(template)


def render_error_template(template: Template, /) -> str:
    """Render a Template using the library's safe ERROR_POLICY."""
    return ERROR_POLICY.render(template)


#  LINE: -- Template Utilities -- -- - -- -- - -- -- - -- -- - -- --


def map_template(
    template: Template, fn: Callable[[Interpolation], Interpolation], /
) -> Template:
    """Return a new Template with `fn` applied to each Interpolation."""
    return Template(
        *(
            fn(item) if isinstance(item, Interpolation) else item
            for item in template
        )
    )


def replace_values(template: Template, values: Iterable[Any], /) -> Template:
    """Return a new Template keeping expressions/conversions/specs with new values."""
    new_values = tuple(values)
    expected = len(template.interpolations)
    if len(new_values) != expected:
        raise _define.FormatValueError(
            f"replace_values() expected {expected} values, got {len(new_values)}"
        )
    it = iter(new_values)
    return map_template(
        template,
        lambda i: Interpolation(
            next(it), i.expression, i.conversion, i.format_spec
        ),
    )


def sanitize_template(
    template: Template, /, *, max_str: int = 120, ellipsis: str = "…"
) -> Template:
    """Clip long `str` interpolation values while preserving all metadata."""

    def _wrap(inter: Interpolation) -> Interpolation:
        val = inter.value
        if isinstance(val, str) and len(val) > max_str:
            val = _clip(val, max_str, ellipsis=ellipsis)
        return Interpolation(
            val, inter.expression, inter.conversion, inter.format_spec
        )

    return map_template(template, _wrap)


def extract_context(
    template: Template, /, *, policy: TemplatePolicy | None = None
) -> dict[str, Any]:
    """Extract `{expression: value_or_rendered}` mapping for diagnostics/logging."""
    out: dict[str, Any] = {}
    for idx, inter in enumerate(template.interpolations):
        key = inter.expression or f"_{idx}"
        key = _fmt.uniqued(key, out)
        out[key] = (
            policy.format_interpolation(inter)
            if policy is not None
            else inter.value
        )
    return out


def inspect_template(
    template: Template, /, *, policy: TemplatePolicy = ERROR_POLICY
) -> str:
    """Return a clean diagnostic breakdown of a Template and its interpolations."""
    lines: list[str] = [
        f"Template({len(template.strings)} strings, {len(template.interpolations)} interpolations)",
        f"  rendered: {policy.render(template)!r}",
    ]
    for idx, item in enumerate(template):
        if isinstance(item, Interpolation):
            val = item.value
            rendered = policy.format_interpolation(item)
            lines.append(
                f"  [{idx}] Interpolation expr={item.expression!r} "
                f"conv={item.conversion!r} spec={item.format_spec!r}"
            )
            lines.append(
                f"        type={type(val).__name__} value={val!r} -> {rendered!r}"
            )
        else:
            lines.append(f"  [{idx}] Text {item!r}")
    return "\n".join(lines)


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# In src/sstcore/port/raising.py

from string.templatelib import Interpolation as _Interpolation
from string.templatelib import Template as _Template

type _TemplateRenderer = Callable[[_Template], str]


def _fallback_render_template(template: _Template, /) -> str:
    """Zero-dependency PEP 750 fallback before primitives.format mounts."""
    parts: list[str] = []
    for item in template:
        if isinstance(item, _Interpolation):
            val: Any = item.value
            if item.conversion == "s":
                val = str(val)
            elif item.conversion == "r":
                val = repr(val)
            elif item.conversion == "a":
                val = ascii(val)
            parts.append(
                format(val, item.format_spec) if item.format_spec else str(val)
            )
        else:
            parts.append(item)
    return "".join(parts)


_template_renderer: _TemplateRenderer = _fallback_render_template


def set_template_renderer(fn: _TemplateRenderer, /) -> _TemplateRenderer:
    """Mount a richer Template renderer (e.g. ERROR_POLICY) from higher layers."""
    global _template_renderer
    previous = _template_renderer
    _template_renderer = fn
    return previous


class _SstError(Exception):
    """The Root of all sst Exceptions"""

    def __init__(self, text: str | _Template = "", /, *args, **kwargs) -> None:
        if isinstance(text, _Template):
            rendered: str = _template_renderer(text)
            self._template: _Template | None = text
        else:
            rendered = text
            self._template = None

        self._text: str = rendered
        self._args: tuple[Any, ...] = args
        self._kwargs: dict[str, Any] = kwargs
        super().__init__(rendered) if rendered else super().__init__(*args)

    def __getstate__(self) -> dict[str, Any]:
        # Raw Template values may hold unpicklable objects (frames, locks, lambdas)
        state = self.__dict__.copy()
        state["_template"] = None
        return state


# INFO:
# def _reduce(self: Exception) -> tuple[Any, ...]:
#     state: dict[str, Any] | None = (
#         self.__getstate__() if hasattr(self, "__getstate__") else (self.__dict__ or None)
#     )
#     return (_rebuild, (name, bases, module, self.args), state)
