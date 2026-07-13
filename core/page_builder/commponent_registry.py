from .component import Component

class ComponentRegistry:
    def __init__(self):
        self.components = {}

    def register(self, module_name: str, name: str, component: Component):
        self.components[f"{module_name}.{name}"] = component
    
    def get(self, module_name: str, name: str):
        return self.components.get(f"{module_name}.{name}")