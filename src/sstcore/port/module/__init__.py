"""
Create the ModulePath Setup

                                  DependencyLevel.sstcore.port[0:2]
"""  # TODO:

__all__: list[str] = [
    "DotStr",
    "DotPath",
    "ModulePath",
]
from ._dot import DotPath, DotStr
from ._path import ModulePath
