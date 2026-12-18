"""
...

---
"""

__all__: list[str] = [
    "Inferno",
]

import sys
from collections.abc import Callable, Iterator
from typing import Any, Unpack

import fire

from ....brick import reflect

# TODO: export from brick.field (when proved useful)
from ....brick.field._gate import GateField
from ....brick.field._sync import SpecField

#
from ....brick.reflect import Binding
from ....port._types import Types as _T  # noqa:N814
from ._data import FireDTO, FireGate, FireSpec
from ._data import FireTypes as _FT  # noqa:N814

IGNORE: str = "__fire_ignore__"  # REMOVE: if other aproach works


def _ignore(namespace: _T.NameSpace, /) -> set[str]:
    """Temporary Helper: preferably withoug setattr flag..."""
    return {
        name for name, attr in namespace.items() if getattr(attr, IGNORE, False)
    }


class Inferno(type):
    """MetaCls: Install Setup for wrapping fire.Fire"""

    tasks: GateField[FireGate] = GateField.bound(FireGate)
    spec: SpecField[FireSpec] = SpecField(FireSpec)

    #  LINE: -- Main -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def __new__(
        mcls,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, Any],
        spec: FireSpec | None = None,
        **ckw: Unpack[_FT.MetaInput],
    ) -> Inferno:

        resolved_spec: FireSpec = (
            spec
            if spec is not None
            # AI: how to build Firespec.empty? either ignore or with Inferno.spec?
            else FireSpec(**ckw)
        )

        # TODO: combine this steps somehow
        ignored: set[str] = _ignore(namespace)
        resolved_spec.exclude.update(ignored)
        if ckw.get("prune", False):
            namespace: _T.NameSpace = resolved_spec.prune(namespace)

        cls: Inferno = super().__new__(mcls, name, bases, namespace)
        mcls.spec.write(cls, resolved_spec)

        for key, attr in namespace.items():
            # AI_QUESTION: isn't it possible to filter only once?
            if resolved_spec.filter(key) and Binding.match(attr):
                cls.tasks[key] = attr

        return cls

    # AI: the below helpers might be helpful and somehow applied, or just copy the useful part
    def _add_dto(cls, dto: FireDTO):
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
                # Sync with Inferno.mount
                raise ValueError(f"duplicate task name: {name!r}")
            dto: FireDTO = FireDTO.create(task)
            setattr(cls, name, staticmethod(task))  #
            cls[name] = dto
        return cls

    def ignore[F: Callable[..., Any]](cls, func: F) -> F:
        raise NotImplementedError(func)

    # NEXT:
    @staticmethod
    def _ignore[F: Callable[..., Any]](func: F) -> F:
        setattr(func, IGNORE, True)  # noqa:B010
        return func

    # AI: the staticmethod ignore looks simpler but brings its own issues with the injected pseudo-flag,
    # - using the ignore to actually track something, writing to the global registry would be perfect

    # NEXT:
    @classmethod
    def _ignore[F: Callable[..., Any]](cls, func: F) -> F:
        """Keep a method public but exclude it from Ember"""
        # AI: nice would be to have a list with all ignores in the end And a list with all accepts
        cls.spec.exclude.add(reflect.objname(func))
        return func
