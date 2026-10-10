from __future__ import annotations
from typing import Callable, Any
from .component import Component

class ComponentRegistry:
    """
    Central registry for reusable UI components.
    Prevents thread/request crosstalk by returning cloned copies of registered Component instances,
    or dynamically evaluating factory callables.
    """

    def __init__(self):
        self.components: dict[str, Any] = {}

    def register(self, module_name: str, name: str, component: Component | Callable):
        """Register a component instance, class, or factory callable."""
        self.components[f"{module_name}.{name}"] = component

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