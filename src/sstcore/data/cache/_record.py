"""
Keep Data in temporary Storage

                          DependencyLevel.sstcore.data.cache[4.0:0]
"""

__all__: list[str] = [
    "ScanRecord",
]

import typing as _typing
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Self

from ...port.empty import MayNot
from ...port.primitives import FormatSpec
from ...port.primitives._zero import EvalField
from ...port.scanner import ScanData
from ...util.path.guard import PathGuard

type _RawKey = tuple[str, str]
type _RawValue = tuple[tuple[Path, ...], datetime]

ICON = "_icon"


@_typing.runtime_checkable
class _DynamicIcon(_typing.Protocol):
    def __call__(self, record: ScanRecord, /) -> str:
        """Provide the Format-Icon based on Record State"""


def _makes_icon(target: object, /) -> _typing.TypeIs[_DynamicIcon]:
    return isinstance(target, _DynamicIcon)


class ScanRecord(ScanData):
    """Extend the Data with Features"""

    @EvalField
    def icon(self) -> str:
        return "★" if self.is_named else "⚡" if self.is_last else "↺"

    def __new__(
        cls,
        name: str,
        paths: Iterable[Path],
        updated_at: datetime,
        /,
        *,
        local_root: MayNot[Path] = None,
        filter_missing: bool = False,
        must_exists: bool = False,
    ) -> Self:
        """Validate the Input"""
        if not isinstance(name, str) or not (cleaned := name.strip()):
            raise ValueError("ScanRecord name must be a non-empty string")
        resolved: list[Path] = PathGuard.absolute(
            paths,
            local_root,
            filter_exists=filter_missing,
            #  AI: before it was unchangeable set to false
            #  must_exists=False,
            #  - when does it make sense to allow this?
            must_exists=must_exists,
        )
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=UTC)
        return super().__new__(cls, cleaned, tuple(resolved), updated_at)

    def __bool__(self) -> bool:
        return bool(self.paths)

    @classmethod
    def capture(
        cls, paths: Iterable[Path], local_root: Path, name: str = "", /
    ) -> Self:
        """Build Resolved and Filtered Record with auto-history"""
        time_now: datetime = datetime.now(UTC)
        return cls(
            name.strip() or cls._format_stamp(time_now),
            tuple(PathGuard.absolute(paths, local_root, filter_exists=True)),
            time_now,
        )

    def validated(self, *, resolve: bool = False) -> Self:
        """Drop Paths that cannot be found on Disk"""
        filtered: tuple[Path, ...] = tuple(
            PathGuard.absolute(self.paths, resolve=resolve, filter_exists=True)
        )
        return self if filtered == self.paths else self._replace(paths=filtered)

    def to_raw(self, local_root: Path, /, existing: bool = False) -> _RawValue:
        """Pack as stdlib-only (rel_paths, updated_at) tuple for SQLite."""
        _paths = PathGuard.relative(self.paths, local_root, existing=existing)
        return tuple(_paths), self.updated_at

    @_typing.overload
    @classmethod
    def from_raw(
        cls,
        raw: _RawValue,
        local_root: Path,
        name: str,
        /,
        *,
        filter_exists: bool = True,
    ) -> Self: ...
    @_typing.overload
    @classmethod
    def from_raw(
        cls,
        raw: MayNot[_RawValue],
        local_root: Path,
        name: str,
        /,
        *,
        filter_exists: bool = True,
    ) -> MayNot[Self]: ...
    @classmethod
    def from_raw(
        cls,
        raw: MayNot[_RawValue],
        local_root: Path,
        name: str,
        /,
        *,
        filter_exists: bool = True,
    ) -> MayNot[Self]:
        """Rehydrate from standard tuple (rel_paths, updated_at)"""
        if raw is None:
            return None
        return cls(
            name,
            PathGuard.absolute(raw[0], local_root, filter_exists=filter_exists),
            raw[1],
        )

    @property
    def label(self) -> str:
        if self.is_named:
            return self.name
        return "last" if self.is_last else self.timestamp

    @property
    def count_label(self) -> str:
        return f"{self.counted} file{'s' if self.counted != 1 else ''}"

    @property
    def sample(self) -> str:
        _shown = ", ".join(path.name for path in self.paths[:2])
        _more = f" +{self.counted - 2}" if self.counted > 2 else ""
        return f"{_shown}{_more}"

    @property
    def counted(self) -> int:
        return len(self.paths)

    @property
    def is_last(self) -> bool:
        return self.name == self.LAST

    @property
    def is_history(self) -> bool:
        return self.name.startswith(self.HIST_PREFIX)

    @property
    def is_named(self) -> bool:
        return not (self.is_last or self.is_history)

    @property
    def timestamp(self) -> str:
        return self.updated_at.astimezone().strftime(self.TIME_FMT)

    @property
    def history_time(self) -> datetime:
        """Parsed timestamp from auto-history name (fallback: updated_at)."""
        return self.updated_at if not self.is_history else self._parse_stamp()

    @classmethod
    def _format_stamp(cls, now: datetime, /) -> str:
        return f"{cls.HIST_PREFIX}{now.strftime(cls.STAMP_FMT)}"

    def _parse_stamp(self) -> datetime:
        try:
            stamp: str = self.name.removeprefix(self.HIST_PREFIX)
            return datetime.strptime(stamp, self.STAMP_FMT).replace(tzinfo=UTC)
        except ValueError:
            return self.updated_at

    def __repr__(self) -> str:
        return self.__format__("ce")

    def __rich__(self) -> str:
        """Render uniform TUI Picker label for Named, History, and Last."""
        detail: str = (
            f"{self.count_label}{self.sep}{self.sample}"
            if self.sample
            else self.count_label
        )
        when = f"[dim]{self.timestamp}[/]"
        if self.is_named:  # LATER: colorbox
            return f"[bold cyan]{self.icon} {self.name}[/] ({detail}) {when}"
        if self.is_last:  # LATER: colorbox
            return f"[bold yellow]{self.icon} last[/] {when} ({detail})"
        return f"[dim]{self.icon} {self.timestamp}[/] ({detail})"

    def joins(self) -> Iterator[str]:
        yield self.label
        yield self.count_label
        if self.sample:
            yield self.sample

    def format_body(self, spec: FormatSpec) -> str | Iterator[str]:
        """Support :t (title), :q (quiet), :v/:vn (verbose paths), and :e (timestamp)."""
        if spec.title:
            return self.label
        if spec.quiet:
            return iter((self.label, self.count_label))
        if spec.verbose:

            def _verbose_items() -> Iterator[str]:
                yield f"{self.label} ({self.count_label}) @ {self.timestamp}"
                for path in self.paths:
                    yield str(path)

            return _verbose_items()
        if spec.extend:
            return iter((*self.joins(), self.timestamp))
        return self.joins()


if __name__ == "__main__":
    from rich import print as rprint

    base = Path.cwd().resolve()
    now = datetime.now(UTC)

    named = ScanRecord(
        "core-modules",
        [
            base / "src/sstcore/data/cache/_record.py",
            base / "src/sstcore/port/primitives/_format.py",
            base / "src/sstcore/util/path/guard/_relative.py",
            base / "src/sstcore/util/path/guard/_pathguard.py",
        ],
        now,
    )
    last = ScanRecord(
        ScanRecord.LAST,
        [base / "pyproject.toml"],
        now,
    )
    history = ScanRecord(
        ScanRecord._format_stamp(now),
        [
            base / "README.md",
            base / "src/sstcore/port/scanner.py",
        ],
        now,
    )

    records = (named, last, history)
    specs = ("", "b", "i", "c", "t", "q", "bq", "e", "ce", "b; | ", "v", "cvn")

    for rec in records:
        print(f"\n=== {rec.label} ===")
        for spec in specs:
            rendered = format(rec, spec)
            tag = f":{spec}" if spec else "<default>"
            if "\n" in rendered:
                print(f"  {tag:<10}\n{rendered}")
            else:
                print(f"  {tag:<10} -> {rendered}")
        print(f"  {'repr()':<10} -> {rec!r}")
        print(f"  {'.joined':<10} -> {rec.joined}")
        rprint(f"  {'__rich__':<10} -> {rec.__rich__()}")

    # Custom dynamic icon override
    named.icon = lambda r: "◆" if r.counted > 2 else "◇"
    print(f"\nCustom icon -> {named}")
