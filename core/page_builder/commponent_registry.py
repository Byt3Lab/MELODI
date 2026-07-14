from .component import Component

class ComponentRegistry:
    def __init__(self):
        self.components = {}

    def register(self, module_name: str, name: str, component: Component):
        self.components[f"{module_name}.{name}"] = component
    
    def get(self, module_name: str, name: str, *args, **kwargs):
        comp = self.components.get(f"{module_name}.{name}")
        if callable(comp):
            return comp(*args, **kwargs)
        return comp