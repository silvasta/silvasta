"""
Support Handling of Python package.module:Object Paths and OTHERS

- TODO
"""

__all__: list[str] = [
    "string_ok",
    "is_dotted",
    "caller_package",
    "is_definition",
    "modulename",
    "qualname",
    "module_exists",
    "resolve_relative",
]


import importlib.util
import inspect
import sys
from keyword import iskeyword
from types import FrameType
from typing import Any

_EXCLUDES = frozenset((__name__,))

type Set = set | frozenset


def string_ok(part: str) -> bool:
    """Is the String a valid Python Identifier but not a reserved Keyword?"""
    return part.isidentifier() and not iskeyword(part)


def is_dotted(target: str, /, *, allow_relative: bool = False) -> bool:
    """Is the Target a legal dotted Python identifier Path?"""
    if path := target.lstrip(".") if allow_relative else target:
        return all(string_ok(part) for part in path.split("."))
    return False


def caller_package(depth: int = 1, excludes: Set = _EXCLUDES) -> str:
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


def is_definition(target: Any, /) -> bool:
    # TODO: explain
    return any(
        (
            inspect.isclass(target),
            inspect.isfunction(target),
            inspect.ismethod(target),
            inspect.isbuiltin(target),
        )
    )


def modulename(target: Any, /, default: str = "builtins") -> str:
    if isinstance(mod := getattr(target, "__module__", None), str) and mod:
        return mod
    return default


def qualname(target: Any, /, default: str = "") -> str:
    for attr in ("__qualname__", "__name__"):
        if isinstance(val := getattr(target, attr, None), str) and val:
            if "<locals>." in val:
                val: Any = val.rpartition("<locals>.")[2]
            if is_dotted(val, allow_relative=False):
                return val
    return default


def module_exists(module: str, /, package: str | None = None) -> bool:
    """Check if the module spec exists without executing the leaf module"""
    try:
        return importlib.util.find_spec(module, package=package) is not None
    except ImportError, ValueError, TypeError:
        return False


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
