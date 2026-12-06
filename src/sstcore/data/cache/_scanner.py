"""
Keep Data in temporary Storage

                          DependencyLevel.sstcore.data.cache[4.0:0]
"""

__all__: list[str] = [
    "DiskScanCache",
    "ScanCacheRecord",
]

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar, NamedTuple, Self

import diskcache

from ...brick import reflect
from ...forge.view import Cli, Rich, view
from ...port.empty import MayNot
from ...port.link import portlink
from ...port.printer import Print
from ...port.scanner import PresetInfo, ScanCaching
from ...util.path.guard import PathGuard
from ...util.print import Printer


@portlink(ScanCaching)
@view(Rich.MODULE, Cli.PATHSTAT)
class DiskScanCache:
    """DiskCache for local Scanner storage"""

    # AI_TASK: this has grown quite fast and with toom uch duplication
    # - figure out where it can be pruned, the idea is to keep it short and compact

    LAST: ClassVar[str] = "__last__"
    HIST_PREFIX: ClassVar[str] = (
        "__hist__"  # CHECK: make this attr/prop of ScanCacheRecord?
    )
    MAX_HISTORY: ClassVar[int] = 10

    @property
    def _tag(self) -> str:
        # IDEA: promote this to `ScanCaching.tag`
        return f"{self.scan_root}"

    def __init__(
        self, cache_dir: Path, scan_root: Path, printer: MayNot[Print] = None
    ):
        """Assume given Paths are verified and ready"""
        self.scan_root: Path = scan_root
        self._print: Print = printer or Printer()
        self._cache = diskcache.Cache(directory=cache_dir)

    class Key(NamedTuple):
        name: str
        tag: str

    def _key(self, name: str = LAST, /) -> Key:
        return self.Key(name, self._tag)

    def _stamped(self, value: ScanCacheRecord, /) -> Key:
        # CHECK: make this attr/prop of ScanCacheRecord?
        return self._key(self._hist_format(value))

    def _hist_format(self, value: ScanCacheRecord) -> str:
        """Transform value into time stamped, sortable string"""
        # CHECK: make this attr/prop of ScanCacheRecord?
        return f"{self.HIST_PREFIX}{value.time.strftime('%Y%m%d_%H%M%S')}"

    # NOTE: @property? and remove include_last?
    def names(self, *, include_last: bool = False) -> Sequence[str]:
        return sorted(
            key.name
            for item in self._cache
            if (key := self.Key(*item)).tag == self._tag
            and (include_last or key.name != self.LAST)
        )

    # NOTE: @property? and remove include_last?
    def presets(self, *, include_last: bool = False) -> dict[str, PresetInfo]:
        # CHECK: sort here? maybe better only here than everywhere else
        # IDEA: use DiskScanCache.__iter__ for this or similar?
        return {
            name: record.to_preset(name, self.scan_root)
            for name in self.names(include_last=include_last)
            if (record := self.find(name))
        }

    @property
    def _recent(self) -> list[tuple[str, PresetInfo]]:
        """Provide all Presets with an time stamped (not given) Name"""
        return sorted(  # TODO: collapse to simple flag for self.presets
            (
                (stamped, preset)
                for stamped, preset in self.presets(include_last=False).items()
                if stamped.startswith(self.HIST_PREFIX)
            ),
            key=lambda kv: kv[1].updated_at,
            reverse=True,
        )

    @property
    def _named(self) -> dict[str, PresetInfo]:
        """Provide all Presets with a user-defined (not auto-prefixed) Name"""
        return {  # TODO: collapse to simple flag for self.presets
            name: preset
            for name, preset in self.presets(include_last=False).items()
            if not name.startswith(self.HIST_PREFIX)
        }

    # NOTE: @property?
    def choices(self) -> dict[str, str]:
        """Prepare Named and Auto-Saved Records for Selecton"""
        items: dict[str, str] = {}
        for name, info in self._named.items():
            # LATER: make this as well PresetInfo.__rich__
            items[name] = f"[bold cyan]★ {name}[/] ({len(info.paths)} files)"
        for key, info in self._recent:
            items[key] = reflect.rich(info)
        return items

    def delete(self, name: str, /) -> bool:
        return bool(self._cache.delete(self._key(name)))

    def clear(self) -> int:
        return self._cache.evict(tag=self._tag)

    def find(self, name: MayNot[str] = LAST) -> MayNot[ScanCacheRecord]:
        """Reject None but apply LAST for "" (empty string)"""
        if name is None:
            return None
        if raw := self._cache.get(self._key(name or self.LAST)):
            return ScanCacheRecord(*raw)

    def load(self, name: MayNot[str] = LAST) -> list[Path]:
        try:
            if record := self.find(name):
                return record.absolute(self.scan_root, filter_exists=True)
        except Exception as error:
            self._print.dip.red(
                f"Failed to Load '{name}' from Cache", f"{error}"
            )
        return []

    def save(
        self,
        selected: Iterable[Path],
        name: str = LAST,
        *,
        update_last: bool = True,
    ) -> None:
        _value = ScanCacheRecord.now(paths=selected, local_root=self.scan_root)
        try:
            if update_last or name == self.LAST:
                self._cache.set(self._key(), _value, tag=self._tag)
            if name != self.LAST:
                self._cache.set(self._stamped(_value), _value, tag=self._tag)
                self._trim_history()
        except Exception as error:
            self._print.dip.red(f"Failed to Save '{name}' to Cache", f"{error}")

    def _trim_history(self) -> None:  # TODO: resolve with prune
        """Purge the stored selections up to the threshold"""
        for outdated in sorted(
            record
            for record in self.names(include_last=False)
            if record.startswith(self.HIST_PREFIX)
        )[: -self.MAX_HISTORY]:
            self.delete(outdated)

    def prune(self) -> int:  # CHECK: compare with _trim_history
        pruned = 0
        for name in self.names(include_last=True):
            if (record := self.find(name)) is None:
                continue
            if (valid := record.valid(self.scan_root)) == record:
                continue
            pruned += len(record.paths) - len(valid.paths)
            self._cache.set(self._key(name), value=valid, tag=self._tag)
        return pruned

    def close(self) -> None:
        self._cache.close()

    def __enter__(self) -> Self:
        self._print.dip.azure("Opening", f"{self!r}")
        self._print(self)
        return self

    def __exit__(self, _type, error: BaseException | None, _tb) -> None:
        if error:
            self._print(error)
        self.close()

    def __contains__(self, name: str = LAST) -> bool:
        # CHECK: prepare for name:object?
        return self._key(name) in self._cache

    def __str__(self) -> str:
        # IDEA: __len__=len(self._cache)
        # FIX: but use like the lenght of the paths?
        return f"{type(self).__name__}[{len(self._cache)} 󱃹]"

    def __repr__(self) -> str:
        # LATER: __rich__ with better colorized name/paths
        return f"{f'{self}'[:-1]} | {self.scan_root}]"

    def _panel_paths(self) -> Iterable[tuple[str, Path]]:
        """Subhook for Cli.PathTabelMixin - Provide Paths to show"""
        # CHECK: is this valid?
        yield from (x.paths for x in self.presets().values())
        # REMOVE: at least 1 verison
        for x in self.presets().values():
            yield from x.paths


class ScanCacheRecord(NamedTuple):
    """Define proper input/output for Cache"""

    # AI_TASK: this here already looks very similar to `PresetInfo`
    # - is there some urgent reason not to collapse the 2 dtos?
    # - for sizes and task like this usually the NamedTuple is prefered
    # check the port.primitives and current work about NamedTuple
    # - which parts of TupleBase or tuple_format might apply here?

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

    def to_preset(self, name: str, local_root: Path, /) -> PresetInfo:
        """Bridge internal Record to public PresetInfo"""
        return PresetInfo(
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

    def valid(self, local_root: Path, /) -> Self:
        """Check FileSystem existance and drop missing paths"""
        return self._replace(
            paths=PathGuard.relative(
                self.paths,
                root=local_root,
                existing=True,
            )
        )
