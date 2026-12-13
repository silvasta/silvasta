"""
Find project root with pyproject.toml and extract data

- Transform to SimpleNamespace with dot access
- Jump to any section or value but try to avoid AttributeErrors

                           DependencyLevel.sstcore.util.path[4.X.1]
"""

__all__: list[str] = [
    "pyproject_path",
    "load_toml",
    "pyproject_toml",
    "pyproject_sns",
    "dict_to_sns",
    "pyproject_name",
    "pyproject_version",
    "pyproject_log_section",
]


import importlib.metadata as _imd
import re
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar, NamedTuple, Self

from loguru import logger

from ...brick import reflect
from ...brick.color.box import Colors
from ...port.color import Color
from ...port.config import ProjectInformation
from ...port.empty import MayNot
from ...port.link import portlink
from ._search import get_project_root

# LATER: somehow integrate: from ...port.modulepath import DotPath

_c = Colors()


class ProjectTheme(NamedTuple):
    project: Color = Color.WHITE
    numbers: Color = Color.AZURE
    alpha: Color = Color.ORANGE
    beta: Color = Color.TEAL
    rc: Color = Color.SLATE
    dev: Color = Color.SLATE
    post: Color = Color.SLATE
    default: Color = Color.AZURE

    def get(self, key: str, default: MayNot[Color] = None, /) -> Color:
        return {
            "a": self.alpha,
            "b": self.beta,
            "rc": self.rc,
            "dev": self.dev,
            "post": self.post,
        }.get(key, default or self.default)


class DotVersion(str):
    """Parse dotted Version String with optional suffix"""

    __slots__ = ()

    REGEX: re.Pattern[str] = re.compile(
        pattern=r"^(?P<release>\d+(?:\.\d+)*)"
        r"(?:\.?(?P<tag>a|alpha|b|beta|rc|dev|post)(?P<pre_num>\d*))?$"
    )
    _theme: ClassVar[ProjectTheme] = ProjectTheme()

    def __new__(cls, target: str = "v0.0.0a1", /, **__) -> Self:
        """Normalize and Validate"""
        if not cls.accepts(cleaned := target.strip().lstrip("v")):
            raise ValueError(f"Invalid version string: {target!r}")
        return super().__new__(cls, object=cleaned)

    def __init__(self, _target: str, /, *, theme: MayNot[ProjectTheme] = None):
        if theme:
            type(self)._theme = theme

    def __rich__(self) -> str:
        _release, _raw_tag, _pre_num = self.parts()
        numbers: str = ".".join(
            _c(num, self._theme.numbers) for num in _release.split(".")
        )
        return _c(f"v{numbers}{_raw_tag}{_pre_num}", self._theme.get(self.tag))

    @staticmethod
    def accepts(target: str, /) -> bool:
        """Is the Target a legal project version identifier?"""
        return bool(DotVersion.REGEX.match(target))

    def parts(self) -> tuple[str, str, str]:
        if match := self.REGEX.match(self):
            _get = self._bind(match)
            return _get("release"), _get("tag"), _get("pre_num")
        return f"{self}", "", ""

    @staticmethod
    def _bind(match: re.Match) -> Callable[[str], str]:
        return lambda key: match.group(key) or ""

    @property
    def release(self) -> str:
        """Numeric dotted core: 0.0.0"""
        return self.parts()[0]

    @property
    def tag(self) -> str:
        """Normalize pre-release tag: a, b, rc, dev, post (or empty '')"""
        raw_tag: str = self.parts()[1]
        return {"alpha": "a", "beta": "b"}.get(raw_tag, raw_tag)

    @property
    def suffix(self) -> str:
        """Full pre-release suffix: a1 (or empty '')"""
        _, _raw_tag, _pre_num = self.parts()
        return f"{_raw_tag}{_pre_num}"


@portlink(ProjectInformation)
@dataclass
class ProjectInfo:
    """Check toml to provide Config and Printer with Info"""

    # NEXT: add home_setup, maybe paths, store here for config and printer

    name: str = "sstcore"
    distribution: str = "silvasta"
    version: DotVersion = DotVersion("0.0.0")

    Theme: ClassVar[type[ProjectTheme]] = ProjectTheme
    _theme: ClassVar[Theme] = Theme()

    def __post_init__(self) -> None:
        self.version = DotVersion(f"{self.version}", theme=self._theme)

    def __str__(self):
        return f"{self.name} v{self.version}"

    def __rich__(self) -> str:
        name: str = _c(self.name, self._theme.project)
        return f"{name} {reflect.rich(self.version)}"

    @classmethod
    def collect(
        cls, name: str = "", distribution_name="", /, *, strict=True
    ) -> Self:
        """Create from given names or Extract from pyproject.toml"""
        try:
            name: str = name or pyproject_name()
            distribution_name: str = distribution_name or name
            info: Self = cls(name, distribution_name)
        except Exception as error:
            if strict:
                raise RuntimeError("Project Name Missing!") from error
            info: Self = cls()
        return info.update_version()

    def update_version(self, log: bool = False) -> Self:
        try:
            if version := _imd.version(distribution_name=self.distribution):
                self.version: DotVersion = DotVersion(version)
        except _imd.PackageNotFoundError:
            if log:
                # NEXT: create HomeDirs
                logger.warning(
                    f"Package '{self.name}' not installed in this environment. "
                    "Are you running in dev mode without 'uv tool install -e .'?"
                )
        return self


def pyproject_path() -> Path:
    """Path to own pyproject.toml file"""
    return get_project_root(indicator="pyproject.toml") / "pyproject.toml"


@lru_cache(maxsize=1)
def load_toml(toml_path: Path) -> dict:
    """Reads and caches toml file as nested dict"""
    if not toml_path.exists():
        raise FileNotFoundError(f"Invalid {toml_path=}")
    with open(toml_path, "rb") as file:
        return tomllib.load(file)


@lru_cache(maxsize=1)
def pyproject_toml(pyproject_toml_path: Path | None = None) -> dict:
    """Read and cache pyproject.toml from path or try recursive path search"""
    path_to_load: Path = pyproject_toml_path or pyproject_path()
    return load_toml(path_to_load)


def pyproject_sns(pyproject_toml_path: Path | None = None) -> SimpleNamespace:
    """Transform pyproject.toml into SimpleNamespace with dot access"""
    toml: dict = pyproject_toml(pyproject_toml_path)
    return dict_to_sns(toml)


def dict_to_sns(data):
    """Transform nested dict to SimpleNamespace with dot access"""
    if isinstance(data, dict):
        # Recursive conversion of dict to unpack all nested values
        return SimpleNamespace(**{k: dict_to_sns(v) for k, v in data.items()})
    elif isinstance(data, list):
        # Recursive conversion of lists in case they contain dicts
        return [dict_to_sns(i) for i in data]
    else:
        return data


def pyproject_name(pyproject_toml_path: Path | None = None) -> str:
    """Fetches project metadata from: [project] in pyproject.toml"""
    pyproject_file: SimpleNamespace = pyproject_sns(pyproject_toml_path)
    return pyproject_file.project.name


def pyproject_version(pyproject_toml_path: Path | None = None) -> str:
    """Fetches project metadata from: [project] in pyproject.toml"""
    pyproject_file: SimpleNamespace = pyproject_sns(pyproject_toml_path)
    return pyproject_file.project.version


def pyproject_log_section(
    pyproject_toml_path: Path | None = None,
) -> SimpleNamespace:
    """Fetches from: [tool.sstcore.logging] in pyproject.toml"""
    pyproject: SimpleNamespace = pyproject_sns()
    tool_project_section: SimpleNamespace = getattr(
        pyproject.tool, pyproject_name(pyproject_toml_path)
    )
    return tool_project_section.logging
