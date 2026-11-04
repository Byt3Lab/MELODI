from __future__ import annotations
import copy
from typing import Any
import jinja2

from core.utils import join_paths, path_exist, read_file
from core import PATH_DIR_BASE_MODULE, PATH_DIR_MODULES
from .assets import AssetManager


class Component:
    """
    Core Component class for MELODI ERP UI composition.

    Features:
    - Recursive slot assembly and template loading.
    - Context inheritance without persistent mutation (preventing memory leaks & request crosstalk).
    - Deep cloning support (.clone()) for safe factory and registry reuse.
    - Declarative asset requirements (.require_css(), .require_js()).
    - Backward-compatible with all existing MELODI modules and controllers.
    """

    def __init__(
        self,
        module_name: str,
        name: str,
        anchor: str = "MELODI_CHILDREN",
        context: dict | None = None,
        props: dict | None = None,
        template_str: str | None = None
    ):
        self.module_name = module_name
        self.name = name
        self.anchor = anchor
        self.context: dict[str, Any] = dict(context) if context is not None else {}
        self.props: dict[str, Any] = dict(props) if props is not None else {}
        self.children: dict[str, list[Component]] = {}
        self.assets: AssetManager = AssetManager()
        self._template_override: str | None = template_str
        self._ui_meta: Any | None = None

    def clone(self) -> Component:
        """
        Creates a deep clone of the component and all nested children.
        Ensures thread-safe and request-safe reuse from ComponentRegistry.
        """
        cloned = Component(
            module_name=self.module_name,
            name=self.name,
            anchor=self.anchor,
            context=copy.deepcopy(self.context),
            props=copy.deepcopy(self.props),
            template_str=self._template_override
        )
        cloned._ui_meta = self._ui_meta
        # Deep clone children tree
        for slot, child_list in self.children.items():
            cloned.children[slot] = [child.clone() for child in child_list]

        # Merge assets
        cloned.assets.merge(self.assets)
        return cloned

    def require_css(self, path: str, priority: int = 20, **attributes) -> Component:
        """Declare a CSS dependency required by this component."""
        self.assets.add_css(path, priority=priority, **attributes)
        return self

    def require_js(
        self,
        path: str,
        priority: int = 20,
        defer: bool = True,
        async_load: bool = False,
        **attributes
    ) -> Component:
        """Declare a JavaScript dependency required by this component."""
        self.assets.add_js(path, priority=priority, defer=defer, async_load=async_load, **attributes)
        return self

    def collect_all_assets(self) -> AssetManager:
        """Recursively collect and merge assets from this component and all children."""
        collector = AssetManager()
        collector.merge(self.assets)
        for _, child_list in self.children.items():
            for child in child_list:
                collector.merge(child.collect_all_assets())
        return collector

    def collect_ui_metas(self) -> list[Any]:
        """Recursively collect UI component metadata from this component and all children."""
        metas = []
        if getattr(self, "_ui_meta", None):
            metas.append(self._ui_meta)
        for _, child_list in self.children.items():
            for child in child_list:
                metas.extend(child.collect_ui_metas())
        return metas

    async def render(self, parent_context: dict | None = None) -> tuple[str, dict]:
        """
        Renders the component and recursively renders all child slots.
        Uses a transient merged context for rendering without permanently mutating self.context.
        """
        template = await self._get_template()

        # Build effective render context: parent inheritance + component context + props
        effective_context = dict(parent_context or {})
        effective_context.update(self.context)
        if self.props:
            effective_context.setdefault("props", self.props)

        collected_context = dict(effective_context)

        # 1. Recursive rendering of child components into slots
        for slot, components in self.children.items():
            rendered_templates = []
            for comp in components:
                # Render child passing down the current effective context
                c_template, child_ctx = await comp.render(parent_context=effective_context)
                if isinstance(child_ctx, dict):
                    collected_context.update(child_ctx)
                rendered_templates.append(c_template)

            children_html = "".join(rendered_templates)

            # Slot placeholder variants for backward compatibility
            variants = [f"<!-- {slot} -->", f"<!--{slot}-->", slot]
            for variant in variants:
                if variant in template:
                    template = template.replace(variant, children_html)
                    break

        # 2. Jinja pre-compilation of component template with isolated context
        if template and ("{%" in template or "{{" in template):
            try:
                def _default_t(key, default=None, **kwargs):
                    return default if default is not None else key

                render_ctx = {
                    "hasattr": hasattr,
                    "getattr": getattr,
                    "len": len,
                    "str": str,
                    "int": int,
                    "t": collected_context.get("t", _default_t),
                    "_": collected_context.get("_", _default_t),
                    **collected_context
                }
                template = jinja2.Template(template).render(**render_ctx)
            except Exception:
                # If complex globals or filters are missing at this tier, Page.render() compiles the whole page
                pass

        return template, collected_context

    def set_context(self, context: dict) -> Component:
        self.context = dict(context)
        return self

    def update_context(self, context: dict) -> Component:
        self.context.update(context)
        return self

    def set_prop(self, key: str, value: Any) -> Component:
        self.props[key] = value
        return self

    def add(self, component: Component, slot: str | None = None) -> Component:
        """
        Append a child component to a specific slot (or the default anchor).
        Supports method chaining.
        """
        actual_slot = self.anchor if slot is None else f"{self.anchor}:{slot}"
        if actual_slot not in self.children:
            self.children[actual_slot] = []
        self.children[actual_slot].append(component)
        return self

    async def _get_template(self) -> str:
        if self._template_override is not None:
            return self._template_override

        p = self.name.split(".")
        if self.module_name == "base":
            path = join_paths(PATH_DIR_BASE_MODULE, "templates")
        else:
            path = join_paths(PATH_DIR_MODULES, self.module_name, "templates")

        for part in p:
            path = join_paths(path, part)

        path += ".html"

        if path_exist(path):
            return read_file(path)

        return ""