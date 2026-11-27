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


def require_entitlement(feature: str, module_name: str | None = None):
    """
    Décorateur pour vérifier qu'une organisation cliente a accès à une fonctionnalité commerciale.
    
    Contrairement à @require_permission (qui valide les permissions RBAC d'un utilisateur individuel),
    @require_entitlement interroge le ModuleEntitlementProvider enregistré par l'éditeur du module
    pour vérifier les droits commerciaux de l'organisation active.

    Règles :
    1. Si aucun ModuleEntitlementProvider n'est enregistré pour le module : accès autorisé (module gratuit).
    2. Si le module cible n'est pas spécifié, il est déduit du request.module.dirname.
    3. Si l'utilisateur est sudo (is_sudo), l'accès est autorisé.
    4. En cas de refus, retourne un statut 402 Payment Required (ou 403) avec un message clair.
    """
    def decorator(func):
        func.__required_entitlement__ = feature

        @wraps(func)
        async def wrapper(request: Request, response: Response, *args, **kwargs):
            # Déterminer le nom du module
            target_module = module_name
            if not target_module:
                if hasattr(request, "module") and request.module:
                    dirname = getattr(request.module, "dirname", None)
                    name = getattr(request.module, "name", None)
                    if isinstance(dirname, str) and dirname:
                        target_module = dirname
                    elif isinstance(name, str) and name:
                        target_module = name
                elif hasattr(request, "module_name") and isinstance(request.module_name, str):
                    target_module = request.module_name

            if not target_module:
                return await func(request, response, *args, **kwargs)

            # Vérifier si l'utilisateur est connecté et récupérer son payload
            user_raw = request.get_session("user_payload") or request.data_context.get("user_payload", None)
            user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})

            # Le Super-Administrateur peut contourner ou tester
            if user.get("is_sudo"):
                return await func(request, response, *args, **kwargs)

            # Récupérer l'organisation active
            headers = getattr(request, "headers", {}) or {}
            query = getattr(request, "query", {}) or {}
            data_context = getattr(request, "data_context", {}) or {}
            org_id = (
                (headers.get("X-Organization-Id") if hasattr(headers, "get") else None)
                or (query.get("org_id") if hasattr(query, "get") else None)
                or user.get("organization_id")
                or (data_context.get("active_organization_id") if hasattr(data_context, "get") else None)
                or "default"
            )

            # Vérifier auprès de l'EntitlementManager
            entitlement_mgr = getattr(request.app, "entitlement_manager", None)
            if entitlement_mgr:
                has_access = await entitlement_mgr.check_access(
                    module_name=target_module,
                    organization_id=str(org_id),
                    feature=feature,
                    context={"user": user, "request": request}
                )
                if not has_access:
                    error_msg = f"Fonctionnalité '{feature}' non incluse dans votre formule active pour le module '{target_module}'."
                    if request.type_request == "api":
                        return response.send_json({
                            "error": error_msg,
                            "code": "ENTITLEMENT_REQUIRED",
                            "module": target_module,
                            "feature": feature
                        }, status=402)
                    else:
                        return await response.send_response(f"<h1>Accès restreint</h1><p>{error_msg}</p>", status_code=402)

            return await func(request, response, *args, **kwargs)

        wrapper.__required_entitlement__ = feature
        return wrapper
    return decorator

