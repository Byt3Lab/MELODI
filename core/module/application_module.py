from __future__ import annotations
from typing import Any, Callable
from .module import Module
from ..page_builder import Component, ComponentTemplate


class ApplicationModule(Module):
    def __init__(self, name: str, router_name: str):
        super().__init__(type_module="APPLICATION", name=name, router_name=router_name)

    def register_component(self, name: str, component: Component | Callable):
        """
        Register a component instance or factory callable into the central component registry.
        Strict signature: (name, component).
        """
        self.app.component_registry.register(self.dirname, name, component)

    def register_many_components(self, components: dict[str, Component | Callable] | list[tuple[str, Any]]):
        """Register multiple components at once."""
        items = components.items() if isinstance(components, dict) else components
        for name, component in items:
            self.register_component(name, component)

    def get_component(self, name: str, **context) -> Component | None:
        """Retrieve a component registered by this module."""
        return self.app.component_registry.get(self.dirname, name, **context)

    def get_module_component(self, module_name: str, name: str, **context) -> Component | None:
        """Retrieve a component registered by any module."""
        return self.app.component_registry.get(module_name, name, **context)

    def render_widget_template(self, template_name: str, **context):
        """Render un template de widget."""
        from os.path import join, exists
        import jinja2

        PATH_DIR_RACINE = self.app.config.PATH_DIR_RACINE

        if self.dirname == "base":
            PATH_DIR_TEMPLATE = join(PATH_DIR_RACINE, 'base', 'widgets', template_name + ".html")
        else:
            PATH_DIR_TEMPLATE = join(PATH_DIR_RACINE, self.dirname, 'widgets', template_name + ".html")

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

    def register_entitlement_provider(self, provider: Any):
        """
        Enregistre le fournisseur de droits commerciaux pour ce module.
        Permet au module de gérer ses propres offres, fonctionnalités premium
        et accès organisations de manière autonome.
        """
        if hasattr(self.app, "entitlement_manager") and self.app.entitlement_manager:
            self.app.entitlement_manager.register_provider(self.dirname, provider)
