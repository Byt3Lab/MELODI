from core.routing import Request, Response
from core.page_builder import Page, Component
from base.components import admin_layout
from base.services.theme_service import ThemeService, SYSTEM_THEMES


class ThemesWebController:
    """
    Contrôleur Web pour l'administration des thèmes et de l'apparence dans MELODI ERP.
    """

    @staticmethod
    async def admin_themes(request: Request, response: Response):
        """Page principale de gestion des thèmes."""
        theme_service = ThemeService(request.module)
        all_themes = await theme_service.get_all_themes()
        org_theme = await theme_service.get_org_theme()
        disabled_themes = await theme_service.get_disabled_themes()

        content = Component(module_name="base", name="admin_themes", context={
            "themes": all_themes,
            "org_theme": org_theme,
            "disabled_themes": disabled_themes,
            "total_themes": len(all_themes),
            "active_themes_count": sum(1 for t in all_themes.values() if t.get("is_active", True))
        })
        page = Page("Thèmes & Apparence | Administration", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def admin_customize_theme(request: Request, response: Response):
        """Page de création ou personnalisation d'un thème."""
        theme_name = request.query.get("theme", "")
        theme_service = ThemeService(request.module)
        all_themes = await theme_service.get_all_themes()

        is_new = not bool(theme_name) or (theme_name not in all_themes)
        target_theme = all_themes.get(theme_name) if not is_new else None

        # Valeurs par défaut des tokens
        default_tokens = {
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

        if target_theme and "tokens" in target_theme and isinstance(target_theme["tokens"], dict):
            current_tokens = {**default_tokens, **target_theme["tokens"]}
        else:
            current_tokens = default_tokens

        content = Component(module_name="base", name="admin_theme_customize", context={
            "is_new": is_new,
            "theme": target_theme,
            "theme_name": theme_name,
            "tokens": current_tokens,
            "all_themes": all_themes
        })
        page_title = "Créer un nouveau thème" if is_new else f"Personnaliser le thème : {target_theme.get('title', theme_name)}"
        page = Page(page_title, admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def save_theme(request: Request, response: Response):
        """Enregistrement d'un thème (création ou modification)."""
        from quart import request as quart_req
        form = await quart_req.form

        theme_service = ThemeService(request.module)
        name = (form.get("name") or "").strip()
        title = (form.get("title") or "").strip()
        description = (form.get("description") or "").strip()
        is_dark = (form.get("is_dark") == "1" or form.get("is_dark") == "true")

        tokens = {
            "color_primary": form.get("color_primary", "#002a4e"),
            "color_primary_hover": form.get("color_primary_hover", "#003d73"),
            "color_accent": form.get("color_accent", "#0b5ed7"),
            "color_accent_hover": form.get("color_accent_hover", "#094ab0"),
            "color_bg": form.get("color_bg", "#f1f5f9"),
            "color_surface": form.get("color_surface", "#ffffff"),
            "color_surface_subtle": form.get("color_surface_subtle", "#f8fafc"),
            "color_text": form.get("color_text", "#0f172a"),
            "color_text_muted": form.get("color_text_muted", "#64748b"),
            "color_border": form.get("color_border", "#e2e8f0"),
            "radius_md": form.get("radius_md", "8px")
        }

        success, msg = await theme_service.save_theme(
            name=name,
            title=title,
            description=description,
            tokens=tokens,
            is_dark=is_dark
        )

        return response.redirect(f"/admin/base/themes?saved={'1' if success else '0'}&msg={msg}")

    @staticmethod
    async def set_org_default_theme(request: Request, response: Response):
        """Définit le thème actif par défaut de l'organisation."""
        theme_name = request.query.get("theme", "")
        if theme_name:
            theme_service = ThemeService(request.module)
            await theme_service.set_org_theme(theme_name)
            if hasattr(request.app, "inject_org_settings"):
                await request.app.inject_org_settings()
        return response.redirect("/admin/base/themes")

    @staticmethod
    async def toggle_theme(request: Request, response: Response):
        """Active ou désactive un thème."""
        theme_name = request.query.get("theme", "")
        if theme_name:
            theme_service = ThemeService(request.module)
            await theme_service.toggle_theme(theme_name)
        return response.redirect("/admin/base/themes")

    @staticmethod
    async def delete_theme(request: Request, response: Response):
        """Supprime un thème personnalisé."""
        theme_name = request.query.get("theme", "")
        if theme_name:
            theme_service = ThemeService(request.module)
            await theme_service.delete_custom_theme(theme_name)
        return response.redirect("/admin/base/themes")

    @staticmethod
    async def set_user_theme(request: Request, response: Response):
        """Bascule le thème de session de l'utilisateur."""
        theme_name = request.query.get("theme", "melodi").strip().lower()
        redirect_to = request.query.get("redirect") or request.referrer or "/admin/base"
        response.set_session("theme", theme_name)
        return response.redirect(redirect_to)


__all__ = ["ThemesWebController"]
