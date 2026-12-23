"""
Support Handling of Python package.module:Object Paths and OTHERS

                             DependencyLevel.sstcore.port.link[0:0]
"""

__all__: list[str] = [
    "is_dunder",
    "is_private",
    "is_definition",
    "is_nullary",
    "string_ok",
    "is_dotted",
    "portlink1",
    "caller_package",
    "module_exists",
    "modulename",
    "qualname",
    "resolve_relative",
]

# TODO: resolve

import importlib.util
import inspect
import sys
from collections.abc import Callable
from inspect import Parameter, signature
from keyword import iskeyword
from types import FrameType
from typing import Any

from .empty import MayNot


def is_private(attr: str, /) -> bool:
    return attr.startswith("_")


def is_dunder(attr: str, /) -> bool:
    return len(attr) > 4 and attr.startswith("__") and attr.endswith("__")


def is_definition(target: Any, /) -> bool:  # TODO: explain __doc__
    return any(
        (
            inspect.isclass(target),
            inspect.isfunction(target),
            inspect.ismethod(target),
            inspect.isbuiltin(target),
        )
    )


def is_nullary(func: MayNot[Callable[..., Any]], /) -> bool:
    """Is this Function callable without any Input?"""
    if func is None:
        return False
    try:
        _params = signature(func).parameters.values()
    except TypeError, ValueError:
        return False
    return not any(
        param.kind
        in (Parameter.POSITIONAL_ONLY, Parameter.POSITIONAL_OR_KEYWORD)
        and param.default is Parameter.empty
        for param in _params
    )


def string_ok(part: str) -> bool:
    """Is the String a valid Python Identifier but not a reserved Keyword?"""
    return part.isidentifier() and not iskeyword(part)


def is_dotted(target: str, /, *, allow_relative: bool = False) -> bool:
    """Is the Target a legal dotted Python identifier Path?"""
    if path := target.lstrip(".") if allow_relative else target:
        return all(string_ok(part) for part in path.split("."))
    return False


def portlink1[C, P](_protocol: type[P], /) -> Callable[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""

        return cls

    return wrapper


# AI_TASK: here it looks like the `FrameWalker` might be useful, at least if everything is prepared
# - some features on the ModulePath that inspect, iterate and collect live frames sounds definitely powerful
# - so far there are no limits what should belong on ModulePath and what not, come up with ideas
def caller_package(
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


# MOVE: format.fmt
def modulename(target: Any, /, default: str = "builtins") -> str:
    if isinstance(mod := getattr(target, "__module__", None), str) and mod:
        return mod
    return default


# MOVE: format.fmt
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
