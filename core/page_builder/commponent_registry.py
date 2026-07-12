from .component import Component

class ComponentRegistry:
    def __init__(self):
        self.components = {}

    def register_component(self, module_name: str, name: str, component: Component):
        self.components[f"{module_name}.{name}"] = component
    
    def get_component(self, module_name: str, name: str):
        return self.components.get(f"{module_name}.{name}")