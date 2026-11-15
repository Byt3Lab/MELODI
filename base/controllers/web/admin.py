from core.routing import Request, Response, require_permission
from core.page_builder import Page, Component
from base.components import admin_layout


class AdminWebController:
    """
    Contrôleur Web principal d'administration du module Base.
    Conforme aux standards AGENTS.md §8.2 (API-First) & §8.6 (Module-as-SPA).
    """

    @staticmethod
    async def admin_dashboard(request: Request, response: Response):
        from base.repositories.user_repository import UserRepository
        from modules.melodi_contacts.repositories.contact_repository import ContactRepository
        from modules.melodi_branches.repositories.branch_repository import BranchRepository
        from base.repositories.setting_repository import SettingRepository

        base_mod = request.app.module_manager.get_module("base")
        user_repo = UserRepository(base_mod or request.module)
        contact_repo = ContactRepository(base_mod or request.module)
        branch_repo = BranchRepository(base_mod or request.module)
        setting_repo = SettingRepository(base_mod or request.module)

        try:
            users = await user_repo.get_all_users()
            contacts = await contact_repo.get_all_contacts()
            branches = await branch_repo.get_all_branches()
            settings = await setting_repo.get_all_settings()
        except Exception:
            users, contacts, branches, settings = [], [], [], {}

        users_count = len(users)
        sudo_users_count = sum(1 for u in users if getattr(u, "is_sudo", False))
        contacts_count = len(contacts)
        branches_count = len(branches)

        clients_count = sum(1 for c in contacts if hasattr(c, "categories") and any(getattr(cat, "slug", "") == 'client' for cat in c.categories))
        fournisseurs_count = sum(1 for c in contacts if hasattr(c, "categories") and any(getattr(cat, "slug", "") == 'fournisseur' for cat in c.categories))
        prospects_count = sum(1 for c in contacts if hasattr(c, "categories") and any(getattr(cat, "slug", "") == 'prospect' for cat in c.categories))

        loaded_modules = list(request.app.module_manager.modules.keys())
        modules_count = len(loaded_modules)

        sidecar_enabled = str(getattr(request.app.config, "SIDECAR_ENABLED", "true")).lower() not in ["false", "0", "off", "disabled"]
        websocket_mode = getattr(request.app.config, "WEBSOCKET_MODE", "native")
        storage_type = getattr(request.app.config, "TYPE_STORAGE", "local")
        cache_mode = getattr(request.app.config, "MODE_CACHE", "local")
        currency = getattr(request.app.config, "CURRENCY", "XAF")

        system_edition = str(settings.get("system_edition") or getattr(request.app.config, "EDITION", "COMMUNITY")).upper()
        license_category = str(settings.get("license_category") or system_edition).upper()
        license_status = settings.get("license_status", "active")

        stats = {
            "users_count": users_count,
            "sudo_users_count": sudo_users_count,
            "contacts_count": contacts_count,
            "branches_count": branches_count,
            "modules_count": modules_count,
            "clients_count": clients_count,
            "fournisseurs_count": fournisseurs_count,
            "prospects_count": prospects_count,
            "sidecar_enabled": sidecar_enabled,
            "websocket_mode": websocket_mode,
            "storage_type": storage_type,
            "cache_mode": cache_mode,
            "currency": currency,
            "system_edition": system_edition,
            "license_category": license_category,
            "license_status": license_status,
            "org_name": request.app.default_global_template_context.get("org_name", "MELODI ERP")
        }

        content = Component(module_name="base", name="admin_dashboard", context={
            "stats": stats
        })
        page = Page("Tableau de Bord Admin", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def base_dashboard(request: Request, response: Response):
        content = Component(module_name="base", name="base_dashboard")
        page = Page("Tableau de bord de base", admin_layout(content))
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
        from modules.melodi_branches.repositories.branch_repository import BranchRepository

        user_raw = request.get_session("user_payload")
        if not user_raw:
            return response.redirect("/admin/login")
        session_user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
        user_id = session_user.get("user_id")

        user_repo = UserRepository(request.module)
        role_repo = RoleRepository(request.module)
        branch_repo = BranchRepository(request.module)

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
        u_branches = await branch_repo.get_user_branches(user_id)

        content = Component(module_name="base", name="profile", context={
            "profile_user": user,
            "user_roles": user_roles,
            "user_branches": u_branches,
            "is_sudo": session_user.get("is_sudo", False)
        })
        page = Page("Mon Profil", admin_layout(content))
        return await response.render_page(page)
