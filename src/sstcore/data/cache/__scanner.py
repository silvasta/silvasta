"""DependencyLevel.sstcore.data.cache[4.0:0]"""

__all__: list[str] = [
    "DiskScanCache",
    "ScanRecord",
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
from ...port.primitives.___format import SpecParse, formattable
from ...port.printer import Print
from ...port.scanner import ScanCaching
from ...util.print import Printer
from ._record import ScanRecord

type _RawKey = tuple[str, str]
type _RawValue = tuple[tuple[Path, ...], datetime]


@portlink(ScanCaching)
@view(Rich.MODULE, Cli.PATHSTAT)
@formattable(icon="󱃹", sep=", ", str_spec="", repr_spec="e")
class DiskScanCache:
    """DiskCache for local Scanner storage (supports **cache unpacking)."""

    LAST: ClassVar[str] = ScanRecord.LAST
    HIST_PREFIX: ClassVar[str] = ScanRecord.HIST_PREFIX
    MAX_HISTORY: ClassVar[int] = 10

    icon: ClassVar[str] = "󱃹"
    sep: ClassVar[str] = ", "

    def __init__(
        self, cache_dir: Path, scan_root: Path, printer: MayNot[Print] = None
    ):
        """Assume given Paths are verified and ready."""
        self.scan_root: Path = scan_root
        self._print: Print = printer or Printer()
        self._cache = diskcache.Cache(directory=cache_dir)

    @property
    def tag(self) -> str:
        return f"{self.scan_root}"

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._keys())

    @property
    def presets(self) -> dict[str, ScanRecord]:
        return {record.name: record for record in self}

    @property
    def named(self) -> dict[str, ScanRecord]:
        return {r.name: r for r in self if r.is_named}

    @property
    def recent(self) -> dict[str, ScanRecord]:
        return {r.name: r for r in self if r.is_history}

    @property
    def last(self) -> MayNot[ScanRecord]:
        return self.find(self.LAST)

    @property
    def choices(self) -> dict[str, str]:
        return {record.name: reflect.rich(record) for record in self if record}

    #  LINE: -- Low-Level Storage -- -- - -- -- - -- -- - -- --

    def _raw_key(self, name: str = LAST, /) -> _RawKey:
        return (self.tag, name)

    def _write_raw(self, name: str, raw: _RawValue, /) -> None:
        self._cache.set(self._raw_key(name), raw, tag=self.tag)

    def _read_raw(self, name: str, /) -> MayNot[_RawValue]:
        return self._cache.get(self._raw_key(name))

    def _keys(self, *, include_last: bool = False) -> Iterator[str]:
        """
        Collect and yield keys for scan_root:

        (optional LAST), named (A-Z), then history (newest-first).

        Finishes iterating SQLite before yielding so callers can safely mutate.
        """
        last: list[str] = []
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
                    last.append(_name)
            elif _name.startswith(self.HIST_PREFIX):
                history.append(_name)
            else:
                named.append(_name)
        yield from last
        yield from sorted(named)
        yield from sorted(history, reverse=True)

    #  LINE: -- Mapping / Container Protocol -- -- - -- -- - -- --

    def keys(self) -> tuple[str, ...]:
        """Return preset names for current scan_root (enables **self)."""
        return self.names

    def __getitem__(self, name: str, /) -> ScanRecord:
        """Return exact stored record (unfiltered) or raise KeyError."""
        if (raw := self._read_raw(name)) is not None:
            return ScanRecord.from_raw(
                raw, self.scan_root, name, filter_exists=False
            )
        raise KeyError(f"Missing preset {name!r} in {self}")

    def __iter__(self) -> Iterator[ScanRecord]:
        for name in self._keys():
            if (record := self.find(name)) is not None:
                yield record

    def __len__(self) -> int:
        return sum(1 for _ in self._keys())

    def __contains__(self, item: object, /) -> bool:
        _name = item.name if isinstance(item, ScanRecord) else item
        return isinstance(_name, str) and self._raw_key(_name) in self._cache

    #  LINE: -- Operations -- -- - -- -- - -- -- - -- -- - -- --

    def find(
        self, name: MayNot[str] = LAST, /, *, filter_exists: bool = True
    ) -> MayNot[ScanRecord]:
        """Reject None, apply LAST for empty string, and rehydrate record."""
        if name is None:
            return None
        _name: str = name.strip() or self.LAST
        return ScanRecord.from_raw(
            self._read_raw(_name),
            self.scan_root,
            _name,
            filter_exists=filter_exists,
        )

    def load(self, name: MayNot[str] = LAST, /) -> list[Path]:
        try:
            if record := self.find(name):
                return list(record.paths)
        except Exception as error:
            self._print.dip.red(
                f"Failed to Load '{name}' from Cache", f"{error}"
            )
        return []

    def save(
        self,
        paths: Iterable[Path],
        name: str = "",
        /,
        *,
        update_last: bool = True,
    ) -> None:
        if not (_record := ScanRecord.capture(paths, self.scan_root, name)):
            return
        try:
            raw: _RawValue = _record.to_raw(self.scan_root)
            self._write_raw(_record.name, raw)
            if update_last and not _record.is_last:
                self._write_raw(self.LAST, raw)
        except Exception as error:
            self._print.dip.red(
                f"Failed to Save '{_record}' to Cache", f"{error}"
            )
            return

        if _record.is_history:
            try:
                self.trim()
            except Exception as error:
                self._print.dip.red("Failed to Trim Cache History", f"{error}")

    def delete(self, name: str, /) -> bool:
        return bool(self._cache.delete(self._raw_key(name)))

    def clear(self) -> int:
        return self._cache.evict(tag=self.tag)

    def trim(self) -> int:
        _hist = [k for k in self._keys() if k.startswith(self.HIST_PREFIX)]
        return sum(self.delete(k) for k in _hist[self.MAX_HISTORY :])

    def prune(self) -> int:
        """Drop missing paths via ScanRecord.valid(), delete empty records, and trim."""
        pruned = 0
        for name in self._keys(include_last=True):
            record: ScanRecord = self[name]
            valid: ScanRecord = record.valid(self.scan_root)
            pruned += (removed := record.counted - valid.counted)
            if not valid:
                self.delete(name)
            elif removed:
                self._write_raw(name, valid.to_raw(self.scan_root))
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
        self.close()

    #  LINE: -- Views & Formatting -- -- - -- -- - -- -- - -- --

    def joins(self) -> Iterator[ScanRecord]:
        yield from self

    def _format_body(self, spec: SpecParse, /) -> str | Iterable[Any]:
        count_num: int = len(self)
        count_str: str = f"{count_num} preset{'s' * (count_num != 1)}"
        if spec.quiet:
            return f"{count_num}"
        if spec.verbose:
            return (f"{count_str} @ {self.scan_root}", *self)
        if spec.extended and spec.multiline:
            return (
                f"{count_str} @ {self.scan_root}",
                *(f"{r:bi}" for r in self),
            )
        if spec.extended:
            return f"{count_str} | {self.scan_root}"
        return count_str

    def _panel_paths(self) -> Iterable[Path]:
        """Subhook for Cli.PathTableMixin - Provide unique Paths across presets."""
        return sorted({path for record in self for path in record.paths})
