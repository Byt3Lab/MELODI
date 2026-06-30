import json
from quart import current_app

def check_user_permission(user: dict, permission: str, app=None) -> bool:
    """
    Vérifie si l'utilisateur donné a la permission spécifiée.
    Prend en charge le contournement par le super-utilisateur (is_sudo)
    et les wildcards (ex: 'base.users:*' autorise 'base.users:create').
    """
    if not user:
        return False
    if user.get("is_sudo"):
        return True

    if app is None:
        try:
            app = current_app
        except RuntimeError:
            return False

    if not app or not hasattr(app, "cache"):
        return False

    user_id = user.get("user_id")
    user_permissions_cache = app.cache.get("user_permissions") or {}
    user_perms = user_permissions_cache.get(user_id, [])

    if permission in user_perms:
        return True

    # Vérification du Wildcard (ex: base.users:* autorise base.users:create)
    parts = permission.split(":")
    if len(parts) == 2:
        wildcard = f"{parts[0]}:*"
        if wildcard in user_perms:
            return True

    return False
