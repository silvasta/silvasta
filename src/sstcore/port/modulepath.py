"""
Support Handling of Python package.module:Object Paths

- ModulePath: 'path.to.module:Optional.WithTarget'
- DotPath: 'string.separated.with.dots'

                             DependencyLevel.sstcore.port.link[0:1]
"""

__all__: list[str] = [
    "DotPath",
    "ModulePath",
    "ModuleInput",
]


import typing as _typing
from types import ModuleType as _ModuleType
from typing import Any as _Any
from typing import Self as _Self
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from . import _zero as _z
from ._types import Types as _T  # noqa: N814
from .primitives import PresetMeta
from .primitives.format import _fmt


class DotPath(str):
    """Validate dotted Python identifier path (like pkg.mod or .sub.mod)"""

    __slots__ = ()

    def __new__(cls, target: str, /, **tkw: _U[_MI.RelativeOk]) -> _Self:
        """Confirm input and create ...valid.dot.path (leading dots on flag)"""

        if target and not cls.accepts(target, **tkw):
            raise ValueError(f"Invalid dotted Python path: {target}")

        return super().__new__(cls, target)

    def __truediv__(self, sub: str) -> _Self:
        """Concat [DotPath("my.path") / "extra.path"] -> [my.path.extra.path]"""
        if not self.accepts(sub, allow_relative=False):
            raise ValueError(f"Invalid dotted segment: {self}::{sub!r}")
        concat: str = f"{self}.{sub}" if self else sub
        return type(self)(concat, allow_relative=self.is_relative)

    @staticmethod
    def accepts(target: str, /, *, allow_relative=False) -> bool:
        """Is the Target a legal dotted Python identifier Path?"""
        if path := target.lstrip(".") if allow_relative else target:
            return all(_fmt.string_ok(part) for part in path.split("."))
        return False

    @property
    def parts(self) -> _T.Iter[str]:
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
        cls, target: str, /, **tkw: _U[_MI.RelativeOk]
    ) -> _MI.Double[_Self]:
        """Split to [module:qualname] or [module:""] or for invalid: ["":""]"""

        _module, _separator, _qualname = target.strip().partition(":")
        if not cls.accepts(_module, **tkw):
            return cls.empty(), cls.empty()

        if _separator:
            if not cls.accepts(_qualname, allow_relative=False):
                return cls.empty(), cls.empty()
            return cls(_module, **tkw), cls.abs(_qualname)

        return cls(_module, **tkw), cls.empty()


class _ModulePathData(_typing.NamedTuple):
    """Assign Attrs and Unlock __new__ for subclasses"""

    module: DotPath
    qualname: DotPath


class ModulePath(_ModulePathData):
    """Represent package.module:qualname including Path Utils"""

    def __new__(cls, module: _MI.DotStr, qualname: _MI.DotStr = "", /):
        """Make new ModulePath out of valid DotPath segments"""
        if not cls.accepts(cls.concat(module, ":", qualname)):
            raise ValueError(f"Invalid for ModulePath: {module=}, {qualname=}")
        return tuple.__new__(cls, (DotPath.rel(module), DotPath.abs(qualname)))

    @staticmethod
    def accepts(target: str, /, **tkw: _U[_MI.AcceptIf]) -> bool:
        """Is the Syntax valid for ModulePaths?"""
        _module, _qualname = DotPath.double_dot(
            target, allow_relative=tkw.get("allow_relative", True)
        )
        _require_qual = tkw.get("require_qual", False)
        return bool(_module) and (not _require_qual or bool(_qualname))

    @property
    def modules(self) -> _T.Tuple:
        """Provide all segmented Module Parts"""
        return tuple(self.module.parts)

    @property
    def quals(self) -> _T.Tuple:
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
        return ".".join(_z.trim_to_next_public(self.modules))

    @property
    def project(self) -> str:
        """Provide Root Package Name (first part in absolute module path)"""
        return "" if self.is_relative else self.modules[0]

    @property
    def submodules(self) -> _T.Tuple:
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

    def evolve(self, **tkw: _U[_MI.ModuleQualname]) -> _Self:
        """Update Module or Qualname on new ModulePath"""
        return type(self)(
            tkw.get("module", self.module), tkw.get("qualname", self.qualname)
        )

    def resolve(self, *anchors: str | _Self, **tkw: _U[_MI.Exists]) -> _Self:
        """Resolve Relative Path to get ModulePath with absolute Path"""
        module: str = self.relative(*anchors, **tkw)
        return self if self.is_absolute else self.evolve(module=module)

    def relative(self, *anchors: str | _Self, **tkw: _U[_MI.Exists]) -> str:
        """Directly check Relative Path and provide Name on Success"""
        return _z.resolve_relative(self.module, *self.norm(anchors), **tkw)

    def detect_project(self, *, raise_error=False) -> str:
        """Inspect root package name and compare with absolute module path"""
        # NEXT:
        detected: str = _z.caller_package(
            depth=2, excludes=_MI.INTERNAL_MODULES
        ).partition(".")[0]
        if self.is_absolute and detected != (assigned := self.project):
            if raise_error:
                raise RuntimeError(f"Project Mismatch: {detected=},{assigned=}")
        return detected

    def module_exists(self, **tkw: _U[_MI._Package]) -> bool:
        """Check if module spec exists without executing leaf module"""
        return _z.module_exists(self.module, **tkw)

    def importable(self, **tkw: _U[_MI._Package]) -> bool:
        """Verify that the module and all qualname attributes can be imported"""
        if not self.module_exists(**tkw):
            return False
        try:
            self.importing(**tkw)
            return True
        except Exception:
            return False

    def lazy_loader(self, **tkw: _U[_MI.Lazy]) -> _T.Loader:
        """Bind Zero-Arg Closure that imports resolved Target"""
        if tkw.get("ensure_exists") and not self.importable(**tkw):
            raise _z.missing_error(self.module_exists(**tkw))
        call_it: bool = tkw.get("call_it", True)
        target: _Any = self.importing(**tkw)
        return lambda: target() if callable(target) and call_it else target

    def import_module(self, **tkw: _U[_MI.Package]) -> _ModuleType:
        """Provide the imported Module, anchor by package for relative paths"""
        return _z.get_module(self.module, **tkw)

    def importing(self, **tkw: _U[_MI._Package]) -> _Any:
        """Import the Attribute defined by qualname from module, anchor by package if relative"""
        return (
            _z.get_module_by_name(self)
            if self.is_absolute and len(self.quals)
            else _z.extract_from_module(self.module, self.qualname.parts, **tkw)
        )

    # TASK: some def to_loader()->Loader:... would be nice

    @classmethod
    def norm(cls, anchors: _T.Iter[_Self | str]) -> _T.Yield[str]:
        """Ensure Anchors are valid module path dot strings"""
        for anchor in anchors:
            normalized: str = _z.normalize_anchor(cls, anchor)
            if DotPath.accepts(normalized):
                yield normalized

    @classmethod
    def identify(cls, target: object, /) -> _Self:
        """Extract ModulePath from Object to Identify"""
        return (
            cls(target.__name__, "")
            if _z.is_module(target)
            else cls(*_z.mod_qual_of_cls(target))
        )

    @classmethod
    def cwd(cls, *, depth: int = 1) -> _Self:
        """Extract current Module/Package of caller as ModulePath"""
        return cls(_z.caller_package(depth + 1))

    @classmethod  # LATER: check by flag if it is importable?
    def parse(cls, target: str, /, **tkw: _U[_MI.RelativeExists]) -> _Self:
        """Parse 'pkg.mod:Cls.attr' or 'pkg.mod' into canonical ModulePath"""
        dotted: _MI.Double[DotPath] = DotPath.double_dot(
            target, allow_relative=tkw.get("allow_relative", True)
        )
        path: _Self = cls(*dotted)  # IDEA: include exist check in __new__!
        if tkw.get("check_exists"):
            path.module_exists()  # FIX: right now it only runs the check
        return path


class ModuleInput(metaclass=PresetMeta):
    """Collect Internal Presets, Types, Kwargs..."""

    type DotStr = DotPath | str
    type Double[T] = tuple[T, T]

    class _ModuleQualname(TypedDict, total=False):
        module: str
        qualname: str

    class _RelativeOk(TypedDict, total=False):
        allow_relative: bool

    class _Package(TypedDict, total=False):
        package: str

    class _Exists(TypedDict, total=False):
        check_exists: bool

    #  LINE: -- closed -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class ModuleQualname(_ModuleQualname, closed=True): ...

    class RelativeOk(_RelativeOk, closed=True): ...

    class Exists(_Exists, total=False, closed=True): ...

    # TODO: don't forget package, otherwise exists makes less sense
    class RelativeExists(_RelativeOk, _Exists, total=False, closed=True): ...

    class Package(_Package, total=False, closed=True): ...

    class AcceptIf(_RelativeOk, total=False, closed=True):
        require_qual: bool

    class Lazy(_Package, total=False, closed=True):
        call_it: bool
        ensure_exists: bool

    INTERNAL_MODULES: set[str] = {
        __name__,
        "sstcore.port.modulepath",
        "sstcore.util.path._module",
        "sstcore.util.path._modulecast",
    }


_MI = ModuleInput
