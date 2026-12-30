"""
Assemble and Expose the ModulePath Setup

                                  DependencyLevel.sstcore.port[0:2]
"""

# AI: one top-level module/package for ModulePath is required
# - everything else can be placed wherever it fits best

""" TEMPORARY INFO (ModulePath outcommented) -> only structures.enum needs ModulePath (so far)
⇒  tc
error[missing-module-member]: Module `sstcore.port.module` has no member `ModulePath`
  --> /home/silvan/PolyBox/Code/sstcore/latest/examples/show_the_module_paths.py:11:42
   |
11 | from sstcore.port.module import DotPath, ModulePath
   |                                          ^^^^^^^^^^

error[missing-module-member]: Module `sstcore.port.module` has no member `ModulePath`
  --> /home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/brick/color/_colorize.py:27:28
   |
27 | from ...port.module import ModulePath
   |                            ^^^^^^^^^^

error[missing-module-member]: Module `sstcore.port.module` has no member `ModulePath`
  --> /home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/port/event/_param.py:36:22
   |
36 | from ..module import ModulePath
   |                      ^^^^^^^^^^

error[missing-module-member]: Module `sstcore.port.module` has no member `ModulePath`
  --> /home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/port/inspecting.py:31:21
   |
31 | from .module import ModulePath as _ModulePath
   |                     ^^^^^^^^^^^^^^^^^^^^^^^^^

error[missing-module-member]: Module `sstcore.port.module` has no member `ModulePath`
  --> /home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/port/structures/enum/_field.py:20:23
   |
20 | from ...module import ModulePath
   |                       ^^^^^^^^^^

error[missing-module-member]: Module `sstcore.port.module` has no member `ModulePath`
  --> /home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/util/path/_module.py:26:28
   |
26 | from ...port.module import ModulePath
   |                            ^^^^^^^^^^

error[missing-module-member]: Module `sstcore.port.module` has no member `ModulePath`
  --> /home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/util/path/_modulecast.py:22:28
   |
22 | from ...port.module import ModulePath
   |                            ^^^^^^^^^^

error[missing-module-member]: Module `sstcore.port.module` has no member `ModulePath`
  --> /home/silvan/PolyBox/Code/sstcore/latest/src/sstcore/util/path/guard/_stubguard.py:15:38
   |
15 | from ....port.module import DotPath, ModulePath
   |                                      ^^^^^^^^^^

Found 8 diagnostics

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
