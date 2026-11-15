from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.repositories.user_repository import UserRepository
from modules.melodi_contacts.repositories.contact_repository import ContactRepository
from base.repositories.role_repository import RoleRepository


class BaseEntitiesAPIController:
    """Contrôleur d'API RESTful pour l'alimentation des filtres universels de base."""

    @staticmethod
    @require_permission("base.users:read")
    async def get_users_api(request: Request, response: Response):
        repo = UserRepository(request.module)
        search = request.query.get("search")
        users = await repo.get_all_users()
        result = []
        for u in users:
            name = u.username or (f"{u.first_name or ''} {u.last_name or ''}".strip())
            email = u.email or (u.contact.email if u.contact else None)
            if search:
                s = search.lower()
                if s not in name.lower() and (not email or s not in email.lower()):
                    continue
            result.append({
                "id": u.user_id,
                "user_id": u.user_id,
                "username": u.username,
                "name": name,
                "email": email,
                "is_active": u.is_active,
                "is_person": u.is_person,
            })
        return response.send_json({"status": "success", "data": result})

    @staticmethod
    @require_permission("base.contacts:read")
    async def get_contacts_api(request: Request, response: Response):
        repo = ContactRepository(request.module)
        search = request.query.get("search")
        contacts = await repo.get_all_contacts()
        result = []
        for c in contacts:
            c_dict = c.to_dict() if hasattr(c, "to_dict") else {
                "id": c.contact_id if hasattr(c, "contact_id") else c.id,
                "first_name": getattr(c, "first_name", ""),
                "last_name": getattr(c, "last_name", ""),
                "company_name": getattr(c, "company_name", ""),
                "email": getattr(c, "email", ""),
                "phone": getattr(c, "phone", ""),
            }
            c_name = f"{c_dict.get('first_name', '')} {c_dict.get('last_name', '')}".strip() or c_dict.get("company_name") or c_dict.get("email") or "Inconnu"
            c_dict["name"] = c_name
            if search:
                s = search.lower()
                if s not in c_name.lower() and s not in (c_dict.get("email") or "").lower() and s not in (c_dict.get("company_name") or "").lower():
                    continue
            result.append(c_dict)
        return response.send_json({"status": "success", "data": result})

    @staticmethod
    @require_permission("base.roles:read")
    async def get_roles_api(request: Request, response: Response):
        from base.utils import resolve_entity_translation
        repo = RoleRepository(request.module)
        search = request.query.get("search")
        roles = await repo.get_all_roles()
        active_lang = request.get_session("lang") or getattr(request, "lang", None) or getattr(request.app.config, "LANG", "fr")
        result = []
        for r in roles:
            t_key = getattr(r, "title_key", None)
            d_key = getattr(r, "description_key", None)
            mod_name = getattr(r, "module_name", None)
            translated_name = resolve_entity_translation(request.app, t_key, default_text=r.name, module_name=mod_name, lang=active_lang)
            translated_desc = resolve_entity_translation(request.app, d_key, default_text=r.description or "", module_name=mod_name, lang=active_lang)

            r_dict = {
                "id": r.role_id,
                "role_id": r.role_id,
                "code": r.slug,
                "slug": r.slug,
                "name": translated_name,
                "raw_name": r.name,
                "title_key": t_key,
                "description": translated_desc,
                "description_key": d_key,
                "module_name": mod_name
            }
            if search:
                s = search.lower()
                if s not in r_dict["name"].lower() and s not in (r_dict.get("code") or "").lower():
                    continue
            result.append(r_dict)
        return response.send_json({"status": "success", "data": result})

    @staticmethod
    @require_permission("base.roles:read")
    async def get_permissions_api(request: Request, response: Response):
        from base.utils import resolve_entity_translation
        repo = RoleRepository(request.module)
        search = request.query.get("search")
        permissions = await repo.get_all_permissions()
        active_lang = request.get_session("lang") or getattr(request, "lang", None) or getattr(request.app.config, "LANG", "fr")
        result = []
        for p in permissions:
            t_key = getattr(p, "title_key", None)
            d_key = getattr(p, "description_key", None)
            fallback_title = getattr(p, "name", None) or p.description or f"{p.module_name}.{p.resource_name}:{p.action_name}"
            fallback_desc = p.description or ""
            translated_title = resolve_entity_translation(request.app, t_key, default_text=fallback_title, module_name=p.module_name, lang=active_lang)
            translated_desc = resolve_entity_translation(request.app, d_key, default_text=fallback_desc, module_name=p.module_name, lang=active_lang)

            p_dict = {
                "id": p.permission_id,
                "permission_id": p.permission_id,
                "code": p.permission_id if hasattr(p, "permission_id") else f"{p.module_name}.{p.resource_name}:{p.action_name}",
                "name": translated_title,
                "title_key": t_key,
                "description": translated_desc,
                "description_key": d_key,
                "module": p.module_name
            }
            if search:
                s = search.lower()
                if s not in p_dict["name"].lower() and s not in p_dict["code"].lower():
                    continue
            result.append(p_dict)
        return response.send_json({"status": "success", "data": result})
