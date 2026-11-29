"""
Handle basic File System Operations, find and extract from Paths

                                  DependencyLevel.sstcore.util[4.X]
"""

__all__: list[str] = [
    "PathCaster",
    "PathSpec",
    "PathArg",
    "PathTypes",
    # modulepaths
    "ModuleCaster",
    "ModuleSpec",
    "ModuleArg",
    "ModuleTypes",
    # search
    "recursive_root",
    "recursive_parent",
    "any_root",
    "find_project_root",
    "get_project_root",
    # pyproject.toml
    "pytoml",
    "ProjectInfo",
    "pyproject_path",
    "pyproject_name",
    "pyproject_sns",
    # homes
    "XdgDefaults",
    "XdgHomes",
    "HomeDirs",
]
from . import _toml as pytoml
from ._modulecast import ModuleArg, ModuleCaster, ModuleSpec, ModuleTypes
from ._pathcast import PathArg, PathCaster, PathSpec, PathTypes
from ._search import (
    any_root,
    find_project_root,
    get_project_root,
    recursive_parent,
    recursive_root,
)
from ._toml import ProjectInfo, pyproject_name, pyproject_path, pyproject_sns
from ._xdg import HomeDirs, XdgDefaults, XdgHomes
