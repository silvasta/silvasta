# src/sstcore/brick/format/tstring.py
"""Rich t-string layer: hook registries, sanitizing, inspection tooling."""

from collections.abc import Callable, Iterator
from string.templatelib import Interpolation, Template
from typing import Any

from sstcore.port._zero import map_template, swap
from sstcore.port.primitives.format import _fmt

type RenderHook = Callable[[Interpolation], Interpolation | str]


# From port.raising: _ERROR_HOOKS: Hooks = {}  # brick.format.tstring может расширять
# class _SstError(Exception):
#     def __init__(self, text: str | Template = "", /, *args, **kwargs) -> None:
#         if isinstance(text, Template):
#             self.tst: Template = text  # keep for re-render/debug
#             text = render(text, _ERROR_HOOKS, fallback=objname)
#         self._text: str = text
#         self._args: tuple[Any, ...] = args
#         self._kwargs: dict[str, Any] = kwargs
#         super().__init__(text) if text else super().__init__(*args)


# --- hooks ---------------------------------------------------------------

HOOKS: dict[type, RenderHook] = {
    BaseException: lambda v: f"{_fmt.objname(v)}: {v}",
}


def register[O](cls: type[O], /) -> Callable[[RenderHook], RenderHook]:
    """Class-decorator: bind a render hook for instances of cls (exact type)."""

    def install(fn: RenderHook) -> RenderHook:
        HOOKS[cls] = fn
        return fn

    return install


# protocol-based option, cleaner than exact-type dict:
class Renderable:
    """Opt-in marker: instances define __tstring__(inter) -> Any | str."""

    def __tstring__(self, inter: Interpolation, /) -> Any: ...


# --- sanitizing ----------------------------------------------------------


def sanitize(template: Template, max_str: int = 120, /) -> Template:
    def clip(value: Any) -> Any:
        if isinstance(value, str) and len(value) > max_str:
            return value[: max_str - 1] + "…"
        return value

    return map_template(template, lambda i: swap(i, value=clip(i.value)))


# --- inspection ----------------------------------------------------------


def items(template: Template) -> Iterator[str | Interpolation]:
    yield from template


def describe(template: Template) -> str:
    out: list[str] = ["--- template ---"]
    for item in items(template):
        if isinstance(item, Interpolation):
            out.append(
                f"expr={item.expression!r} conv={item.conversion!r} "
                f"spec={item.format_spec!r} type={type(item.value).__name__}"
            )
        else:
            out.append(f"str={item!r}")
    return "\n".join(out)
