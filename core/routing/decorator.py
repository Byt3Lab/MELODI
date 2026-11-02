from functools import wraps
import json
from core.routing import Request, Response


def require_permission(permission: str):
    """
    Décorateur pour sécuriser les routes en vérifiant les permissions de l'utilisateur.
    Supporte les permissions exactes et les wildcards (ex: 'base.users:*').
    """
    def decorator(func):
        func.__required_permission__ = permission

        @wraps(func)
        async def wrapper(request:Request, response:Response, *args, **kwargs):
            # 1. Vérifier si l'utilisateur est connecté et récupérer son payload
            user_raw = request.get_session("user_payload") or request.data_context.get("user_payload", None)
       
            if not user_raw:
                if request.type_request == "api":
                    return response.send_json({"error": "Utilisateur non authentifié."}), 401
                else:
                    return response.redirect("/admin/login")

            user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw

            # 2. Le Super-Administrateur (is_sudo) contourne toutes les vérifications
            if user.get("is_sudo"):
                return await func(request, response, *args, **kwargs)

            # 3. Récupérer les permissions de l'utilisateur depuis le cache global
            user_id = user.get("user_id")
            user_permissions_cache = request.app.cache.get("user_permissions") or {}
            user_perms = user_permissions_cache.get(user_id, [])

            # 4. Vérification de la permission exacte ou avec wildcard
            has_permission = False
            if permission in user_perms:
                has_permission = True
            else:
                # Vérification du Wildcard (ex: base.users:* autorise base.users:create)
                parts = permission.split(":")
                if len(parts) == 2:
                    wildcard = f"{parts[0]}:*"
                    if wildcard in user_perms:
                        has_permission = True

            if not has_permission:
                # Renvoyer une réponse d'erreur 403 Forbidden
                if request.type_request == "web":
                    return await response.send_response(" <h1>Accès refusé : vous n'avez pas la permission requise.</h1> "), 403
                else:
                    return response.send_json({"error": "Accès refusé : vous n'avez pas la permission requise."}), 403

            return await func(request, response, *args, **kwargs)

        wrapper.__required_permission__ = permission
        return wrapper
    return decorator
