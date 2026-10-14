from __future__ import annotations
from typing import Any
import jinja2

from .component import Component
from .assets import AssetManager
from .theme import theme_manager


class Page:
    """
    Page orchestrator for MELODI ERP.

    Responsibilities:
    - Root component rendering and slot resolution.
    - Recursive asset aggregation (CSS & JS) with automatic deduplication.
    - Central Design System foundation and theme asset registration.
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

    def set_context(self, context: dict) -> Page:
        self.context = dict(context)
        return self

    def update_context(self, context: dict) -> Page:
        self.context.update(context)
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

        # 4. Ensure core design system foundation and theme are registered in AssetManager
        version_param = self.context.get("app_version")
        version_suffix = f"?v={version_param}" if version_param else ""
        assets.add_css(f"/static/base/design_system/tokens.css{version_suffix}", priority=0)
        assets.add_css(f"/static/base/design_system/common.css{version_suffix}", priority=5)
        assets.add_css(f"{theme_stylesheet}{version_suffix}", priority=8)
        assets.add_css(f"/static/base/design_system/components.css{version_suffix}", priority=10)
        assets.add_js(f"/static/base/design_system/common.js{version_suffix}", priority=5)

        # 5. Render root component hierarchy passing current context
        template, comp_ctx = await self.root_component.render(parent_context=self.context)
        if isinstance(comp_ctx, dict):
            self.context.update(comp_ctx)

        # 6. Render head_styles and body_scripts deduplicated against any pre-existing tags in template
        head_styles = assets.render_head_styles(existing_html=template)
        body_scripts = assets.render_body_scripts(existing_html=template)

        self.context["head_styles"] = head_styles
        self.context["body_scripts"] = body_scripts

        # Ensure legacy templates using only {{ head|default('') }} receive head styles seamlessly
        existing_head = self.context.get("head", "")
        if "<!-- MELODI_HEAD_STYLES -->" not in template and "{{ head_styles" not in template:
            if head_styles and head_styles not in existing_head:
                self.context["head"] = f"{existing_head}\n{head_styles}".strip()

        # 7. Final Jinja compilation
        rendered_html = self.compile(template, **self.context)

        # 8. Inject assets if placeholders are present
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