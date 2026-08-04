from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.repositories.user_repository import UserRepository
from base.repositories.contact_repository import ContactRepository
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
        repo = RoleRepository(request.module)
        search = request.query.get("search")
        roles = await repo.get_all_roles()
        result = []
        for r in roles:
            r_dict = r.to_dict() if hasattr(r, "to_dict") else {
                "id": r.role_id,
                "role_id": r.role_id,
                "code": r.slug,
                "slug": r.slug,
                "name": r.name,
                "description": r.description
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
        repo = RoleRepository(request.module)
        search = request.query.get("search")
        permissions = await repo.get_all_permissions()
        result = []
        for p in permissions:
            p_dict = p.to_dict() if hasattr(p, "to_dict") else {
                "id": p.permission_id,
                "permission_id": p.permission_id,
                "code": p.permission_key if hasattr(p, "permission_key") else f"{p.module_name}.{p.resource_name}:{p.action_name}",
                "name": f"{p.module_name}.{p.resource_name}:{p.action_name}",
                "module": p.module_name
            }
            if search:
                s = search.lower()
                if s not in p_dict["name"].lower() and s not in p_dict["code"].lower():
                    continue
            result.append(p_dict)
        return response.send_json({"status": "success", "data": result})
