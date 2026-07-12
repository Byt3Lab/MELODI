from core.utils import join_paths, file_exists, read_file
from core import PATH_DIR_BASE_MODULE, PATH_DIR_MODULES

class Component:
    def __init__(self, module_name: str, name: str, anchor: str = "MELODI_CHILDREN", context: Dict = None):
        self.module_name = module_name
        self.name = name
        self.anchor = anchor
        self.context = context if context is not None else {}
        self.children: dict[str, list[Component]] = {}       
        self.context = context
        
    async def render(self) -> str:
        template = await self._get_template()
        
        for slot, components in self.children.items():
            c_template, c_context = await components.render()
            
            template = template.replace(f"<!--{slot}-->", c_template)
            self.context.update(c_context)

        return template, self.context

    def add(self, component: Component, slot: str = None) -> 'Component':
        actual_slot = self.anchor if slot is None else f"{self.anchor}:{slot}"
        if actual_slot not in self.children:   
            self.children[actual_slot] = []
        self.children[actual_slot].append(component)

        return component

    def _get_template(self):
        p = self.name.split("/")
        if self.module_name == "base":
            path = join_paths(PATH_DIR_BASE_MODULE, "templates")
        else:
            path = join_paths(PATH_DIR_MODULES, self.module_name, "templates")

        for i in range(len(p)):
            path = join_paths(path, p[i])

        path += ".html"

        if file_exists(path):
            return read_file(path)

        return ""