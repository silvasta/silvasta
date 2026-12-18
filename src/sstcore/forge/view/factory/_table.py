"""
Develop the DtoFamily to the next Level

              DependencyLevel.sstcore.forge.view.factory[c.2.4.0.0]
"""

__all__: list[str] = [
    "TableViewDTO",
]

from collections.abc import Sequence
from typing import Self, Unpack

from ....port.event import EventParams as _EP  # noqa:N814
from ....port.event import EventTypes as _ET  # noqa:N814
from ....port.event import TableDTO


class TableViewDTO(TableDTO, name="table"):
    @classmethod
    def from_matrix(cls, matrix: _ET.Matrix, **tkw: Unpack[_EP.Panel]) -> Self:
        return cls.create(content=tuple(tuple(row) for row in matrix), **tkw)

    @classmethod
    def from_rows(cls, rows: _ET.Rows, /, **tkw: Unpack[_EP.Rows]) -> Self:
        return cls.create(
            content=tuple(
                tuple(v)
                if isinstance(v, Sequence) and not isinstance(v, (str, bytes))
                else (v,)
                for v in rows.values()
            ),
            row_names=tuple(rows.keys()),
            **tkw,
        )

    @classmethod
    def from_cols(cls, cols: _ET.Cols, **tkw: Unpack[_EP.Cols]) -> Self:
        """Transform mapping of {col_name: column_values} into a transposed table."""
        return cls.create(
            content=tuple(
                tuple(val for val in row)
                for row in zip(*cols.values(), strict=True)
            ),
            col_names=tuple(cols.keys()),
            **tkw,
        )

    @classmethod
    def from_records(
        cls, records: _ET.Records, **tkw: Unpack[_EP.Record]
    ) -> Self:
        """Transform sequence of row dicts [{'ColA': 1, 'ColB': 2}] into a table."""
        if not records:
            return cls.create(((),), **tkw)

        resolved_headers: tuple[str, ...] = (
            tuple(headers)
            if (headers := tkw.get("headers"))
            else tuple(dict.fromkeys(k for row in records for k in row.keys()))
        )
        return cls.create(
            content=tuple(
                tuple(str(row.get(h, "")) for h in resolved_headers)
                for row in records
            ),
            col_names=resolved_headers,
            **tkw,
        )

    @classmethod
    def from_map(cls, mapping: _ET.Map, **tkw: Unpack[_EP.Map]) -> Self:
        """Create a 2-column inspection table from any key-value mapping."""
        return cls.create(
            content=tuple((str(k), v) for k, v in mapping.items()),
            col_names=(tkw.get("key_col", "Key"), tkw.get("val_col", "Value")),
            **tkw,
        )
