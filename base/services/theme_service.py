import os
import json
import re
from typing import Any
from core.page_builder.theme import theme_manager, ThemeDefinition
from base.repositories.setting_repository import SettingRepository
from core.utils import join_paths, path_exist, write_file, read_file

SYSTEM_THEMES = {
    "melodi": {
        "name": "melodi",
        "title": "MELODI Original",
        "description": "Thème officiel standard bleu marine (#002a4e) avec surfaces claires épurées.",
        "css_path": "/static/base/design_system/themes/default.css",
        "is_dark": False,
        "is_system": True,
        "tokens": {
            "color_primary": "#002a4e",
            "color_primary_hover": "#003d73",
            "color_accent": "#0b5ed7",
            "color_accent_hover": "#094ab0",
            "color_bg": "#f1f5f9",
            "color_surface": "#ffffff",
            "color_surface_subtle": "#f8fafc",
            "color_text": "#0f172a",
            "color_text_muted": "#64748b",
            "color_border": "#e2e8f0",
            "radius_md": "8px"
        }
    },
    "light": {
        "name": "light",
        "title": "Clair (Light)",
        "description": "Thème clair moderne, haute lisibilité et tons bleus lumineux.",
        "css_path": "/static/base/design_system/themes/light.css",
        "is_dark": False,
        "is_system": True,
        "tokens": {
            "color_primary": "#1d4ed8",
            "color_primary_hover": "#1e40af",
            "color_accent": "#3b82f6",
            "color_accent_hover": "#2563eb",
            "color_bg": "#f8fafc",
            "color_surface": "#ffffff",
            "color_surface_subtle": "#f1f5f9",
            "color_text": "#0f172a",
            "color_text_muted": "#475569",
            "color_border": "#cbd5e1",
            "radius_md": "8px"
        }
    },
    "dark": {
        "name": "dark",
        "title": "Sombre (Dark)",
        "description": "Mode ardoise nocturne avec surfaces contrastées reposantes pour les yeux.",
        "css_path": "/static/base/design_system/themes/dark.css",
        "is_dark": True,
        "is_system": True,
        "tokens": {
            "color_primary": "#3b82f6",
            "color_primary_hover": "#60a5fa",
            "color_accent": "#60a5fa",
            "color_accent_hover": "#93c5fd",
            "color_bg": "#0b0f19",
            "color_surface": "#151c2e",
            "color_surface_subtle": "#1e293b",
            "color_text": "#f8fafc",
            "color_text_muted": "#94a3b8",
            "color_border": "#2d3b55",
            "radius_md": "8px"
        }
    }
}


class ThemeService:
    """
    Service central de gestion des thèmes MELODI ERP.
    - Synchronisation avec ThemeManager (core).
    - Persistance dans SettingModel (custom_themes, disabled_themes, org_theme).
    - Génération de feuilles de styles CSS personnalisées respectant les tokens.
    """

    SETTING_CUSTOM_THEMES = "custom_themes"
    SETTING_DISABLED_THEMES = "disabled_themes"
    SETTING_ORG_THEME = "org_theme"

    def __init__(self, module_or_app=None):
        self.module = module_or_app
        self.setting_repo = SettingRepository(module_or_app)

    async def get_org_theme(self) -> str:
        """Retourne le thème par défaut configuré pour l'organisation."""
        theme = await self.setting_repo.get_setting(self.SETTING_ORG_THEME, "melodi")
        return (theme or "melodi").strip().lower()

    async def set_org_theme(self, theme_name: str) -> bool:
        """Définit le thème actif de l'organisation."""
        theme_name = (theme_name or "melodi").strip().lower()
        all_themes = await self.get_all_themes()
        if theme_name not in all_themes:
            return False

        # Vérifier qu'il n'est pas désactivé
        disabled = await self.get_disabled_themes()
        if theme_name in disabled:
            # Réactiver si choisi comme défaut
            await self.toggle_theme(theme_name, enable=True)

        await self.setting_repo.set_setting(self.SETTING_ORG_THEME, theme_name)
        return True

    async def get_disabled_themes(self) -> list[str]:
        """Retourne la liste des thèmes désactivés."""
        raw = await self.setting_repo.get_setting(self.SETTING_DISABLED_THEMES, "[]")
        try:
            items = json.loads(raw)
            return [str(x).strip().lower() for x in items] if isinstance(items, list) else []
        except Exception:
            return []

    async def get_custom_themes(self) -> dict[str, dict]:
        """Retourne le dictionnaire des thèmes personnalisés."""
        raw = await self.setting_repo.get_setting(self.SETTING_CUSTOM_THEMES, "{}")
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    async def get_all_themes(self) -> dict[str, dict]:
        """Retourne la totalité des thèmes (système + personnalisés) avec état actif/inactif."""
        themes = {}
        disabled = set(await self.get_disabled_themes())
        org_theme = await self.get_org_theme()

        # 1. Thèmes système
        for key, s in SYSTEM_THEMES.items():
            themes[key] = dict(s)
            themes[key]["is_active"] = (key not in disabled)
            themes[key]["is_org_default"] = (key == org_theme)

        # 2. Thèmes personnalisés
        custom = await self.get_custom_themes()
        for key, c in custom.items():
            t_copy = dict(c)
            t_copy["is_system"] = False
            t_copy["is_active"] = (key not in disabled)
            t_copy["is_org_default"] = (key == org_theme)
            themes[key] = t_copy

        return themes

    async def get_active_themes(self) -> dict[str, dict]:
        """Retourne uniquement les thèmes actuellement activés."""
        all_themes = await self.get_all_themes()
        return {k: v for k, v in all_themes.items() if v.get("is_active", True)}

    async def toggle_theme(self, theme_name: str, enable: bool | None = None) -> bool:
        """Active ou désactive un thème."""
        key = theme_name.strip().lower()
        if key == "melodi":
            # Le thème standard ne peut être désactivé
            return False

        org_theme = await self.get_org_theme()
        if key == org_theme and enable is False:
            # Ne pas désactiver le thème actuellement par défaut
            return False

        disabled = set(await self.get_disabled_themes())
        if enable is None:
            if key in disabled:
                disabled.remove(key)
            else:
                disabled.add(key)
        elif enable:
            disabled.discard(key)
        else:
            disabled.add(key)

        await self.setting_repo.set_setting(self.SETTING_DISABLED_THEMES, json.dumps(list(disabled)))
        return True

    def generate_theme_css(self, theme_name: str, tokens: dict, is_dark: bool = False) -> str:
        """Génère le code CSS conforme aux Design Tokens MELODI."""
        key = theme_name.strip().lower()
        primary = tokens.get("color_primary", "#002a4e")
        primary_hover = tokens.get("color_primary_hover", primary)
        accent = tokens.get("color_accent", "#0b5ed7")
        accent_hover = tokens.get("color_accent_hover", accent)
        bg = tokens.get("color_bg", "#f1f5f9" if not is_dark else "#0b0f19")
        surface = tokens.get("color_surface", "#ffffff" if not is_dark else "#151c2e")
        surface_subtle = tokens.get("color_surface_subtle", "#f8fafc" if not is_dark else "#1e293b")
        text = tokens.get("color_text", "#0f172a" if not is_dark else "#f8fafc")
        text_muted = tokens.get("color_text_muted", "#64748b" if not is_dark else "#94a3b8")
        border = tokens.get("color_border", "#e2e8f0" if not is_dark else "#2d3b55")
        radius = tokens.get("radius_md", "8px")

        css = f"""/**
 * MELODI ERP — Thème Personnalisé [{theme_name}]
 * Généré automatiquement par ThemeService
 */

[data-theme="{key}"] {{
  --ds-color-primary:        {primary};
  --ds-color-primary-hover:  {primary_hover};
  --ds-color-primary-active: {primary_hover};
  --ds-color-primary-text:   {"#ffffff" if not is_dark else "#0f172a"};

  --ds-color-accent:         {accent};
  --ds-color-accent-hover:   {accent_hover};

  --ds-color-bg:             {bg};
  --ds-color-surface:        {surface};
  --ds-color-surface-subtle: {surface_subtle};
  --ds-color-surface-hover:  {surface_subtle};

  --ds-color-text:           {text};
  --ds-color-text-muted:     {text_muted};
  --ds-color-text-subtle:    {text_muted};
  --ds-color-text-inverse:   {"#0f172a" if is_dark else "#ffffff"};

  --ds-color-border:         {border};
  --ds-color-border-subtle:  {border};
  --ds-color-border-strong:  {border};

  --ds-radius-md:            {radius};
}}

body[data-theme="{key}"] {{
  background-color: var(--ds-color-bg);
  color: var(--ds-color-text);
}}
"""
        return css

    async def save_theme(self, name: str, title: str, description: str, tokens: dict, is_dark: bool = False) -> tuple[bool, str]:
        """Crée ou met à jour un thème personnalisé."""
        key = re.sub(r"[^a-z0-9_-]", "", name.strip().lower())
        if not key or len(key) < 2:
            return False, "Le nom identifiant du thème est invalide (2 lettres min, alphanumérique)."

        # Protection des thèmes système
        if key in SYSTEM_THEMES:
            return False, f"Le thème '{key}' est un thème système protégé et ne peut pas être écrasé."

        # Chemin du fichier CSS personnalisé
        css_filename = f"{key}.css"
        css_rel_path = f"/static/base/design_system/themes/custom/{css_filename}"
        css_file_disk = join_paths("base", "static", "design_system", "themes", "custom", css_filename)

        css_content = self.generate_theme_css(key, tokens, is_dark=is_dark)
        write_file(css_file_disk, css_content)

        # Enregistrement dans les custom_themes
        custom = await self.get_custom_themes()
        custom[key] = {
            "name": key,
            "title": title.strip() or key.capitalize(),
            "description": description.strip(),
            "css_path": css_rel_path,
            "is_dark": bool(is_dark),
            "tokens": tokens
        }
        await self.setting_repo.set_setting(self.SETTING_CUSTOM_THEMES, json.dumps(custom))

        # Synchroniser immédiatement avec le ThemeManager
        theme_manager.register_theme(
            name=key,
            title=title.strip() or key.capitalize(),
            css_path=css_rel_path,
            is_dark=bool(is_dark)
        )

        return True, "Thème enregistré avec succès."

    async def delete_custom_theme(self, theme_name: str) -> tuple[bool, str]:
        """Supprime un thème personnalisé."""
        key = theme_name.strip().lower()
        if key in SYSTEM_THEMES:
            return False, "Les thèmes système natifs ne peuvent pas être supprimés."

        org_theme = await self.get_org_theme()
        if key == org_theme:
            return False, "Ce thème est actuellement défini comme thème par défaut de l'organisation."

        custom = await self.get_custom_themes()
        if key not in custom:
            return False, "Thème introuvable."

        # Supprimer le fichier CSS
        css_filename = f"{key}.css"
        css_file_disk = join_paths("base", "static", "design_system", "themes", "custom", css_filename)
        if path_exist(css_file_disk):
            try:
                os.remove(css_file_disk)
            except Exception:
                pass

        del custom[key]
        await self.setting_repo.set_setting(self.SETTING_CUSTOM_THEMES, json.dumps(custom))

        # Retirer de ThemeManager
        theme_manager.unregister_theme(key)

        return True, "Thème supprimé avec succès."

    async def sync_with_theme_manager(self):
        """Enregistre tous les thèmes personnalisés dans ThemeManager (appelé au démarrage de l'app)."""
        custom = await self.get_custom_themes()
        for key, t in custom.items():
            if t.get("name") and t.get("css_path"):
                theme_manager.register_theme(
                    name=t["name"],
                    title=t.get("title", t["name"]),
                    css_path=t["css_path"],
                    is_dark=bool(t.get("is_dark", False))
                )
