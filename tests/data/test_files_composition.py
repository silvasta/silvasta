"""
Unit tests for sstcore.data.files

- mixin composition and subclassing

"""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pydantic import BaseModel, Field

import sstcore.data.files as files_pkg
from sstcore.data.files import (
    BaseModelFiles,
    FileQueryMixin,
    FileRegistry,
    FileScanMixin,
    FileSyncMixin,
    ModelFilesMixin,
    SstFile,
    SstFiles,
    SstFilesCore,
)
from sstcore.port.empty import Ghost
from sstcore.port.files import SyncMode

# ---------------------------------------------------------------------------
# Helpers / Realistic Downstream Subclasses (Sachmis-style)
# ---------------------------------------------------------------------------


class CustomFile(SstFile):
    """Downstream SstFile subclass (mirrors SachmisFile)."""

    remote_id: str | None = None


class CustomPlainFiles(SstFiles[CustomFile]):
    """Plain-Python subclass with custom FileT."""

    def _create_local_file(self, path: Path, /) -> CustomFile:
        return CustomFile(path=path, remote_id="local")


class CustomModelFiles(BaseModelFiles[CustomFile]):
    """Pydantic subclass via BaseModelFiles (mirrors SachmisFiles)."""

    project_name: str = "sachmis"

    def _create_local_file(self, path: Path) -> CustomFile:
        return CustomFile(path=path, remote_id="local")


class UnparameterizedModelFiles(BaseModelFiles):
    """Pydantic subclass relying on PEP 695 default type params."""

    label: str = "default"


class DirectMixinModelFiles(
    ModelFilesMixin,
    BaseModel,
    SstFilesCore[CustomFile, Path],
):
    """Custom BaseModel composed directly from ModelFilesMixin + Core."""

    root_dir: Path = Field(default_factory=Path.cwd)
    vault: list[CustomFile] = Field(default_factory=list)
    mode: SyncMode = SyncMode.IGNORE

    def _create_local_file(self, path: Path) -> CustomFile:
        return CustomFile(path=path)


class MinimalRegistry(FileRegistry[SstFile, Path]):
    """Bare FileRegistry subclass to verify abstract hook behavior."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.vault: list[SstFile] = []

    def _create_local_file(self, path: Path, /) -> SstFile:
        return SstFile(path=path)


# ---------------------------------------------------------------------------
# 1. Ghost & Package Export Sanity
# ---------------------------------------------------------------------------


def test_ghost_parametrization_returns_self_and_erases_base() -> None:
    """Subscripting Ghost must keep returning Ghost, never None."""
    assert Ghost[int] is Ghost
    assert Ghost[int, str] is Ghost

    _Base = BaseModel if TYPE_CHECKING else Ghost  # noqa:N806

    class GenericWithGhost[T](_Base[T]):  # ty: ignore
        value: int = 1

    class MixedWithPydantic(BaseModel, GenericWithGhost[str]):
        name: str = "ok"

    obj = MixedWithPydantic()
    assert obj.name == "ok"
    assert obj.value == 1
    assert Ghost not in GenericWithGhost.__mro__


def test_public_all_exports_exist() -> None:
    """Every symbol declared in sstcore.data.files.__all__ is importable."""
    missing = [
        name for name in files_pkg.__all__ if not hasattr(files_pkg, name)
    ]
    assert missing == [], f"Missing exports in __all__: {missing}"


# ---------------------------------------------------------------------------
# 2. Mixin & Metaclass Composition
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "mixin_cls",
    [FileRegistry, FileQueryMixin, FileScanMixin, FileSyncMixin, SstFilesCore],
)
def test_mixins_have_plain_type_metaclass(mixin_cls: type) -> None:
    """Mixins must stay on plain `type` so BaseModel composition never clashes."""
    assert type(mixin_cls) is type


def test_custom_subclass_of_each_concrete_base_is_constructible(
    tmp_path: Path,
) -> None:
    """All concrete entry points and downstream subclasses instantiate cleanly."""
    instances = [
        SstFiles(root_dir=tmp_path),
        CustomPlainFiles(root_dir=tmp_path),
        BaseModelFiles(root_dir=tmp_path),
        CustomModelFiles(root_dir=tmp_path),
        UnparameterizedModelFiles(root_dir=tmp_path),
        DirectMixinModelFiles(root_dir=tmp_path),
        MinimalRegistry(root_dir=tmp_path),
    ]
    for reg in instances:
        assert reg.root_dir == tmp_path
        assert reg.files == []


# ---------------------------------------------------------------------------
# 3. FileRegistry Hook Behavior
# ---------------------------------------------------------------------------


def test_file_registry_base_hook_raises_not_implemented(
    tmp_path: Path,
) -> None:
    """Calling create_local_file without overriding _create_local_file fails."""
    sample = tmp_path / "a.txt"
    sample.write_text("hi")

    class IncompleteRegistry(FileRegistry[SstFile, Path]):
        def __init__(self, root_dir: Path) -> None:
            self.root_dir = root_dir
            self.vault: list[SstFile] = []

    reg = IncompleteRegistry(tmp_path)
    with pytest.raises(NotImplementedError):
        reg.create_local_file(sample)


# ---------------------------------------------------------------------------
# 4. Plain-Python SstFiles Behavior
# ---------------------------------------------------------------------------


def test_sstfiles_and_subclass_file_operations(tmp_path: Path) -> None:
    """SstFiles and CustomPlainFiles attach, query, and scan real files."""
    f1 = tmp_path / "alpha.py"
    f2 = tmp_path / "sub" / "beta.py"
    f2.parent.mkdir()
    f1.write_text("print(1)")
    f2.write_text("print(2)")

    plain = SstFiles.sprout_at(tmp_path)
    assert set(plain.names) == {"alpha.py", "beta.py"}
    assert len(plain.confirmed()) == 2
    assert plain.unconfirmed() == []
    assert [f.name for f in plain.by_name("alpha.py")] == ["alpha.py"]

    custom = CustomPlainFiles.sprout_at(tmp_path)
    assert len(custom.files) == 2
    assert all(isinstance(f, CustomFile) for f in custom.files)
    assert all(f.remote_id == "local" for f in custom.files)


# ---------------------------------------------------------------------------
# 5. Pydantic BaseModelFiles & Sachmis-Style Subclass Behavior
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "model_cls",
    [
        BaseModelFiles,
        CustomModelFiles,
        UnparameterizedModelFiles,
        DirectMixinModelFiles,
    ],
)
def test_pydantic_models_sprout_query_and_roundtrip(
    tmp_path: Path,
    model_cls: type[BaseModel],
) -> None:
    """Pydantic registries support sprout_at, lazy scanner, and JSON roundtrip."""
    doc = tmp_path / "notes.py"
    doc.write_text("x = 1\n")

    reg = model_cls.sprout_at(tmp_path)  # ty:ignore
    assert reg.names == ["notes.py"]
    assert reg.confirmed() == reg.files
    assert reg.paths() == {Path("notes.py")}
    assert reg.paths(resolve=True) == {doc}

    _ = reg.scanner
    payload = reg.model_dump(mode="json")
    assert "vault" in payload
    assert "_scanner" not in payload

    restored = model_cls.model_validate(payload)
    assert restored.root_dir == tmp_path  # ty:ignore
    assert restored.names == ["notes.py"]  # ty:ignore


def test_add_single_sstfile_does_not_unpack_basemodel(tmp_path: Path) -> None:
    """Adding one BaseModel file stores the instance rather than field tuples."""
    f = tmp_path / "single.py"
    f.write_text("pass\n")

    plain = SstFiles(root_dir=tmp_path)
    plain.add(SstFile(path=Path("single.py")))
    assert len(plain.files) == 1
    assert isinstance(plain.files[0], SstFile)

    model = CustomModelFiles(root_dir=tmp_path)
    model.add(CustomFile(path=Path("single.py"), remote_id="r1"))
    assert len(model.files) == 1
    assert isinstance(model.files[0], CustomFile)


def test_pydantic_descriptors_policy_and_item_id(tmp_path: Path) -> None:
    """_item_id and policy descriptors work for reads and instance overrides."""
    reg = CustomModelFiles(root_dir=tmp_path)
    sample = CustomFile(path=Path("sub/doc.py"))

    assert reg._item_id(sample) == Path("sub/doc.py")
    assert reg.policy is not None

    # Verify instance-level override goes through StrategyField.__set__
    reg._item_id = lambda item: item.name
    assert reg._item_id(sample) == "doc.py"


def test_pydantic_files_validation_alias_and_mode_coercion(
    tmp_path: Path,
) -> None:
    """BaseModelFiles accepts `files` alias and resolves SyncMode values."""
    sample = CustomFile(path=Path("x.txt"), remote_id="r1")

    reg = CustomModelFiles(
        root_dir=tmp_path,
        files=[sample],  # type: ignore[call-arg]
        mode=SyncMode.IGNORE,
        project_name="sachmis-test",
    )
    assert reg.project_name == "sachmis-test"
    assert len(reg.files) == 1
    assert isinstance(reg.files[0], CustomFile)
    assert reg.files[0].remote_id == "r1"
