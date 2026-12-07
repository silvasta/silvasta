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
from typing import Self

from ...port.primitives._format import SpecParse, _format_box
from ...port.scanner import ScanData
from ...util.path.guard import PathGuard

type _RawKey = tuple[str, str]
type _RawValue = tuple[tuple[Path, ...], datetime]


class ScanRecord(ScanData):
    """Extend the Data with Features"""

    # IDEA: use __new__ to verify/apply PathGuard.absolute?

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
        return f"{self.counted} file{'s' * (self.counted != 1)}"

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

    @classmethod
    def _format_stamp(cls, now: datetime, /) -> str:
        return f"{cls.HIST_PREFIX}{now.strftime(cls.STAMP_FMT)}"

    def __format__(self, spec: str, /) -> str:
        # MOVE: create new __format__ collector?
        # - port.format?
        # - port.primitives.format
        # - port.form?
        parsed: SpecParse = SpecParse.read(spec)
        _sep = parsed.separator if parsed.separator is not None else self.sep

        if parsed.verbose and parsed.multiline:
            _head = _sep.join((self.label, self.timestamp, self.count_label))
            _lines = "\n".join(f"  {p}" for p in self.paths)
            _body = f"{_head}\n{_lines}" if _lines else _head
            if parsed.bare:
                return _body
            else:
                return _format_box(self, parsed.icon_only, _body)
        else:
            _body = _sep.join(self.joins())
            if parsed.bare and not parsed.verbose:
                if parsed.icon_only:
                    return f"{self.icon} {_body}"
                else:
                    return _body
            else:
                _icon_only = parsed.icon_only or not parsed.verbose
                return _format_box(self, _icon_only, _body)

    def __str__(self):  # LATER: sync with icon/SpecParse/__format__
        return f"{type(self).__name__}['{self.name}' {len(self.paths)}  ]"

    def __rich__(self) -> str:
        """Render uniform TUI Picker label for Named, History, and Last."""
        _detail = (
            f"{self.count_label} · {self.sample}"
            if self.sample
            else self.count_label
        )
        if self.is_named:  # LATER: ColorBox
            return (
                f"[bold cyan]{self.icon} {self.name}[/] "
                f"({_detail}) [dim]{self.timestamp}[/]"
            )
        if self.is_last:  # LATER: ColorBox
            return (
                f"[bold yellow]{self.icon} last[/] "
                f"[dim]{self.timestamp}[/] ({_detail})"
            )
        return f"[dim]{self.icon} {self.timestamp}[/] ({_detail})"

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
            name=name,
            paths=tuple(
                PathGuard.absolute(  # MOVE: verify in __new__?
                    raw[0], local_root, filter_exists=filter_exists
                )
            ),
            updated_at=raw[1],
        )

    # @classmethod
    # def _from_raw(
    #     cls,
    #     raw: MayNot[_RawValue],
    #     local_root: Path,
    #     name: str,
    #     /,
    #     *,
    #     filter_exists: bool = True,
    # ) -> MayNot[Self]:
    #     """Rehydrate from stdlib-only (rel_paths, updated_at) tuple."""
    #     if raw is not None:
    #         paths: tuple[Path, ...] = tuple(
    #             PathGuard.absolute(
    #                 raw[0], local_root, filter_exists=filter_exists
    #             )
    #         )
    #         return cls(name=name, paths=paths, updated_at=raw[1])
    #
    # @classmethod
    # def _from_raw(
    #     cls,
    #     raw: MayNot[_RawValue],
    #     local_root: Path,
    #     name: str,
    #     /,
    #     *,
    #     filter_exists: bool = True,
    # ) -> MayNot[Self]:
    #     """Rehydrate from stdlib-only (rel_paths, updated_at) tuple."""
    #     if raw is not None:
    #         return None
    #     paths: tuple[Path, ...] = tuple(
    #         PathGuard.absolute(raw[0], local_root, filter_exists=filter_exists)
    #     )
    #     return cls(name=name, paths=paths, updated_at=raw[1])
    #
    def to_raw(self, local_root: Path, /) -> _RawValue:
        """Pack as stdlib-only (rel_paths, updated_at) tuple for SQLite."""
        rel_paths: tuple[Path, ...] = tuple(
            PathGuard.relative(self.paths, local_root, strict=False)
        )
        return rel_paths, self.updated_at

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
            name=name.strip() or cls._format_stamp(_now),
            paths=tuple(
                PathGuard.absolute(paths, local_root, filter_exists=True)
            ),
            updated_at=_now,
        )
