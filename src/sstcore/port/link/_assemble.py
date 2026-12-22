"""
Construct The Main Class

                           DependencyLevel.sstcore.port.link[0.4:3]
"""

__all__: list[str] = [
    "_PortLink",
]


import dataclasses as _dc
import typing as _t

from ..empty import MayNot
from ._control import LinkConfig, Tap
from ._data import PortLinkStore
from ._define import LinkInputs as _LI  # noqa:N814
from ._define import LinkRegistry, PortLinkCollect, PortLinker
from ._operate import Reflector, schema1


@_dc.dataclass(frozen=True, slots=True)
class _PortLink:
    """Define the Main Operations and Attributes of PortLink"""

    tap: Tap
    registry: LinkRegistry

    @property
    def config(self) -> LinkConfig:
        return self.tap.config

    def __str__(self):
        return f"{type(self).__name__}[4.2]"

    def __call__[C, P](self, protocol: type[P], /) -> PortLinker[C, P]:
        """Merge docstrings and enforce static type check"""

        def portlinker(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)

            if self.config.apply_merge:
                self.docmerge(cls, protocol)

            return self.tap.trace(cls)

        return portlinker

    def docmerge(self, cls: type, protocol: type):
        """Apply the Protocol Docs to Cls for both MRO pipelines"""

        with Reflector(self.tap) as reflect:
            if self.config.report > 0 and self.tap.watches(cls):
                self.tap.printer.panel("Start of Reflector", title=cls.__name__)
            with reflect.detector.on(mode="hard") as detect:
                local_data: PortLinkStore = (
                    detect.portlinks(cls) or PortLinkStore()
                )
            if protocol in local_data:
                return cls

            task_data: PortLinkCollect = local_data.edit()
            for attr in self.config.surface(protocol):
                attr_data: PortLinkCollect = reflect.collector(
                    protocol, cls, attr
                )
                target: type | None = reflect.collector.nearest_target
                attr_doc: str = reflect.redactor(attr_data[attr])

                if target is None or not attr_doc:
                    continue

                with reflect.projector.on(mode="soft") as project:
                    project.doc(target, attr_doc)
                    task_data.absorb(attr_data)  # absorb on inject success

            with reflect.projector.on(mode="hard") as project:
                final_data: PortLinkStore = task_data.save()
                project.portlinks(cls, final_data)
                # LATER: separate registration
                self.registry.register(port=protocol, plug=cls)

    def show(self):
        # LATER: what if printer is NOOP_PRINTER? mute this as well?
        # - use some view on registry instead?
        self.tap.printer.overview(self, self.registry)

    def evolve(self, **changes: _t.Unpack[_LI.Config]) -> _t.Self:
        """Spawn new PortLink with isolated derived Tap"""
        return _dc.replace(self, tap=self.tap.evolve(**changes))

    @classmethod
    def boot(
        cls, *, tap: MayNot[Tap] = None, registry: MayNot[LinkRegistry] = None
    ) -> _t.Self:
        return cls(
            tap=Tap(LinkConfig(merge=schema1)) if tap is None else tap,
            registry=LinkRegistry() if registry is None else registry,
        )
