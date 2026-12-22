"""
Support Handling of Python package.module:Object Paths

- ModulePath: 'path.to.module:Optional.WithTarget'
- DotPath: 'string.separated.with.dots'

                             DependencyLevel.sstcore.port.link[0:1]
"""

__all__: list[str] = [
    "DotStr",
    "DotPath",
    "ModulePath",
]


import collections.abc as _cabc
import importlib as _importlib
import inspect as _inspect
import pkgutil as _pkgutil
import typing as _typing
from types import ModuleType as _ModuleType
from typing import Any as _Any
from typing import Self as _Self
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from . import _zero as _z
from ._types import _LockedClsMeta

type DotStr = DotPath | str


class _ModulePathBase(_typing.NamedTuple):
    """Assign Attrs and Unlock __new__ for subclasses"""

    module: DotPath
    qualname: DotPath


class ModulePath(_ModulePathBase):
    """Represent package.module:qualname including Path Utils"""

    def __new__(cls, module: DotStr, qualname: DotStr = "", /):
        """Make new ModulePath out of valid DotPath segments"""

        if not cls.accepts(cls.concat(module, ":", qualname)):
            raise ValueError(f"Invalid for ModulePath: {module=}, {qualname=}")

        return tuple.__new__(cls, (DotPath.rel(module), DotPath.abs(qualname)))

    @staticmethod
    def accepts(target: str, /, **tkw: _U[_Definitions.RelQual]) -> bool:
        """Is the Syntax valid for ModulePaths?"""
        _module, _qual = DotPath.double_dot(
            target, allow_relative=tkw.get("allow_relative", True)
        )
        return bool(_module) and (
            not tkw.get("require_qual", False) or bool(_qual)
        )

    @property
    def modules(self) -> tuple[str, ...]:
        """Provide all segmented Module Parts"""
        return tuple(self.module.parts)

    @property
    def quals(self) -> tuple[str, ...]:
        """Provide all segmented Qualname Parts"""
        return tuple(self.qualname.parts)

    @property
    def depth(self) -> int:
        """Relative Degree: Number of leading dots (0 for absolute paths)"""
        return self.module.depth

    @property
    def is_relative(self) -> bool:  # noqa:D102
        return self.module.is_relative

    @property
    def is_absolute(self) -> bool:  # noqa:D102
        return not self.module.is_relative

    @property
    def public(self) -> str:
        """Walk upwards until next Public Package"""
        parts: list[str] = list(self.modules)
        while len(parts) > 1 and parts[-1].startswith("_"):
            parts.pop()
        return ".".join(parts)

    @property
    def project(self) -> str:
        """Provide Root Package Name (first part in absolute module path)"""
        return "" if self.is_relative else self.modules[0]

    @property
    def submodules(self) -> tuple[str, ...]:
        """Module segments after root project (or all segments if relative)"""
        return self.modules if self.is_relative else self.modules[1:]

    @property
    def target(self) -> str:
        """Provide nested Qualname Target (last part in qualname path)"""
        return "" if not self.quals else self.quals[-1]

    @property
    def dotted(self) -> str:
        """Format Path per Instance and '.' separated"""
        return self.concat(self.module, ".", self.qualname)

    @staticmethod
    def concat(module: str, sep: str, qualname: str, /) -> str:
        """Generic Path Format of Module optional with Separator and Qualname"""
        return f"{module}{f'{sep}{qualname}' if qualname else ''}"

    def concatenating(self, sep: str, /) -> str:
        """Format Path per Instance State and with custom Separator"""
        return self.concat(self.module, sep, self.qualname)

    def __str__(self) -> str:
        """Format Path per Instance and ':' separated"""
        return self.concat(self.module, ":", self.qualname)

    def __truediv__(self, extension: str) -> _Self:
        """
        Extend Module Path, Replace(":") or Extend("::") Qualname

        - ModulePath("my.path") / "next" # = "my.path.next"
        - ModulePath("my.path:Cls") / "next" # = "my.path.next:Cls"

        - ModulePath("my.path:Cls") / ":next" # = "my.path:next"
        - ModulePath("my.path:Cls") / "::next" # = "my.path:Cls.next"

        """
        if extension.startswith("::"):
            return self.evolve(qualname=self.qualname / extension[2:])

        if extension.startswith(":"):
            return self.evolve(qualname=extension[1:])

        return self.evolve(module=self.module / extension)

    def evolve(self, **tkw: _U[_Definitions.ModQual]) -> _Self:
        """Update Module or Qualname on new ModulePath"""
        return type(self)(
            tkw.get("module", self.module), tkw.get("qualname", self.qualname)
        )

    def resolve(
        self, *anchors: str | _Self, check_exists: bool = True
    ) -> _Self:
        """Resolve Relative into Absolute ModulePath"""
        return (
            self
            if self.is_absolute
            else self.evolve(
                module=_z.resolve_relative(
                    self.module, *self.norm(anchors), check_exists=check_exists
                )
            )
        )

    def detect_project(self, *, raise_error=False) -> str:
        """Inspect root package name and compare with absolute module path"""
        detected: str = _z.caller_package(
            depth=2, excludes=_Definitions.INTERNAL_MODULES
        ).partition(".")[0]
        if self.is_absolute and detected != (assigned := self.project):
            if raise_error:
                raise RuntimeError(f"Project Mismatch: {detected=},{assigned=}")
        return detected

    def module_exists(self, package: str | None = None) -> bool:
        """Check if module spec exists without executing leaf module"""
        return _z.module_exists(self.module, package=package)

    def importable(self, package: str | None = None) -> bool:
        """Verify that the module and all qualname attributes can be imported"""
        if not self.module_exists(package=package):
            return False
        try:
            self.importing(package)
            return True
        except Exception:
            return False

    def lazy_loader(
        self,
        *,
        call_if_callable: bool = True,
        ensure_exists: bool = False,
        package: str | None = None,
    ) -> _cabc.Callable[[], _Any]:
        """Bind Zero-Arg Closure that imports resolved Target"""

        if ensure_exists and not self.importable(package=package):
            raise (
                ImportError(f"Missing Qualname Object for Import: {self}")
                if self.module_exists(package)
                else ImportError(f"Missing Module for Import: {self}")
            )

        def loader() -> _Any:
            return (
                target()
                if callable(target := self.importing(package))
                and call_if_callable
                else target
            )

        return loader

    def import_module(self, package: str | None = None) -> _ModuleType:
        """Provide the imported Module, anchor by package for relative paths"""
        return _importlib.import_module(self.module, package=package)

    def importing(self, package: str | None = None) -> _Any:
        """Import the Attribute defined by qualname from module, anchor by package if relative"""

        if self.is_absolute and len(self.quals):
            return _pkgutil.resolve_name(f"{self}")

        module: _ModuleType = _importlib.import_module(self.module, package)
        extracted: _Any = module
        for next_part in self.qualname.parts:
            extracted: _Any = getattr(extracted, next_part)

        return extracted

    @classmethod
    def norm(cls, anchors: _cabc.Iterable[_Self | str]) -> _cabc.Iterator[str]:
        """Ensure Anchors are valid module path dot strings"""
        for anchor in anchors:
            match anchor:
                case cls():
                    normalized: str = anchor.module
                case str():
                    normalized: str = anchor
                case _:
                    raise TypeError(f"Need ModulePath or str, but: {anchor=}")
            if DotPath.accepts(normalized):
                yield normalized

    @classmethod
    def identify(cls, target: _Any, /) -> _Self:
        """Extract ModulePath from Object to Identify"""
        if _inspect.ismodule(target):
            return cls(target.__name__, "")
        _obj = target if _z.is_definition(target) else type(target)
        return cls(_z.modulename(_obj), _z.qualname(_obj))

    @classmethod
    def cwd(cls, *, depth: int = 1) -> _Self:
        """Extract current Module/Package of caller as ModulePath"""
        return cls(_z.caller_package(depth + 1))

    @classmethod  # LATER: check by flag if it is importable?
    def parse(cls, target: str, /, **tkw: _U[_Definitions.Rel]) -> _Self:
        """Parse 'pkg.mod:Cls.attr' or 'pkg.mod' into canonical ModulePath"""
        return cls(*DotPath.double_dot(target, **tkw))


class _Definitions(metaclass=_LockedClsMeta):
    """Collect Internal Presets, Types, Kwargs..."""

    INTERNAL_MODULES: frozenset[str] = frozenset(
        {
            __name__,  # CHECK: was defined in ._zero before
            "sstcore.port.modulepath",
            "sstcore.util.path._module",
            "sstcore.util.path._modulecast",
        }
    )

    #  LINE: -- Fragments -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class _ModQual(TypedDict, total=False):
        module: str
        qualname: str

    class _Rel(TypedDict, total=False):
        allow_relative: bool

    #  LINE: -- TypedKwargs -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class ModQual(_ModQual, closed=True): ...

    class Rel(_Rel, closed=True): ...

    class RelQual(_Rel, total=False, closed=True):
        require_qual: bool


class DotPath(str):
    """Validate dotted Python identifier path (like pkg.mod or .sub.mod)"""

    # AI_QUESTION: what about this as template but with like a suffix for a0,b0,...?

    __slots__ = ()

    def __new__(cls, target: str, /, **tkw: _U[_Definitions.Rel]) -> _Self:
        """Confirm input and create ...valid.dot.path (leading dots on flag)"""

        if target and not cls.accepts(target, **tkw):
            raise ValueError(f"Invalid dotted Python path: {target}")

        return super().__new__(cls, target)

    def __truediv__(self, sub: str) -> _Self:
        """Concat [DotPath("my.path") / "extra.path"] -> [my.path.extra.path]"""

        if not self.accepts(sub, allow_relative=False):
            raise ValueError(f"Invalid dotted segment: {sub!r}")

        return type(self)(
            f"{self}.{sub}" if self else sub, allow_relative=self.is_relative
        )

    @staticmethod
    def accepts(target: str, /, *, allow_relative=False) -> bool:
        """Is the Target a legal dotted Python identifier Path?"""
        if path := target.lstrip(".") if allow_relative else target:
            return all(_z.string_ok(part) for part in path.split("."))
        return False

    @property
    def parts(self) -> _cabc.Iterator[str]:
        """Identifier segments with leading dots stripped"""
        if path := self.lstrip("."):
            yield from path.split(".")

    @property
    def depth(self) -> int:
        """Relative Degree: Number of leading dots (0 for absolute paths)"""
        return len(self) - len(self.lstrip("."))

    @property
    def is_relative(self) -> bool:  # noqa:D102
        return self.startswith(".")

    @property
    def is_absolute(self) -> bool:  # noqa:D102
        return not self.startswith(".")

    #  LINE: -- Constructor -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    @classmethod
    def abs(cls, target, /) -> _Self:
        """Create DotPath with absolute Path enforced"""
        return cls(target, allow_relative=False)

    @classmethod
    def rel(cls, target, /) -> _Self:
        """Create DotPath with relative Path allowed"""
        return cls(target, allow_relative=True)

    @classmethod
    def merge(cls, *dotparts: str) -> _Self:
        """Create DotPath from dot stripped segments (e.g. suffixes)"""
        return cls(".".join(s.strip(".") for s in dotparts))

    @classmethod
    def empty(cls) -> _Self:
        """Create DotPath without any segment"""
        return cls("")

    @classmethod
    def double_dot(
        cls, target: str, /, **tkw: _U[_Definitions.Rel]
    ) -> tuple[_Self, _Self]:
        """Split to [module:qualname] or [module:""] or for invalid: ["":""]"""
        _module, _separator, _qualname = target.strip().partition(":")

        # AI: maybe this is enough, although the ModulePath.identify normalization would be nice

        if not cls.accepts(_module, **tkw):
            return cls.empty(), cls.empty()

        if _separator:
            if not cls.accepts(_qualname, allow_relative=False):
                return cls.empty(), cls.empty()
            return cls(_module, **tkw), cls.abs(_qualname)

        return cls(_module, **tkw), cls.empty()
