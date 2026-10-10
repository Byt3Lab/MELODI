from __future__ import annotations
from typing import NamedTuple

class ThemeDefinition(NamedTuple):
    name: str
    title: str
    css_path: str
    is_dark: bool = False


class ThemeManager:
    """
    Central theme manager for MELODI ERP Design System.
    Handles theme registration, resolution order (default -> org -> user),
    and generation of HTML attributes and stylesheet paths.
    """

    DEFAULT_THEME = "melodi"

    # Known aliases for backward compatibility (e.g., historical 'nigth' typo)
    ALIASES = {
        "night": "dark",
        "nigth": "dark",
        "sombre": "dark",
        "clair": "light",
        "default": "melodi",
    }

    def __init__(self):
        self._themes: dict[str, ThemeDefinition] = {}
        self._register_default_themes()

    def _register_default_themes(self):
        self.register_theme(
            name="melodi",
            title="MELODI Original",
            css_path="/static/base/design_system/themes/default.css",
            is_dark=False
        )
        self.register_theme(
            name="light",
            title="Clair",
            css_path="/static/base/design_system/themes/light.css",
            is_dark=False
        )
        self.register_theme(
            name="dark",
            title="Sombre",
            css_path="/static/base/design_system/themes/dark.css",
            is_dark=True
        )

    def register_theme(self, name: str, title: str, css_path: str, is_dark: bool = False):
        """Register a new or custom theme definition."""
        key = name.strip().lower()
        self._themes[key] = ThemeDefinition(
            name=key,
            title=title or key.capitalize(),
            css_path=css_path,
            is_dark=is_dark
        )

    def normalize_theme_name(self, name: str | None) -> str:
        """Normalize theme name taking aliases into account."""
        if not name:
            return self.DEFAULT_THEME
        clean = str(name).strip().lower()
        clean = self.ALIASES.get(clean, clean)
        return clean if clean in self._themes else self.DEFAULT_THEME

    def resolve_theme(self, user_pref: str | None = None, org_pref: str | None = None) -> str:
        """
        Resolution hierarchy:
        1. User preference (if valid)
        2. Organization preference (if valid)
        3. Default ('melodi')
        """
        if user_pref:
            normalized = self.normalize_theme_name(user_pref)
            if normalized:
                return normalized
        if org_pref:
            normalized = self.normalize_theme_name(org_pref)
            if normalized:
                return normalized
        return self.DEFAULT_THEME

    def get_theme(self, name: str | None) -> ThemeDefinition:
        """Get theme definition with fallback to default."""
        resolved = self.normalize_theme_name(name)
        return self._themes.get(resolved, self._themes[self.DEFAULT_THEME])

    def get_theme_stylesheet(self, name: str | None) -> str:
        """Return stylesheet URL for a theme."""
        theme = self.get_theme(name)
        return theme.css_path

    def unregister_theme(self, name: str):
        """Unregister a custom theme definition if not a default theme."""
        key = name.strip().lower()
        if key not in {"melodi", "light", "dark"} and key in self._themes:
            del self._themes[key]

    def load_custom_themes(self, custom_themes: list[dict]):
        """Load or update multiple custom theme definitions."""
        for t in custom_themes:
            if isinstance(t, dict) and t.get("name") and t.get("css_path"):
                self.register_theme(
                    name=t["name"],
                    title=t.get("title", t["name"]),
                    css_path=t["css_path"],
                    is_dark=bool(t.get("is_dark", False))
                )

    def list_themes(self) -> list[ThemeDefinition]:
        """Return all registered themes."""
        return list(self._themes.values())


# Global default instance
theme_manager = ThemeManager()

