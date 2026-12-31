"""
Assemble and Expose the ModulePath Setup

                                  DependencyLevel.sstcore.port[0:2]
"""

__all__: list[str] = [
    "DotStr",
    "DotPath",
    "ModulePath",
    "is_module",
]
from ._dot import DotPath, DotStr
from ._func import is_module
from ._path import ModulePath
