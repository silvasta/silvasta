"""
Keep Data in temporary Storage

                          DependencyLevel.sstcore.data.cache[4.0:0]
"""

__all__: list[str] = [
    "ScanRecord",
]

from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Self, overload

from ...port.empty import MayNot
from ...port.primitives.___format import SpecParse
from ...port.scanner import ScanData
from ...util.path.guard import PathGuard

type _RawKey = tuple[str, str]
type _RawValue = tuple[tuple[Path, ...], datetime]


class ScanRecord(ScanData):
    """Extend ScanData with Path Validation, Serialization, and Views."""

    def __new__(
        cls,
        name: str = "",
        paths: Iterable[Path] = (),
        updated_at: MayNot[datetime] = None,
    ) -> Self:
        """Normalize name, deduplicate paths in order, and default UTC timestamp."""
        _time: datetime = updated_at or datetime.now(UTC)
        _name: str = name.strip() or cls._format_stamp(_time)
        _paths: tuple[Path, ...] = (
            paths
            if isinstance(paths, tuple) and len(paths) <= 1
            else tuple(dict.fromkeys(paths))
        )
        return super().__new__(cls, _name, _paths, _time)

    def __bool__(self) -> bool:
        return bool(self.paths)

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
    def icon(self) -> str:
        if "_icon" in vars(self):
            return vars(self)["_icon"]
        if self.is_named:
            return "★"
        return "⚡" if self.is_last else "↺"

    @icon.setter
    def icon(self, value: str) -> None:
        vars(self)["_icon"] = value

    @icon.deleter
    def icon(self) -> None:
        vars(self).pop("_icon", None)

    @property
    def timestamp(self) -> str:
        return self.updated_at.astimezone().strftime(self.TIME_FMT)

    @property
    def label(self) -> str:
        if self.is_named:
            return self.name
        return "last" if self.is_last else self.timestamp

    @property
    def count_label(self) -> str:
        return f"{self.counted} file{'s' * (self.counted != 1)}"

    @property
    def sample(self) -> str:
        _shown = ", ".join(path.name for path in self.paths[:2])
        _more = f" +{self.counted - 2}" if self.counted > 2 else ""
        return f"{_shown}{_more}"

    @classmethod
    def _format_stamp(cls, now: datetime, /) -> str:
        return f"{cls.HIST_PREFIX}{now.strftime(cls.STAMP_FMT)}"

    #  LINE: -- Presentation -- -- - -- -- - -- -- - -- -- - -- --

    def joins(self) -> Iterator[str]:
        yield self.label
        yield self.count_label
        if self.sample:
            yield self.sample

    def _format_body(self, spec: SpecParse, /) -> str:
        """Hook into generalized TupleBase.__format__."""
        sep: str = spec.inline_sep(self.sep)
        if spec.quiet:
            return f"'{self.label}' ({self.counted})"
        if spec.title_only:
            return self.label
        if (spec.verbose or spec.extended) and spec.multiline:
            head: str = sep.join((self.label, self.timestamp, self.count_label))
            lines: str = "\n".join(f"  {p}" for p in self.paths)
            return f"{head}\n{lines}" if lines else head
        if spec.extended or spec.verbose:
            return sep.join((*self.joins(), self.timestamp))
        return sep.join(self.joins())

    def __repr__(self) -> str:
        return self.__format__("e")

    def __rich__(self) -> str:
        """Render uniform TUI Picker label for Named, History, and Last."""
        _detail = (
            f"{self.count_label} · {self.sample}"
            if self.sample
            else self.count_label
        )
        if self.is_named:
            return (
                f"[bold cyan]{self.icon} {self.name}[/] "
                f"({_detail}) [dim]{self.timestamp}[/]"
            )
        if self.is_last:
            return (
                f"[bold yellow]{self.icon} last[/] "
                f"[dim]{self.timestamp}[/] ({_detail})"
            )
        return f"[dim]{self.icon} {self.timestamp}[/] ({_detail})"

    #  LINE: -- Transfer & Validation -- -- - -- -- - -- -- - -- --

    def relative(
        self, local_root: Path, /, *, existing: bool = False
    ) -> tuple[Path, ...]:
        """Convert record paths relative to local_root (optionally existing only)."""
        if existing:
            return tuple(
                PathGuard.relative(self.paths, root=local_root, existing=True)
            )
        return tuple(PathGuard.relative(self.paths, local_root, strict=False))

    def absolute(
        self, local_root: Path, /, *, filter_exists: bool = False
    ) -> Self:
        """Return record with paths resolved as absolute against local_root."""
        resolved = tuple(
            PathGuard.absolute(
                self.paths, local_root, filter_exists=filter_exists
            )
        )
        return self if resolved == self.paths else self._replace(paths=resolved)

    def valid(self, local_root: MayNot[Path] = None, /) -> Self:
        """Drop missing filesystem paths (resolving against local_root if given)."""
        if local_root is not None:
            return self.absolute(local_root, filter_exists=True)
        existing = tuple(p for p in self.paths if p.exists())
        return self if existing == self.paths else self._replace(paths=existing)

    @overload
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
    @overload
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
        """Rehydrate from stdlib-only (rel_paths, updated_at) tuple."""
        if raw is None:
            return None
        return cls(
            name=name,
            paths=PathGuard.absolute(
                raw[0], local_root, filter_exists=filter_exists
            ),
            updated_at=raw[1],
        )

    def to_raw(
        self, local_root: Path, /, *, existing: bool = False
    ) -> _RawValue:
        """Pack as stdlib-only (rel_paths, updated_at) tuple for SQLite."""
        return self.relative(local_root, existing=existing), self.updated_at

    @classmethod
    def capture(
        cls,
        paths: Iterable[Path],
        local_root: Path,
        name: str = "",
        /,
    ) -> Self:
        """Build resolved record with UTC timestamp and auto-history name."""
        return cls(
            name=name,
            paths=PathGuard.absolute(paths, local_root, filter_exists=True),
            updated_at=datetime.now(UTC),
        )
