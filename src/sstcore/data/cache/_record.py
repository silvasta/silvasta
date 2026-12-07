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
from typing import ClassVar, Self

from ...port.primitives import __format, _format
from ...port.scanner import ScanData
from ...util.path.guard import PathGuard

type _RawKey = tuple[str, str]
type _RawValue = tuple[tuple[Path, ...], datetime]


class ScanRecord(ScanData):
    """Extend the Data with Features"""

    format_flags: ClassVar[frozenset[str]] = _format.FLAGS_COMMON

    def __new__(
        cls,
        name: str,
        paths: Iterable[Path],
        updated_at: datetime,
        /,
    ) -> Self:
        if not isinstance(name, str) or not (cleaned := name.strip()):
            raise ValueError("ScanRecord name must be a non-empty string")
        resolved: tuple[Path, ...] = tuple(paths)
        if any(not isinstance(path, Path) for path in resolved):
            raise TypeError("ScanRecord paths must be Path objects")
        if any(not path.is_absolute() for path in resolved):
            raise ValueError("ScanRecord paths must be absolute")
        if not isinstance(updated_at, datetime):
            raise TypeError("ScanRecord.updated_at must be datetime")
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=UTC)
        return super().__new__(cls, cleaned, resolved, updated_at)

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def relatives(self, root: Path, /) -> tuple[Path, ...]:
        """Pack paths relative to root (storage format)."""
        return tuple(PathGuard.relative(self.paths, root, strict=False))

    def valid(self, root: Path, /) -> Self:
        """Drop paths that no longer exist under root. Return self when clean."""
        kept: tuple[Path, ...] = tuple(
            # CHECK:
            PathGuard.absolute(self.relatives(root), root, must_exists=True)
        )
        return self if kept == self.paths else self._replace(paths=kept)

    @property
    def hist_time(self) -> datetime:
        # CHECK:
        """Parsed timestamp from auto-history name (fallback: updated_at)."""
        stamp: str = self.name.removeprefix(self.HIST_PREFIX)
        try:
            return datetime.strptime(stamp, self.STAMP_FMT).replace(tzinfo=UTC)
        except ValueError:
            return self.updated_at

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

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
        return f"{self.counted} file{'s' if self.counted != 1 else ''}"

    @property
    def sample(self) -> str:
        _shown = ", ".join(path.name for path in self.paths[:2])
        _more = f" +{self.counted - 2}" if self.counted > 2 else ""
        return f"{_shown}{_more}"

    def joins(self) -> Iterator[str]:
        yield self.label
        yield self.count_label
        if self.sample:
            yield self.sample

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def _format_body(self, parsed: _format.SpecParse, /) -> str:
        sep: str = parsed.active_sep(fallback=self.sep)
        if parsed.verbose and parsed.multiline:
            head: str = sep.join((self.label, self.timestamp, self.count_label))
            lines: str = "\n".join(f"{path}" for path in self.paths)
            return f"{head}\n{lines}" if lines else head
        return sep.join(self.joins())

    # CHECK:
    def format_chrome(self, parsed: __format.SpecParse, body: str) -> str:
        # Compact view hides the class name. Verbose keeps it.
        # bare+icon prefixes, because this type is used in dense lists.
        if parsed.bare and not parsed.verbose:
            return f"{self.icon} {body}" if parsed.icon_only else body
        return __format.format_box(
            self, parsed.icon_only or not parsed.verbose, body
        )

    def ___format__(self, spec: str, /) -> str:  # CHECK:
        parsed: _format.SpecParse = _format.SpecParse.read(spec)
        _sep = parsed.separator if parsed.separator is not None else self.sep

        if parsed.verbose and parsed.multiline:
            _head = _sep.join((self.label, self.timestamp, self.count_label))
            _lines = "\n".join(f"  {p}" for p in self.paths)
            _body = f"{_head}\n{_lines}" if _lines else _head
            if parsed.bare:
                return _body
            else:
                return _format._format_box(self, parsed.icon_only, _body)
        else:
            _body = _sep.join(self.joins())
            if parsed.bare and not parsed.verbose:
                if parsed.icon_only:
                    return f"{self.icon} {_body}"
                else:
                    return _body
            else:
                _icon_only = parsed.icon_only or not parsed.verbose
                return _format._format_box(self, _icon_only, _body)

    def __format__(self, spec: str, /) -> str:
        return __format.render(self, spec)

    def __rich__(self) -> str:
        """Render uniform TUI Picker label for Named, History, and Last."""
        detail: str = (
            f"{self.count_label} {self.sep} {self.sample}"
            if self.sample
            else self.count_label
        )
        when = f"[dim]{self.timestamp}[/]"
        if self.is_named:
            return f"[bold cyan]{self.icon} {self.name}[/] ({detail}) {when}"
        if self.is_last:
            return f"[bold yellow]{self.icon} last[/] {when} ({detail})"
        return f"[dim]{self.icon} {self.timestamp}[/] ({detail})"

    @classmethod
    def _format_stamp(cls, now: datetime, /) -> str:
        return f"{cls.HIST_PREFIX}{now.strftime(cls.STAMP_FMT)}"

    @classmethod
    def from_raw(
        cls,
        raw: _RawValue,
        local_root: Path,
        name: str,
        /,
        *,
        filter_exists: bool = True,
    ) -> Self:
        """Rehydrate from stdlib-only (rel_paths, updated_at) tuple."""
        return cls(
            name,
            tuple(  # MOVE: verify in __new__?
                PathGuard.absolute(
                    raw[0], local_root, filter_exists=filter_exists
                )
            ),
            raw[1],
        )

    def to_raw(self, local_root: Path, /) -> _RawValue:
        """Pack as stdlib-only (rel_paths, updated_at) tuple for SQLite."""
        rel_paths: tuple[Path, ...] = tuple(
            PathGuard.relative(self.paths, local_root, strict=False)
        )
        return rel_paths, self.updated_at

    def drop_missing(self, local_root: Path, /) -> Self:
        """Same filter as load/find. Identity if nothing is missing."""
        kept = tuple(
            PathGuard.absolute(self.paths, local_root, filter_exists=True)
        )
        if kept == self.paths:
            return self
        return self._replace(paths=kept)

    @classmethod
    def capture(
        cls,
        paths: Iterable[Path],
        local_root: Path,
        name: str = "",
        /,
    ) -> Self:
        """Build resolved record with UTC timestamp and auto-history name."""
        _now = datetime.now(UTC)
        return cls(
            name.strip() or cls._format_stamp(_now),
            tuple(PathGuard.absolute(paths, local_root, filter_exists=True)),
            _now,
        )
