from __future__ import annotations

import json
from typing import Any, Optional

from core.routing import Request, Response
from base.services.spotlight_registry import SpotlightRegistry


def _resolve_request_user(request: Request) -> Optional[dict]:
    """Récupère l'utilisateur authentifié (JWT data_context ou session Quart)."""
    data_ctx = getattr(request, "data_context", None)
    if isinstance(data_ctx, dict) and data_ctx.get("user_payload"):
        raw = data_ctx.get("user_payload")
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str):
            try:
                return json.loads(raw)
            except (ValueError, TypeError):
                pass

    try:
        from quart import session
        raw = session.get("user_payload")
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str):
            return json.loads(raw)
    except Exception:
        pass

    return None


def _resolve_request_lang(request: Request, user: Optional[dict]) -> str:
    """Détecte la langue active (query ?lang, session Quart, profil utilisateur, cookie, ou 'fr')."""
    params = getattr(request, "query", None) or getattr(request, "query_params", None) or {}
    if isinstance(params, dict) or hasattr(params, "get"):
        q_lang = params.get("lang")
        if q_lang:
            return str(q_lang).strip().lower()

    try:
        from quart import session
        s_lang = session.get("lang") or session.get("language")
        if s_lang:
            return str(s_lang).strip().lower()
    except Exception:
        pass

    if isinstance(user, dict):
        u_lang = user.get("language_code") or user.get("lang")
        if u_lang:
            return str(u_lang).strip().lower()

    cookies = getattr(request, "cookies", None)
    if cookies and hasattr(cookies, "get"):
        c_lang = cookies.get("lang") or cookies.get("melodi_lang")
        if c_lang:
            return str(c_lang).strip().lower()

    return "fr"


class SpotlightAPIController:
    """
    Contrôleur API REST JSON pour MELODI Spotlight (style GitHub Command Palette).
    - GET /api/base/spotlight/catalog : commandes statiques & providers autorisés (RBAC)
    - GET /api/base/spotlight/query   : résultats dynamiques des providers enregistrés
    """

    @staticmethod
    async def get_catalog(request: Request, response: Response):
        user = _resolve_request_user(request)
        if not user:
            return response.send_json({"success": False, "error": "Authentification requise"}, status=401)

        try:
            app = getattr(request, "app", None)
            lang = _resolve_request_lang(request, user)
            registry = SpotlightRegistry.get_instance(app)
            catalog = registry.get_catalog_for_user(user, lang=lang)
            return response.send_json({
                "success": True,
                "lang": lang,
                "commands": catalog["commands"],
                "providers": catalog["providers"],
            })
        except Exception as exc:
            return response.send_json({"success": False, "error": str(exc), "commands": [], "providers": []}, status=500)

    @staticmethod
    async def query(request: Request, response: Response):
        user = _resolve_request_user(request)
        if not user:
            return response.send_json({"success": False, "error": "Authentification requise"}, status=401)

        try:
            app = getattr(request, "app", None)
            lang = _resolve_request_lang(request, user)
            registry = SpotlightRegistry.get_instance(app)
            params: dict[str, Any] = (
                getattr(request, "query", None)
                or getattr(request, "query_params", None)
                or getattr(request, "args", None)
                or {}
            )
            q = str(params.get("q", "") or "")
            target = str(params.get("target", "") or "")
            path = str(params.get("path", "") or "")

            result = await registry.query_providers(
                query=q,
                target=target,
                user=user,
                context={"path": path},
                lang=lang,
            )
            return response.send_json({
                "success": True,
                "items": result["items"],
                "took_ms": result["took_ms"],
                "cached": result.get("cached", False),
            })
        except Exception as exc:
            return response.send_json({"success": False, "error": str(exc), "items": []}, status=500)
