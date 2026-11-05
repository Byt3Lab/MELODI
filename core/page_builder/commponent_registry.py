from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable, Any
from .component import Component, ComponentTemplate


@dataclass
class UIComponentMeta:
    """Metadata describing a reusable UI component across PageBuilder and MelodiJS."""
    module_name: str
    name: str
    tag: str
    js: str | None = None
    css: str | None = None
    template: str | None = None
    props: list[str] = field(default_factory=list)
    dependencies: list[Any] = field(default_factory=list)
    description: str = ""

    @property
    def identifier(self) -> str:
        return f"{self.module_name}.{self.name}"


class ComponentRegistry:
    """
    Central registry for reusable UI components.
    Prevents thread/request crosstalk by returning cloned copies of registered Component instances,
    or dynamically evaluating factory callables with contextual arguments.
    """

    def __init__(self):
        self.components: dict[str, Any] = {}
        self.tag_index: dict[str, Any] = {}
        self.ui_components: dict[str, UIComponentMeta] = {}
        # Set this instance as default registry
        ComponentRegistry.set_default(self)

    _default_registry: ComponentRegistry | None = None

    @classmethod
    def get_default(cls) -> ComponentRegistry:
        if cls._default_registry is None:
            cls._default_registry = ComponentRegistry()
        return cls._default_registry

    @classmethod
    def set_default(cls, registry: ComponentRegistry):
        cls._default_registry = registry

    def register(self, module_name: str, name: str, component: Component | Callable):
        """
        Register a component instance or factory callable.
        Strict signature: (module_name, name, component).
        """
        key = f"{module_name}.{name}"
        self.components[key] = component

        # Index tag if available
        if isinstance(component, Component) and component.tag:
            self.tag_index[component.tag] = component

    def get(self, module_name: str, name: str, *args, **context) -> Component | None:
        """
        Retrieve a component.
        - If callable: invoke with **context.
        - If Component instance: return deep clone with updated context.
        """
        key = f"{module_name}.{name}"
        comp = self.components.get(key)
        if comp is None:
            return None

        if callable(comp):
            try:
                res = comp(*args, **context)
            except TypeError:
                res = comp()
                if isinstance(res, Component) and context:
                    res.update_context(context)
            return res

        if isinstance(comp, Component):
            cloned = comp.clone()
            if context:
                cloned.update_context(context)
            return cloned

        return comp

    def get_by_tag(self, tag: str, **context) -> Component | None:
        """Retrieve a component by its custom HTML tag."""
        comp = self.tag_index.get(tag)
        if comp is None:
            return None
        if callable(comp):
            res = comp(**context)
            return res
        if isinstance(comp, Component):
            cloned = comp.clone()
            if context:
                cloned.update_context(context)
            return cloned
        return comp

    def has(self, module_name: str, name: str) -> bool:
        """Check if a component is registered."""
        return f"{module_name}.{name}" in self.components

    def list_all(self) -> list[str]:
        """List all registered component identifiers."""
        return list(self.components.keys())

    def clear(self):
        """Clear all registered components."""
        self.components.clear()
        self.tag_index.clear()
        self.ui_components.clear()
