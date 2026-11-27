"""
Helper de résolution de traduction pour les entités système (permissions, rôles, agences).
Permet de traduire dynamiquement les clés d'entités selon la langue courante de la requête
ou du contexte utilisateur en consultant en priorité le module propriétaire puis le module base.
"""
from typing import Any

def resolve_entity_translation(
    app: Any,
    key: str | None,
    default_text: str | None = None,
    module_name: str | None = None,
    lang: str | None = None
) -> str:
    """
    Résout la traduction d'une clé d'entité :
    1. Si key est vide ou None, renvoie default_text ou ""
    2. Si module_name est fourni et existe dans app.module_manager.modules, tente module.t(key, lang=lang)
    3. Si non résolu, tente la traduction globale/base via core.utils.translation.t
    4. Repli final sur default_text si non vide, sinon sur key.
    """
    if not key or not str(key).strip():
        return default_text or ""

    clean_key = str(key).strip()
    fallback_val = default_text if default_text is not None and default_text != "" else clean_key

    # 1. Tenter la traduction via le module propriétaire
    if app and hasattr(app, "module_manager") and module_name:
        owner_mod = app.module_manager.modules.get(module_name)
        if owner_mod and hasattr(owner_mod, "t"):
            try:
                translated = owner_mod.t(clean_key, default=None, lang=lang)
                if translated and translated != clean_key:
                    return translated
            except Exception:
                pass

    # 2. Tenter la traduction via le module base
    if app and hasattr(app, "module_manager"):
        base_mod = app.module_manager.modules.get("base")
        if base_mod and hasattr(base_mod, "t"):
            try:
                translated = base_mod.t(clean_key, default=None, lang=lang)
                if translated and translated != clean_key:
                    return translated
            except Exception:
                pass

    # 3. Tenter le helper global
    try:
        from core.utils.translation import t
        translated = t(clean_key, default=None, lang=lang)
        if translated and translated != clean_key:
            return translated
    except Exception:
        pass

    return fallback_val
