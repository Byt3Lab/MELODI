from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable, Any
from .component import Component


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
    or dynamically evaluating factory callables.
    Supports namespaced UI components with automatic script/stylesheet mapping.
    """

    def __init__(self):
        self.components: dict[str, Any] = {}
        self.ui_components: dict[str, UIComponentMeta] = {}
        self.tag_index: dict[str, UIComponentMeta] = {}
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
        """Register a component instance, class, or factory callable."""
        self.components[f"{module_name}.{name}"] = component

    def register_ui(
        self,
        module_name: str,
        name: str,
        tag: str,
        js: str | None = None,
        css: str | None = None,
        template: str | None = None,
        props: list[str] | None = None,
        dependencies: list[Any] | None = None,
        factory: Callable | None = None,
        description: str = ""
    ):
        """Register a UI component with its frontend tag, assets, and optional template."""
        key = f"{module_name}.{name}"
        meta = UIComponentMeta(
            module_name=module_name,
            name=name,
            tag=tag,
            js=js,
            css=css,
            template=template,
            props=props or [],
            dependencies=dependencies or [],
            description=description
        )
        self.ui_components[key] = meta
        self.tag_index[tag] = meta

        if factory:
            self.register(module_name, name, factory)

    def get_ui(self, module_name: str, name: str) -> UIComponentMeta | None:
        """Retrieve UI metadata for a given module and component name."""
        return self.ui_components.get(f"{module_name}.{name}")

    def get_ui_by_tag(self, tag: str) -> UIComponentMeta | None:
        """Retrieve UI metadata by its custom HTML tag."""
        return self.tag_index.get(tag)

    def has_ui(self, module_name: str, name: str) -> bool:
        """Check if a UI component is registered."""
        return f"{module_name}.{name}" in self.ui_components

    def list_ui_components(self) -> list[UIComponentMeta]:
        """List all registered UI components."""
        return list(self.ui_components.values())

    def get(self, module_name: str, name: str, *args, **kwargs) -> Component | None:
        """
        Retrieve a component.
        - If registered item is a callable (factory or class), instantiate/call it.
        - If registered item is an existing Component instance, return a deep clone.
        """
        comp = self.components.get(f"{module_name}.{name}")
        if callable(comp):
            return comp(*args, **kwargs)
        if isinstance(comp, Component):
            return comp.clone()
        return comp

    def has(self, module_name: str, name: str) -> bool:
        """Check if a component is registered."""
        return f"{module_name}.{name}" in self.components

    def list_all(self) -> list[str]:
        """List all registered component identifiers."""
        return list(self.components.keys())

    def clear(self):
        """Clear all registered components (useful for testing and reload)."""
        self.components.clear()
        self.ui_components.clear()
        self.tag_index.clear()
