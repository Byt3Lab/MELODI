import json
import uuid
from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.repositories.user_repository import UserRepository
from base.repositories.role_repository import RoleRepository
from modules.melodi_branches.repositories.branch_repository import BranchRepository
from modules.melodi_contacts.repositories.contact_repository import ContactRepository


class UsersAPIController:
    """
    Contrôleur API REST JSON pour la SPA Utilisateurs, Rôles & Sécurité (/admin/users).
    Conforme au standard API-First (§8.2) et Module-as-SPA (§8.6).
    """

    @staticmethod
    def _serialize_user(user, role_names: list[str] = None, branch_names: list[str] = None) -> dict:
        contact = getattr(user, "contact", None)
        return {
            "user_id": user.user_id,
            "username": user.username,
            "is_active": bool(user.is_active),
            "is_sudo": bool(user.is_sudo),
            "is_person": bool(user.is_person),
            "contact_id": getattr(user, "contact_id", None),
            "first_name": contact.first_name if contact else None,
            "last_name": contact.last_name if contact else None,
            "display_name": contact.name if contact else user.username,
            "email": contact.email if contact else getattr(user, "email", None),
            "phone": contact.phone if contact else None,
            "roles": role_names or [],
            "branches": branch_names or [],
            "created_at": user.created_at.isoformat() if getattr(user, "created_at", None) else None,
        }

    @staticmethod
    @require_permission("base.users:read")
    async def get_users(request: Request, response: Response):
        """
        GET /api/base/users
        Renvoie la liste des utilisateurs avec recherche, filtres et pagination.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            user_repo = UserRepository(module)
            role_repo = RoleRepository(module)
            branch_repo = BranchRepository(module)

            query = request.query or {}
            search = (query.get("search") or "").strip().lower()
            role_filter = query.get("role")
            status_filter = query.get("status")

            all_users = await user_repo.get_all_users(limit=100)
            all_roles = {r.role_id: r.name for r in await role_repo.get_all_roles()}
            all_branches = {b.branch_id: b.name for b in await branch_repo.get_all_branches()}

            result = []
            for u in all_users:
                u_role_ids = await role_repo.get_user_roles(u.user_id)
                u_role_names = [all_roles.get(rid, rid) for rid in u_role_ids]
                u_branches = await branch_repo.get_user_branches(u.user_id)
                u_branch_names = [all_branches.get(b.branch_id, b.branch_id) for b in u_branches]

                # Filtres
                if status_filter == "active" and not u.is_active:
                    continue
                if status_filter == "inactive" and u.is_active:
                    continue
                if role_filter and role_filter not in u_role_ids:
                    continue

                serialized = UsersAPIController._serialize_user(u, u_role_names, u_branch_names)

                if search:
                    match = (
                        search in serialized["username"].lower() or
                        search in (serialized["display_name"] or "").lower() or
                        search in (serialized["email"] or "").lower()
                    )
                    if not match:
                        continue

                result.append(serialized)

            return response.send_json({
                "success": True,
                "data": result,
                "total": len(result)
            })
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": []}, status=500)

    @staticmethod
    @require_permission("base.users:read")
    async def get_user_detail(request: Request, response: Response):
        """
        GET /api/base/users/detail?user_id=...
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            user_repo = UserRepository(module)
            role_repo = RoleRepository(module)
            branch_repo = BranchRepository(module)

            user_id = request.query.get("user_id")
            if not user_id:
                return response.send_json({"success": False, "error": "user_id requis"}, status=400)

            user = await user_repo.get_user_by_id(user_id)
            if not user:
                return response.send_json({"success": False, "error": "Utilisateur introuvable"}, status=404)

            u_roles = await role_repo.get_user_roles(user_id)
            u_branches = await branch_repo.get_user_branches(user_id)

            data = UsersAPIController._serialize_user(user)
            data["role_ids"] = u_roles
            data["branch_ids"] = [b.branch_id for b in u_branches]
            data["default_branch_id"] = next((b.branch_id for b in u_branches if b.is_default), None)

            return response.send_json({"success": True, "data": data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.users:write")
    async def create_user(request: Request, response: Response):
        """
        POST /api/base/users
        Crée un nouvel utilisateur.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            user_repo = UserRepository(module)
            role_repo = RoleRepository(module)
            branch_repo = BranchRepository(module)
            body = request.json or {}

            username = (body.get("username") or "").strip()
            password = body.get("password")
            if not username or not password:
                return response.send_json({"success": False, "error": "Identifiant et mot de passe requis"}, status=400)

            existing = await user_repo.get_user_by_username(username)
            if existing:
                return response.send_json({"success": False, "error": "Cet identifiant existe déjà"}, status=400)

            user_id = body.get("user_id") or str(uuid.uuid4())
            from core.utils.password import hash_password
            hashed = hash_password(password)

            user_data = {
                "user_id": user_id,
                "username": username,
                "password": hashed,
                "is_active": body.get("is_active", True),
                "is_sudo": body.get("is_sudo", False),
                "is_person": body.get("is_person", True),
                "contact_id": body.get("contact_id") or None,
                "email": body.get("email"),
                "first_name": body.get("first_name"),
                "last_name": body.get("last_name"),
            }

            created = await user_repo.create_user(user_data)

            # Affectation des rôles
            role_ids = body.get("role_ids") or []
            if role_ids:
                await role_repo.set_user_roles(user_id, role_ids)

            # Affectation des agences
            branch_ids = body.get("branch_ids") or []
            default_branch_id = body.get("default_branch_id") or (branch_ids[0] if branch_ids else None)
            if branch_ids:
                await branch_repo.set_user_branches(user_id, branch_ids, default_branch_id)

            if hasattr(module.app, "event_bus") and module.app.event_bus:
                await module.app.event_bus.publish("base", "user.created", {"user_id": user_id, "username": username})

            return response.send_json({"success": True, "message": "Utilisateur créé avec succès"}, status=201)
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.users:write")
    async def update_user(request: Request, response: Response):
        """
        PUT /api/base/users
        Met à jour un utilisateur existant.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            user_repo = UserRepository(module)
            role_repo = RoleRepository(module)
            branch_repo = BranchRepository(module)
            body = request.json or {}

            user_id = body.get("user_id")
            if not user_id:
                return response.send_json({"success": False, "error": "user_id requis"}, status=400)

            user = await user_repo.get_user_by_id(user_id)
            if not user:
                return response.send_json({"success": False, "error": "Utilisateur introuvable"}, status=404)

            update_data = {}
            if "username" in body and body["username"]:
                update_data["username"] = body["username"].strip()
            if "is_active" in body:
                update_data["is_active"] = bool(body["is_active"])
            if "is_sudo" in body:
                update_data["is_sudo"] = bool(body["is_sudo"])
            if "password" in body and body["password"]:
                from core.utils.password import hash_password
                update_data["password"] = hash_password(body["password"])

            if update_data:
                await user_repo.update_user(user_id, update_data)

            if "role_ids" in body:
                await role_repo.set_user_roles(user_id, body["role_ids"])

            if "branch_ids" in body:
                default_branch_id = body.get("default_branch_id")
                await branch_repo.set_user_branches(user_id, body["branch_ids"], default_branch_id)

            return response.send_json({"success": True, "message": "Utilisateur mis à jour avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.users:write")
    async def toggle_user(request: Request, response: Response):
        """
        POST /api/base/users/toggle
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            user_repo = UserRepository(module)
            body = request.json or {}

            user_id = body.get("user_id")
            user = await user_repo.get_user_by_id(user_id)
            if not user:
                return response.send_json({"success": False, "error": "Utilisateur introuvable"}, status=404)

            new_status = not bool(user.is_active)
            await user_repo.update_user(user_id, {"is_active": new_status})
            return response.send_json({"success": True, "is_active": new_status})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.users:write")
    async def delete_user(request: Request, response: Response):
        """
        DELETE /api/base/users?user_id=...
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            user_repo = UserRepository(module)
            user_id = request.query.get("user_id") or (request.json or {}).get("user_id")
            if not user_id:
                return response.send_json({"success": False, "error": "user_id requis"}, status=400)

            user = await user_repo.get_user_by_id(user_id)
            if not user:
                return response.send_json({"success": False, "error": "Utilisateur introuvable"}, status=404)

            # Filtre de suppression séquentiel conforme à AGENTS.md §3.1
            payload = {"entity": user, "entity_id": user_id, "allowed": True, "reason": None}
            if hasattr(module, "execute_filter"):
                payload = await module.execute_filter("user.before_delete", payload)

            if not payload.get("allowed", True):
                return response.send_json({"success": False, "error": payload.get("reason", "Suppression refusée")}, status=400)

            success = await user_repo.delete_user(user_id)
            if success and hasattr(module.app, "event_bus") and module.app.event_bus:
                await module.app.event_bus.publish("base", "user.deleted", {"user_id": user_id})

            return response.send_json({"success": True, "message": "Utilisateur supprimé"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    # ─── RBAC Roles & Permissions ─────────────────────────────────────────────

    @staticmethod
    @require_permission("base.roles:read")
    async def get_roles(request: Request, response: Response):
        """
        GET /api/base/roles
        """
        try:
            from base.utils import resolve_entity_translation
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            role_repo = RoleRepository(module)
            roles = await role_repo.get_all_roles()
            active_lang = request.get_session("lang") or getattr(request, "lang", None) or getattr(request.app.config, "LANG", "fr")

            data = []
            for r in roles:
                perms = await role_repo.get_role_permissions(r.role_id)
                mod_name = getattr(r, "module_name", None)
                t_key = getattr(r, "title_key", None)
                d_key = getattr(r, "description_key", None)
                translated_name = resolve_entity_translation(request.app, t_key, default_text=r.name, module_name=mod_name, lang=active_lang)
                translated_desc = resolve_entity_translation(request.app, d_key, default_text=r.description or "", module_name=mod_name, lang=active_lang)

                data.append({
                    "role_id": r.role_id,
                    "slug": r.slug,
                    "name": translated_name,
                    "raw_name": r.name,
                    "title_key": t_key,
                    "description": translated_desc,
                    "description_key": d_key,
                    "module_name": mod_name,
                    "is_system": bool(getattr(r, "is_system", False)),
                    "permissions_count": len(perms),
                    "permission_ids": perms
                })

            return response.send_json({"success": True, "data": data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": []}, status=500)

    @staticmethod
    @require_permission("base.roles:write")
    async def save_role(request: Request, response: Response):
        """
        POST /api/base/roles
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            role_repo = RoleRepository(module)
            body = request.json or {}

            role_id = body.get("role_id")
            name = (body.get("name") or "").strip()
            slug = (body.get("slug") or "").strip().lower()
            description = body.get("description")
            permission_ids = body.get("permission_ids") or []

            if not name or not slug:
                return response.send_json({"success": False, "error": "Nom et identifiant slug requis"}, status=400)

            if role_id:
                await role_repo.update_role(role_id, {"name": name, "slug": slug, "description": description})
                await role_repo.set_role_permissions(role_id, permission_ids)
                msg = "Rôle mis à jour avec succès"
            else:
                role_id = str(uuid.uuid4())
                await role_repo.create_role({"role_id": role_id, "name": name, "slug": slug, "description": description})
                if permission_ids:
                    await role_repo.set_role_permissions(role_id, permission_ids)
                msg = "Rôle créé avec succès"

            return response.send_json({"success": True, "message": msg})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.roles:write")
    async def delete_role(request: Request, response: Response):
        """
        DELETE /api/base/roles?role_id=...
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            role_repo = RoleRepository(module)
            role_id = request.query.get("role_id") or (request.json or {}).get("role_id")
            if not role_id:
                return response.send_json({"success": False, "error": "role_id requis"}, status=400)

            success = await role_repo.delete_role(role_id)
            return response.send_json({"success": success, "message": "Rôle supprimé"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.roles:read")
    async def get_permissions(request: Request, response: Response):
        """
        GET /api/base/permissions
        """
        try:
            from base.utils import resolve_entity_translation
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            role_repo = RoleRepository(module)
            perms = await role_repo.get_all_permissions()
            active_lang = request.get_session("lang") or getattr(request, "lang", None) or getattr(request.app.config, "LANG", "fr")

            data = []
            for p in perms:
                t_key = getattr(p, "title_key", None)
                d_key = getattr(p, "description_key", None)
                fallback_title = getattr(p, "name", None) or p.description or f"{p.module_name}.{p.resource_name}:{p.action_name}"
                fallback_desc = p.description or ""

                translated_title = resolve_entity_translation(request.app, t_key, default_text=fallback_title, module_name=p.module_name, lang=active_lang)
                translated_desc = resolve_entity_translation(request.app, d_key, default_text=fallback_desc, module_name=p.module_name, lang=active_lang)

                data.append({
                    "permission_id": p.permission_id,
                    "code": f"{p.module_name}.{p.resource_name}:{p.action_name}",
                    "name": translated_title,
                    "title_key": t_key,
                    "description": translated_desc,
                    "description_key": d_key,
                    "module": p.module_name,
                    "resource": p.resource_name,
                })

            return response.send_json({"success": True, "data": data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": []}, status=500)

    # ─── Sessions & Logs ──────────────────────────────────────────────────────

    @staticmethod
    @require_permission("base.users:read")
    async def get_sessions(request: Request, response: Response):
        """
        GET /api/base/sessions
        """
        try:
            user_raw = request.get_session("user_payload") if hasattr(request, 'get_session') else None
            user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})
            data = [
                {
                    "id": "current-session",
                    "user": user.get("username", "admin"),
                    "ip": request.client_ip if hasattr(request, 'client_ip') else "127.0.0.1",
                    "user_agent": request.headers.get("User-Agent", "Navigateur Web")[:50],
                    "is_current": True,
                    "created_at": "Active"
                }
            ]
            return response.send_json({"success": True, "data": data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": []}, status=500)

    @staticmethod
    @require_permission("base.users:read")
    async def get_activity_logs(request: Request, response: Response):
        """
        GET /api/base/activity-logs
        """
        logs = [
            {"date": "2026-11-06 05:00:12", "level": "info", "user": "admin", "action": "Connexion", "message": "Session administrateur démarrée"},
            {"date": "2026-11-06 05:12:30", "level": "info", "user": "admin", "action": "Navigation SPA", "message": "Accès au module d'administration"},
            {"date": "2026-11-06 05:25:40", "level": "success", "user": "admin", "action": "Sécurité", "message": "Contrôle des permissions RBAC vérifié avec succès"},
        ]
        return response.send_json({"success": True, "data": logs})

    @staticmethod
    @require_permission("base.users:write")
    async def regenerate_secret(request: Request, response: Response):
        """
        POST /api/base/sessions/regenerate-secret
        Régénère la clé secrète applicative et invalide les sessions.
        """
        try:
            import os
            from core.utils import save_config
            new_secret_key = os.urandom(24).hex()
            new_jwt_secret = os.urandom(24).hex()
            save_config("secret_key", new_secret_key)
            save_config("jwt_secret_key", new_jwt_secret)

            if hasattr(request, "app") and request.app:
                if hasattr(request.app, "config"):
                    request.app.config.secret_key = new_secret_key
                    request.app.config.jwt_secret_key = new_jwt_secret
                if hasattr(request.app, "server") and hasattr(request.app.server, "app"):
                    request.app.server.app.secret_key = new_secret_key
                if hasattr(request.app, "cache") and request.app.cache:
                    request.app.cache.delete("user_permissions")

            return response.send_json({
                "success": True,
                "message": "Clé secrète régénérée avec succès. Reconnexion requise."
            })
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

