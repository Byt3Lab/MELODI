import jinja2
from core.utils import join_paths, path_exist, read_file
from core import PATH_DIR_BASE_MODULE, PATH_DIR_MODULES

class Component:
    def __init__(self, module_name: str, name: str, anchor: str = "MELODI_CHILDREN", context: dict = None):
        self.module_name = module_name
        self.name = name
        self.anchor = anchor
        self.context = context if context is not None else {}
        self.children: dict[str, list[Component]] = {}       
        
    async def render(self) -> tuple[str, dict]:
        template = await self._get_template()
        collected_context = {**self.context}
        
        # 1. Rendu récursif des sous-composants enfants
        for slot, components in self.children.items():
            rendered_templates = []
            for comp in components:
                # Héritage descendant du contexte parent vers l'enfant (sans écraser les clés propres de l'enfant)
                merged_child_context = {**self.context, **comp.context}
                comp.update_context(merged_child_context)

                c_template, child_context = await comp.render()
                if isinstance(child_context, dict):
                    collected_context.update(child_context)
                rendered_templates.append(c_template)

            children_html = "".join(rendered_templates)

            variants = [f"<!-- {slot} -->", f"<!--{slot}-->", slot]
            
            for variant in variants:
                if variant in template:
                    template = template.replace(variant, children_html)
                    break

        # 2. Pré-compilation Jinja isolée du composant avec son propre dictionnaire de contexte
        if template and ("{%" in template or "{{" in template):
            try:
                template = jinja2.Template(template).render(**collected_context)
            except Exception:
                # En cas de dépendance globale complexe à la racine de la page, la compilation finale de Page la gérera
                pass

        return template, collected_context

    
    def set_context(self, context: dict) -> None:
        self.context = context
    
    def update_context(self, context: dict) -> None:
        self.context.update(context)

    def add(self, component: 'Component', slot: str = None) -> 'Component':
        actual_slot = self.anchor if slot is None else f"{self.anchor}:{slot}"
        if actual_slot not in self.children:   
            self.children[actual_slot] = []
        self.children[actual_slot].append(component)

        return self

    async def _get_template(self) -> str:
        p = self.name.split(".")
        if self.module_name == "base":
            path = join_paths(PATH_DIR_BASE_MODULE, "templates")
        else:
            path = join_paths(PATH_DIR_MODULES, self.module_name, "templates")

        for i in range(len(p)):
            path = join_paths(path, p[i])

        path += ".html"

        if path_exist(path):
            return read_file(path)

        return ""