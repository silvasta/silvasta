"""DependencyLevel.sstcore.data.cache[4.0:0]"""

__all__: list[str] = [
    "DiskScanCache",
    "ScanRecord",
]

from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar, NamedTuple, Self

import diskcache

from ...brick import reflect
from ...forge.view import Cli, Rich, view
from ...port.empty import MayNot
from ...port.link import portlink
from ...port.printer import Print
from ...port.scanner import ScanCaching
from ...util.path.guard import PathGuard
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

    def __init__(
        self, cache_dir: Path, scan_root: Path, printer: MayNot[Print] = None
    ):
        """Assume given Paths are verified and ready"""
        self.scan_root: Path = scan_root
        self._print: Print = printer or Printer()
        self._cache = diskcache.Cache(directory=cache_dir)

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
        return {record.name: reflect.rich(record) for record in self}

    @property
    def tag(self) -> str:
        return f"{self.scan_root}"

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def _raw_key(self, name: str = LAST, /) -> _RawKey:
        return (self.tag, name)

    def _write_raw(self, name: str, raw: _RawValue, /) -> None:
        self._cache.set(self._raw_key(name), raw, tag=self.tag)

    def _read_raw(self, name: str, /) -> MayNot[_RawValue]:
        return self._cache.get(self._raw_key(name))

    def _keys(self, *, include_last: bool = False) -> Iterator[str]:
        """Yield keys for scan_root: named (A-Z), then history (newest-first)."""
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

    def keys(self): ...  # TODO: only strings? or tuple[tag,name]?

    #  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def __getitem__(self, name: str) -> ScanRecord:
        # CHECK: find balance of __getitem__ and find
        # - when using filter_exists?
        # - at least once it needs to be without
        if raw := self._read_raw(name):
            return ScanRecord.from_raw(
                raw, self.scan_root, name, filter_exists=False
            )
        raise LookupError(f"Missing Value for ['{name}'] of {self}")

    def __iter__(self) -> Iterator[ScanRecord]:
        for name in self._keys():
            if record := self.find(name):
                yield record

    def __len__(self) -> int:
        return sum(1 for _ in self._keys())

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
            if update_last or _record.is_last:
                self._write_raw(self.LAST, _record.to_raw(self.scan_root))
                # CHECK: what is difference of the 2 _write_raw??
            if not _record.is_last:
                self._write_raw(_record.name, _record.to_raw(self.scan_root))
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

    def trim(self) -> int:
        _hist = [k for k in self._keys() if k.startswith(self.HIST_PREFIX)]
        return sum(self.delete(k) for k in _hist[self.MAX_HISTORY :])

    def prune(self) -> int:
        pruned = 0
        # IDEA: **self??
        for name in list(self._keys(include_last=True)):  # why list?
            if not bool(record := self[name]):
                continue
            valid_rel: tuple[Path, ...] = tuple(
                PathGuard.relative(  # MOVE: into ScanRecord
                    record.paths, root=self.scan_root, existing=True
                )  # IDEA: this as 1 property of ScanRecord
            )
            if valid_rel == tuple(record.paths):
                continue
            pruned += len(record.paths) - len(valid_rel)
            if valid_rel:
                self._write_raw(name, (valid_rel, record.updated_at))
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


class _ScanRecord(NamedTuple):
    """Define proper input/output for Cache"""

    # INFO: former version

    paths: list[Path]
    time: datetime

    @classmethod
    def now(cls, paths: Iterable[Path], local_root: Path | None = None) -> Self:
        """Create with current UTC and optional trim paths to local_root"""
        return cls(
            paths=PathGuard.relative(paths, local_root, strict=False)
            if local_root
            else list(paths),
            time=datetime.now(UTC),
        )

    def to_preset(self, name: str, local_root: Path, /) -> ScanRecord:
        """Bridge internal Record to public ScanRecord"""
        return ScanRecord(
            name=name,
            paths=tuple(self.absolute(local_root, filter_exists=True)),
            updated_at=self.time,
        )

    def absolute(
        self, local_root: Path, /, filter_exists: bool = False
    ) -> list[Path]:
        """Resolve to absolute paths and optional drop missing files"""
        return PathGuard.absolute(
            self.paths, local_root, filter_exists=filter_exists
        )

    # AI_TASK: check if absolute and valid still might be useful

    def valid(self, local_root: Path, /) -> Self:
        """Check FileSystem existance and drop missing paths"""
        return self._replace(
            paths=PathGuard.relative(
                self.paths,
                root=local_root,
                existing=True,
            )
        )
