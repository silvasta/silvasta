"""
...

---
"""

__all__: list[str] = [
    "Inferno",
]

import sys
from collections.abc import Callable, Iterator
from typing import Any, Unpack, overload

import fire

from ....brick import reflect
from ....brick.field import GateField, SpecField

#
from ....brick.reflect import Binding
from ....port._types import Types as _T  # noqa:N814
from ._data import FireDTO, FireGate, FireSpec
from ._data import FireTypes as _FT  # noqa:N814

IGNORE: str = "__fire_ignore__"  # REMOVE: if other approach works


def _ignore(namespace: _T.NameSpace, /) -> set[str]:  # REMOVE:
    """Temporary Helper: preferably withoug setattr flag..."""
    return {
        name for name, attr in namespace.items() if getattr(attr, IGNORE, False)
    }


def todo(target, **tkw: Unpack[_FT.CliInput]) -> Iterator[tuple[str, Any]]:
    # AI: missing is adding this somehow to the signatures
    return reflect.typehint.iter(target)


class Inferno(type):
    """MetaCls: Install Setup for wrapping fire.Fire"""

    tasks: GateField[FireGate] = GateField.bound(FireGate)
    spec: SpecField[FireSpec] = SpecField(FireSpec)

    #  LINE: -- Main -- -- - -- -- - -- -- - -- -- - -- -- - -- --
    @overload
    def __call__(cls, **kwargs) -> Any: ...  # TODO: type kwargs
    @overload
    def __call__(cls, *tasks: Binding.Call) -> Inferno: ...
    def __call__(cls, *tasks: Binding.Call, **kwargs) -> Any:
        if tasks and kwargs:
            raise TypeError("Pass either tasks to mount or kwargs for init")
        if tasks:
            mounted: Inferno = type(f"{cls.__name__}CLI", (cls,), {})
            return mounted.prepare(*tasks)
        else:
            return super().__call__(**kwargs)

    def __new__(
        mcls,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, Any],
        spec: FireSpec | None = None,
        **ckw: Unpack[_FT.MetaInput],
    ) -> Inferno:

        _spec: FireSpec = mcls.spec.ensure(mcls, spec)  # CHECK:

        ignored: set[str] = _ignore(namespace)  # REMOVE: ??
        _spec.exclude.update(ignored)

        if ckw.get("prune", False):  # IMPORTANT: prune here! on flag
            namespace: _T.NameSpace = _spec.prune(namespace)

        cls: Inferno = super().__new__(mcls, name, bases, namespace)
        mcls.spec.write(cls, _spec)

        for key, attr in namespace.items():
            if _spec.filter(key) and Binding.match(attr):
                cls.tasks[key] = attr

        return cls

    #  LINE: -- Methods on cli -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def fire(cls) -> None:
        """Launch the CLI; empty argv runs the DEFAULT action"""
        args: list[str] = list(sys.argv[1:])
        has_command: bool = any(not a.startswith("-") for a in args)

        if not has_command:
            app = cls()
            match cls.spec.default:
                case "pick":
                    app.pick()
                case "all":
                    app.all()
                case "safe":
                    app._safe = True
                    app.all()
                case "help":
                    sys.argv.append("--help")

        # NEXT: probably remove, wrong place, wrong call
        # - something that prepares the tasks like:
        # cls = type("FireRuntime", (cls,), {})
        fire.Fire(cls)

    def prepare(cls, *tasks: Binding.Call) -> Inferno:
        """Load injected Functions and Methods as staticmethods"""
        for task in tasks:
            name: str = reflect.funcname(task)
            if not cls.spec.filter(name):  # CHECK: negation
                raise ValueError(f"task name must be public: {name!r}")
            if name in cls:
                raise ValueError(f"duplicate task name: {name!r}")
            dto: FireDTO = FireDTO.create(task)
            setattr(cls, name, staticmethod(task))  # ty:ignore FIX:
            cls[name] = dto
        return cls

    # NEXT:
    @staticmethod
    def _ignore[F: Callable[..., Any]](func: F) -> F:
        setattr(func, IGNORE, True)  # noqa:B010
        return func

    # AI: the staticmethod ignore looks simpler but brings its own issues with the injected pseudo-flag,
    # - using the ignore to actually track something, writing to the global registry would be perfect

    # NEXT:
    @classmethod
    def ignore[F: Callable[..., Any]](cls, func: F) -> F:
        """Keep a method public but exclude it from Ember"""
        # AI: nice would be to have a list with all ignores in the end And a list with all accepts
        cls.spec.exclude.add(reflect.objname(func))  # ty:ignore FIX:
        return func

    def _add_dto(cls, dto: FireDTO):
        # AI: this here is mostly to delete, maybe the idea with the staticmethod?
        cls.tasks[dto.name] = dto
        if dto.name not in vars(cls):
            attr: Any = (
                staticmethod(dto.func)
                if dto.binding is Binding.FUNC
                else dto.func
            )
            setattr(cls, dto.name, attr)
        return dto

    #  LINE: -- Dunders -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def __getitem__(cls, key: str) -> FireDTO:
        return cls.tasks[key]

    def __setitem__(cls, key: str, target: Binding.Call | FireDTO) -> None:
        cls.tasks[key] = (
            target if isinstance(target, FireDTO) else FireDTO.create(target)
        )

    def __contains__(cls, target: object) -> bool:
        """Is the Target a registered Name, DTO or Function?"""
        if isinstance(target, str):
            return target in cls.tasks
        if isinstance(target, FireDTO):
            return cls.tasks.get(target.name) == target
        if callable(target):
            return any(dto.func is target for dto in cls.tasks.values())
        return False

    def __len__(cls) -> int:
        """How many Cls Task are available?"""
        return len(cls.tasks)

    def __iter__(cls) -> Iterator[FireDTO]:
        """Provide all registered FireDTOs"""
        return iter(cls.tasks.values())

    def __dir__(cls) -> list[str]:  # IMPORTANT:
        raise NotImplementedError

    def __str__(cls):
        return f"{cls.__name__}[{len(cls)}]"

    def __repr__(cls):
        tasks: str = "\n".join(f"{' ' * 4}{task}" for task in cls)
        return f"{cls}[{f'\n{tasks}\n' or '...'}]"
