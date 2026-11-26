from core.routing import Request, Response, require_permission
from core.page_builder import Page, Component
from base.components import admin_layout


class AdminWebController:
    """
    Contrôleur Web principal d'administration du module Base.
    Conforme aux standards AGENTS.md §8.2 (API-First) & §8.6 (Module-as-SPA).
    """

    DASHBOARD_STATS_CACHE_KEY = "base:dashboard_widget_stats"
    DASHBOARD_STATS_TTL_SECONDS = 86400  # 24 heures

    @classmethod
    async def get_dashboard_stats(cls, app, force_refresh: bool = False) -> dict:
        """Calcule ou récupère depuis le cache (24h) les statistiques du widget système."""
        from datetime import datetime
        cache = getattr(app, "cache", None)

        if not force_refresh and cache is not None:
            try:
                cached = await cache.async_get(cls.DASHBOARD_STATS_CACHE_KEY)
            except Exception:
                cached = cache.get(cls.DASHBOARD_STATS_CACHE_KEY)
            if isinstance(cached, dict) and "users_count" in cached:
                return cached

        from base.repositories.user_repository import UserRepository
        from base.repositories.role_repository import RoleRepository
        from core.module.module_manager import ModuleManager
        from core.orm import select, func
        from base.models import UserModel

        base_mod = app.module_manager.get_module("base")
        user_repo = UserRepository(base_mod)
        role_repo = RoleRepository(base_mod)

        users_count = 0
        sudo_users_count = 0
        roles_count = 0
        permissions_count = 0

        try:
            users_count = int(await user_repo.get_all_users(count=True) or 0)
            async with user_repo.get_session() as session:
                res_sudo = await session.execute(
                    select(func.count()).select_from(UserModel).where(UserModel.is_sudo == True)
                )
                sudo_users_count = int(res_sudo.scalar() or 0)
        except Exception:
            pass

        try:
            roles = await role_repo.get_all_roles()
            roles_count = len(roles)
        except Exception:
            pass

        try:
            permissions = await role_repo.get_all_permissions()
            permissions_count = len(permissions)
        except Exception:
            pass

        loaded_modules = list(app.module_manager.modules.keys())
        modules_count = len(loaded_modules)
        installed_modules = list(getattr(app.module_manager, "list_modules_installs", []) or loaded_modules)
        total_modules_count = len(installed_modules)
        publishers_count = len({
            ModuleManager.parse_module_namespace(m)["publisher"] or ("melodi" if m == "base" else "other")
            for m in installed_modules
        })

        stats = {
            "users_count": users_count,
            "sudo_users_count": sudo_users_count,
            "roles_count": roles_count,
            "permissions_count": permissions_count,
            "modules_count": modules_count,
            "total_modules_count": total_modules_count,
            "publishers_count": publishers_count,
            "org_name": app.default_global_template_context.get("org_name", "MELODI ERP"),
            "cached_at": datetime.now().strftime("%d/%m %H:%M"),
        }

        if cache is not None:
            try:
                await cache.async_set(cls.DASHBOARD_STATS_CACHE_KEY, stats, ttl=cls.DASHBOARD_STATS_TTL_SECONDS)
            except Exception:
                try:
                    cache.set(cls.DASHBOARD_STATS_CACHE_KEY, stats, ttl=cls.DASHBOARD_STATS_TTL_SECONDS)
                except Exception:
                    pass

        return stats

    @staticmethod
    async def refresh_dashboard_stats(request: Request, response: Response):
        """POST /api/base/dashboard/refresh-stats — Force le recalcul et met à jour le cache 24h."""
        stats = await AdminWebController.get_dashboard_stats(request.app, force_refresh=True)
        return response.send_json({"success": True, "data": stats})

    @staticmethod
    async def admin_dashboard(request: Request, response: Response):
        force_refresh = str((request.query or {}).get("refresh", "")).lower() in ("1", "true", "yes")
        stats = await AdminWebController.get_dashboard_stats(request.app, force_refresh=force_refresh)
        response.global_template_context["stats"] = stats

        content = Component(module_name="base", name="admin_dashboard", context={
            "stats": stats
        })
        page = Page("Tableau de Bord Admin", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def base_dashboard(request: Request, response: Response):
        force_refresh = str((request.query or {}).get("refresh", "")).lower() in ("1", "true", "yes")
        stats = await AdminWebController.get_dashboard_stats(request.app, force_refresh=force_refresh)
        response.global_template_context["stats"] = stats

        content = Component(module_name="base", name="base_dashboard", context={
            "stats": stats
        })
        page = Page("Tableau de bord de base", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def widgets_settings(request: Request, response: Response):
        """Page de personnalisation de la visibilité des widgets du tableau de bord."""
        content = Component(module_name="base", name="widgets_settings", context={})
        page = Page("Personnalisation des Widgets - MELODI", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def local_servers(request: Request, response: Response):
        """Gestion des serveurs locaux connectés sur le Serveur Central."""
        content = Component(module_name="base", name="local_servers", context={})
        content.add_template("spa/local_servers_shell.html")
        page = Page("Serveurs Locaux - MELODI", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.users:read")
    async def admin_users(request: Request, response: Response):
        """
        SPA Shell Route pour la gestion des utilisateurs, rôles et sécurité (/admin/users).
        Sert le squelette HTML ultra-léger instantanément sans requêtes SQL directes (§8.6).
        MelodiJS, MelodiRouter (hash mode) et MelodiStore prennent le relais côté client.
        """
        content = Component(module_name="base", name="users_shell")
        content.add_template("spa/users_shell.html")
        page = Page("Gestion des Utilisateurs", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def profile(request: Request, response: Response):
        import json
        from base.repositories.user_repository import UserRepository
        from base.repositories.role_repository import RoleRepository

        user_raw = request.get_session("user_payload")
        if not user_raw:
            return response.redirect("/admin/login")
        session_user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
        user_id = session_user.get("user_id")

        user_repo = UserRepository(request.module)
        role_repo = RoleRepository(request.module)

        if request.method == "POST":
            form = request.form
            action = form.get("action")

            if action == "preferences":
                from base.models.user_model import UserModel
                from core.orm import select
                async with user_repo.get_session() as session:
                    stmt = select(UserModel).filter_by(user_id=user_id)
                    res = await session.execute(stmt)
                    u = res.scalars().first()
                    if u:
                        u.language_code = form.get("language_code") or "fr"
                        u.timezone = form.get("timezone") or None
                        await session.commit()

            elif action == "password":
                from core.utils.password import hash_password, verify_password
                from base.models.user_model import UserModel
                from core.orm import select
                current_pwd = form.get("current_password")
                new_pwd = form.get("new_password")
                confirm_pwd = form.get("confirm_password")
                if new_pwd and new_pwd == confirm_pwd:
                    async with user_repo.get_session() as session:
                        stmt = select(UserModel).filter_by(user_id=user_id)
                        res = await session.execute(stmt)
                        u = res.scalars().first()
                        if u and verify_password(current_pwd, u.password):
                            u.password = hash_password(new_pwd)
                            await session.commit()

            elif action == "signature":
                from base.models.user_model import UserModel
                from core.orm import select
                signature_data = form.get("signature_data")
                if signature_data:
                    async with user_repo.get_session() as session:
                        stmt = select(UserModel).filter_by(user_id=user_id)
                        res = await session.execute(stmt)
                        u = res.scalars().first()
                        if u:
                            u.signature_data = signature_data
                            await session.commit()

            return response.redirect("/admin/base/profile")

        user = await user_repo.get_user_by_id(user_id)
        if not user:
            return response.redirect("/admin/login")

        u_role_ids = await role_repo.get_user_roles(user_id)
        all_roles = await role_repo.get_all_roles()
        user_roles = [r for r in all_roles if r.role_id in u_role_ids]

        content = Component(module_name="base", name="profile", context={
            "profile_user": user,
            "user_roles": user_roles,
            "is_sudo": session_user.get("is_sudo", False)
        })
        page = Page("Mon Profil", admin_layout(content))
        return await response.render_page(page)
