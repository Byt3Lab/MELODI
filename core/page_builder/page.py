from __future__ import annotations
from typing import Any
import jinja2

from .component import Component
from .assets import AssetManager
from .theme import theme_manager
from .commponent_registry import ComponentRegistry, UIComponentMeta
from core import PATH_DIR_BASE_MODULE, PATH_DIR_MODULES
from core.utils import join_paths, path_exist, read_file


class Page:
    """
    Page orchestrator for MELODI ERP.

    Responsibilities:
    - Root component rendering and slot resolution.
    - Recursive asset aggregation (CSS & JS) with automatic deduplication.
    - Central Design System foundation and theme asset registration.
    - Page-scoped UI components resolution (scripts, stylesheets, and Jinja templates).
    - Theme resolution and context injection (Default -> Org -> User).
    - Jinja2 final compilation and safe injection into HTML shell.
    """

    def __init__(
        self,
        title: str,
        root_component: Component,
        context: dict | None = None,
        theme: str | None = None
    ):
        self.title = title
        self.root_component = root_component
        self.context: dict[str, Any] = dict(context or {})
        self.theme = theme
        self.required_ui_components: list[tuple[str, str]] = []

    def set_context(self, context: dict) -> Page:
        self.context = dict(context)
        return self

    def update_context(self, context: dict) -> Page:
        self.context.update(context)
        return self

    def require_ui_component(self, module_name: str, name: str) -> Page:
        """
        Déclare qu'un composant UI d'un module est requis pour le rendu de CETTE page.
        Ses assets JS et CSS seront automatiquement inclus dans la page,
        et si un template Jinja2 est associé, il sera pré-compilé et injecté en balise <template id="tpl-{tag}">.
        """
        item = (module_name, name)
        if item not in self.required_ui_components:
            self.required_ui_components.append(item)
        return self

    async def render(self) -> str:
        # 1. Resolve theme
        user_theme = self.context.get("theme") or self.theme
        org_theme = self.context.get("org_theme")
        resolved_theme = theme_manager.resolve_theme(user_pref=user_theme, org_pref=org_theme)
        theme_stylesheet = theme_manager.get_theme_stylesheet(resolved_theme)

        # 2. Inject standard design system and layout variables into context BEFORE component render
        self.context["title"] = self.title
        self.context["theme"] = resolved_theme
        self.context["active_theme"] = resolved_theme

        # 3. Collect and aggregate all assets from component tree
        assets: AssetManager = self.root_component.collect_all_assets()

        # 4. Resolve page-scoped UI components (both explicitly declared, collected from tree, and transitive dependencies)
        comp_registry: ComponentRegistry = self.context.get("component_registry") or ComponentRegistry.get_default()
        resolved_ui_metas: dict[str, UIComponentMeta] = {}

        def _resolve_meta_with_deps(meta: UIComponentMeta):
            if not meta or not isinstance(meta, UIComponentMeta):
                return
            if meta.identifier in resolved_ui_metas:
                return
            resolved_ui_metas[meta.identifier] = meta
            for dep in getattr(meta, "dependencies", []):
                if isinstance(dep, (list, tuple)) and len(dep) == 2:
                    dep_mod, dep_name = dep
                elif isinstance(dep, str) and "." in dep:
                    dep_mod, dep_name = dep.split(".", 1)
                else:
                    dep_mod, dep_name = meta.module_name, dep
                dep_meta = comp_registry.get_ui(dep_mod, dep_name)
                if dep_meta:
                    _resolve_meta_with_deps(dep_meta)

        # 4a. Collect UI metas implicitly attached to components in tree
        for meta in self.root_component.collect_ui_metas():
            _resolve_meta_with_deps(meta)

        # 4b. Collect explicitly required UI components for this page
        for mod_name, c_name in self.required_ui_components:
            meta = comp_registry.get_ui(mod_name, c_name)
            if meta:
                _resolve_meta_with_deps(meta)

        # 4c. Process assets and templates for all resolved UI components
        component_templates: list[str] = []
        for meta in resolved_ui_metas.values():
            if meta.js:
                assets.add_js(meta.js, priority=25)
            if meta.css:
                assets.add_css(meta.css, priority=20)
            if meta.template:
                # Find template file
                if meta.template.startswith("/"):
                    tpl_path = meta.template
                elif meta.module_name == "base":
                    tpl_path = join_paths(PATH_DIR_BASE_MODULE, "templates", meta.template)
                else:
                    tpl_path = join_paths(PATH_DIR_MODULES, meta.module_name, "templates", meta.template)

                if not tpl_path.endswith(".html") and not path_exist(tpl_path):
                    if path_exist(f"{tpl_path}.html"):
                        tpl_path = f"{tpl_path}.html"

                if path_exist(tpl_path):
                    raw_template = read_file(tpl_path)
                    # Scoper automatiquement t() pour qu'il cible le module propriétaire du composant par défaut
                    comp_context = dict(self.context)
                    parent_t = self.context.get("t")
                    if callable(parent_t):
                        def _make_scoped_t(mod_name):
                            def _scoped_t(key: str, default: str | None = None, **kw):
                                kw.setdefault("module", mod_name)
                                return parent_t(key, default=default, **kw)
                            return _scoped_t
                        scoped = _make_scoped_t(meta.module_name)
                        comp_context["t"] = scoped
                        comp_context["_"] = scoped

                    compiled_tpl = self.compile(raw_template, **comp_context)
                    component_templates.append(f'<template id="tpl-{meta.tag}">\n{compiled_tpl}\n</template>')

        # 5. Ensure core design system foundation and theme are registered in AssetManager
        version_param = self.context.get("app_version")
        version_suffix = f"?v={version_param}" if version_param else ""
        assets.add_css(f"/static/base/design_system/tokens.css{version_suffix}", priority=0)
        assets.add_css(f"/static/base/design_system/common.css{version_suffix}", priority=5)
        assets.add_css(f"{theme_stylesheet}{version_suffix}", priority=8)
        assets.add_css(f"/static/base/design_system/components.css{version_suffix}", priority=10)
        assets.add_js(f"/static/base/design_system/common.js{version_suffix}", priority=5)

        # 6. Render root component hierarchy passing current context
        template, comp_ctx = await self.root_component.render(parent_context=self.context)
        if isinstance(comp_ctx, dict):
            self.context.update(comp_ctx)

        # 7. Render head_styles and body_scripts deduplicated against any pre-existing tags in template
        head_styles = assets.render_head_styles(existing_html=template)
        body_scripts = assets.render_body_scripts(existing_html=template)

        self.context["head_styles"] = head_styles
        self.context["body_scripts"] = body_scripts

        # Ensure legacy templates using only {{ head|default('') }} receive head styles seamlessly
        existing_head = self.context.get("head", "")
        if "<!-- MELODI_HEAD_STYLES -->" not in template and "{{ head_styles" not in template:
            if head_styles and head_styles not in existing_head:
                self.context["head"] = f"{existing_head}\n{head_styles}".strip()

        # 8. Final Jinja compilation
        rendered_html = self.compile(template, **self.context)

        # 9. Inject component templates if any
        joined_templates = ("\n" + "\n".join(component_templates) + "\n") if component_templates else ""
        if "<!-- MELODI_COMPONENT_TEMPLATES -->" in rendered_html:
            rendered_html = rendered_html.replace("<!-- MELODI_COMPONENT_TEMPLATES -->", joined_templates)
        elif joined_templates and "<!-- MELODI_BODY_SCRIPTS -->" in rendered_html:
            rendered_html = rendered_html.replace("<!-- MELODI_BODY_SCRIPTS -->", f"{joined_templates}<!-- MELODI_BODY_SCRIPTS -->")
        elif joined_templates and "</body>" in rendered_html:
            rendered_html = rendered_html.replace("</body>", f"{joined_templates}</body>")
        elif joined_templates:
            rendered_html += joined_templates

        # 10. Inject assets if placeholders are present
        if "<!-- MELODI_HEAD_STYLES -->" in rendered_html:
            if head_styles and head_styles not in rendered_html:
                rendered_html = rendered_html.replace("<!-- MELODI_HEAD_STYLES -->", head_styles)
            else:
                rendered_html = rendered_html.replace("<!-- MELODI_HEAD_STYLES -->", "")
        if "<!-- MELODI_BODY_SCRIPTS -->" in rendered_html:
            if body_scripts and body_scripts not in rendered_html:
                rendered_html = rendered_html.replace("<!-- MELODI_BODY_SCRIPTS -->", body_scripts)
            else:
                rendered_html = rendered_html.replace("<!-- MELODI_BODY_SCRIPTS -->", "")

        return rendered_html

    def compile(self, _template_str_: str, **context) -> str:
        if not _template_str_:
            return ""
        mock_registry = type("MockRegistry", (), {"get_zone": lambda self, *a, **kw: []})()
        from core.utils.translation import interpolate
        safe_context = {
            "redirect": lambda *args, **kwargs: "",
            "registry": mock_registry,
            "current_user": None,
            "t": lambda key, default=None, context=None, **kw: interpolate(str(default if default is not None else key), context),
            "_": lambda key, default=None, context=None, **kw: interpolate(str(default if default is not None else key), context),
            "hasattr": hasattr,
            "getattr": getattr,
            "len": len,
            "str": str,
            "int": int,
            **context
        }
        template = jinja2.Template(_template_str_)
        return template.render(**safe_context)
