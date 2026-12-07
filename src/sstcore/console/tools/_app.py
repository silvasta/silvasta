"""
Collect and assemble mini-tools for example app

- transform util functions to Typer executables with Arg handling
"""

from pathlib import Path

from typer import Context, Option

from ...data.cache import DiskScanCache
from ...port.config import Config, HomeSetup, Paths
from ...port.event.dto import LogDTO
from ...port.filter import FilterArgs
from ...system import System
from ...util.filter import ProjectFilter
from ...util.path import any_root
from ...util.print import printer
from ...util.scan import SummaryFileMachine
from .. import _args
from .._engine import SafeTyper
from ..select import TreeSelectorApp  # noqa:N814
from ..tui import LogMonitorApp
from ._monitor import log_monitor
from ._scanner import folder_scanner
from ._writer import stub_typer

app = SafeTyper(
    name="tools",
    help="Basic Equipment for Development",
    default_home=HomeSetup.GLOBAL,
)


@app.command("scanner")
def launch_folder_scanner(
    ctx: Context,
    root: _args.IO.Root = None,
    preset: _args.Select.Preset = "",
    select_cache: _args.Select.Cache = False,
    manage_cache: _args.Select.Manage = False,
    filter_box: _args.Filter.Profile = FilterArgs.PROJECT,
    include: _args.Filter.Include = None,
    exclude: _args.Filter.Exclude = None,
    require_all: _args.Filter.Require = None,
    hidden: _args.Filter.Hidden = False,
    output_file: _args.IO.Out = None,
    file_type: _args.IO.FileType = SummaryFileMachine.MD,
    sort: _args.Select.Sort = TreeSelectorApp.Sort.SELECTION,
    # NEXT: flag for Cache manager?
):
    """Folder Scanner with TreeSelector: Write combined file!"""

    system: System = ctx.obj["system"]
    paths: Paths = system.config.paths
    scan_root: Path = (root or any_root()).resolve()  # LATER: make this auto
    cache_dir: Path = paths.scanner_cache(scan_root, suffix="")

    folder_scanner(
        scan_root=scan_root,
        output_file=output_file or paths.summary_file(suffix=file_type),
        preset=preset,
        select_cache=select_cache,
        manage_cache=manage_cache,
        cache=DiskScanCache(cache_dir, scan_root, system.printer),  # ty:ignore FIX:
        filter=ProjectFilter.clone(
            filter_box.build(
                include=include,
                exclude=exclude,
                require_all=require_all,
                allow_hidden=hidden,
            )
        ),
        printer=system.printer,
        sort=sort,
    )


@app.command("writer")
def launch_stub_engine(
    ctx: Context,
    _output_file: _args.IO.Out = None,
    # _file_type: StubFileMachine = StubFileMachine.TYPE,
    _select_cache: _args.Select.Cache = False,
    _select: bool = False,
):
    """StubFile Writer for fast an efficient Typing!"""
    system: System = ctx.obj["system"]
    _paths: Paths = system.config.paths
    stub_typer(Path())


@app.command("monitor")
def launch_log_monitor_2(
    ctx: Context,
    file: _args.IO.Log = None,
    tail: bool = Option(True, help="Keep watching the file for new entries"),
):
    """Log Console Monitor: Analyze log file entries!"""

    config: Config = ctx.obj["config"]

    def render_adapter(dto: LogDTO):
        return printer.render(dto)  # LATER: improve adapter

    LogMonitorApp(
        log_file=file or config.log_result.struct_log_file,
        render_func=render_adapter,
        tail=tail,
    ).run()


@app.command("monitor1")
def launch_log_monitor_1(file: _args.IO.Log = None):  # TODO: improveCLI hint
    """Log Console Scroll: Watch new log file entries!"""
    log_monitor(log_path=file)


@app.command("config")
def config_details_and_write(
    ctx: Context, write_config: _args.Exec.Write = False
):
    """Print config to Console, optional write new json settings"""
    config: Config = ctx.obj["config"]

    printer(config)
    printer(config.paths.homes)
    printer(config.settings.file)

    if write_config:
        config.save_settings()


@app.command("print")
def print_file(path: Path):
    """Print Prompt, Response or any Markdown File in Rich style"""
    printer.header(path.name)
    match path.suffix:
        case ".json":
            printer(path.read_text())
        case ".md":
            printer.md(path.read_text())
        case _:  # LATER: other file types? match as function of printer?!
            printer.md(path.read_text())


if __name__ == "__main__":
    app()
