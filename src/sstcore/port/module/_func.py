"""
Support Handling of Python package.module:Object Paths

                                DependencyLevel.sstcore.port[0.2:1]
"""

__all__: list[str] = [
    "is_module",
    "module_exists",
    "load_module",
    "find_module",
    "module_extract",
    "resolve_relative",
    "caller_package",
    # helper
    "normalize_anchor",
    "mod_qual_of_cls",
    "trim_to_next_public",
]

import importlib
import importlib.util
import inspect
import pkgutil
from contextlib import suppress
from types import ModuleType
from typing import Any, Literal, TypeIs
from typing import Unpack as _U  # noqa: N814

from .._types import Types as _T  # noqa: N814
from .._types import _Stringable
from .._zero import is_definition
from ..empty import MayNot
from ..primitives import FrameWalker, fmt
from ._define import _MI, ModuleRaiser

type _Task = Literal["find_spec", "resolve_name"]

_Pkg = _MI.Package


def is_module(target: Any, /) -> TypeIs[ModuleType]:
    return inspect.ismodule(target)


def find_module(target: _Stringable, /) -> Any:
    return pkgutil.resolve_name(f"{target}")


def load_module(module: str, /, **tkw: _U[_Pkg]) -> ModuleType:
    return importlib.import_module(module, tkw.get("package"))


def module_exists(module: str, /, package: MayNot[str] = None) -> bool:
    """Check if the module spec exists without executing the leaf module"""
    return _safe_importlib("find_spec", module, package) is not None


def module_extract(module: str, parts: _T.StrIter, **tkw: _U[_Pkg]) -> Any:
    extracted: Any = load_module(module, **tkw)
    for next_part in parts:
        extracted: Any = getattr(extracted, next_part)
    return extracted


# LATER: expose directly or via ModulePath.cwd() ?
def caller_package(depth: int = 1, excludes: _T.Set[str] = frozenset()) -> str:
    for frame, module in FrameWalker(depth=depth):
        if module not in excludes:
            pkg: str = frame.f_globals.get("__package__") or module
            if isinstance(pkg, str) and pkg and pkg != "__main__":
                return pkg
            if (spec := frame.f_globals.get("__spec__")) and spec.parent:
                return spec.parent
    return (__package__ or __name__).partition(".")[0]


def resolve_relative(
    module: str, /, *anchors: str, ensure_exists: bool = True
) -> str:
    """Resolve relative Module against Candidate Anchors"""

    def is_not_missing(module_name, /) -> bool:
        """Module Exists or is Not Required"""
        return not ensure_exists or module_exists(module_name)

    if not module.startswith("."):
        if is_not_missing(module):
            return module
        raise ModuleRaiser.missing_module(module)

    for anchor in (candidates := _prepare_candidates(anchors)):
        if resolved_module := _safe_importlib("resolve_name", module, anchor):
            if is_not_missing(resolved_module):
                return resolved_module
    else:
        raise ModuleRaiser.unresolved_relative(module, repr(candidates))


def _prepare_candidates(anchors) -> tuple[str, ...]:
    return anchors or (
        caller_package(depth=1, excludes=frozenset((__name__,))),
    )


def _safe_importlib(task: _Task, mod_name: str, package: str | None, /) -> Any:
    match task:
        case "find_spec":
            _call = importlib.util.find_spec
        case "resolve_name":
            _call = importlib.util.resolve_name
    with suppress(ImportError, ValueError):  # -TypeError: assume mod valid str
        return _call(mod_name, package)


#  LINE: -- ModulePath Helper -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def mod_qual_of_cls(target: object) -> tuple[str, str]:  # NEXT: f"{:m}"
    _target = target if is_definition(target) else type(target)
    return fmt.modulename(_target), fmt.qualname(_target)


def trim_to_next_public(modules: _T.StrSeq) -> _T.StrSeq:
    parts: list[str] = list(modules)
    while len(parts) > 1 and parts[-1].startswith("_"):
        parts.pop()
    return parts


def normalize_anchor(cls: type, anchor: Any) -> str:
    match anchor:
        case cls():
            return anchor.module
        case str():
            return anchor
        case _:
            raise ModuleRaiser.normalize_anchor(anchor)
