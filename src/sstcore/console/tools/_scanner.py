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
from ..tui.cache import CacheManagerApp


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

    # AI_TASK: assuming in the input is a flag like: manage_cache
    # - the idea is to create a mini tool that allow for operation at the cache
    # - discuss different ideas for that

    with cache:
        if manage_cache:
            # CHECK:_manage_cache(cache, printer)
            _chosen = CacheManagerApp(cache=cache, scan_root=scan_root).run()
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

    printer.dip.green("Summary File created!", f" Total Lines: {len(summary)}")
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


def _manage_cache(cache: ScanCaching, printer: Print) -> None:
    """Inspect and upkeep the selection cache for the current root."""
    actions: dict[str, str] = {
        "list": "Show all presets",
        "delete": "Delete one preset",
        "prune": "Drop missing paths + trim history",
        "clear": "Delete ALL presets",
        "done": "Back to scanning",
    }
    # AI: this at least does something, but nothing really useful/comfortable...
    while True:
        try:
            match selector.single_linear(actions):
                case "list":
                    printer.panel(
                        "\n".join(f"{r:vn}" for r in cache), "Cached Presets"
                    )
                case "delete":
                    if victim := selector.single_linear(cache.choices):
                        printer.dip.green("Deleted", victim) if cache.delete(
                            victim
                        ) else printer.warn("Nothing deleted")
                case "prune":
                    printer.dip.green(
                        "Pruned", f"{cache.prune()} paths removed"
                    )
                case "clear":
                    if (
                        selector.single_linear(
                            {"yes": "Confirm", "no": "Cancel"}
                        )
                        == "yes"
                    ):
                        printer.dip.green("Cleared", f"{cache.clear()} presets")
                case _:
                    return
        except TuiSelectorError:
            return
