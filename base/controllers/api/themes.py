from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.services.theme_service import ThemeService


class ThemesAPIController:
    """
    Contrôleur API REST JSON pour la SPA Apparence, Thèmes & Langues (/admin/appearance).
    Conforme au standard API-First (§8.2) et Module-as-SPA (§8.6).
    """

    @staticmethod
    async def get_themes(request: Request, response: Response):
        """
        GET /api/base/themes
        Retourne la liste des thèmes et le thème actif de l'organisation.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            theme_service = ThemeService(module)
            all_themes = await theme_service.get_all_themes()
            org_theme = await theme_service.get_org_theme()
            disabled_themes = await theme_service.get_disabled_themes()

            data = [
                {
                    "name": name,
                    "title": t.get("title", name),
                    "description": t.get("description", ""),
                    "is_dark": t.get("is_dark", False),
                    "is_system": t.get("is_system", False),
                    "is_active": name not in disabled_themes,
                    "is_org_default": name == org_theme,
                    "tokens": t.get("tokens", {}),
                }
                for name, t in all_themes.items()
            ]

            return response.send_json({
                "success": True,
                "data": data,
                "org_theme": org_theme
            })
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": []}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def set_org_theme(request: Request, response: Response):
        """
        POST /api/base/themes/set-org
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            theme_service = ThemeService(module)
            body = request.json or {}
            theme_name = body.get("theme")
            if not theme_name:
                return response.send_json({"success": False, "error": "theme requis"}, status=400)

            await theme_service.set_org_theme(theme_name)
            if hasattr(request.app, "inject_org_settings"):
                await request.app.inject_org_settings()

            return response.send_json({"success": True, "org_theme": theme_name})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def save_theme(request: Request, response: Response):
        """
        POST /api/base/themes
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            theme_service = ThemeService(module)
            body = request.json or {}

            name = (body.get("name") or "").strip()
            title = (body.get("title") or "").strip()
            description = body.get("description", "")
            is_dark = bool(body.get("is_dark", False))
            tokens = body.get("tokens") or {}

            if not name or not title:
                return response.send_json({"success": False, "error": "name et title requis"}, status=400)

            success, msg = await theme_service.save_theme(
                name=name,
                title=title,
                description=description,
                tokens=tokens,
                is_dark=is_dark
            )

            return response.send_json({"success": success, "message": msg})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_theme(request: Request, response: Response):
        """
        DELETE /api/base/themes?theme=...
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            theme_service = ThemeService(module)
            theme_name = request.query.get("theme") or (request.json or {}).get("theme")
            if not theme_name:
                return response.send_json({"success": False, "error": "theme requis"}, status=400)

            await theme_service.delete_custom_theme(theme_name)
            return response.send_json({"success": True, "message": "Thème supprimé"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)
