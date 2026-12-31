"""
Support Handling of Python package.module:Object Paths

                                DependencyLevel.sstcore.port[0.2:0]
"""

__all__: list[str] = [
    "ModulePathError",
    "ModuleRaiser",
    "ModuleInputs",
]

from typing import Any

from typing_extensions import TypedDict

from ...zero import VOID
from ...zero import Types as _T  # noqa: N814
from ...zero._announce import _Stringable
from ..error import SstPortError
from ..essentials._hashed import PresetMeta
from ..format import FORMAT_GATE, FormatFrame, FormatGate
from ..loader import LoaderInputs
from ..raising import RaiserField, RaiserMeta, RaiserParams

MODULE_GATE: FormatGate = FORMAT_GATE.derive(
    default_frame=FormatFrame.BARE,
)
DOT_GATE: FormatGate = FORMAT_GATE.derive(
    exclude="e", default_frame=FormatFrame.BARE
)


class ModulePathError(SstPortError):
    """Base error for ModulePath and DotPath operations"""


class ModuleRaiser(metaclass=RaiserMeta):
    """Structured error definitions for DotPath and ModulePath"""

    _error = ModulePathError

    invalid_dot = RaiserField[[_Stringable]](
        ValueError, "Invalid dotted Python path: {target}"
    )
    invalid_segment = RaiserField[[Any, Any]](
        ValueError, "Invalid dotted segment: {base}::{sub}"
    )
    invalid_path = RaiserField[[str, str]](
        ValueError, "Invalid ModulePath: module={module}, qualname={qualname}"
    )

    @RaiserField.deco(
        TypeError,
        "Expected ModulePath or str, got {anchor_type}: {anchor}",
    )
    def normalize_anchor(anchor: Any):  # noqa:N805
        return RaiserParams.create(text_args=(type(anchor).__name__, anchor))

    missing_module = RaiserField[[Any]](ImportError, "Module not found: {path}")
    missing_qualname = RaiserField(
        ImportError, "Qualname not found on module: {path}"
    )
    unresolved_relative = RaiserField[[Any, Any]](
        ImportError, "Cannot resolve relative {module} from {anchors}"
    )
    project_mismatch = RaiserField[[Any, Any]](
        RuntimeError,
        "Project mismatch: detected={detected}, assigned={assigned}",
    )


class ModuleInputs(metaclass=PresetMeta):
    """Collect Internal Presets, Types, Kwargs..."""

    type Double[T] = tuple[T, T]

    class _ModuleQualname(TypedDict, total=False):
        module: str
        qualname: str

    class _RelativeOk(TypedDict, total=False):
        allow_relative: bool

    class _Package(TypedDict, total=False):
        package: str

    class _Exist(TypedDict, total=False):
        ensure_exists: bool

    class _Lazy(_Package, _Exist, total=False):
        call_it: bool

    #  LINE: -- closed -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    # TASK: use again the closed ones as default, less skips

    class ModuleQualname(_ModuleQualname, closed=True): ...

    class RelativeOk(_RelativeOk, closed=True): ...

    class Exist(_Exist, total=False, closed=True): ...

    # TODO: don't forget package, otherwise exists makes less sense
    class RelativeExist(_RelativeOk, _Exist, total=False, closed=True): ...

    class Package(_Package, total=False, closed=True): ...

    class AcceptIf(_RelativeOk, total=False, closed=True):
        require_qual: bool

    class Lazy(_Lazy, total=False, closed=True): ...

    class LazyLoad(_Lazy, LoaderInputs.Extras, total=False, closed=True): ...

    INTERNAL_MODULES: set[str] = {
        __name__,
        "sstcore.port.modulepath",
        "sstcore.util.path._module",
        "sstcore.util.path._modulecast",
    }

    @staticmethod
    def exist(tkw: _Exist, default: bool = False) -> bool:
        return tkw.get("ensure_exists", default)

    @staticmethod
    def allow_rel(tkw: _RelativeOk, default: bool = True, /) -> _RelativeOk:
        return {"allow_relative": tkw.get("allow_relative", default)}

    @staticmethod
    def package(tkw: _T.StrMap) -> Package:
        return {"package": package} if (package := tkw.get("package")) else {}

    @staticmethod
    def lazy(tkw: _T.StrMap) -> Lazy:
        unpacked: ModuleInputs.Lazy = {
            "package": tkw.get("package", VOID),
            "call_it": tkw.get("call_it", VOID),
            "ensure_exists": tkw.get("ensure_exists", VOID),
        }
        return _unvoid(unpacked)


def _unvoid[TD](data: TD, /) -> TD:  # CHECK: reusable?
    return {k: v for k, v in data.items() if v is not VOID}  # ty:ignore


_MI = ModuleInputs
