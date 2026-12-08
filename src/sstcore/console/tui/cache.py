"""Interactive 2-pane manager for ScanCaching entries and presets."""

__all__ = ["CacheManagerApp"]

from pathlib import Path

from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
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

from ...port.scanner import ScanCaching

# AI: this is not even bad, so far it looked interesting, issue was mainly that the cache itself was not already working well enough


class RenameModal(ModalScreen[str | None]):
    """Prompt for a new preset name."""

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, current_name: str) -> None:
        super().__init__()
        self.current_name = current_name

    def compose(self) -> ComposeResult:
        with Vertical(id="modal-dialog"):
            yield Label(f"Rename '{self.current_name}' to:")
            yield Input(value=self.current_name, id="rename-input")
            with Horizontal(id="modal-buttons"):
                yield Button("Save", variant="primary", id="save")
                yield Button("Cancel", id="cancel")

    @on(Input.Submitted, "#rename-input")
    def submit_input(self, event: Input.Submitted) -> None:
        name: str = event.value.strip()
        self.dismiss(name if name and name != self.current_name else None)

    @on(Button.Pressed)
    def handle_button(self, event: Button.Pressed) -> None:
        if event.button.id == "save":
            name: str = self.query_one("#rename-input", Input).value.strip()
            self.dismiss(name if name and name != self.current_name else None)
        else:
            self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmModal(ModalScreen[bool]):
    """Yes/No confirmation for destructive cache operations."""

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
    """Manage DiskScanCache presets; returns a preset key if user chooses to load it."""

    CSS = """
    #left-pane { width: 38%; border-right: solid cyan; padding: 0 1; }
    #right-pane { width: 62%; padding: 1 2; }
    #modal-dialog {
        align: center middle;
        width: 50;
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
        Binding("r", "rename_entry", "Rename / Preset"),
        Binding("d", "delete_entry", "Delete"),
        Binding("R", "reset_cache", "Reset All"),
        Binding("enter", "load_entry", "Load & Scan"),
        Binding("q", "quit_manager", "Quit"),
    ]

    def __init__(self, cache: ScanCaching, scan_root: Path) -> None:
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
            with Vertical(id="right-pane"):
                yield Static(
                    "Select an entry to inspect files...", id="preview"
                )
        yield Footer()

    def on_mount(self) -> None:
        self.title = f"Scanner Cache · {self.scan_root.name}"
        self._refresh_list()

    def _current_key(self) -> str | None:
        opt_list = self.query_one("#cache-list", OptionList)
        idx = opt_list.highlighted
        if idx is None or not (0 <= idx < len(self._keys)):
            return None
        return self._keys[idx]

    def _refresh_list(self) -> None:
        opt_list = self.query_one("#cache-list", OptionList)
        opt_list.clear_options()
        choices = self.cache.choices or {}
        self._keys = list(choices.keys())

        for key, label in choices.items():
            opt_list.add_option(Option(label, id=key))

        if self._keys:
            opt_list.highlighted = 0
            self._update_preview(self._keys[0])
        else:
            self.query_one("#preview", Static).update(
                "[dim]Cache is empty.[/dim]"
            )

    def _update_preview(self, key: str) -> None:
        files = self.cache.load(key)
        lines = [f"[bold]{key}[/bold] ({len(files)} files)\n"]
        for path in files:
            try:
                rel = path.relative_to(self.scan_root)
            except ValueError:
                rel = path
            exists_mark = (
                "[green]✓[/green]" if path.exists() else "[red]✗ missing[/red]"
            )
            lines.append(f"  {exists_mark} {rel}")
        self.query_one("#preview", Static).update("\n".join(lines))

    @on(OptionList.OptionHighlighted, "#cache-list")
    def on_highlight(self, event: OptionList.OptionHighlighted) -> None:
        if event.option_id:
            self._update_preview(event.option_id)

    def action_cursor_down(self) -> None:
        self.query_one("#cache-list", OptionList).action_cursor_down()

    def action_cursor_up(self) -> None:
        self.query_one("#cache-list", OptionList).action_cursor_up()

    def action_rename_entry(self) -> None:
        if not (key := self._current_key()):
            return

        def apply_rename(new_name: str | None) -> None:
            if not new_name:
                return
            self.cache.rename(key, new_name)  # ty:ignore FIX:
            self.notify(f"Renamed '{key}' -> '{new_name}'")
            self._refresh_list()

        self.push_screen(RenameModal(key), apply_rename)

    def action_delete_entry(self) -> None:
        if not (key := self._current_key()):
            return

        def apply_delete(confirmed: bool) -> None:
            if not confirmed:
                return
            self.cache.delete(key)
            self.notify(f"Deleted '{key}'", severity="warning")
            self._refresh_list()

        self.push_screen(  # ty:ignore FIX:
            ConfirmModal(f"Delete cached entry '{key}'?"),
            apply_delete,
        )

    def action_reset_cache(self) -> None:
        if not self._keys:
            return

        def apply_reset(confirmed: bool) -> None:
            if not confirmed:
                return
            self.cache.reset()  # ty:ignore FIX:
            self.notify("Cache cleared", severity="warning")
            self._refresh_list()

        self.push_screen(  # ty:ignore FIX:
            ConfirmModal(
                f"Reset ALL {len(self._keys)} entries for {self.scan_root.name}?"
            ),
            apply_reset,
        )

    def action_load_entry(self) -> None:
        if key := self._current_key():
            self.exit(result=key)

    def action_quit_manager(self) -> None:
        self.exit(result=None)
