from core.routing.request import Request
from core.routing.response import Response
from core.routing import Request, Response, require_permission

class AdminWebController:
    @staticmethod
    async def admin_dashboard(request: Request, response: Response):
        return await response.render_template("admin_dashboard")

    @staticmethod
    async def base_dashboard(request: Request, response: Response):
        return await response.render_template("base_dashboard")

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
        
        # Associer à chaque utilisateur la liste des IDs de ses rôles et agences
        user_roles_map = {}
        user_branches_map = {}
        user_default_branch_map = {}
        for u in users:
            u_role_ids = await role_repo.get_user_roles(u.user_id)
            user_roles_map[u.user_id] = u_role_ids
            
            u_branches = await branch_repo.get_user_branches(u.user_id)
            user_branches_map[u.user_id] = [ub.branch_id for ub in u_branches]
            user_default_branch_map[u.user_id] = next((ub.branch_id for ub in u_branches if ub.is_default), None)

        return await response.render_template(
            "admin_users", 
            users=users, 
            roles=roles, 
            branches=branches, 
            user_roles_map=user_roles_map,
            user_branches_map=user_branches_map,
            user_default_branch_map=user_default_branch_map
        )

    @staticmethod
    @require_permission("base.users:create")
    async def admin_add_user(request: Request, response: Response):
        from base.repositories.user_repository import UserRepository
        from base.repositories.role_repository import RoleRepository
        from core.utils.password import hash_password
        from quart import request as quart_req
        import uuid
        
        user_repo = UserRepository(request.module)
        role_repo = RoleRepository(request.module)
        
        if quart_req.method == "POST":
            form = await quart_req.form
            username = form.get("username")
            password = form.get("password")
            is_person = form.get("is_person") == "true"
            role_ids = form.getlist("roles")
            
            if username and password:
                user_id = str(uuid.uuid4())
                user_data = {
                    "user_id": user_id,
                    "username": username,
                    "password": hash_password(password),
                    "is_person": is_person,
                    "is_active": True,
                    "is_sudo": False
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
        return await response.render_template("users/user_form", action="Create", roles=roles, user=None)

    @staticmethod
    @require_permission("base.users:read")
    async def admin_sessions(request: Request, response: Response):
        return await response.render_template("admin_sessions")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_regenerate_secret(request: Request, response: Response):
        import os
        from core.utils import join_paths, write_file
        
        # 1. Générer de nouvelles clés
        new_secret_key = os.urandom(24).hex()
        new_jwt_secret = os.urandom(24).hex()
        
        # 2. Sauvegarder dans la configuration
        secret_path = join_paths(request.app.config.PATH_DIR_CONFIG, "secret_key.txt")
        jwt_path = join_paths(request.app.config.PATH_DIR_CONFIG, "jwt_secret_key.txt")
        
        write_file(path_file=secret_path, content=new_secret_key)
        write_file(path_file=jwt_path, content=new_jwt_secret)
        
        # 3. Mettre à jour en mémoire
        request.app.config.secret_key = new_secret_key
        request.app.config.jwt_secret_key = new_jwt_secret
        
        # 4. Appliquer immédiatement au serveur (déconnecte tout le monde)
        request.app.server.app.secret_key = new_secret_key
        
        # Invalider le cache utilisateur pour forcer la reconnexion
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
        return await response.render_template("admin_logs", logs=logs)

    @staticmethod
    @require_permission("base.users:update")
    async def admin_edit_user_roles(request: Request, response: Response):
        from base.repositories.role_repository import RoleRepository
        from base.repositories.branch_repository import BranchRepository
        from quart import request as quart_req
        
        user_id = request.query.get("user_id") or request.form.get("user_id")
        form = await quart_req.form
        role_ids = form.getlist("roles")
        branch_ids = form.getlist("branches")
        default_branch_id = form.get("default_branch")
        
        role_repo = RoleRepository(request.module)
        await role_repo.set_user_roles(user_id, role_ids)
        
        branch_repo = BranchRepository(request.module)
        await branch_repo.set_user_branches(user_id, branch_ids, default_branch_id)
        
        # Invalider et régénérer le cache RBAC
        await request.app.init_rbac_cache()
        
        return response.redirect("/admin/base/users")

    @staticmethod
    @require_permission("base.roles:read")
    async def admin_roles(request: Request, response: Response):
        from base.repositories.role_repository import RoleRepository
        import uuid
        from quart import request as quart_req

        role_repo = RoleRepository(request.module)
        
        if quart_req.method == "POST":
            # Sécurité supplémentaire pour l'écriture
            user_raw = request.get_session("user_payload")
            import json
            user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
            if not user.get("is_sudo") and "base.roles:create" not in (request.app.cache.get("user_permissions") or {}).get(user.get("user_id"), []):
                return await response.abort(403, "Accès refusé.")

            form = await quart_req.form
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
                # Associer les permissions sélectionnées lors de la création
                permission_ids = form.getlist("permissions")
                await role_repo.set_role_permissions(role_id, permission_ids)
                
                await request.app.init_rbac_cache()
                return response.redirect("/admin/base/users/roles")

        roles = await role_repo.get_all_roles()
        permissions = await role_repo.get_all_permissions()
        
        # Grouper les permissions par module
        grouped_permissions = {}
        for p in permissions:
            if p.module_name not in grouped_permissions:
                grouped_permissions[p.module_name] = []
            grouped_permissions[p.module_name].append(p)

        return await response.render_template("admin_roles", roles=roles, grouped_permissions=grouped_permissions)

    @staticmethod
    @require_permission("base.roles:update")
    async def admin_edit_role(request: Request, response: Response):
        from base.repositories.role_repository import RoleRepository
        from quart import request as quart_req
        
        role_id = request.query.get("role_id") or request.form.get("role_id")
        role_repo = RoleRepository(request.module)
        role = await role_repo.get_role_by_id(role_id)
        
        if not role:
            return await response.abort(404, "Rôle non trouvé")
            
        if quart_req.method == "POST":
            form = await quart_req.form
            name = form.get("name")
            description = form.get("description")
            permission_ids = form.getlist("permissions")
            
            if name:
                await role_repo.update_role(role_id, {
                    "name": name,
                    "description": description
                })
                await role_repo.set_role_permissions(role_id, permission_ids)
                
                # Invalider et régénérer le cache RBAC
                await request.app.init_rbac_cache()
                return response.redirect("/admin/base/users/roles")

        permissions = await role_repo.get_all_permissions()
        role_permission_ids = await role_repo.get_role_permissions(role_id)
        
        # Grouper les permissions par module
        grouped_permissions = {}
        for p in permissions:
            if p.module_name not in grouped_permissions:
                grouped_permissions[p.module_name] = []
            grouped_permissions[p.module_name].append(p)

        return await response.render_template("admin_edit_role", role=role, grouped_permissions=grouped_permissions, role_permission_ids=role_permission_ids)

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
    async def profile(request: Request, response: Response):
        return await response.render_template("profile")

    @staticmethod
    async def notifications(request: Request, response: Response):
        return await response.render_template("admin_notifications")

    @staticmethod
    async def logs(request: Request, response: Response):
        return await response.render_template("logs")
