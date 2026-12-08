"""
Prepare Arguments and Options for Typer

- UNDER CONSTRUCTION!

- Provide ready-to-use Annotations
- Build custom Annotations with Factory


Example with module import:
    from sstcore.cli import sargs
    from project.cli import args

    @app.command()
    def typer_func(task: args.Task, dry_run: sargs.DryRun): ...

"""

__all__: list[str] = [
    "Boot",
    "Exec",
    "Filter",
    "IO",
    "Select",
    #
    "Factory",
]


from enum import Enum
from pathlib import Path
from typing import Annotated, Any

import typer

from ..forge.engine import StaticFuncMeta, StaticFuncMetaData
from ..forge.engine._static_func import LockedStaticMeta
from ..port.filter import FilterArgs
from ..port.primitives import LockedClsMeta
from ..system.config import HomeSetup
from ..util.scan import SummaryFileMachine
from .select import TreeSelectorApp


class Factory(metaclass=LockedStaticMeta):
    """Collect Methods for assembling annotated args"""

    def enum[EnumT: Enum](
        enum: type[EnumT],  # noqa:N805
        help_text: str = "",
        /,
        *flags: str,
    ) -> Any:
        """Inject {value: Name} mapping into the help string of an IntEnum."""
        mapping: str = ", ".join(f"{m.value}: {m.name}" for m in enum)
        full_help_text: str = f"{help_text} [{mapping}]".strip()
        return typer.Option(*flags, help=full_help_text)

    def flag(help_text: str, /, *flags: str) -> Any:  # noqa:N805
        """Generates Typer metadata for boolean flags."""
        return typer.Option(*flags, help=help_text)

    def filter(help_text: str, /, *flags: str) -> Any:  # noqa:N805
        """Build Typer metadata for comma-separated keyword lists."""
        return typer.Option(
            *flags, help=help_text, callback=Factory._parse_keywords
        )

    def file(
        desc: str,  # noqa:N805
        /,
        *flags: str,
        exists: bool = False,
        dir_okay: bool = True,
    ) -> Any:
        """Generates Typer metadata for a single file option."""
        cli_flags: tuple[str, ...] = flags if flags else ("--file", "-f")
        return typer.Option(
            *cli_flags,
            help=f"Select {desc} file by path",
            exists=exists,
            dir_okay=dir_okay,
        )

    def files(desc: str, /, *flags: str, exists: bool = False) -> Any:  # noqa:N805
        """Generates Typer metadata for a multiple files option."""
        cli_flags: tuple[str, ...] = flags if flags else ("--files", "-F")
        return typer.Option(
            *cli_flags,
            help=f"Add {desc} files from paths",
            exists=exists,
        )

    def dir(
        desc: str,  # noqa:N805
        /,
        *flags: str,
        exists: bool = False,
    ) -> Any:
        """Build Typer metadata for a directory path."""
        cli_flags: tuple[str, ...] = flags or ("--dir", "-d")
        return typer.Option(
            *cli_flags,
            help=f"{desc} Directory",
            exists=exists,
            dir_okay=True,
            file_okay=False,
        )

    def _parse_keywords(values: list[str] | None) -> list[str]:  # noqa:N805
        """Allows both: -i .py -i .rs  AND  -i .py,.rs"""
        return list(
            dict.fromkeys(
                item.strip()
                for v in values or []
                for item in v.split(",")  # LATER: adapt this for other?
                if item.strip()
            )
        )


#  LINE: -- Boot -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class Boot(metaclass=LockedClsMeta):
    """Locked Global CLI argument annotations"""

    def settings(*flags: str) -> Any:
        return Factory.file("JSON SettingFile", "--json", *flags)

    def verbose(*flags: str) -> Any:
        return Factory.flag("Enforce All Logs", "--verbose", *flags)

    def quiet(*flags: str) -> Any:
        return Factory.flag("Mute Terminal Prints", "--quiet", *flags)

    def home(*flags: str) -> Any:
        return Factory.enum(HomeSetup, "Home Directory Mode", "--home", *flags)

    Settings = Annotated[Path | None, settings("-j")]
    Verbose = Annotated[bool, verbose("-v")]
    Quiet = Annotated[bool, quiet("-q")]
    Home = Annotated[HomeSetup, home()]


class IO(metaclass=StaticFuncMeta, data=StaticFuncMetaData()):
    """Filesystem Targets and Output Paths"""

    def root(*flags: str) -> Any:
        return Factory.dir("Target Root", "--root", *flags)

    def out(*flags: str) -> Any:
        return Factory.file("Output", "--out", *flags)

    def log(*flags: str) -> Any:
        return Factory.file("Log", "--log", *flags)

    def file(*flags: str) -> Any:
        return Factory.file("Target", "--file", *flags)

    def files(*flags: str) -> Any:
        return Factory.files("Target", "--files", *flags)

    def file_type(*flags: str) -> Any:
        return Factory.flag("Output File Format", "--file-type", *flags)

    Root = Annotated[Path | None, root("-r")]
    Out = Annotated[Path | None, out("-o")]
    Log = Annotated[Path | None, log("-l")]
    File = Annotated[Path | None, file("-f")]
    Files = Annotated[list[Path] | None, files("-F")]
    FileType = Annotated[SummaryFileMachine, file_type()]


class Exec(metaclass=LockedStaticMeta):
    """Execution and Side-Effect Controls"""

    def dry_run(*flags: str) -> Any:
        return Factory.flag("Simulate Without Execution", "--dry", *flags)

    def write(*flags: str) -> Any:
        return Factory.flag("Write State to Disk", "--write", *flags)

    def tail(*flags: str) -> Any:
        return Factory.flag("Watch File for New Entries", "--tail", *flags)

    DryRun = Annotated[bool, dry_run()]
    Write = Annotated[bool, write("-w")]
    Tail = Annotated[bool, tail("-t")]


class Filter(metaclass=LockedClsMeta):
    """Path and Keyword Filtering"""

    def profile(*flags: str) -> Any:
        return Factory.enum(FilterArgs, "Filter Profile", "--filter", *flags)

    def include(*flags: str) -> Any:
        return Factory.filter(
            "Include Keywords (Comma-Separated)", "--include", *flags
        )

    def exclude(*flags: str) -> Any:
        return Factory.filter(
            "Exclude Keywords (Comma-Separated)", "--exclude", *flags
        )

    def require(*flags: str) -> Any:
        return Factory.filter("Require All Keywords", "--all", *flags)

    def hidden(*flags: str) -> Any:
        return Factory.flag(
            "Include Hidden Files and Dotfiles", "--hidden", *flags
        )

    Profile = Annotated[FilterArgs, profile("-f")]
    Include = Annotated[list[str] | None, include("-i")]
    Exclude = Annotated[list[str] | None, exclude("-e")]
    Require = Annotated[list[str] | None, require("-a")]
    Hidden = Annotated[bool, hidden("-H")]


class Select(metaclass=LockedStaticMeta):
    """TUI Picker and Scan Cache Options"""

    def preset(*flags: str) -> Any:
        return Factory.flag("Load Named Preset", "--preset", *flags)

    def cache(*flags: str) -> Any:
        return Factory.flag("Pick recent Selection", "--select", *flags)

    def manage(*flags: str) -> Any:
        return Factory.flag("Manage recent Selections", "--select", *flags)

    def sort(*flags: str) -> Any:
        return Factory.enum(
            TreeSelectorApp.Sort, "Selection Order", "--sort", *flags
        )

    Preset = Annotated[str, preset("-p")]
    Cache = Annotated[bool, cache("-s")]
    Manage = Annotated[bool, manage("-m")]
    Sort = Annotated[TreeSelectorApp.Sort, sort()]
