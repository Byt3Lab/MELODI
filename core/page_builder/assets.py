from __future__ import annotations
from dataclasses import dataclass, field
from typing import Literal


def clean_asset_path(path: str) -> str:
    """Extract path without query string for duplicate checking (e.g., ?v=1.0)."""
    return path.split("?")[0].strip()


@dataclass
class Asset:
    path: str
    asset_type: Literal["css", "js"]
    priority: int = 20  # lower number = loaded earlier
    defer: bool = True
    async_load: bool = False
    attributes: dict[str, str] = field(default_factory=dict)

    def render(self) -> str:
        if self.asset_type == "css":
            attrs = "".join(f' {k}="{v}"' for k, v in self.attributes.items())
            return f'<link rel="stylesheet" href="{self.path}"{attrs}>'
        elif self.asset_type == "js":
            extra = []
            if self.defer:
                extra.append("defer")
            if self.async_load:
                extra.append("async")
            for k, v in self.attributes.items():
                extra.append(f'{k}="{v}"')
            attr_str = (" " + " ".join(extra)) if extra else ""
            return f'<script src="{self.path}"{attr_str}></script>'
        return ""


class AssetManager:
    """
    Central manager for CSS and JavaScript assets.
    Provides deterministic ordering, priority queues, and automatic deduplication
    across nested component hierarchies, layouts, and pre-existing HTML tags.
    """

    def __init__(self):
        # Keyed by clean normalized path (without ?v=...)
        self._css_assets: dict[str, Asset] = {}
        self._js_assets: dict[str, Asset] = {}

    def add_css(self, path: str, priority: int = 20, **attributes) -> AssetManager:
        """Add a CSS file if not already registered (or upgrade priority/version if better)."""
        key = clean_asset_path(path)
        if key in self._css_assets:
            existing = self._css_assets[key]
            if priority < existing.priority:
                existing.priority = priority
            # Prefer versioned path if the new one has ?v= and existing doesn't
            if "?" in path and "?" not in existing.path:
                existing.path = path
            return self

        self._css_assets[key] = Asset(
            path=path,
            asset_type="css",
            priority=priority,
            attributes=attributes
        )
        return self

    def add_js(
        self,
        path: str,
        priority: int = 20,
        defer: bool = True,
        async_load: bool = False,
        **attributes
    ) -> AssetManager:
        """Add a JavaScript file if not already registered (or upgrade priority/version if better)."""
        key = clean_asset_path(path)
        if key in self._js_assets:
            existing = self._js_assets[key]
            if priority < existing.priority:
                existing.priority = priority
            if "?" in path and "?" not in existing.path:
                existing.path = path
            return self

        self._js_assets[key] = Asset(
            path=path,
            asset_type="js",
            priority=priority,
            defer=defer,
            async_load=async_load,
            attributes=attributes
        )
        return self

    def merge(self, other: AssetManager) -> AssetManager:
        """Merge another AssetManager into this one."""
        for css in other._css_assets.values():
            self.add_css(css.path, css.priority, **css.attributes)
        for js in other._js_assets.values():
            self.add_js(js.path, js.priority, defer=js.defer, async_load=js.async_load, **js.attributes)
        return self

    def get_sorted_css(self) -> list[Asset]:
        """Return list of CSS assets sorted by priority (lowest first)."""
        return sorted(self._css_assets.values(), key=lambda a: a.priority)

    def get_sorted_js(self) -> list[Asset]:
        """Return list of JS assets sorted by priority (lowest first)."""
        return sorted(self._js_assets.values(), key=lambda a: a.priority)

    def render_head_styles(self, existing_html: str = "") -> str:
        """
        Render HTML <link> tags for all registered CSS assets.
        Filters out any asset whose base URL is already present in existing_html.
        """
        tags = []
        for asset in self.get_sorted_css():
            clean = clean_asset_path(asset.path)
            if existing_html and clean in existing_html:
                # Already present in layout or pre-rendered template: skip to avoid duplicates!
                continue
            tags.append(asset.render())
        return "\n".join(tags)

    def render_body_scripts(self, existing_html: str = "") -> str:
        """
        Render HTML <script> tags for all registered JS assets.
        Filters out any asset whose base URL is already present in existing_html.
        """
        tags = []
        for asset in self.get_sorted_js():
            clean = clean_asset_path(asset.path)
            if existing_html and clean in existing_html:
                continue
            tags.append(asset.render())
        return "\n".join(tags)
