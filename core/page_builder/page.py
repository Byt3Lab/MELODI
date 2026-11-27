from __future__ import annotations
from typing import Any
import json
import jinja2

from .component import Component, ComponentTemplate, _cached_jinja_template, _get_ds_helpers, _active_page_assets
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
    - Client-side active user permissions injection (window.melodi.user_permission).
    - Jinja2 final compilation and safe injection into HTML shell.
    """

    def __init__(
        self,
        title: str,
        root_component: Component,
        context: dict | None = None,
        theme: str | None = None,
        module_name: str | None = None,
        inject_permissions: bool | list[str] | str | None = None
    ):
        self.title = title
        self.root_component = root_component
        self.context: dict[str, Any] = dict(context or {})
        self.theme = theme
        self.module_name = module_name
        self._inject_permissions = inject_permissions
        self.required_components: list[tuple[str, str]] = []

    def inject_permissions(self, modules: bool | list[str] | str = True) -> Page:
        """
        Active l'injection des permissions de l'utilisateur actif pour le client JS (window.melodi.user_permission).
        - True : injecte par défaut uniquement les permissions du module effectuant le rendu.
        - ['module_a', 'module_b'] : injecte les permissions pour les modules spécifiés.
        - '*' : injecte toutes les permissions de l'utilisateur.
        """
        self._inject_permissions = modules
        return self

    def with_permissions(self, modules: bool | list[str] | str = True) -> Page:
        return self.inject_permissions(modules)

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

    async def render(self, inject_permissions: bool | list[str] | str | None = None) -> str:
        if inject_permissions is not None:
            self._inject_permissions = inject_permissions

        # 1. Resolve theme
        user_theme = self.context.get("theme") or self.theme
        org_theme = self.context.get("org_theme")
        resolved_theme = theme_manager.resolve_theme(user_pref=user_theme, org_pref=org_theme)
        theme_stylesheet = theme_manager.get_theme_stylesheet(resolved_theme)

        # 2. Inject standard design system and layout variables into context BEFORE component render
        self.context["title"] = self.title
        self.context["theme"] = resolved_theme
        self.context["active_theme"] = resolved_theme

        # 2b. Traiter la demande d'injection des permissions utilisateur
        user_permission_tag = ""
        inject_opts = self._inject_permissions if self._inject_permissions is not None else self.context.get("inject_permissions")
        if inject_opts:
            # Identifier le module par défaut qui fait le rendu de la page
            default_mod = (
                self.module_name
                or self.context.get("current_module")
                or self.context.get("module_name")
                or (getattr(self.root_component, "module_name", None) if self.root_component else None)
                or "base"
            )

            # Déterminer les modules cibles
            if inject_opts is True:
                target_modules = [default_mod]
            elif isinstance(inject_opts, str):
                if inject_opts in ("*", "__all__"):
                    target_modules = "*"
                else:
                    target_modules = [inject_opts]
            elif isinstance(inject_opts, (list, tuple, set)):
                target_modules = list(inject_opts)
            else:
                target_modules = [default_mod]

            # Filtrer les permissions de l'utilisateur actif
            all_user_perms = self.context.get("user_permissions") or []
            if target_modules == "*":
                filtered_perms = list(all_user_perms)
            else:
                target_set = set(target_modules)
                filtered_perms = [
                    p for p in all_user_perms
                    if (p.split(".")[0] if "." in p else p) in target_set
                ]

            user = self.context.get("current_user")
            perm_payload = {
                "user_id": user.get("user_id") if isinstance(user, dict) else None,
                "username": user.get("username") if isinstance(user, dict) else None,
                "is_sudo": bool(user.get("is_sudo")) if isinstance(user, dict) else False,
                "permissions": filtered_perms,
                "modules": list(target_modules) if isinstance(target_modules, list) else [target_modules]
            }

            perm_json = json.dumps(perm_payload)
            user_permission_tag = f'<script id="__MELODI_USER_PERMISSIONS__" type="application/json">{perm_json}</script>\n'

        comp_registry: ComponentRegistry = self.context.get("component_registry") or ComponentRegistry.get_default()

        # 3. Collect and aggregate all assets from component tree and explicitly required components
        assets: AssetManager = self.root_component.collect_all_assets(registry=comp_registry)

        for mod_name, c_name in self.required_components:
            req_comp = comp_registry.get(mod_name, c_name)
            if req_comp:
                assets.merge(req_comp.collect_all_assets(registry=comp_registry))

        # Bind active AssetManager so any {{ ds_*() }} invoked inside Jinja2 templates
        # automatically registers and deduplicates its CSS/JS assets into this Page.
        assets_token = _active_page_assets.set(assets)
        try:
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

                    for slot, slot_children in comp.children.items():
                        rendered_slot = "".join(
                            c.render_sync(parent_context=comp_context) if isinstance(c, Component) else str(c)
                            for c in slot_children
                        )
                        for variant in (f"<!-- {slot} -->", f"<!--{slot}-->", slot):
                            if variant in raw_tpl:
                                raw_tpl = raw_tpl.replace(variant, rendered_slot)
                                break

                    compiled_tpl = self.compile(raw_tpl, **comp_context)
                    component_templates.append(f'<template id="{tid}">\n{compiled_tpl}\n</template>')

            # 5. Ensure core design system foundation and theme are registered in AssetManager
            from core.utils.url import _url
            version_param = self.context.get("app_version")
            v_opt = {"v": version_param} if version_param else {}
            assets.add_css(_url("static", {"module": "base", "path": "design_system/tokens.css", **v_opt}), priority=0)
            assets.add_css(_url("static", {"module": "base", "path": "design_system/common.css", **v_opt}), priority=5)
            if theme_stylesheet.startswith("/static/base/"):
                theme_rel = theme_stylesheet.replace("/static/base/", "")
                assets.add_css(_url("static", {"module": "base", "path": theme_rel, **v_opt}), priority=8)
            else:
                assets.add_css(f"{theme_stylesheet}?v={version_param}" if version_param else theme_stylesheet, priority=8)
            assets.add_css(_url("static", {"module": "base", "path": "design_system/components.css", **v_opt}), priority=10)
            assets.add_js(_url("static", {"module": "base", "path": "design_system/common.js", **v_opt}), priority=5)
            if user_permission_tag:
                assets.add_js(_url("static", {"module": "base", "path": "utils/user_permission.js", **v_opt}), priority=4)

            # 6. Render root component hierarchy passing current context
            # (All {{ ds_*() }} calls inside child templates execute here and merge their assets into `assets`)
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

            # 8. Final Jinja compilation (captures any {{ ds_*() }} in top-level template as well)
            rendered_html = self.compile(template, **self.context)

            # Refresh head_styles and body_scripts in case step 8 invoked additional {{ ds_*() }} components
            head_styles = assets.render_head_styles(existing_html=rendered_html)
            body_scripts = assets.render_body_scripts(existing_html=rendered_html)
        finally:
            _active_page_assets.reset(assets_token)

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

        # 11. Inject user permissions JSON tag if requested
        if user_permission_tag and user_permission_tag not in rendered_html:
            if "<!-- MELODI_BODY_SCRIPTS -->" in rendered_html:
                rendered_html = rendered_html.replace("<!-- MELODI_BODY_SCRIPTS -->", f"{user_permission_tag}<!-- MELODI_BODY_SCRIPTS -->")
            elif "</body>" in rendered_html:
                rendered_html = rendered_html.replace("</body>", f"{user_permission_tag}</body>")
            else:
                rendered_html += user_permission_tag

        return rendered_html

    def compile(self, _template_str_: str, **context) -> str:
        if not _template_str_:
            return ""
        mock_registry = type("MockRegistry", (), {"get_zone": lambda self, *a, **kw: []})()
        from core.utils.translation import interpolate
        from core.utils.url import _url
        safe_context = {
            **_get_ds_helpers(),
            "_url": _url,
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
        template = _cached_jinja_template(_template_str_)
        return template.render(**safe_context)
