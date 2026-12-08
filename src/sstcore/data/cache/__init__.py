"""
Store Data in Temporary Location

- scanner: Provide the FolderScanner with persistent local storage

                                  DependencyLevel.sstcore.data[4:0]
"""

__all__: list[str] = [
    "DiskScanCache",
    "ScanRecord",
]
from ._record import ScanRecord
from ._scanner import DiskScanCache
