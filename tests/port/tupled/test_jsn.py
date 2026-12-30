from pathlib import Path
from typing import NamedTuple

import pytest

from sstcore.port.primitives._json import JsonBundle, JsonField
from sstcore.port.primitives.tupled._engine._json import TupleJsonCodec


class _Leaf(NamedTuple):
    k: str
    v: int = 0


_Leaf.json = JsonField(TupleJsonCodec).__get__(None, _Leaf)


class _Node(NamedTuple):
    name: str
    leaf: _Leaf
    items: list[_Leaf] = []
    pair: tuple[_Leaf, ...] = ()
    maybe: _Leaf | None = None


_Node.json = JsonField(TupleJsonCodec).__get__(None, _Node)


class TestTupleJsonCodec:
    def test_dump_and_load_recursive_roundtrip(self) -> None:
        codec = TupleJsonCodec(_Node)
        original = _Node(
            name="root",
            leaf=_Leaf("a", 1),
            items=[_Leaf("b", 2), _Leaf("c", 3)],
            pair=(_Leaf("d", 4),),
            maybe=_Leaf("e", 5),
        )

        dumped = codec.dump(original)
        assert dumped == {
            "name": "root",
            "leaf": {"k": "a", "v": 1},
            "items": [{"k": "b", "v": 2}, {"k": "c", "v": 3}],
            "pair": [{"k": "d", "v": 4}],
            "maybe": {"k": "e", "v": 5},
        }
        assert codec.load(dumped) == original

    def test_load_applies_schema_defaults(self) -> None:
        codec = TupleJsonCodec(_Leaf)
        assert codec.load({"k": "only-key"}) == _Leaf("only-key", 0)

    def test_dump_rejects_non_namedtuple(self) -> None:
        codec = TupleJsonCodec(_Leaf)
        with pytest.raises(TypeError):
            codec.dump({"k": "x", "v": 1})  # type: ignore[arg-type]

    def test_load_rejects_non_dict(self) -> None:
        codec = TupleJsonCodec(_Leaf)
        with pytest.raises(TypeError):
            codec.load(["not", "a", "dict"])

    def test_file_and_bundle_roundtrip(self, tmp_path: Path) -> None:
        bundle = JsonBundle(leaves=_Leaf, nodes=_Node)
        path = tmp_path / "tupled_bundle.json"

        leaf = _Leaf("x", 9)
        node = _Node("n", leaf)
        bundle.write(path, leaves=leaf, nodes=[node])

        loaded = bundle.read(path)
        assert loaded == {"leaves": [leaf], "nodes": [node]}
