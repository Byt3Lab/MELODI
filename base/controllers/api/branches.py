import json
import uuid
from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.repositories.branch_repository import BranchRepository
from base.repositories.setting_repository import SettingRepository
from base.repositories.contact_repository import ContactRepository


class BranchesAPIController:
    """
    Contrôleur API REST JSON pour la SPA Branches & Structure (/admin/branches).
    Conforme au standard API-First (§8.2) et Module-as-SPA (§8.6).
    """

    @staticmethod
    def _serialize_branch(branch, full: bool = True) -> dict:
        data = {
            "branch_id": branch.branch_id,
            "name": branch.name,
            "code": getattr(branch, "code", "") or "",
        }
        if not full:
            return data

        categories = [
            {"slug": c.slug, "name": c.name}
            for c in getattr(branch, "categories", [])
        ]
        types_list = [c.slug for c in getattr(branch, "categories", [])]

        data.update({
            "description": branch.description or "",
            "parent_branch_id": branch.parent_branch_id or "",
            "manager_contact_id": branch.manager_contact_id or "",
            "email": branch.email or "",
            "phone": branch.phone or "",
            "country": branch.country or "",
            "state": branch.state or "",
            "city": branch.city or "",
            "city_id": getattr(branch, "city_id", "") or "",
            "zone_id": getattr(branch, "zone_id", None),
            "zip_code": branch.zip_code or "",
            "street": branch.street or "",
            "street2": branch.street2 or "",
            "currency_code": getattr(branch, "currency_code", "XAF") or "XAF",
            "timezone": getattr(branch, "timezone", "Africa/Douala") or "Africa/Douala",
            "is_active": bool(getattr(branch, "is_active", True)),
            "categories": categories,
            "types_list": types_list,
            "created_at": branch.created_at.isoformat() if getattr(branch, "created_at", None) else None,
            "updated_at": branch.updated_at.isoformat() if getattr(branch, "updated_at", None) else None,
        })
        return data

    @staticmethod
    async def get_branches(request: Request, response: Response):
        """
        GET /api/base/branches
        Renvoie la liste des succursales avec support des filtres temps-réel.
        """
        try:
            module = getattr(request, 'module', None)
            if not module and hasattr(request, 'app') and request.app:
                module = request.app.module_manager.modules.get("base")

            repo = BranchRepository(module)
            query = request.query or {}

            # Si mode=select (compatibilité historique sélecteur navbar)
            if query.get("mode") == "select":
                all_branches = await repo.get_all_branches()
                user_raw = request.get_session("user_payload") if hasattr(request, 'get_session') else None
                user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})
                if user.get("is_sudo") or not user.get("branches"):
                    accessible = all_branches
                else:
                    user_bids = {b.get("id") or b.get("branch_id") for b in user.get("branches", [])}
                    accessible = [b for b in all_branches if b.branch_id in user_bids]
                    if not accessible:
                        accessible = all_branches

                data = [
                    {"branch_id": b.branch_id, "name": b.name, "code": getattr(b, "code", "") or ""}
                    for b in accessible if getattr(b, "is_active", True)
                ]
                return response.send_json({"success": True, "data": data})

            # Mode SPA avec filtres
            filters = {}
            if query.get("search"):
                filters["search"] = query.get("search").strip()
            if query.get("type"):
                filters["type"] = query.get("type").strip()
            if query.get("status"):
                filters["status"] = query.get("status").strip()
            if query.get("country"):
                filters["country_id"] = query.get("country").strip()
            if query.get("currency"):
                filters["currency"] = query.get("currency").strip()

            branches = await repo.get_all_branches(filters=filters if filters else None)
            serialized = [BranchesAPIController._serialize_branch(b, full=True) for b in branches]

            # Récupérer l'ID de l'agence principale (organisation)
            setting_repo = SettingRepository(module)
            org_branch_id = await setting_repo.get_setting("org_branch_id")

            return response.send_json({
                "success": True,
                "data": serialized,
                "total": len(serialized),
                "org_branch_id": org_branch_id
            })
        except Exception as e:
            import traceback
            traceback.print_exc()
            return response.send_json({"success": False, "error": str(e), "data": []}, status=500)

    @staticmethod
    async def get_branch_detail(request: Request, response: Response):
        """
        GET /api/base/branches/detail?branch_id=...
        Renvoie la fiche complète d'une succursale avec ses utilisateurs rattachés.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = BranchRepository(module)
            contact_repo = ContactRepository(module)
            branch_id = request.query.get("branch_id")
            if not branch_id:
                return response.send_json({"success": False, "error": "branch_id requis"}, status=400)

            branch = await repo.get_branch_by_id(branch_id)
            if not branch:
                return response.send_json({"success": False, "error": "Succursale introuvable"}, status=404)

            branch_data = BranchesAPIController._serialize_branch(branch, full=True)

            # Responsable
            manager_data = None
            if branch.manager_contact_id:
                manager = await contact_repo.get_contact_by_id(branch.manager_contact_id)
                if manager:
                    manager_data = {
                        "contact_id": manager.contact_id,
                        "name": manager.name,
                        "email": manager.email,
                        "phone": manager.phone
                    }
            branch_data["manager"] = manager_data

            # Utilisateurs rattachés
            users = await repo.get_branch_users(branch_id)
            branch_data["users"] = [
                {
                    "user_id": u.user_id,
                    "username": u.username,
                    "name": u.contact.name if u.contact else u.username,
                    "email": u.contact.email if u.contact else "",
                    "is_sudo": u.is_sudo
                }
                for u in users
            ]

            return response.send_json({"success": True, "data": branch_data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    async def get_types(request: Request, response: Response):
        """
        GET /api/base/branches/types
        Renvoie les types / catégories d'agences disponibles avec support i18n.
        """
        try:
            from base.utils import resolve_entity_translation
            module = getattr(request, 'module', None) or (request.app.module_manager.modules.get("base") if hasattr(request, "app") and request.app else None)
            app = getattr(request, 'app', None) or (module.app if module else None)
            active_lang = (request.get_session("lang") if hasattr(request, "get_session") else None) or getattr(request, "lang", None) or (getattr(app.config, "LANG", "fr") if app and hasattr(app, "config") else "fr")
            
            data = []
            seen_slugs = set()

            if app and hasattr(app, "db") and hasattr(app.db, "get_session"):
                try:
                    from base.models.branch_model import BranchCategoryModel
                    from core.orm import select
                    async with app.db.get_session() as session:
                        stmt = select(BranchCategoryModel).order_by(BranchCategoryModel.name)
                        res = await session.execute(stmt)
                        db_cats = res.scalars().all()
                        for cat in db_cats:
                            t_key = getattr(cat, "title_key", None)
                            d_key = getattr(cat, "description_key", None)
                            mod_name = getattr(cat, "module_name", None)
                            icon = getattr(cat, "icon", None) or cat.description
                            translated_name = resolve_entity_translation(app, t_key, default_text=cat.name, module_name=mod_name, lang=active_lang)
                            translated_desc = resolve_entity_translation(app, d_key, default_text=cat.description or "", module_name=mod_name, lang=active_lang)
                            data.append({
                                "slug": cat.slug,
                                "name": translated_name,
                                "raw_name": cat.name,
                                "title_key": t_key,
                                "description": translated_desc,
                                "description_key": d_key,
                                "icon": icon,
                                "module_name": mod_name
                            })
                            seen_slugs.add(cat.slug)
                except Exception:
                    pass

            if app and hasattr(app, "get_branch_types"):
                types = app.get_branch_types()
                for t in types:
                    if t.slug in seen_slugs:
                        continue
                    t_key = getattr(t, "title_key", None)
                    d_key = getattr(t, "description_key", None)
                    mod_name = getattr(t.module, "dirname", None) if getattr(t, "module", None) else None
                    icon = getattr(t, "icon", None)
                    translated_name = resolve_entity_translation(app, t_key, default_text=t.name, module_name=mod_name, lang=active_lang)
                    translated_desc = resolve_entity_translation(app, d_key, default_text=getattr(t, "description", "") or "", module_name=mod_name, lang=active_lang)
                    data.append({
                        "slug": t.slug,
                        "name": translated_name,
                        "raw_name": t.name,
                        "title_key": t_key,
                        "description": translated_desc,
                        "description_key": d_key,
                        "icon": icon,
                        "module_name": mod_name
                    })
                    seen_slugs.add(t.slug)

            return response.send_json({"success": True, "data": data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.branches:write")
    async def create_branch(request: Request, response: Response):
        """
        POST /api/base/branches
        Crée une nouvelle succursale.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = BranchRepository(module)
            body = request.json or {}

            name = (body.get("name") or "").strip()
            code = (body.get("code") or "").strip().upper()
            if not name or not code:
                return response.send_json({"success": False, "error": "Le nom et le code sont obligatoires"}, status=400)

            branch_id = body.get("branch_id") or str(uuid.uuid4())
            user_raw = request.get_session("user_payload") if hasattr(request, 'get_session') else None
            user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})

            data = {
                "branch_id": branch_id,
                "name": name,
                "code": code,
                "description": body.get("description") or None,
                "parent_branch_id": body.get("parent_branch_id") or None,
                "manager_contact_id": body.get("manager_contact_id") or None,
                "email": body.get("email") or None,
                "phone": body.get("phone") or None,
                "country": body.get("country") or None,
                "state": body.get("state") or None,
                "city": body.get("city") or None,
                "city_id": body.get("city_id") or None,
                "zip_code": body.get("zip_code") or None,
                "street": body.get("street") or None,
                "street2": body.get("street2") or None,
                "currency_code": body.get("currency_code") or "XAF",
                "timezone": body.get("timezone") or "Africa/Douala",
                "is_active": body.get("is_active", True),
                "created_by": user.get("user_id") if user else None,
            }
            selected_types = body.get("selected_types") or []

            created = await repo.create_branch(data, selected_types=selected_types)
            if created and hasattr(module.app, "event_bus") and module.app.event_bus:
                await module.app.event_bus.publish("base", "branch.created", {"branch_id": branch_id, "name": name})

            return response.send_json({
                "success": True,
                "message": "Agence créée avec succès",
                "data": BranchesAPIController._serialize_branch(created, full=True)
            }, status=201)
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.branches:write")
    async def update_branch(request: Request, response: Response):
        """
        PUT /api/base/branches
        Met à jour une succursale existante.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = BranchRepository(module)
            body = request.json or {}

            branch_id = body.get("branch_id")
            if not branch_id:
                return response.send_json({"success": False, "error": "branch_id requis"}, status=400)

            data = {}
            for field in [
                "name", "code", "description", "parent_branch_id", "manager_contact_id",
                "email", "phone", "country", "state", "city", "city_id", "zip_code",
                "street", "street2", "currency_code", "timezone", "is_active"
            ]:
                if field in body:
                    data[field] = body[field]

            selected_types = body.get("selected_types")
            updated = await repo.update_branch(branch_id, data, selected_types=selected_types)
            if not updated:
                return response.send_json({"success": False, "error": "Succursale introuvable"}, status=404)

            if hasattr(module.app, "event_bus") and module.app.event_bus:
                await module.app.event_bus.publish("base", "branch.updated", {"branch_id": branch_id})

            return response.send_json({
                "success": True,
                "message": "Agence mise à jour avec succès",
                "data": BranchesAPIController._serialize_branch(updated, full=True)
            })
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.branches:write")
    async def delete_branch(request: Request, response: Response):
        """
        DELETE /api/base/branches?branch_id=...
        Supprime une succursale avec exécution séquentielle du filtre de suppression.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = BranchRepository(module)
            setting_repo = SettingRepository(module)

            branch_id = request.query.get("branch_id") or (request.json or {}).get("branch_id")
            if not branch_id:
                return response.send_json({"success": False, "error": "branch_id requis"}, status=400)

            org_branch_id = await setting_repo.get_setting("org_branch_id")
            if branch_id == org_branch_id:
                return response.send_json({"success": False, "error": "Impossible de supprimer l'agence principale de l'organisation"}, status=400)

            branch = await repo.get_branch_by_id(branch_id)
            if not branch:
                return response.send_json({"success": False, "error": "Agence introuvable"}, status=404)

            # Filtre de suppression séquentiel conforme à AGENTS.md §3.1
            payload = {
                "entity": branch,
                "entity_id": branch_id,
                "allowed": True,
                "reason": None
            }
            if hasattr(module, "execute_filter"):
                payload = await module.execute_filter("branch.before_delete", payload)

            if not payload.get("allowed", True):
                return response.send_json({
                    "success": False,
                    "error": payload.get("reason", "Suppression refusée par un module dépendant.")
                }, status=400)

            success = await repo.delete_branch(branch_id)
            if success and hasattr(module.app, "event_bus") and module.app.event_bus:
                await module.app.event_bus.publish("base", "branch.deleted", {"branch_id": branch_id})

            return response.send_json({"success": True, "message": "Agence supprimée avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.branches:write")
    async def toggle_branch(request: Request, response: Response):
        """
        POST /api/base/branches/toggle
        Bascule le statut actif/inactif d'une agence.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = BranchRepository(module)
            setting_repo = SettingRepository(module)
            body = request.json or {}

            branch_id = body.get("branch_id")
            if not branch_id:
                return response.send_json({"success": False, "error": "branch_id requis"}, status=400)

            org_branch_id = await setting_repo.get_setting("org_branch_id")
            if branch_id == org_branch_id:
                return response.send_json({"success": False, "error": "Impossible de désactiver l'agence principale"}, status=400)

            branch = await repo.get_branch_by_id(branch_id)
            if not branch:
                return response.send_json({"success": False, "error": "Agence introuvable"}, status=404)

            new_status = not bool(branch.is_active)
            await repo.update_branch(branch_id, {"is_active": new_status})
            return response.send_json({"success": True, "is_active": new_status})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.branches:write")
    async def assign_user(request: Request, response: Response):
        """
        POST /api/base/branches/users
        Assigne un utilisateur à une succursale.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = BranchRepository(module)
            body = request.json or {}
            branch_id = body.get("branch_id")
            user_id = body.get("user_id")
            is_default = bool(body.get("is_default", False))

            if not branch_id or not user_id:
                return response.send_json({"success": False, "error": "branch_id et user_id requis"}, status=400)

            await repo.add_user_to_branch(user_id, branch_id, is_default=is_default)
            return response.send_json({"success": True, "message": "Utilisateur affecté avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.branches:write")
    async def remove_user(request: Request, response: Response):
        """
        DELETE /api/base/branches/users
        Détache un utilisateur d'une succursale.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = BranchRepository(module)
            body = request.json or {}
            branch_id = body.get("branch_id") or request.query.get("branch_id")
            user_id = body.get("user_id") or request.query.get("user_id")

            if not branch_id or not user_id:
                return response.send_json({"success": False, "error": "branch_id et user_id requis"}, status=400)

            await repo.remove_user_from_branch(user_id, branch_id)
            return response.send_json({"success": True, "message": "Utilisateur détaché avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    async def switch_branch(request: Request, response: Response):
        """
        POST /api/base/branches/switch
        Bascule l'agence active en session.
        """
        try:
            body = request.json or {}
            branch_id = body.get("branch_id")
            if not branch_id:
                return response.send_json({"success": False, "error": "branch_id requis"}, status=400)

            user_raw = request.get_session("user_payload") if hasattr(request, "get_session") else None
            user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})

            if user:
                user_branches = user.get("branches", [])
                is_authorized = user.get("is_sudo") or any(b.get("id") == branch_id or b.get("branch_id") == branch_id for b in user_branches)
                if branch_id == "all" and user.get("is_sudo"):
                    user["active_branch"] = "all"
                    response.set_session("user_payload", json.dumps(user))
                elif is_authorized:
                    user["active_branch"] = branch_id
                    response.set_session("user_payload", json.dumps(user))
                else:
                    return response.send_json({"success": False, "error": "Non autorisé pour cette agence"}, status=403)

            return response.send_json({"success": True, "active_branch": branch_id})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

