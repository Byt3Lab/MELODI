import json
from core.routing import Request, Response

async def auth_required_middleware(request: Request, response: Response):
    user = request.get_session("user_payload")
    if not user:
        return response.redirect("/admin/login") 
    payload = json.loads(user)
    request.data_context["user_payload"] = payload
    return None

async def jwt_auth_middleware(request: Request, response: Response):
    # return response.render_json({"error": "Authentification requise via token JWT"}, status_code=401)

    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        user = request.get_session("user_payload")
        if user:
            request.data_context["user_payload"] = user
            return None
        return response.render_json({"error": "Authentification requise via token JWT"}, status_code=401)
        
    token = auth_header.split(" ")[1]
    from core.utils.jwt import JwtUtils
    payload = JwtUtils.decode(token)
    if not payload:
        return response.render_json({"error": "Token JWT invalide ou expiré"}, status_code=401)
        
    from base.repositories.user_repository import UserRepository
    module_for_repo = request.module
    if not module_for_repo and hasattr(request, "app") and request.app:
        module_for_repo = request.app.module_manager.get_module("base")
    user_repo = UserRepository(module_for_repo)
    user = await user_repo.get_user_by_id(payload.get("user_id"))
    if not user or not user.is_active:
        return response.render_json({"error": "Utilisateur introuvable ou inactif"}, status_code=401)
        
    user_payload = {
        "user_id": user.user_id,
        "username": user.username,
        "is_sudo": user.is_sudo,
        "role": "admin" if user.is_sudo else None
    }
    
    # Load user permissions for RBAC
    permissions_map = request.app.cache.get("user_permissions") or {}
    user_permissions = permissions_map.get(user.user_id, [])
    user_payload["permissions"] = user_permissions
    request.data_context["user_payload"] = user_payload
    
    return None
