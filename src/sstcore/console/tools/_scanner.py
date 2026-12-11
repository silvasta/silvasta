"""
Scan Folder and assemble Summary

- use scanner with predefined filter to get Paths
- build PathTree and select from TUI
- write (plain text files) to combined_summary file
  - use suffix [.md .txt .xml] to dispatch_summary type

"""

__all__: list[str] = [
    "folder_scanner",
]

from pathlib import Path

import typer

from ...error import TuiSelectorError
from ...port.color import Color
from ...port.printer import Print
from ...port.scanner import ScanCaching, ScanMode
from ...util.filter import PathFilter
from ...util.path.guard import PathGuard
from ...util.scan import FolderScanner, SummaryFile
from ..select import TreeSelectorApp, selector
from ..tui._cache import CacheManagerApp


def folder_scanner(
    scan_root: Path,
    output_file: Path,
    cache: ScanCaching,
    filter: PathFilter,
    printer: Print,
    preset: str = "",
    select_cache: bool = False,
    manage_cache: bool = False,
    sort: str = TreeSelectorApp.Sort.SELECTION,
    scan_mode: ScanMode = ScanMode.READ,
):
    """Launch Scanner, select from Filesystem Tree and write to file"""

    with cache:
        if manage_cache:
            _chosen = CacheManagerApp(cache=cache, scan_root=scan_root).run()
            # NEXT:
            # NEXT:
            # NEXT:
            if not _chosen:
                return  # user pressed 'q' after editing; context manager saves changes
            preset: str = _chosen  # user pressed Enter -> jump straight into TreeSelectorApp

        selector = TreeSelectorApp(
            sst_tree=FolderScanner(scan_root, filter).tree(),
            sort_method=sort,
            pre_select=_select_preset(cache, printer, preset, select_cache),
        )
        if not (selected_files := selector.run()):
            printer.warn("No files selected...")
            raise typer.Exit()

        printer.lines.len("Selected Files", selected_files, color=Color.PURPLE)
        new_preset_name: str = input("New Preset Name (Enter to confirm): ")
        cache.save(selected_files, new_preset_name)  # LATER: make this Panel?
        printer(cache)
        printer(cache.names)

    summary: SummaryFile = SummaryFile.scan(
        output_file, selected_files, local_root=scan_root, scan_mode=scan_mode
    )
    summary.write()

    printer.dip(
        "Summary File created!", f" Total Lines: {len(summary)}", color="green"
    )
    printer.panel(
        output_file,
        PathGuard.relative(output_file, strict=False),
        color=Color.BLUE,
        # topic="Results",# TASK: fix the DTO input, topic/title/color specific
    )
    printer.lines(f"nvim {output_file}", color=Color.BLUE)


def _select_preset(
    cache: ScanCaching, printer: Print, preset: str, select_cache: bool
) -> list[Path]:
    """Launch Picker or find by Preset Name to start File Picker from previous Selection"""

    previous_selections: list[Path] = []

    if select_cache:
        if choices := cache.choices:
            try:
                chosen_key: str = selector.single_linear(choices)
                previous_selections.extend(cache.load(chosen_key))
            except TuiSelectorError:
                printer.warn("Start with Empty Selection")
        else:
            printer.danger("No cached selections found for this root")

    if preset:
        if preset in cache:
            previous_selections.extend(cache.load(preset))
        else:
            printer.warn(f"No {preset} Selection found in {cache}")

    return previous_selections
