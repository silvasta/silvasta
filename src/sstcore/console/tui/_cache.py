"""Interactive 2-pane manager for ScanCaching entries and presets."""

__all__ = [
    "CacheManagerApp",
    "START_EMPTY",
]

from pathlib import Path

from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    OptionList,
    Static,
)
from textual.widgets.option_list import Option

from ...port.scanner import ScanCaching, ScanData

START_EMPTY = "__start_empty__"


class RenameModal(ModalScreen[str | None]):
    """Prompt for a new preset name."""

    DEFAULT_CSS = """
    RenameModal { align: center middle; }
    """
    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, current_name: str, *, is_history: bool = False) -> None:
        super().__init__()
        self.current_name = current_name
        self.is_history = is_history

    def compose(self) -> ComposeResult:
        title = (
            "Save history entry as preset:"
            if self.is_history
            else f"Rename '{self.current_name}' to:"
        )
        with Vertical(id="modal-dialog"):
            yield Label(title)
            yield Input(
                value="" if self.is_history else self.current_name,
                placeholder="Enter preset name...",
                id="rename-input",
            )
            with Horizontal(id="modal-buttons"):
                yield Button("Save", variant="primary", id="save")
                yield Button("Cancel", id="cancel")

    def on_mount(self) -> None:
        self.query_one("#rename-input", Input).focus()

    def _submit(self, raw_value: str) -> None:
        name = raw_value.strip()
        self.dismiss(name if name and name != self.current_name else None)

    @on(Input.Submitted, "#rename-input")
    def submit_input(self, event: Input.Submitted) -> None:
        self._submit(event.value)

    @on(Button.Pressed)
    def handle_button(self, event: Button.Pressed) -> None:
        if event.button.id == "save":
            self._submit(self.query_one("#rename-input", Input).value)
        else:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmModal(ModalScreen[bool]):
    """Yes/No confirmation for destructive cache operations."""

    DEFAULT_CSS = """
    ConfirmModal { align: center middle; }
    """
    BINDINGS = [
        Binding("y", "confirm", "Yes"),
        Binding("n", "cancel", "No"),
        Binding("escape", "cancel", "Cancel"),
    ]

    def __init__(self, prompt: str) -> None:
        super().__init__()
        self.prompt = prompt

    def compose(self) -> ComposeResult:
        with Vertical(id="modal-dialog"):
            yield Label(self.prompt)
            with Horizontal(id="modal-buttons"):
                yield Button("Confirm", variant="error", id="yes")
                yield Button("Cancel", id="no")

    @on(Button.Pressed)
    def handle_button(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


class CacheManagerApp(App[str | None]):
    """Select or manage DiskScanCache presets in one unified view."""

    CSS = """
    #left-pane { width: 42%; border-right: solid cyan; padding: 0 1; }
    #cache-list { height: 1fr; }
    #right-pane { width: 58%; padding: 1 2; }
    #modal-dialog {
        width: 54;
        height: auto;
        padding: 1 2;
        border: thick $accent;
        background: $surface;
    }
    #modal-buttons { height: auto; margin-top: 1; align-horizontal: right; }
    """

    BINDINGS = [
        Binding("j", "cursor_down", "Down"),
        Binding("k", "cursor_up", "Up"),
        Binding("enter", "load_entry", "Load", show=True),
        Binding("n", "start_empty", "New Scan"),
        Binding("r", "rename_entry", "Rename"),
        Binding("d", "delete_entry", "Delete"),
        Binding("p", "prune_cache", "Prune"),
        Binding("R", "reset_cache", "Clear All"),
        Binding("q", "quit_manager", "Quit"),
    ]

    def __init__(self, cache: ScanCaching, scan_root: Path) -> None:
        """Install Cache and Scan Root - ready to operate"""
        super().__init__()
        self.cache = cache
        self.scan_root = scan_root
        self._keys: list[str] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal():
            with Vertical(id="left-pane"):
                yield Static("Cached Selections & Presets", classes="header")
                yield OptionList(id="cache-list")
            with VerticalScroll(id="right-pane"):
                yield Static(
                    "Select an entry to inspect files...", id="preview"
                )
        yield Footer()

    def on_mount(self) -> None:
        self.title = f"Scanner Cache · {self.scan_root.name}"
        self._refresh_list()
        self.query_one("#cache-list", OptionList).focus()

    def _current_key(self) -> str | None:
        opt_list = self.query_one("#cache-list", OptionList)
        idx = opt_list.highlighted
        if idx is None or not (0 <= idx < len(self._keys)):
            return None
        return self._keys[idx]

    def _refresh_list(self, focus_key: str | None = None) -> None:
        opt_list = self.query_one("#cache-list", OptionList)
        prev_idx = opt_list.highlighted or 0
        opt_list.clear_options()

        choices = self.cache.choices or {}
        self._keys = list(choices.keys())

        for key, label in choices.items():
            opt_list.add_option(Option(label, id=key))

        if not self._keys:
            self.query_one("#preview", Static).update(
                "[dim]Cache is empty. Press 'n' for a new scan or 'q' to quit.[/dim]"
            )
            return

        if focus_key and focus_key in self._keys:
            target_idx = self._keys.index(focus_key)
        else:
            target_idx = min(prev_idx, len(self._keys) - 1)

        opt_list.highlighted = target_idx
        self._update_preview(self._keys[target_idx])

    def _update_preview(self, key: str) -> None:
        record: ScanData = self.cache[key]
        when = record.updated_at.astimezone().strftime(ScanData.TIME_FMT)
        title = (
            f"History ({when})"
            if key.startswith(self.cache.HIST_PREFIX)
            else f"{key} [dim]· {when}[/dim]"
        )

        lines = [f"[bold]{title}[/bold] ({len(record.paths)} files)\n"]
        for path in record.paths:
            try:
                rel = path.relative_to(self.scan_root)
            except ValueError:
                rel = path
            mark = (
                "[green]✓[/green]" if path.exists() else "[red]✗ missing[/red]"
            )
            lines.append(f"  {mark} {rel}")

        self.query_one("#preview", Static).update("\n".join(lines))

    @on(OptionList.OptionHighlighted, "#cache-list")
    def on_highlight(self, event: OptionList.OptionHighlighted) -> None:
        if event.option_id:
            self._update_preview(event.option_id)

    @on(OptionList.OptionSelected, "#cache-list")
    def on_select(self, event: OptionList.OptionSelected) -> None:
        """Handles Enter and mouse clicks on the OptionList."""
        if event.option_id:
            self.exit(result=event.option_id)

    def action_cursor_down(self) -> None:
        self.query_one("#cache-list", OptionList).action_cursor_down()

    def action_cursor_up(self) -> None:
        self.query_one("#cache-list", OptionList).action_cursor_up()

    @work
    async def action_rename_entry(self) -> None:
        if not (key := self._current_key()):
            return
        is_hist = key.startswith(self.cache.HIST_PREFIX)
        new_name = await self.push_screen_wait(
            RenameModal(key, is_history=is_hist)
        )
        if not new_name:
            return
        if new_name in self.cache:
            overwrite = await self.push_screen_wait(
                ConfirmModal(f"Preset '{new_name}' already exists. Overwrite?")
            )
            if not overwrite:
                return
            ok = self.cache.rename(key, new_name, overwrite=True)
        else:
            ok = self.cache.rename(key, new_name)

        if ok:
            self.notify(f"Saved as '{new_name}'")
            self._refresh_list(focus_key=new_name)
        else:
            self.notify(f"Invalid preset name: '{new_name}'", severity="error")

    @work
    async def action_delete_entry(self) -> None:
        if not (key := self._current_key()):
            return
        confirmed = await self.push_screen_wait(
            ConfirmModal(f"Delete cached entry '{key}'?")
        )
        if confirmed and self.cache.delete(key):
            self.notify(f"Deleted '{key}'", severity="warning")
            self._refresh_list()

    def action_prune_cache(self) -> None:
        removed = self.cache.prune()
        if removed:
            self.notify(f"Pruned {removed} missing path(s).")
            self._refresh_list()
        else:
            self.notify("All cached paths exist — nothing to prune.")

    @work
    async def action_reset_cache(self) -> None:
        if not self._keys:
            return
        confirmed = await self.push_screen_wait(
            ConfirmModal(
                f"Clear ALL {len(self._keys)} entries for {self.scan_root.name}?"
            )
        )
        if confirmed:
            count = self.cache.clear()
            self.notify(f"Cleared {count} cache entries", severity="warning")
            self._refresh_list()

    def action_load_entry(self) -> None:
        if key := self._current_key():
            self.exit(result=key)

    def action_start_empty(self) -> None:
        self.exit(result=START_EMPTY)

    def action_quit_manager(self) -> None:
        self.exit(result=None)
