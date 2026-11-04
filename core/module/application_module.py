from __future__ import annotations
from typing import Any
from .module import Module
from ..page_builder import Component

class ApplicationModule(Module):
    def __init__(self, name:str, router_name:str):
        super().__init__(type_module="APPLICATION", name=name, router_name=router_name)
        
    def register_component(self, name: str, component):
        self.app.component_registry.register(self.dirname, name, component)

    def register_many_components(self, components: dict[str, Component] | list[tuple[str, Any]]):
        items = components.items() if isinstance(components, dict) else components
        for name, component in items:
            self.register_component(name, component)

    def get_component(self, name: str, *args, **kwargs):
        return self.app.component_registry.get(self.dirname, name, *args, **kwargs)

    def get_module_component(self, module_name: str, name: str, *args, **kwargs):
        return self.app.component_registry.get(module_name, name, *args, **kwargs)

    def register_ui_component(
        self,
        name: str,
        tag: str | None = None,
        js: str | None = None,
        css: str | None = None,
        template: str | None = None,
        props: list[str] | None = None,
        dependencies: list[Any] | None = None,
        template_str: str | None = None,
        factory: Any | None = None,
        description: str = ""
    ):
        """
        Enregistre un composant UI réutilisable avec gestion automatique du préfixage anti-conflit.
        Tag par défaut : <{module_kebab}-{name_kebab}>
        """
        if not tag:
            module_prefix = self.dirname.replace("_", "-")
            name_suffix = name.replace("_", "-")
            tag = f"{module_prefix}-{name_suffix}"

        def _default_factory(**kwargs) -> Component:
            attrs = [f'{k.replace("_", "-")}="{v}"' for k, v in kwargs.items()]
            attr_str = (" " + " ".join(attrs)) if attrs else ""
            html = template_str if template_str else f"<{tag}{attr_str}></{tag}>"

            comp = Component(
                module_name=self.dirname,
                name=f"ui_{name}",
                template_str=html,
                props=kwargs
            )
            if js:
                comp.require_js(js, priority=25)
            if css:
                comp.require_css(css, priority=20)

            from core.page_builder import UIComponentMeta
            comp._ui_meta = UIComponentMeta(
                module_name=self.dirname,
                name=name,
                tag=tag,
                js=js,
                css=css,
                template=template,
                props=props or [],
                dependencies=dependencies or [],
                description=description
            )
            return comp

        actual_factory = factory or _default_factory

        self.app.component_registry.register_ui(
            module_name=self.dirname,
            name=name,
            tag=tag,
            js=js,
            css=css,
            template=template,
            props=props,
            dependencies=dependencies,
            factory=actual_factory,
            description=description
        )

    def get_ui_component(self, name: str, *args, **kwargs) -> Component | None:
        """Récupère un composant UI du module courant."""
        return self.app.component_registry.get(self.dirname, name, *args, **kwargs)

    def get_module_ui_component(self, module_name: str, name: str, *args, **kwargs) -> Component | None:
        """Récupère un composant UI d'un module tiers."""
        return self.app.component_registry.get(module_name, name, *args, **kwargs)
    
    def render_widget_template(self, template_name:str, **context):
        from os.path import join, exists
        import jinja2

        """Render un template de widget."""
        PATH_DIR_RACINE = self.app.config.PATH_DIR_RACINE

        if self.dirname == "base":
            PATH_DIR_TEMPLATE = join(PATH_DIR_RACINE, 'base', 'widgets', template_name+".html")
        else:
            PATH_DIR_TEMPLATE = join(PATH_DIR_RACINE, self.dirname, 'widgets', template_name+".html")

        if exists(PATH_DIR_TEMPLATE):
            with open(PATH_DIR_TEMPLATE, "r", encoding="utf-8") as f:
                template_str = f.read()

            def _render(**kwargs):
                ctx = {"t": self.t, "_": self.t, **context, **kwargs}
                if "stats" not in ctx or ctx["stats"] is None:
                    ctx["stats"] = {}
                return jinja2.Template(template_str).render(**ctx)

            return _render
        else:
            return None
  