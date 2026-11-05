from __future__ import annotations
from typing import Any
import jinja2

from .component import Component, ComponentTemplate
from .assets import AssetManager
from .theme import theme_manager
from .commponent_registry import ComponentRegistry


class Page:
    """
    Page orchestrator for MELODI ERP.

    Responsibilities:
    - Root component rendering and slot resolution.
    - Recursive asset aggregation (CSS & JS) with automatic deduplication.
    - Central Design System foundation and theme asset registration.
    - Page-scoped UI components resolution (scripts, stylesheets, and ejected Jinja templates).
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
        self.required_components: list[tuple[str, str]] = []

    def set_context(self, context: dict) -> Page:
        self.context = dict(context)
        return self

    def update_context(self, context: dict) -> Page:
        self.context.update(context)
        return self

    def require_component(self, module_name: str, name: str, slot: str | None = None, **context) -> Page:
        """
        All-in-one shortcut to require a component for this page.
        - If `slot` is specified: instantiates the component from registry with `**context`
          and attaches it directly to the root component tree: `root_component.add(comp, slot=slot)`.
        - If `slot` is None: registers the component as required on this page so its assets (CSS, JS)
          and ejected templates (as_template=True) are loaded into the page without adding DOM markup.
        """
        if slot is not None:
            comp_registry: ComponentRegistry = self.context.get("component_registry") or ComponentRegistry.get_default()
            child = comp_registry.get(module_name, name, **context)
            if child:
                self.root_component.add(child, slot=slot)
                self.root_component.add_dependency(module_name, name)
        else:
            item = (module_name, name)
            if item not in self.required_components:
                self.required_components.append(item)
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

        comp_registry: ComponentRegistry = self.context.get("component_registry") or ComponentRegistry.get_default()

        # 3. Collect and aggregate all assets from component tree and explicitly required components
        assets: AssetManager = self.root_component.collect_all_assets(registry=comp_registry)

        for mod_name, c_name in self.required_components:
            req_comp = comp_registry.get(mod_name, c_name)
            if req_comp:
                assets.merge(req_comp.collect_all_assets(registry=comp_registry))

        # 4. Collect all ejected templates (as_template=True)
        raw_ejected = self.root_component.collect_ejected_templates(registry=comp_registry)
        for mod_name, c_name in self.required_components:
            req_comp = comp_registry.get(mod_name, c_name)
            if req_comp:
                raw_ejected.extend(req_comp.collect_ejected_templates(registry=comp_registry))

        # Deduplicate ejected templates by template_id
        seen_template_ids = set()
        component_templates: list[str] = []

        for comp, tpl in raw_ejected:
            tid = tpl.template_id or f"tpl-{comp.tag}"
            if tid in seen_template_ids:
                continue
            seen_template_ids.add(tid)

            raw_tpl = comp.resolve_template_content(tpl)
            if raw_tpl:
                # Compile template with translation resolver scoped to the owning component's module
                comp_context = dict(self.context)
                comp_context.update(comp.context)
                if comp.props:
                    comp_context.setdefault("props", comp.props)

                parent_t = self.context.get("t")

                def _make_scoped_t(owning_module: str):
                    def _scoped_t(key: str, default: str | None = None, **kw):
                        kw.setdefault("module", owning_module)
                        if callable(parent_t):
                            return parent_t(key, default=default, **kw)
                        return default if default is not None else key
                    return _scoped_t

                scoped = _make_scoped_t(comp.module_name)
                comp_context["t"] = scoped
                comp_context["_"] = scoped

                compiled_tpl = self.compile(raw_tpl, **comp_context)
                component_templates.append(f'<template id="{tid}">\n{compiled_tpl}\n</template>')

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
