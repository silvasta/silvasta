import sstcore.port.primitives.tupled._engine as engine


def test_engine_all_symbols_exist_and_are_complete() -> None:
    assert engine.__all__
    for name in engine.__all__:
        assert hasattr(engine, name), f"Missing exported symbol: {name}"
