from core.routing import Request, Response, require_permission
from core.page_builder import Page, Component
from base.components import admin_layout

class AdminWebController:
    @staticmethod
    async def admin_dashboard(request: Request, response: Response):
        from base.repositories.user_repository import UserRepository
        from base.repositories.contact_repository import ContactRepository
        from base.repositories.branch_repository import BranchRepository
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

        license_category = str(settings.get("license_category", "free")).upper()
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
        from base.repositories.user_repository import UserRepository
        from base.repositories.role_repository import RoleRepository
        from base.repositories.branch_repository import BranchRepository

        user_repo = UserRepository(request.module)
        role_repo = RoleRepository(request.module)
        branch_repo = BranchRepository(request.module)
        
        users = await user_repo.get_all_users()
        roles = await role_repo.get_all_roles()
        branches = await branch_repo.get_all_branches()
        
        search_query = request.query.get("search") or ""
        role_filter = request.query.get("role") or ""
        branch_filter = request.query.get("branch") or ""
        type_filter = request.query.get("type") or ""
        status_filter = request.query.get("status") or ""
        
        user_roles_map = {}
        user_branches_map = {}
        user_default_branch_map = {}
        
        filtered_users = []
        for u in users:
            if search_query:
                q = search_query.lower()
                username_match = q in (u.username or "").lower()
                email_match = u.contact and q in (u.contact.email or "").lower()
                name_match = u.contact and (
                    q in (u.contact.first_name or "").lower() or 
                    q in (u.contact.last_name or "").lower() or 
                    q in (u.contact.company_name or "").lower()
                )
                if not (username_match or email_match or name_match):
                    continue
                    
            u_role_ids = await role_repo.get_user_roles(u.user_id)
            if role_filter and role_filter not in u_role_ids:
                continue
                
            u_branches = await branch_repo.get_user_branches(u.user_id)
            u_branch_ids = [ub.branch_id for ub in u_branches]
            if branch_filter and branch_filter not in u_branch_ids:
                continue
                
            if type_filter:
                is_human = type_filter == "person"
                if u.is_person != is_human:
                    continue
                    
            if status_filter:
                is_active_val = status_filter == "active"
                if u.is_active != is_active_val:
                    continue
                
            filtered_users.append(u)
            user_roles_map[u.user_id] = u_role_ids
            user_branches_map[u.user_id] = u_branch_ids
            user_default_branch_map[u.user_id] = next((ub.branch_id for ub in u_branches if ub.is_default), None)

        content = Component(module_name="base", name="admin_users", context={
            "users": filtered_users, 
            "roles": roles, 
            "branches": branches,
            "user_roles_map": user_roles_map,
            "user_branches_map": user_branches_map,
            "user_default_branch_map": user_default_branch_map,
            "search_query": search_query,
            "active_role": role_filter,
            "active_branch": branch_filter,
            "active_type": type_filter,
            "active_status": status_filter,
            "error": request.query.get("error")
        })
        page = Page("Gestion des utilisateurs", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.users:create")
    async def admin_add_user(request: Request, response: Response):
        from base.repositories.user_repository import UserRepository
        from base.repositories.role_repository import RoleRepository
        from core.utils.password import hash_password
        import uuid
        
        user_repo = UserRepository(request.module)
        role_repo = RoleRepository(request.module)
        
        if request.method == "POST":
            form = request.form
            username = form.get("username")
            password = form.get("password")
            is_person = form.get("is_person") == "true"
            role_ids = form.getlist("roles")
            is_sudo = form.get("is_sudo") == "true"
            
            if username and password:
                if is_sudo and not is_person:
                    err_msg = "Un super-administrateur doit être un utilisateur humain."
                    roles = await role_repo.get_all_roles()
                    content = Component(module_name="base", name="users/user_form", context={
                        "action": "Create", "roles": roles, "user": None, "error": err_msg
                    })
                    page = Page("Ajouter un utilisateur", admin_layout(content))
                    return await response.render_page(page)

                if is_sudo:
                    async with user_repo.get_session() as session:
                        from base.models.user_model import UserModel
                        from core.orm import select
                        from sqlalchemy import func
                        stmt = select(func.count(UserModel.user_id)).filter_by(is_sudo=True)
                        res = await session.execute(stmt)
                        count = res.scalar() or 0
                    if count >= 5:
                        err_msg = "La limite de 5 super-administrateurs a été atteinte."
                        roles = await role_repo.get_all_roles()
                        content = Component(module_name="base", name="users/user_form", context={
                            "action": "Create", "roles": roles, "user": None, "error": err_msg
                        })
                        page = Page("Ajouter un utilisateur", admin_layout(content))
                        return await response.render_page(page)

                user_id = str(uuid.uuid4())
                user_data = {
                    "user_id": user_id,
                    "username": username,
                    "password": hash_password(password),
                    "is_person": is_person,
                    "is_active": True,
                    "is_sudo": is_sudo,
                    "language_code": form.get("language_code") or "fr",
                    "timezone": form.get("timezone") or None
                }
                
                if is_person:
                    user_data["email"] = form.get("email")
                    user_data["first_name"] = form.get("first_name")
                    user_data["last_name"] = form.get("last_name")
                
                await user_repo.create_user(user_data)
                await role_repo.set_user_roles(user_id, role_ids)
                await request.app.init_rbac_cache()
                return response.redirect("/admin/base/users")
                
        roles = await role_repo.get_all_roles()
        content = Component(module_name="base", name="users/user_form", context={
            "action": "Create", "roles": roles, "user": None
        })
        page = Page("Ajouter un utilisateur", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.users:read")
    async def admin_sessions(request: Request, response: Response):
        content = Component(module_name="base", name="admin_sessions")
        page = Page("Sessions actives", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_regenerate_secret(request: Request, response: Response):
        import os
        from core.utils import join_paths, write_file, save_config
        
        new_secret_key = os.urandom(24).hex()
        new_jwt_secret = os.urandom(24).hex()
        
        save_config("secret_key", new_secret_key)
        save_config("jwt_secret_key", new_jwt_secret)

        secret_path = join_paths(request.app.config.PATH_DIR_CONFIG, "secret_key.txt")
        jwt_path = join_paths(request.app.config.PATH_DIR_CONFIG, "jwt_secret_key.txt")
        write_file(path_file=secret_path, content=new_secret_key)
        write_file(path_file=jwt_path, content=new_jwt_secret)
        
        request.app.config.secret_key = new_secret_key
        request.app.config.jwt_secret_key = new_jwt_secret
        request.app.server.app.secret_key = new_secret_key
        
        request.app.cache.delete("user_permissions")
        return response.redirect("/admin/login")

    @staticmethod
    @require_permission("base.users:read")
    async def admin_activity_logs(request: Request, response: Response):
        logs = [
            {"date": "2026-06-29 03:00:12", "level": "info", "user": "root", "action": "Connexion", "message": "Utilisateur root connecté avec succès"},
            {"date": "2026-06-29 03:02:45", "level": "info", "user": "root", "action": "Création Rôle", "message": "Création du rôle 'RH'"},
            {"date": "2026-06-29 03:05:10", "level": "warning", "user": "Système", "action": "Cache", "message": "Invalidation du cache RBAC suite à modification"},
        ]
        content = Component(module_name="base", name="admin_logs", context={"logs": logs})
        page = Page("Logs d'activité", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.users:update")
    async def admin_edit_user_roles(request: Request, response: Response):
        from base.repositories.role_repository import RoleRepository
        from base.repositories.branch_repository import BranchRepository
        
        user_id = request.query.get("user_id") or request.form.get("user_id")
        form = request.form
        role_ids = form.getlist("roles")
        branch_ids = form.getlist("branches")
        default_branch_id = form.get("default_branch")
        
        role_repo = RoleRepository(request.module)
        await role_repo.set_user_roles(user_id, role_ids)
        
        branch_repo = BranchRepository(request.module)
        await branch_repo.set_user_branches(user_id, branch_ids, default_branch_id)
        await request.app.init_rbac_cache()
        return response.redirect("/admin/base/users")

    @staticmethod
    @require_permission("base.roles:read")
    async def admin_roles(request: Request, response: Response):
        from base.repositories.role_repository import RoleRepository
        import uuid

        role_repo = RoleRepository(request.module)
        
        if request.method == "POST":
            user_raw = request.get_session("user_payload")
            import json
            user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
            if not user.get("is_sudo") and "base.roles:create" not in (request.app.cache.get("user_permissions") or {}).get(user.get("user_id"), []):
                return await response.abort(403, "Accès refusé.")

            form = request.form
            name = form.get("name")
            slug = form.get("slug")
            description = form.get("description")
            
            if name and slug:
                role_id = str(uuid.uuid4())
                await role_repo.create_role({
                    "role_id": role_id,
                    "name": name,
                    "slug": slug,
                    "description": description,
                    "created_by": user.get("user_id") if user else None
                })
                permission_ids = form.getlist("permissions")
                await role_repo.set_role_permissions(role_id, permission_ids)
                await request.app.init_rbac_cache()
                return response.redirect("/admin/base/users/roles")

        roles = await role_repo.get_all_roles()
        permissions = await role_repo.get_all_permissions()
        
        grouped_permissions = {}
        for p in permissions:
            if p.module_name not in grouped_permissions:
                grouped_permissions[p.module_name] = []
            grouped_permissions[p.module_name].append(p)

        content = Component(module_name="base", name="admin_roles", context={
            "roles": roles, "grouped_permissions": grouped_permissions
        })
        page = Page("Rôles et permissions", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.roles:update")
    async def admin_edit_role(request: Request, response: Response):
        from base.repositories.role_repository import RoleRepository
        
        role_id = request.query.get("role_id") or request.form.get("role_id")
        role_repo = RoleRepository(request.module)
        role = await role_repo.get_role_by_id(role_id)
        
        if not role:
            return await response.abort(404, "Rôle non trouvé")
            
        if request.method == "POST":
            form = request.form
            name = form.get("name")
            description = form.get("description")
            permission_ids = form.getlist("permissions")
            
            if name:
                await role_repo.update_role(role_id, {
                    "name": name,
                    "description": description
                })
                await role_repo.set_role_permissions(role_id, permission_ids)
                await request.app.init_rbac_cache()
                return response.redirect("/admin/base/users/roles")

        permissions = await role_repo.get_all_permissions()
        role_permission_ids = await role_repo.get_role_permissions(role_id)
        
        grouped_permissions = {}
        for p in permissions:
            if p.module_name not in grouped_permissions:
                grouped_permissions[p.module_name] = []
            grouped_permissions[p.module_name].append(p)

        content = Component(module_name="base", name="admin_edit_role", context={
            "role": role, 
            "grouped_permissions": grouped_permissions, 
            "role_permission_ids": role_permission_ids
        })
        page = Page("Modifier le rôle", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.roles:delete")
    async def admin_delete_role(request: Request, response: Response):
        from base.repositories.role_repository import RoleRepository
        role_id = request.query.get("role_id") or request.form.get("role_id")
        role_repo = RoleRepository(request.module)
        
        await role_repo.delete_role(role_id)
        await request.app.init_rbac_cache()
        return response.redirect("/admin/base/users/roles")

    @staticmethod
    @require_permission("base.users:read")
    async def admin_view_user(request: Request, response: Response):
        from base.repositories.user_repository import UserRepository
        from base.repositories.role_repository import RoleRepository
        from base.repositories.branch_repository import BranchRepository
        
        user_repo = UserRepository(request.module)
        role_repo = RoleRepository(request.module)
        branch_repo = BranchRepository(request.module)
        
        user_id = request.query.get("user_id")
        user = await user_repo.get_user_by_id(user_id)
        if not user:
            return await response.abort(404, "Utilisateur non trouvé")
            
        u_role_ids = await role_repo.get_user_roles(user_id)
        all_roles = await role_repo.get_all_roles()
        user_roles = [r for r in all_roles if r.role_id in u_role_ids]
        u_branches = await branch_repo.get_user_branches(user_id)
        
        content = Component(module_name="base", name="admin_view_user", context={
            "target_user": user,
            "user_roles": user_roles,
            "user_branches": u_branches
        })
        page = Page("Détails de l'utilisateur", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def profile(request: Request, response: Response):
        import json
        from base.repositories.user_repository import UserRepository
        from base.repositories.role_repository import RoleRepository
        from base.repositories.branch_repository import BranchRepository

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

    @staticmethod
    async def notifications(request: Request, response: Response):
        content = Component(module_name="base", name="admin_notifications")
        page = Page("Notifications", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def logs(request: Request, response: Response):
        content = Component(module_name="base", name="logs")
        page = Page("Journaux", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.users:delete")
    async def admin_delete_user(request: Request, response: Response):
        from base.repositories.user_repository import UserRepository
        
        user_repo = UserRepository(request.module)
        form = request.form
        user_id = form.get("user_id")
        
        if user_id:
            user = await user_repo.get_user_by_id(user_id)
            if user:
                if user.is_sudo:
                    return await response.abort(403, "Impossible de supprimer un utilisateur administrateur système.")
                if user.is_active:
                    import urllib.parse
                    err_msg = "L'utilisateur doit d'abord être désactivé avant de pouvoir être supprimé."
                    return response.redirect(f"/admin/base/users?error={urllib.parse.quote(err_msg)}")
                
                await user_repo.delete_user(user_id)
                await request.app.init_rbac_cache()
                
        return response.redirect("/admin/base/users")

    @staticmethod
    @require_permission("base.users:update")
    async def admin_toggle_user_status(request: Request, response: Response):
        from base.repositories.user_repository import UserRepository
        
        user_repo = UserRepository(request.module)
        form = request.form
        user_id = form.get("user_id")
        
        if user_id:
            user = await user_repo.get_user_by_id(user_id)
            if user:
                if user.is_sudo:
                    return await response.abort(403, "Impossible de modifier le statut de l'administrateur système.")
                
                new_status = not user.is_active
                await user_repo.update_user(user_id, {"is_active": new_status})
                await request.app.init_rbac_cache()
                
        return response.redirect("/admin/base/users")
