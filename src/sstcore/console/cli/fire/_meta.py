"""
...

---
"""

__all__: list[str] = [
    "Inferno",
]

import sys
from collections.abc import Callable, Iterator
from typing import Any, Never, Unpack

import fire

from ....brick import reflect
from ....brick.field._gate import GateField
from ....brick.field._sync import SpecField
from ....brick.reflect import Binding, Visibility
from ....port.empty import VOID, MayBe
from ....port.structures import MapGate
from ._data import FireSpec, TaskDTO
from ._data import FireTypes as _FT  # noqa:N814


class TaskGate(MapGate[str, TaskDTO]):
    """Registry gate enforcing public visibility, spec filtering, and uniqueness."""

    def __init__(self, owner: Inferno) -> None:
        # AI: how to resolve the Inferno from here?
        # - just use TaskGate[T:Inferno]?
        # - why parametrize at all?
        self.owner: Inferno = owner
        super().__init__()

    def locksmith(self, key: Any) -> str:
        name: str = key if isinstance(key, str) else reflect.funcname(key)
        if Visibility.classify(name) is not Visibility.PUBLIC:
            raise ValueError(f"Task name must be public: {name!r}")
        if not self.owner.spec.filter(name):
            raise ValueError(
                f"Task {name!r} excluded by {self.owner.__name__}.spec"
            )
        return name

    def refine(self, value: Any) -> TaskDTO:
        return value if isinstance(value, TaskDTO) else TaskDTO.create(value)

    def __merging__(self, lock: str, data: MayBe[TaskDTO] = VOID, /) -> Never:
        raise ValueError(f"Ex: {{{lock!r}: {data!r}}} on {self.owner.__name__}")

    # IDEA: def items()->tuple[str,TaskDTO]:...
    # IDEA: def __iter__()->Iterator[tuple[str,TaskDTO]]:...


class Inferno(type):
    """MetaCls: Install Setup for wrapping fire.Fire"""

    tasks: GateField[TaskGate] = GateField.bound(TaskGate)
    spec: SpecField[FireSpec] = SpecField(FireSpec)

    #  LINE: -- Main -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def __new__(
        mcls,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, Any],
        prune: bool = True,  # NEXT:
        spec: FireSpec | None = None,
        **ckw: Unpack[_FT.ClsInput],
    ) -> Inferno:
        _ = ckw  # TODO:
        # TASK: inspect signatures and Unpack typed kwargs

        if prune:
            namespace: dict[str, Any] = {
                key: attr
                # AI: how to iterate over the tasks?
                # (the current execution here is broken, but it will be not the last time where it is needed)
                for key, attr in mcls.tasks.items()  # ty:ignore FIX:
                # AI: how to get the filter here?
                # (the current execution here is broken, but it will be not the last time where it is needed)
                if mcls.spec.filter(key)  # ty:ignore FIX:
            }
        cls: Inferno = super().__new__(mcls, name, bases, namespace)
        mcls.spec.build(cls, spec, **ckw)
        return cls

    #  LINE: -- Dunders -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def __getitem__(cls, key: str) -> TaskDTO:
        return cls.tasks[key]

    def __setitem__(cls, key: str, target: Binding.Call | TaskDTO) -> None:
        cls.tasks[key] = (
            target if isinstance(target, TaskDTO) else TaskDTO.create(target)
        )

    def __contains__(cls, target: object) -> bool:
        """Is the Target a registered Name, DTO or Function?"""
        if isinstance(target, str):
            return target in cls.tasks
        if isinstance(target, TaskDTO):
            return cls.tasks.get(target.name) == target
        if callable(target):
            return any(dto.func is target for dto in cls.tasks.values())
        return False

    def __len__(cls) -> int:
        """How many Cls Task are available?"""
        return len(cls.tasks)

    def __iter__(cls) -> Iterator[TaskDTO]:
        """Provide all registered TaskDTOs"""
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
            dto: TaskDTO = TaskDTO.create(task)
            setattr(cls, name, staticmethod(task))  # ty:ignore FIX:
            cls[name] = dto
        return cls

    def ignore[F: Callable[..., Any]](cls, func: F) -> F:
        raise NotImplementedError(func)

    # NEXT:
    @staticmethod
    def _ignore[F: Callable[..., Any]](func: F) -> F:
        setattr(func, "__fire_ignore__", True)  # noqa:B010
        return func

    # NEXT:
    @classmethod
    def _ignore[F: Callable[..., Any]](cls, func: F) -> F:
        """Keep a method public but exclude it from Ember"""
        cls.spec.exclude.add(reflect.objname(func))  # ty:ignore FIX:
        return func

    #  LINE: -- Collected, to refactor/remove -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def _filter_vars(cls) -> None:
        # FIX: vars(cls)?? not from Meta but from Cls
        """Collect the subclass body into its own registry copy"""
        cls.tasks: _FT.TaskData = {}

        for name, member in vars(cls).items():
            if cls.spec.filter(name) and Binding.match(member):
                task: TaskDTO = TaskDTO.create(member)
                cls[task.name] = task

    def _check_unique(cls, dto: TaskDTO):
        if Visibility.classify(dto.name) is not Visibility.PUBLIC:
            raise ValueError(f"Task name must be public: {dto.name!r}")
        if dto.name in cls.tasks:
            raise ValueError(
                f"Command {dto.name!r} already mounted on {cls.__name__}"
            )

    def _add_dto(cls, dto: TaskDTO):
        cls.tasks[dto.name] = dto
        if dto.name not in vars(cls):
            attr: Any = (
                staticmethod(dto.func)
                if dto.binding is Binding.FUNC
                else dto.func
            )
            setattr(cls, dto.name, attr)
        return dto
