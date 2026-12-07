"""DependencyLevel.sstcore.data.cache[4.0:0]"""

__all__: list[str] = [
    "DiskScanCache",
    "ScanRecord",
]

from collections.abc import Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import ClassVar, Self

import diskcache

from ...brick import reflect
from ...forge.view import Cli, Rich, view
from ...port.empty import MayNot
from ...port.link import portlink
from ...port.primitives import _format
from ...port.printer import Print
from ...port.scanner import ScanCaching
from ...util.print import Printer
from ._record import ScanRecord

type _RawKey = tuple[str, str]
type _RawValue = tuple[tuple[Path, ...], datetime]


@portlink(ScanCaching)
@view(Rich.MODULE, Cli.PATHSTAT)
class DiskScanCache:
    """DiskCache for local Scanner storage"""

    LAST: ClassVar[str] = ScanRecord.LAST
    HIST_PREFIX: ClassVar[str] = ScanRecord.HIST_PREFIX
    MAX_HISTORY: ClassVar[int] = 10
    icon: ClassVar[str] = "󱃹"
    sep: ClassVar[str] = ", "
    format_flags: ClassVar[frozenset[str]] = _format.FLAGS_COMMON

    def __init__(
        self, cache_dir: Path, scan_root: Path, printer: MayNot[Print] = None
    ):
        """Assume given Paths are verified and ready"""
        self.scan_root: Path = scan_root
        self._print: Print = printer or Printer()
        self._cache = diskcache.Cache(directory=cache_dir)

    @property
    def names(self) -> tuple[str, ...]:
        return self.keys()

    @property
    def presets(self) -> dict[str, ScanRecord]:
        return {record.name: record for record in self}

    @property
    def named(self) -> dict[str, ScanRecord]:
        return {record.name: record for record in self if record.is_named}

    @property
    def recent(self) -> dict[str, ScanRecord]:
        return {record.name: record for record in self if record.is_history}

    @property
    def last(self) -> MayNot[ScanRecord]:
        return self.find(self.LAST)

    @property
    def choices(self) -> dict[str, str]:
        return {record.name: reflect.rich(record) for record in self}

    @property
    def tag(self) -> str:
        return f"{self.scan_root}"

    def keys(self, *, include_last: bool = False) -> tuple[str, ...]:
        """Stored names. No-arg form is what ``**cache`` unpacks."""
        return tuple(self._iter_names(include_last=include_last))

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def _raw_key(self, name: str = LAST, /) -> _RawKey:
        return (self.tag, name)

    def _write_raw(self, name: str, raw: _RawValue, /) -> None:
        self._cache.set(self._raw_key(name), value=raw, tag=self.tag)

    def _read_raw(self, name: str, /) -> MayNot[_RawValue]:
        return self._cache.get(self._raw_key(name))

    def _rehydrate(
        self, name: str, /, *, filter_exists: bool
    ) -> MayNot[ScanRecord]:
        return (
            None
            if (raw := self._read_raw(name)) is None
            else ScanRecord.from_raw(
                raw, self.scan_root, name, filter_exists=filter_exists
            )
        )

    def _iter_names(self, *, include_last: bool = False) -> Iterator[str]:
        """Yield for scan_root: named (A-Z), then history (newest-first)"""
        named: list[str] = []
        history: list[str] = []
        for item in self._cache:
            if not (isinstance(item, tuple) and len(item) == 2):
                continue
            _tag, _name = item
            if _tag != self.tag:
                continue
            if _name == self.LAST:
                if include_last:
                    yield _name
            elif _name.startswith(self.HIST_PREFIX):
                history.append(_name)
            else:
                named.append(_name)
        yield from sorted(named)
        yield from sorted(history, reverse=True)

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def __getitem__(self, name: str) -> ScanRecord:
        """Storage view. Missing files are kept so prune can see them."""
        if record := self._rehydrate(name, filter_exists=False):
            return record
        raise KeyError(name)

    def __iter__(self) -> Iterator[ScanRecord]:
        for name in self.keys():
            if record := self.find(name):
                yield record

    def __len__(self) -> int:
        return len(self.keys())

    def __contains__(self, item: object, /) -> bool:
        _name = item.name if isinstance(item, ScanRecord) else item
        return isinstance(_name, str) and self._raw_key(_name) in self._cache

    def find(self, name: MayNot[str] = LAST, /) -> MayNot[ScanRecord]:
        """Reject None, apply LAST for empty string, and rehydrate record."""
        if raw := self._read_raw(_name := name or self.LAST):
            return ScanRecord.from_raw(raw, self.scan_root, _name)

    def load(self, name: MayNot[str] = LAST) -> list[Path]:
        try:
            if record := self.find(name):
                return list(record.paths)
        except Exception as error:
            self._print.dip.red(
                f"Failed to Load '{name}' from Cache", f"{error}"
            )
        return []

    def save(
        self, paths: Iterable[Path], name: str = "", /, *, touch: bool = True
    ):
        _record = ScanRecord.capture(paths, self.scan_root, name)
        if not _record:
            return
        _raw = _record.to_raw(self.scan_root)
        try:
            if touch or _record.is_last:
                self._write_raw(self.LAST, _raw)
            if not _record.is_last:
                self._write_raw(_record.name, _raw)
                if _record.is_history:
                    # CHECK: proper error message if this fails?
                    # IDEA: include another try/except in trim?
                    self.trim()
        except Exception as error:
            self._print.dip.red(
                f"Failed to Save '{_record}' to Cache", f"{error}"
            )

    def delete(self, name: str, /) -> bool:
        return bool(self._cache.delete(self._raw_key(name)))

    def clear(self) -> int:
        return self._cache.evict(tag=self.tag)

    def trim(self) -> int | None:
        """None for catched Exc"""
        try:
            history: list[str] = [
                name
                for name in self.keys()
                if name.startswith(self.HIST_PREFIX)
            ][self.MAX_HISTORY :]
            return sum(self.delete(name) for name in history)
        except Exception as error:
            self._print.dip.red(f"Failed to Trim History {self}", f"{error}")

    def prune(self) -> int:
        """Drop missing paths. After this, getitem and find agree."""
        pruned = 0
        for name in self.keys(include_last=True):
            current: ScanRecord = self[name]
            kept: ScanRecord = current.drop_missing(self.scan_root)
            if not (dropped := current.counted - kept.counted):
                continue
            pruned += dropped
            if kept:
                self._write_raw(name, kept.to_raw(self.scan_root))
            else:
                self.delete(name)
        self.trim()
        return pruned

    def close(self) -> None:
        self._cache.close()

    def __enter__(self) -> Self:
        self._print.dip.azure("Preparing", f"{self!r}")
        return self

    def __exit__(self, _type, error: BaseException | None, _tb) -> None:
        if error:
            self._print(error)
        self.close()  # LATER: return True? or handle in SafeTyper?

    def __str__(self) -> str:
        return f"{type(self).__name__}[{len(self)} {self.icon}]"

    def __repr__(self) -> str:
        # LATER: __rich__ with better colorized name/paths
        return f"{f'{self}'[:-1]} | {self.scan_root}]"

    def joins(self) -> Iterator[ScanRecord]:
        yield from self

    def _panel_paths(self) -> Iterable[Path]:
        """Subhook for Cli.PathTabelMixin - Provide Paths to show"""
        seen: set[Path] = set()  # LATER: probably reduce...
        for record in self:
            seen |= set(record.paths)
        return sorted(seen)
