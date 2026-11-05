from __future__ import annotations
import copy
from dataclasses import dataclass
from typing import Any, Callable
import jinja2

from core.utils import join_paths, path_exist, read_file
from core import PATH_DIR_BASE_MODULE, PATH_DIR_MODULES
from .assets import AssetManager


@dataclass
class ComponentTemplate:
    """Represents a template attached to a component."""
    path: str
    as_template: bool = False
    template_id: str | None = None
    template_str: str | None = None


class Component:
    """
    Core Component class for MELODI ERP UI composition.

    Features:
    - Clean separation of Component Identity (slug) from Template file paths.
    - Multi-template support with explicit ejection control (.add_template(path, as_template, template_id)).
      * as_template=False (default): Rendered directly in SSR.
      * as_template=True: Ejected into <template id="{template_id}"> for MelodiJS client hydration.
    - Declarative asset requirements (.require_css(), .require_js()) accepting str or list[str].
    - Declarative dependency declaration (.add_dependency(module_name, component_name)) for child components.
    - Fluent shortcut (.require_component(module_name, name, slot=..., **context)).
    - Context inheritance without persistent mutation (preventing memory leaks & request crosstalk).
    - Deep cloning support (.clone()) for safe factory and registry reuse.
    """

    def __init__(
        self,
        module_name: str,
        name: str,
        anchor: str = "MELODI_CHILDREN",
        context: dict | None = None,
        props: dict | None = None,
        tag: str | None = None,
        template_str: str | None = None
    ):
        self.module_name = module_name
        self.name = name
        self.anchor = anchor
        self.context: dict[str, Any] = dict(context) if context is not None else {}
        self.props: dict[str, Any] = dict(props) if props is not None else {}
        self.tag: str = tag or f"{module_name.replace('_', '-')}-{name.replace('_', '-')}"
        self._explicit_tag: bool = tag is not None
        self.templates: list[ComponentTemplate] = []
        if template_str is not None:
            self.templates.append(ComponentTemplate(path="", as_template=False, template_str=template_str))
        self.dependencies: list[tuple[str, str]] = []
        self.children: dict[str, list[Component]] = {}
        self.assets: AssetManager = AssetManager()
        self._ui_meta: Any | None = None

    def add_template(
        self,
        path: str,
        as_template: bool = False,
        template_id: str | None = None,
        template_str: str | None = None
    ) -> Component:
        """
        Attaches a template file or template string to the component.

        :param path: Relative or absolute path to the Jinja2 template file.
        :param as_template: If False (default), rendered directly in SSR in the component slot.
                            If True, ejected into <template id="{template_id}"> for MelodiJS client hydration.
        :param template_id: Custom ID for the <template> tag. Defaults to f"tpl-{self.tag}".
        :param template_str: Optional inline template content.
        """
        tid = template_id
        if as_template and not tid:
            tid = f"tpl-{self.tag}"
        self.templates.append(ComponentTemplate(
            path=path,
            as_template=as_template,
            template_id=tid,
            template_str=template_str
        ))
        return self

    def add_dependency(self, module_name: str, component_name: str) -> Component:
        """Declare that this component depends on another component (child/subcomponent)."""
        dep = (module_name, component_name)
        if dep not in self.dependencies:
            self.dependencies.append(dep)
        return self

    def require_component(self, module_name: str, name: str, slot: str | None = None, **context) -> Component:
        """
        Shortcut: fetch a component from the default registry with context and attach it to a slot.
        """
        from .commponent_registry import ComponentRegistry
        registry = ComponentRegistry.get_default()
        child = registry.get(module_name, name, **context)
        if child:
            self.add(child, slot=slot)
            self.add_dependency(module_name, name)
        return self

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
            tag=self.tag
        )
        cloned.templates = [copy.copy(t) for t in self.templates]
        cloned.dependencies = list(self.dependencies)
        cloned._ui_meta = self._ui_meta

        for slot, child_list in self.children.items():
            cloned.children[slot] = [child.clone() for child in child_list]

        cloned.assets.merge(self.assets)
        return cloned

    def require_css(self, path: str | list[str] | tuple[str, ...], priority: int = 20, **attributes) -> Component:
        """Declare a CSS dependency (or list of CSS dependencies) required by this component."""
        if isinstance(path, (list, tuple)):
            for p in path:
                self.assets.add_css(p, priority=priority, **attributes)
        else:
            self.assets.add_css(path, priority=priority, **attributes)
        return self

    def require_js(
        self,
        path: str | list[str] | tuple[str, ...],
        priority: int = 20,
        defer: bool = True,
        async_load: bool = False,
        **attributes
    ) -> Component:
        """Declare a JavaScript dependency (or list of JS dependencies) required by this component."""
        if isinstance(path, (list, tuple)):
            for p in path:
                self.assets.add_js(p, priority=priority, defer=defer, async_load=async_load, **attributes)
        else:
            self.assets.add_js(path, priority=priority, defer=defer, async_load=async_load, **attributes)
        return self

    def collect_all_assets(self, registry: Any = None, visited: set | None = None) -> AssetManager:
        """
        Recursively collect and merge assets from this component, all its children,
        and its declared dependencies.
        """
        if visited is None:
            visited = set()
        key = (self.module_name, self.name)
        if key in visited:
            return AssetManager()
        visited.add(key)

        collector = AssetManager()
        collector.merge(self.assets)

        for _, child_list in self.children.items():
            for child in child_list:
                collector.merge(child.collect_all_assets(registry=registry, visited=visited))

        if registry is None:
            from .commponent_registry import ComponentRegistry
            registry = ComponentRegistry.get_default()

        for dep_mod, dep_name in self.dependencies:
            if (dep_mod, dep_name) not in visited:
                dep_comp = registry.get(dep_mod, dep_name)
                if dep_comp:
                    collector.merge(dep_comp.collect_all_assets(registry=registry, visited=visited))

        return collector

    def collect_ejected_templates(
        self,
        registry: Any = None,
        visited: set | None = None
    ) -> list[tuple[Component, ComponentTemplate]]:
        """
        Recursively collect all templates configured with as_template=True from this component,
        its children, and its declared dependencies.
        """
        if visited is None:
            visited = set()
        key = (self.module_name, self.name)
        if key in visited:
            return []
        visited.add(key)

        results: list[tuple[Component, ComponentTemplate]] = []
        for tpl in self.templates:
            if tpl.as_template:
                results.append((self, tpl))

        for _, child_list in self.children.items():
            for child in child_list:
                results.extend(child.collect_ejected_templates(registry=registry, visited=visited))

        if registry is None:
            from .commponent_registry import ComponentRegistry
            registry = ComponentRegistry.get_default()

        for dep_mod, dep_name in self.dependencies:
            if (dep_mod, dep_name) not in visited:
                dep_comp = registry.get(dep_mod, dep_name)
                if dep_comp:
                    results.extend(dep_comp.collect_ejected_templates(registry=registry, visited=visited))

        return results

    def collect_ui_metas(self) -> list[Any]:
        """Collect UI metadata if attached."""
        metas = []
        if getattr(self, "_ui_meta", None):
            metas.append(self._ui_meta)
        for _, child_list in self.children.items():
            for child in child_list:
                metas.extend(child.collect_ui_metas())
        return metas

    def resolve_template_content(self, tpl: ComponentTemplate) -> str:
        """Resolves raw template string from a ComponentTemplate definition."""
        if tpl.template_str is not None:
            return tpl.template_str

        if not tpl.path:
            return ""

        if tpl.path.startswith("/"):
            tpl_path = tpl.path
        elif self.module_name == "base":
            tpl_path = join_paths(PATH_DIR_BASE_MODULE, "templates", tpl.path)
        else:
            tpl_path = join_paths(PATH_DIR_MODULES, self.module_name, "templates", tpl.path)

        if not tpl_path.endswith(".html") and not path_exist(tpl_path):
            if path_exist(f"{tpl_path}.html"):
                tpl_path = f"{tpl_path}.html"

        if path_exist(tpl_path):
            return read_file(tpl_path)

        return ""

    async def render(self, parent_context: dict | None = None) -> tuple[str, dict]:
        """
        Renders the component and recursively renders all child slots.
        Renders only templates where as_template=False (SSR templates).
        """
        # If no templates have been explicitly attached, check if a template file exists matching self.name
        if not self.templates and self.name:
            resolved_path = self.name.replace(".", "/")
            candidate = ComponentTemplate(path=resolved_path, as_template=False)
            if self.resolve_template_content(candidate):
                self.templates.append(candidate)

        ssr_templates = [t for t in self.templates if not t.as_template]
        raw_parts = [self.resolve_template_content(t) for t in ssr_templates]
        template = "\n".join(part for part in raw_parts if part)

        # If no SSR template is provided, but an explicit custom tag or props exist, render as HTML custom tag
        if not template and not ssr_templates and (self._explicit_tag or self.props):
            combined_props = dict(self.props)
            combined_props.update(self.context)
            attrs = [
                f'{k.replace("_", "-")}="{v}"'
                for k, v in combined_props.items()
                if not k.startswith("_") and isinstance(v, (str, int, float, bool))
            ]
            attr_str = (" " + " ".join(attrs)) if attrs else ""
            template = f"<{self.tag}{attr_str}><!-- {self.anchor} --></{self.tag}>"

        effective_context = dict(parent_context or {})
        effective_context.update(self.context)
        if self.props:
            effective_context.setdefault("props", self.props)

        collected_context = dict(effective_context)

        # 1. Recursive rendering of child components into slots
        for slot, components in self.children.items():
            rendered_templates = []
            for comp in components:
                c_template, child_ctx = await comp.render(parent_context=effective_context)
                if isinstance(child_ctx, dict):
                    collected_context.update(child_ctx)
                rendered_templates.append(c_template)

            children_html = "".join(rendered_templates)

            variants = [f"<!-- {slot} -->", f"<!--{slot}-->", slot]
            for variant in variants:
                if variant in template:
                    template = template.replace(variant, children_html)
                    break

        # 2. Jinja pre-compilation with scoped translation lookup
        if template and ("{%" in template or "{{" in template):
            try:
                parent_t = collected_context.get("t")

                def _scoped_t(key: str, default: str | None = None, **kwargs):
                    kwargs.setdefault("module", self.module_name)
                    if callable(parent_t):
                        return parent_t(key, default=default, **kwargs)
                    return default if default is not None else key

                render_ctx = {
                    "hasattr": hasattr,
                    "getattr": getattr,
                    "len": len,
                    "str": str,
                    "int": int,
                    "t": _scoped_t,
                    "_": _scoped_t,
                    **collected_context
                }
                template = jinja2.Template(template).render(**render_ctx)
            except Exception:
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
