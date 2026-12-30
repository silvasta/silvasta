"""
Unit tests for sstcore.port.module:
- DotPath (_dot.py)
- Helper functions (_func.py)
- ModulePath (_path.py)
- ModuleInputs & ModuleRaiser contracts (_define.py)
"""

from __future__ import annotations

import importlib.util
import math
from typing import Any

import pytest

import sstcore.port.module._dot as dot_mod
from sstcore.port.module import DotPath, ModulePath, is_module
from sstcore.port.module import _func as mfunc
from sstcore.port.module._define import ModuleInputs


class DummyEntity:
    """Top-level helper class for identification, import, and loader tests."""

    class Nested:
        value = 99

    def method(self) -> str:
        return "ok"

    @staticmethod
    def factory() -> int:
        return 42


def dummy_fn() -> str:
    return "called"


# =============================================================================
# 1. DotPath: Validation, Constructors, Properties, Operations & Formatting
# =============================================================================


@pytest.mark.parametrize(
    ("raw", "allow_rel", "expected"),
    [
        ("package.module.sub", False, True),
        ("hello", False, True),
        ("_private._sub", False, True),
        (".module", False, False),
        (".module", True, True),
        ("..pkg.mod", True, True),
        ("...", True, False),
        ("", False, False),
        ("", True, False),
        ("hello..", False, False),
        ("a..b", False, False),
        ("pkg.class.sub", False, False),  # Python keyword
        ("pkg.mod:Cls", False, False),  # ':' not valid in DotPath
        ("123invalid", False, False),
    ],
)
def test_dotpath_accepts_and_init(
    raw: str, allow_rel: bool, expected: bool
) -> None:
    assert DotPath.accepts(raw, allow_relative=allow_rel) is expected
    if expected:
        dp = DotPath(raw, allow_relative=allow_rel)
        assert dp == raw
        assert isinstance(dp, str)
    elif raw:
        with pytest.raises(ValueError):
            DotPath(raw, allow_relative=allow_rel)


def test_dotpath_empty_and_constructors() -> None:
    empty = DotPath.empty()
    assert empty == ""
    assert DotPath("") == ""
    assert tuple(empty.parts) == ()
    assert empty.depth == 0
    assert empty.is_relative is False
    assert empty.is_absolute is True

    abs_dp = DotPath.abs("a.b.c")
    assert abs_dp == "a.b.c"
    assert abs_dp.depth == 0
    assert abs_dp.is_absolute is True
    assert abs_dp.is_relative is False
    assert tuple(abs_dp.parts) == ("a", "b", "c")

    with pytest.raises(ValueError):
        DotPath.abs(".relative")

    rel_dp = DotPath.rel("..pkg.sub")
    assert rel_dp == "..pkg.sub"
    assert rel_dp.is_relative is True
    assert rel_dp.is_absolute is False
    assert rel_dp.depth == 2
    assert tuple(rel_dp.parts) == ("pkg", "sub")

    assert DotPath.merge(".a.", ".b.c.") == "a.b.c"


def test_dotpath_truediv() -> None:
    abs_dp = DotPath("pkg.mod")
    assert abs_dp / "sub" == "pkg.mod.sub"
    assert abs_dp / "sub.leaf" == "pkg.mod.sub.leaf"

    rel_dp = DotPath.rel("..pkg.sub")
    extended = rel_dp / "leaf"
    assert extended == "..pkg.sub.leaf"
    assert extended.is_relative is True
    assert extended.depth == 2

    assert DotPath.empty() / "root" == "root"

    with pytest.raises(ValueError):
        _ = rel_dp / ".invalid_rel"

    with pytest.raises(ValueError):
        _ = abs_dp / "bad..seg"


@pytest.mark.parametrize(
    ("raw", "allow_rel", "expected"),
    [
        ("pkg.mod:Cls.sub", False, ("pkg.mod", "Cls.sub")),
        ("  pkg.mod:Cls  ", False, ("pkg.mod", "Cls")),
        ("pkg.mod", False, ("pkg.mod", "")),
        (".mod:Cls", False, ("", "")),
        (".mod:Cls", True, (".mod", "Cls")),
        ("pkg.mod:", False, ("", "")),
        ("pkg.mod:.Cls", True, ("", "")),
        (":Cls", False, ("", "")),
        ("pkg.mod:Cls:extra", False, ("", "")),
    ],
)
def test_dotpath_double_dot(
    raw: str, allow_rel: bool, expected: tuple[str, str]
) -> None:
    mod, qual = DotPath.double_dot(raw, allow_relative=allow_rel)
    assert isinstance(mod, DotPath)
    assert isinstance(qual, DotPath)
    assert (mod, qual) == expected


def test_dotpath_formatting() -> None:
    dp = DotPath("pkg.mod.leaf")
    rel = DotPath.rel("..pkg.leaf")

    assert f"{dp}" == "pkg.mod.leaf"
    assert f"{dp:t}" == "leaf"
    assert f"{DotPath.empty():t}" == ""
    assert "parts=3" in f"{dp:v}"
    assert "depth=2" in f"{rel:v}"
    assert "parts=2" in f"{rel:v}"


# =============================================================================
# 2. Low-level Helper Functions (_func.py)
# =============================================================================


def test_func_is_module_and_loading() -> None:
    assert is_module(math) is True
    assert is_module(DummyEntity) is False
    assert is_module("math") is False

    assert mfunc.find_module("math:sqrt") is math.sqrt
    assert mfunc.load_module("math") is math
    assert mfunc.load_module("._dot", package="sstcore.port.module") is dot_mod

    assert mfunc.module_exists("math") is True
    assert mfunc.module_exists("._dot", package="sstcore.port.module") is True
    assert mfunc.module_exists("non_existent_pkg_xyz_999") is False

    assert mfunc.module_extract("math", ("sqrt",)) is math.sqrt
    assert (
        mfunc.module_extract(
            "._dot", ("DotPath",), package="sstcore.port.module"
        )
        is DotPath
    )


def test_func_resolve_relative() -> None:
    assert mfunc.resolve_relative("math") == "math"
    assert (
        mfunc.resolve_relative("._dot", "sstcore.port.module")
        == "sstcore.port.module._dot"
    )
    assert (
        mfunc.resolve_relative(
            "._imaginary", "sstcore.port.module", ensure_exists=False
        )
        == "sstcore.port.module._imaginary"
    )

    with pytest.raises(ImportError):
        mfunc.resolve_relative("non_existent_pkg_xyz_999", ensure_exists=True)

    with pytest.raises(ImportError):
        mfunc.resolve_relative(
            "._imaginary", "sstcore.port.module", ensure_exists=True
        )


def test_func_helpers() -> None:
    assert mfunc.trim_to_next_public(("sstcore", "port", "_priv", "_sub")) == [
        "sstcore",
        "port",
    ]
    assert mfunc.trim_to_next_public(("_only_priv",)) == ["_only_priv"]
    assert mfunc.trim_to_next_public(("a", "b")) == ["a", "b"]

    assert mfunc.normalize_anchor(ModulePath, ModulePath("a.b", "C")) == "a.b"
    assert mfunc.normalize_anchor(ModulePath, "a.b") == "a.b"
    with pytest.raises(TypeError):
        mfunc.normalize_anchor(ModulePath, 123)

    mod, qual = mfunc.mod_qual_of_cls(DummyEntity())
    assert mod == __name__
    assert qual == "DummyEntity"

    pkg = mfunc.caller_package()
    assert isinstance(pkg, str) and bool(pkg)


# =============================================================================
# 3. ModulePath: Syntax, Parsing, Properties, Evolution & Formatting
# =============================================================================


@pytest.mark.parametrize(
    ("raw", "kwargs", "expected"),
    [
        ("package.module.sub", {}, True),
        ("package.module.sub", {"require_qual": True}, False),
        ("package.module.sub:Cls", {"require_qual": True}, True),
        ("module:Cls.sub_attr", {"require_qual": True}, True),
        (".module:Cls", {}, True),  # allow_relative defaults to True
        (".module:Cls", {"allow_relative": False}, False),
        (".module:Cls", {"allow_relative": True, "require_qual": True}, True),
        ("package:Cls:", {}, False),
        ("package:Cls:attr", {}, False),
        ("package.for:Cls", {}, False),
        ("hello..", {}, False),
        ("", {}, False),
    ],
)
def test_modulepath_accepts(
    raw: str, kwargs: dict[str, bool], expected: bool
) -> None:
    assert ModulePath.accepts(raw, **kwargs) is expected


def test_modulepath_invalid_construction() -> None:
    with pytest.raises(ValueError):
        ModulePath("", "Cls")

    with pytest.raises(ValueError):
        ModulePath("pkg.for", "Cls")

    with pytest.raises(ValueError):
        ModulePath("pkg.mod", ".RelQual")


def test_modulepath_properties_and_truediv() -> None:
    mp = ModulePath.parse("sstcore.port._private:MyCls.method")
    mod, qual = mp  # NamedTuple unpacking

    assert mod == "sstcore.port._private"
    assert qual == "MyCls.method"
    assert mp.project == "sstcore"
    assert mp.modules == ("sstcore", "port", "_private")
    assert mp.submodules == ("port", "_private")
    assert mp.public == "sstcore.port"
    assert mp.quals == ("MyCls", "method")
    assert mp.target == "method"
    assert mp.depth == 0
    assert mp.is_absolute is True
    assert mp.is_relative is False
    assert mp.dotted == "sstcore.port._private.MyCls.method"
    assert mp.concatenating("/") == "sstcore.port._private/MyCls.method"
    assert str(mp) == "sstcore.port._private:MyCls.method"

    # Relative path properties
    rel = ModulePath.parse("..util._helper:Func", allow_relative=True)
    assert rel.is_relative is True
    assert rel.is_absolute is False
    assert rel.depth == 2
    assert rel.project == ""
    assert rel.submodules == ("util", "_helper")
    assert rel.public == "util"
    assert rel.target == "Func"

    # No-qualname path
    bare = ModulePath("math")
    assert bare.quals == ()
    assert bare.target == ""
    assert bare.dotted == "math"
    assert str(bare) == "math"

    # __truediv__ DSL: module ext, qualname replace (:), qualname ext (::)
    assert str(mp / "sub") == "sstcore.port._private.sub:MyCls.method"
    assert str(mp / ":OtherCls") == "sstcore.port._private:OtherCls"
    assert (
        str(mp / "::sub_attr") == "sstcore.port._private:MyCls.method.sub_attr"
    )
    assert str(mp / "sub" / ":") == "sstcore.port._private.sub"
    assert str(bare / "::sqrt") == "math:sqrt"


def test_modulepath_evolve_and_norm() -> None:
    mp = ModulePath("a.b", "Cls")
    assert mp.evolve(module="x.y") == ModulePath("x.y", "Cls")
    assert mp.evolve(qualname="Other") == ModulePath("a.b", "Other")
    assert mp.evolve(qualname="") == ModulePath("a.b", "")

    anchors = list(
        ModulePath.norm(
            [ModulePath("a.b", "C"), "c.d", ".rel_ignored", "bad.."]
        )
    )
    assert anchors == ["a.b", "c.d"]

    with pytest.raises(TypeError):
        list(ModulePath.norm([123]))  # type: ignore[list-item]


def test_modulepath_parse_flags() -> None:
    assert ModulePath.parse("math", ensure_exists=True) == ModulePath(
        "math", ""
    )
    assert ModulePath.parse("._dot:DotPath", allow_relative=True) == ModulePath(
        "._dot", "DotPath"
    )
    assert ModulePath.parse(
        "._dot:DotPath",
        allow_relative=True,
        ensure_exists=True,
        package="sstcore.port.module",
    ) == ModulePath("._dot", "DotPath")

    with pytest.raises(ValueError):
        ModulePath.parse("._dot:DotPath", allow_relative=False)

    with pytest.raises(ImportError):
        ModulePath.parse("non_existent_pkg_xyz_999", ensure_exists=True)


def test_modulepath_formatting() -> None:
    mp = ModulePath("sstcore.port._private", "MyCls.method")
    bare = ModulePath("sstcore.port")
    rel = ModulePath(".._priv", "Fn")

    assert f"{mp}" == "sstcore.port._private:MyCls.method"
    assert f"{mp:t}" == "method"
    assert f"{bare:t}" == "port"
    assert f"{mp:q}" == "sstcore.port:MyCls.method"
    assert "public=sstcore.port" in f"{mp:e}"
    assert "project=sstcore" in f"{bare:e}"
    assert "relative depth=2" in f"{rel:e}"
    assert "module='sstcore.port._private'" in f"{mp:v}"
    assert "qualname='MyCls.method'" in f"{mp:v}"
    assert "depth=2" in f"{rel:v}"


# =============================================================================
# 4. Object Identification, CWD & Project Detection
# =============================================================================


@pytest.mark.parametrize(
    ("obj", "expected_mod", "expected_qual"),
    [
        (math, "math", ""),
        (DummyEntity, __name__, "DummyEntity"),
        (DummyEntity(), __name__, "DummyEntity"),
        (DummyEntity.Nested, __name__, "DummyEntity.Nested"),
        (DummyEntity.method, __name__, "DummyEntity.method"),
        (DummyEntity().method, __name__, "DummyEntity.method"),
        (dummy_fn, __name__, "dummy_fn"),
        (ModulePath("a.b", "C"), ModulePath.__module__, "ModulePath"),
    ],
)
def test_modulepath_identify(
    obj: Any, expected_mod: str, expected_qual: str
) -> None:
    mp = ModulePath.identify(obj)
    assert mp.module == expected_mod
    assert mp.qualname == expected_qual


def test_modulepath_identify_local_class() -> None:
    """Locally defined classes (<locals>) should strip <locals> cleanly."""

    class LocalEntity:
        pass

    mp = ModulePath.identify(LocalEntity())
    assert mp.module == __name__
    assert mp.qualname == "LocalEntity"


def test_cwd_and_detect_project() -> None:
    cwd = ModulePath.cwd()
    assert cwd.module != ""

    mp = ModulePath("unrelated_project_xyz.mod")
    detected = mp.detect_project(raise_error=False)
    assert isinstance(detected, str) and bool(detected)

    with pytest.raises(RuntimeError):
        mp.detect_project(raise_error=True)


# =============================================================================
# 5. Resolution, Existence, Importing & Lazy Loaders
# =============================================================================


def test_resolve_relative_and_absolute() -> None:
    rel = ModulePath.parse("._dot:DotPath", allow_relative=True)

    resolved_str = rel.resolve("sstcore.port.module")
    assert resolved_str == ModulePath("sstcore.port.module._dot", "DotPath")
    assert resolved_str.importable() is True

    resolved_mp = rel.resolve(ModulePath("sstcore.port.module"))
    assert resolved_mp == resolved_str

    # Absolute path returns self unchanged
    abs_mp = ModulePath("math", "sqrt")
    assert abs_mp.resolve(ensure_exists=True) is abs_mp

    # Unresolvable / missing targets
    with pytest.raises(ImportError):
        ModulePath("non_existent_pkg_xyz_999").resolve(ensure_exists=True)

    with pytest.raises(ImportError):
        ModulePath("._does_not_exist").resolve(
            "sstcore.port.module", ensure_exists=True
        )

    # ensure_exists=False allows resolving synthetic module names
    synthetic = ModulePath("._synthetic", "Cls").resolve(
        "sstcore.port.module", ensure_exists=False
    )
    assert synthetic == ModulePath("sstcore.port.module._synthetic", "Cls")


def test_existence_and_importing() -> None:
    valid = ModulePath("math", "sqrt")
    missing_attr = ModulePath("math", "non_existent_func")
    missing_mod = ModulePath("non_existent_pkg_xyz_999", "Cls")
    rel = ModulePath("._dot", "DotPath")

    assert valid.module_exists() is True
    assert valid.importable() is True
    assert valid.import_module() is math
    assert valid.importing() is math.sqrt

    assert rel.module_exists(package="sstcore.port.module") is True
    assert rel.importable(package="sstcore.port.module") is True
    assert rel.import_module(package="sstcore.port.module") is dot_mod
    assert rel.importing(package="sstcore.port.module") is DotPath

    assert missing_attr.module_exists() is True
    assert missing_attr.importable() is False

    assert missing_mod.module_exists() is False
    assert missing_mod.importable() is False

    # Nested stdlib module
    nested = ModulePath("importlib.util", "find_spec")
    assert nested.importing() is importlib.util.find_spec


def test_lazy_loader_and_to_loader() -> None:
    fn_mp = ModulePath("math", "sqrt")
    fn_loader = fn_mp.lazy_loader(call_it=False, ensure_exists=True)
    assert fn_loader() is math.sqrt

    factory_mp = ModulePath.identify(DummyEntity.factory)
    val_loader = factory_mp.lazy_loader(call_it=True, ensure_exists=True)
    assert val_loader() == 42

    rel_loader = ModulePath("._dot", "DotPath").lazy_loader(
        package="sstcore.port.module", call_it=False, ensure_exists=True
    )
    assert rel_loader() is DotPath

    # Missing attribute vs missing module errors
    with pytest.raises(ImportError):
        ModulePath("math", "non_existent_func").lazy_loader(ensure_exists=True)

    with pytest.raises(ImportError):
        ModulePath("non_existent_pkg_xyz_999", "Cls").lazy_loader(
            ensure_exists=True
        )

    # Memoized Loader wrapper (no extra kwargs to avoid forwarding issues)
    loader = factory_mp.to_loader()
    assert loader() == 42


# =============================================================================
# 6. ModuleInputs Helpers (_define.py)
# =============================================================================


def test_module_inputs_helpers() -> None:
    assert ModuleInputs.exist({}) is False
    assert ModuleInputs.exist({}, default=True) is True
    assert ModuleInputs.exist({"ensure_exists": True}) is True

    assert ModuleInputs.allow_rel({}) == {"allow_relative": True}
    assert ModuleInputs.allow_rel({}, False) == {"allow_relative": False}
    assert ModuleInputs.allow_rel({"allow_relative": False}) == {
        "allow_relative": False
    }

    assert ModuleInputs.package({}) == {}
    assert ModuleInputs.package({"package": "sstcore.port"}) == {
        "package": "sstcore.port"
    }

    assert ModuleInputs.lazy(
        {"package": "pkg", "call_it": False, "unrelated": 123}
    ) == {"package": "pkg", "call_it": False}
