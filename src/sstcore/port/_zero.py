"""
Support Handling of Python package.module:Object Paths and OTHERS

                             DependencyLevel.sstcore.port.link[0:0]
"""

__all__: list[str] = [
    "is_dunder",
    "is_private",
    "is_definition",
    "portlink1",
    "caller_package",
    "module_exists",
    "resolve_relative",
]
import importlib as _importlib
import importlib.util
import inspect
import inspect as _inspect
import pkgutil as _pkgutil
import sys
from collections.abc import Callable
from types import FrameType, ModuleType
from typing import Any, TypeIs

from ._types import Types as _T  # noqa: N814
from ._types import _Stringable
from .empty import MayNot
from .primitives.format import _fmt
from .raising import SstPortError


def is_private(attr: str, /) -> bool:
    return attr.startswith("_")


def is_dunder(attr: str, /) -> bool:
    return len(attr) > 4 and attr.startswith("__") and attr.endswith("__")


def portlink1[C, P](_protocol: type[P], /) -> Callable[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""

        return cls

    return wrapper


#  LINE: -- modulpath helper -- -- - -- -- - -- -- - -- -- - -- -- - -- --


def is_definition(target: Any, /) -> bool:  # TODO: explain __doc__
    return any(
        (
            inspect.isclass(target),
            inspect.isfunction(target),
            inspect.ismethod(target),
            inspect.isbuiltin(target),
        )
    )


def is_module(target: Any, /) -> TypeIs[ModuleType]:
    return _inspect.ismodule(target)


class ModulePathError(SstPortError): ...


def missing_error(module_exists: bool) -> type[ModulePathError & ImportError]:  # ty:ignore
    _prefix = "MissingQualname" if module_exists else "MissingModule"
    return ModulePathError.weave(ImportError, prefix=_prefix)


def normalize_anchor(cls, anchor) -> str:
    match anchor:
        case cls():
            return anchor.module
        case str():
            return anchor
        case _:
            # raise TypeError(f"Need ModulePath or str, but: {anchor=}")
            _error = ModulePathError.weave(TypeError, middle="Normalize")
            raise _error(f"Received: {type(anchor)}::{anchor=}")


def mod_qual_of_cls(target: object) -> tuple[str, str]:
    _obj = target if is_definition(target) else type(target)
    return _fmt.modulename(_obj), _fmt.qualname(_obj)


def trim_to_next_public(modules: _T.StrSeq) -> _T.StrSeq:
    parts: list[str] = list(modules)
    while len(parts) > 1 and parts[-1].startswith("_"):
        parts.pop()
    return parts


#  LINE: -- ModulePath Importing -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# NEXT: this executed by FrameWalker?
def caller_package(  # AI_QUESTION: hot to apply FrameWalker here?
    depth: int = 1, excludes: set | frozenset = frozenset((__name__,))
) -> str:
    """Walk stack frames past internal path modules to find caller's package"""
    frame: FrameType | None = sys._getframe(depth)
    while frame is not None:
        module: str | None = frame.f_globals.get("__name__", "")
        if isinstance(module, str) and module not in excludes:
            pkg: str | None = frame.f_globals.get("__package__") or module
            if isinstance(pkg, str) and pkg and pkg != "__main__":
                return pkg
            if (spec := frame.f_globals.get("__spec__")) and spec.parent:
                return spec.parent
        frame: FrameType | None = frame.f_back
    return (__package__ or __name__).partition(".")[0]


def module_exists(module: str, /, package: MayNot[str] = None) -> bool:
    """Check if the module spec exists without executing the leaf module"""
    try:
        return importlib.util.find_spec(module, package=package) is not None
    except ImportError, ValueError, TypeError:
        return False


def get_module(module: str, /, **kwargs) -> ModuleType:
    return _importlib.import_module(module, kwargs.get("package"))


def get_module_by_name(module: _Stringable, /) -> ModuleType:
    return _pkgutil.resolve_name(f"{module}")


def extract_from_module(
    module: str,
    parts: _T.StrIter,
    package: MayNot[str] = None,
) -> Any:
    module: ModuleType = _importlib.import_module(module, package)
    extracted: Any = module
    for next_part in parts:
        extracted: Any = getattr(extracted, next_part)
    return extracted


def resolve_relative(
    module: str, /, *anchors: str, check_exists: bool = True
) -> str:
    """Resolve relative module against candidate anchors, optionally probing existence."""

    if not module.startswith("."):
        return module  # WARN: is it resolved then? what about check_exists?

    for anchor in (candidates := anchors or (caller_package(depth=1),)):
        try:
            resolved: str = importlib.util.resolve_name(module, anchor)
        except ValueError, ImportError:
            continue

        if not check_exists or module_exists(resolved):
            return resolved

    raise ImportError(f"Cannot resolve relative {module=} for {candidates!r}")
