"""
Support Handling of Python package.module:Object Paths

                     DependencyLevel.sstcore.port.primitives[0.1:4]
"""

__all__: list[str] = [
    "normalize_anchor",
    "mod_qual_of_cls",
    "trim_to_next_public",
    #
    "module_exists",
    "get_module",
    "get_module_by_name",
    "extract_from_module",
    "resolve_relative",
    "caller_package",
]

import importlib as _importlib
import importlib.util
import pkgutil as _pkgutil
from types import ModuleType
from typing import Any

from .._types import Types as _T  # noqa: N814
from .._types import _Stringable
from .._zero import is_definition
from ..empty import MayNot
from ..primitives import FrameWalker
from ..primitives.format import _fmt
from ._define import _MI, ModuleRaiser


def normalize_anchor(cls: type, anchor: Any) -> str:
    match anchor:
        case cls():
            return anchor.module
        case str():
            return anchor
        case _:
            raise ModuleRaiser.normalize_anchor(
                # REMOVE: type(anchor).__name__, repr(anchor)
                anchor  # Exactly for cases like that exists the Raiser
            )


def mod_qual_of_cls(target: object) -> tuple[str, str]:
    obj = target if is_definition(target) else type(target)
    return _fmt.modulename(obj), _fmt.qualname(obj)


def trim_to_next_public(modules: _T.StrSeq) -> _T.StrSeq:
    parts: list[str] = list(modules)
    while len(parts) > 1 and parts[-1].startswith("_"):
        parts.pop()
    return parts


#  LINE: -- ModulePath Importing -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def module_exists(module: str, /, package: MayNot[str] = None) -> bool:
    """Check if the module spec exists without executing the leaf module"""
    try:
        return importlib.util.find_spec(module, package=package) is not None
    except ImportError, ValueError, TypeError:
        return False


def get_module(module: str, /, *, package: MayNot[str] = None) -> ModuleType:
    return _importlib.import_module(module, package)


def get_module_by_name(target: _Stringable, /) -> Any:
    return _pkgutil.resolve_name(f"{target}")


def extract_from_module(
    module: str,
    parts: _T.StrIter,
    package: MayNot[str] = None,
) -> Any:
    extracted: Any = get_module(module, package=package)
    for next_part in parts:
        extracted: Any = getattr(extracted, next_part)
    return extracted


def resolve_relative(
    module: str, /, *anchors: str, ensure_exists: bool = True
) -> str:
    """Resolve relative module against candidate anchors, optionally probing existence."""

    if not module.startswith("."):
        if ensure_exists and not module_exists(module):
            raise ModuleRaiser.missing_module(module)
        return module

    candidates: tuple[str, ...] = anchors or (
        caller_package(depth=1, excludes=frozenset((__name__,))),
    )
    for anchor in candidates:
        try:
            resolved: str = importlib.util.resolve_name(module, anchor)
        except ValueError, ImportError:
            continue

        if not ensure_exists or module_exists(resolved):
            return resolved
    else:
        raise ModuleRaiser.unresolved_relative(module, repr(candidates))


def caller_package(depth: int = 1, excludes: _T.Set[str] = frozenset()) -> str:
    _skip = excludes or _MI.INTERNAL_MODULES
    for frame, module in FrameWalker(depth=depth):
        if module in excludes:
            continue
        pkg: str | None = frame.f_globals.get("__package__") or module
        if isinstance(pkg, str) and pkg and pkg != "__main__":
            return pkg
        if (spec := frame.f_globals.get("__spec__")) and spec.parent:
            return spec.parent
    return (__package__ or __name__).partition(".")[0]
