"""DependencyLevel.sstcore.data.cache[4.0:0]"""

__all__: list[str] = [
    "DiskScanCache",
]

from collections.abc import Iterable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar, Self

import diskcache

from ...brick import reflect
from ...forge.view import Cli, Rich, view
from ...port.empty import MayNot
from ...port.link import portlink
from ...port.primitives import FormatSpec, _format
from ...port.printer import Print
from ...port.scanner import ScanCaching
from ...util.print import Printer
from ._record import ScanRecord

type _RawKey = tuple[str, str]
type _RawValue = tuple[tuple[Path, ...], datetime]


@portlink(ScanCaching)
@view(Rich.MODULE, Cli.PATHSTAT)
@_format.fmt(icon=" 󱃹", sep=", ", repr_spec="e")
class DiskScanCache:
    """DiskCache for local Scanner storage"""

    LAST: ClassVar[str] = ScanRecord.LAST
    HIST_PREFIX: ClassVar[str] = ScanRecord.HIST_PREFIX
    MAX_HISTORY: ClassVar[int] = 10

    def __init__(
        self, cache_dir: Path, scan_root: Path, printer: MayNot[Print] = None
    ):
        """Assume given Paths are verified and ready"""
        self.scan_root: Path = scan_root
        self._print: Print = printer or Printer()
        self._cache = diskcache.Cache(directory=cache_dir)

    def __enter__(self) -> Self:
        self._print.dip.azure("Preparing", f"{self:q}")
        return self

    def __exit__(self, _type, error: BaseException | None, _tb) -> None:
        if error:
            self._print(error)
        self.close()
        if not error:
            self._print.dip.azure("Closing", f"{self:q}")

    def __contains__(self, item: object, /) -> bool:
        _name = item.name if isinstance(item, ScanRecord) else item
        return isinstance(_name, str) and self._raw_key(_name) in self._cache

    def __getitem__(self, name: str) -> ScanRecord:
        if record := self._rehydrate(name, filter_exists=False):
            return record
        raise KeyError(name)

    def __iter__(self) -> Iterator[ScanRecord]:
        for name in self.keys():
            if record := self.find(name):
                yield record

    def __len__(self) -> int:
        return len(self.keys())

    def keys(self, *, include_last: bool = False) -> tuple[str, ...]:
        return tuple(self._iter_names(include_last=include_last))

    def close(self) -> None:
        self._cache.close()

    def delete(self, name: str, /) -> bool:
        return bool(self._cache.delete(self._raw_key(name)))

    def clear(self) -> int:
        return self._cache.evict(tag=self.tag)

    def load(self, name: MayNot[str] = LAST) -> list[Path]:
        try:
            if isinstance(name, str) and name in self:
                return list(self[name].paths)
        except Exception as error:
            self._print.dip(
                "Failed to Load", f"'{name}'", f"{error}", color="red"
            )
        return []

    def save(self, paths: Iterable[Path], name="", /, *, touch: bool = True):
        if not (_record := ScanRecord.capture(paths, self.scan_root, name)):
            return
        _raw = _record.to_raw(self.scan_root)
        try:
            if touch or _record.is_last:
                self._write_raw(self.LAST, _raw)
            if not _record.is_last:
                self._write_raw(_record.name, _raw)
        except Exception as error:
            self._print.dip(
                "Failed to Save:", f"'{_record}'", f"{error}", color="red"
            )

        if _record.is_history:
            self.trim()

    def find(self, name: MayNot[str] = LAST, /) -> MayNot[ScanRecord]:
        """Reject None, apply LAST for empty string, and rehydrate record."""
        if raw := self._read_raw(_name := name or self.LAST):
            return ScanRecord.from_raw(raw, self.scan_root, _name)

    def rename(
        self, old_name: str, new_name: str, /, *, overwrite: bool = False
    ) -> bool:
        """Move raw record to a new key without altering paths or updated_at."""
        target: str = new_name.strip()
        if (
            not target
            or old_name == target
            or old_name == self.LAST
            or target == self.LAST
            or target.startswith(self.HIST_PREFIX)
        ):
            return False

        if not overwrite and target in self:
            return False

        if (raw := self._read_raw(old_name)) is None:
            return False

        self._write_raw(target, raw)
        self.delete(old_name)
        return True

    def trim(self) -> int:
        """Use negative Value for swallowed Exception"""
        try:
            _hist = [k for k in self.keys() if k.startswith(self.HIST_PREFIX)]
            return sum(self.delete(k) for k in _hist[self.MAX_HISTORY :])
        except Exception as error:
            self._print.dip(
                "Failed to Trim Cache History", f"{error}", color="red"
            )
            return -1

    def prune(self) -> int:
        """Drop missing paths via ScanRecord.valid(), delete empty records, and trim."""
        pruned = 0
        for name in self.keys(include_last=True):
            record: ScanRecord = self[name]
            valid: ScanRecord = record.validated(self.scan_root)
            pruned += (removed := record.counted - valid.counted)
            if not valid:
                self.delete(name)
            elif removed:
                self._write_raw(name, valid.to_raw(self.scan_root))
        self.trim()
        return pruned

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

    @property
    def tag(self) -> str:
        return f"{self.scan_root}"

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

    #  LINE: -- Format -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def _panel_paths(self) -> Iterable[Path]:
        """Subhook for Cli PathTableMixin: Provide unique Paths across presets"""
        return sorted({path for record in self for path in record.paths})

    def joins(self) -> Iterator[ScanRecord]:
        yield from self

    def _counts(self) -> tuple[int, int, int]:
        """Count (total, named, history) without rehydrating records"""
        history: int = sum(k.startswith(self.HIST_PREFIX) for k in self.keys())
        return len(self), len(self) - history, history

    sep: Any

    def format_body(self, spec: FormatSpec) -> str | Iterator[ScanRecord]:
        """1-line summary, expand records on :v or :n"""
        if spec.verbose or spec.newline:
            return self.joins()

        _total, _named, _history = self._counts()
        if spec.title:
            return f"{_total}"
        if spec.quiet:
            return f"{_total} (★ {_named}, ↺ {_history})"

        parts: list[str] = [
            self.scan_root.name,
            f"★ {_named}",
            f"↺ {_history}/{self.MAX_HISTORY}",
        ]
        if spec.extend and (last := self.last):
            parts.append(f"last {last.timestamp}")

        return spec.join_sep(self.sep).join(parts)
