"""
Support Handling of Python package.module:Object Paths

- ModulePath: 'path.to.module:Optional.WithTarget'

                           DependencyLevel.sstcore.port.module[0.2:XXX]
"""

__all__: list[str] = [
    "ModulePath",
]


import typing as _typing
from types import ModuleType as _ModuleType
from typing import Any as _Any
from typing import Self as _Self
from typing import Unpack as _U  # noqa:N814

from .. import _zero as _z
from .._types import Types as _T  # noqa: N814
from ..primitives import Loader
from ..primitives.format import FormatSpec, addfmt
from . import _func as _m
from ._define import _MI, MODULE_GATE, ModuleRaiser
from ._dot import DotPath, DotStr


class _ModulePathData(_typing.NamedTuple):
    """Assign Attrs and Unlock __new__ for subclasses"""

    module: DotPath
    qualname: DotPath


@addfmt(icon="◰", sep=", ", gate=MODULE_GATE, str_spec="b", repr_spec="cv")
class ModulePath(_ModulePathData):
    """Represent package.module:qualname including Path Utils"""

    def __new__(cls, module: DotStr, qualname: DotStr = "", /):
        """Make new ModulePath out of valid DotPath segments"""
        if not cls.accepts(cls.concat(module, ":", qualname)):
            raise ModuleRaiser.invalid_path(module, qualname)
        return tuple.__new__(cls, (DotPath.rel(module), DotPath.abs(qualname)))

    @staticmethod
    def accepts(target: str, /, **tkw: _U[_MI.AcceptIf]) -> bool:
        """Is the Syntax valid for ModulePaths?"""
        _module, _qualname = DotPath.double_dot(target, **_MI.allow_rel(tkw))
        _require_qual = tkw.get("require_qual", False)
        return bool(_module) and (not _require_qual or bool(_qualname))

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

    def format_body(self, spec: FormatSpec, /) -> str | _T.StrIter:
        """Render canonical, quiet, title, extended, or verbose views."""
        if spec.verbose:
            return self._format_verbose()

        if spec.title:
            return self.target or self.modules[-1]

        path_sep: str = spec.sep if spec.sep is not None else ":"
        base_mod: str = self.public if spec.quiet else self.module
        rendered: str = self.concat(base_mod, path_sep, self.qualname)

        if spec.extend:
            ctx: str = (
                f"relative depth={self.depth}"
                if self.is_relative
                else (
                    f"public={self.public}"
                    if self.public != self.module
                    else f"project={self.project}"
                )
            )
            return f"{rendered} ({ctx})"

        return rendered

    def _format_verbose(self) -> _T.StrIter:
        """Yield structural key-value fields for :v / :vn / repr()."""
        yield f"module={str(self.module)!r}"
        if self.qualname:
            yield f"qualname={str(self.qualname)!r}"
        if self.is_relative:
            yield f"depth={self.depth}"
        else:
            yield f"project={self.project!r}"
            if self.public != self.module:
                yield f"public={self.public!r}"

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
        return ".".join(_m.trim_to_next_public(self.modules))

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

    # def __str__(self) -> str:
    #     """Format Path per Instance and ':' separated"""
    #     return self.concat(self.module, ":", self.qualname)

    def evolve(self, **tkw: _U[_MI.ModuleQualname]) -> _Self:
        """Update Module or Qualname on new ModulePath"""
        return type(self)(
            tkw.get("module", self.module), tkw.get("qualname", self.qualname)
        )

    def resolve(self, *anchors: str | _Self, **tkw: _U[_MI.Exist]) -> _Self:
        """Resolve Relative Path to get ModulePath with absolute Path"""
        if self.is_relative:
            return self.evolve(module=self.relative(*anchors, **tkw))
        if tkw.get("ensure_exists") and not self.module_exists():
            raise ModuleRaiser.missing_module(self)
        return self

    def relative(self, *anchors: str | _Self, **tkw: _U[_MI.Exist]) -> str:
        """Directly check Relative Path and provide Name on Success"""
        return _m.resolve_relative(self.module, *self.norm(anchors), **tkw)

    def detect_project(self, *, raise_error=False) -> str:
        """Inspect root package name and compare with absolute module path"""
        detected: str = _m.caller_package(  # MOVE: into _module
            depth=2, excludes=_MI.INTERNAL_MODULES
        )
        if self.is_absolute and detected != (assigned := self.project):
            if raise_error:
                raise ModuleRaiser.project_mismatch(detected, assigned)
        return detected

    def module_exists(self, **tkw: _U[_MI.Package]) -> bool:
        """Check if module spec exists without executing leaf module"""
        return _m.module_exists(self.module, **tkw)

    def importable(self, **tkw: _U[_MI.Package]) -> bool:
        """Verify that the module and all qualname attributes can be imported"""
        if not self.module_exists(**tkw):
            return False
        try:
            self.importing(**tkw)
            return True
        except Exception:
            return False

    def import_module(self, **tkw: _U[_MI.Package]) -> _ModuleType:
        """Provide the imported Module, anchor by package for relative paths"""
        return _m.get_module(self.module, **tkw)

    def importing(self, **tkw: _U[_MI.Package]) -> _Any:
        """Import the Attribute defined by qualname from module, anchor by package if relative"""
        return (
            _m.get_module_by_name(self)
            if self.is_absolute and self.quals
            else _m.extract_from_module(self.module, self.qualname.parts, **tkw)
        )

    def lazy_loader(self, **tkw: _U[_MI.Lazy]) -> _T.Loader:
        """Bind Zero-Arg Closure that imports resolved Target"""
        if _MI.exist(tkw) and not self.importable(**_MI.package(tkw)):
            if self.module_exists(**_MI.package(tkw)):
                raise ModuleRaiser.missing_qualname(self)
            raise ModuleRaiser.missing_module(self)
        call_it: bool = tkw.get("call_it", True)

        def _load() -> _Any:
            target: _Any = self.importing(**_MI.package(tkw))
            return target() if callable(target) and call_it else target

        return _load

    def to_loader(self, **tkw: _U[_MI.LazyLoad]) -> Loader[[], _Any]:
        """Wrap lazy_loader in a memoized, resettable Loader."""
        return Loader(self.lazy_loader(**_MI.lazy(tkw)), **tkw)

    @classmethod
    def norm(cls, anchors: _T.Iter[_Self | str], /) -> _T.Yield[str]:
        """Ensure Anchors are valid module path dot strings"""
        for anchor in anchors:
            normalized: str = _m.normalize_anchor(cls, anchor)
            if DotPath.accepts(normalized):
                yield normalized

    @classmethod
    def identify(cls, target: object, /) -> _Self:
        """Extract ModulePath from Object to Identify"""
        return (
            cls(target.__name__, "")
            if _z.is_module(target)
            else cls(*_m.mod_qual_of_cls(target))
        )

    @classmethod
    def cwd(cls, *, depth: int = 1) -> _Self:
        """Extract current Module/Package of caller as ModulePath"""
        return cls(_m.caller_package(depth + 1))

    @classmethod  # LATER: check by flag if it is importable?
    def parse(cls, target: str, /, **tkw: _U[_MI.RelativeExist]) -> _Self:
        """Parse 'pkg.mod:Cls.attr' or 'pkg.mod' into canonical ModulePath"""
        _dotted = DotPath.double_dot(target, **_MI.allow_rel(tkw, True))
        path: _Self = cls(*_dotted)  # IDEA: include exist check in __new__!
        if _MI.exist(tkw) and not path.module_exists(**_MI.package(tkw)):
            raise ModuleRaiser.missing_module(path)
        return path
