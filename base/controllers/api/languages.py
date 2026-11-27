from core.routing import Request, Response
from base.services.language_service import LanguageService
from base.services.hub_client_service import HubClientService


class LanguagesAPIController:
    """
    API pour la gestion et l'installation des langues de MELODI.
    """

    @staticmethod
    async def list_languages_api(request: Request, response: Response):
        lang_service = LanguageService(request.module)
        modules_data = lang_service.get_installed_languages_by_module()
        app_obj = getattr(request, "app", None)
        default_lang = "fr"
        if app_obj and getattr(app_obj, "config", None):
            default_lang = (getattr(app_obj.config, "LANG", None) or "fr").strip().lower()
        session_obj = getattr(request, "session", None)
        current_lang = default_lang
        if session_obj and hasattr(session_obj, "get") and session_obj.get("lang"):
            current_lang = str(session_obj.get("lang")).strip().lower()
        return response.render_json({
            "success": True,
            "modules": modules_data,
            "default_lang": default_lang,
            "current_lang": current_lang
        }, status_code=200)

    @staticmethod
    async def search_hub_languages_api(request: Request, response: Response):
        """Recherche les packs de langues disponibles sur le Hub pour un module."""
        query_obj = getattr(request, "query", None) or {}
        module_slug = (query_obj.get("module") or "").strip() or None
        lang_code = (query_obj.get("lang") or "").strip() or None

        hub_service = HubClientService(request.module)
        result = await hub_service.search_languages_catalog(
            module_slug=module_slug,
            lang_code=lang_code
        )
        return response.render_json({
            "success": result.get("status") == "success",
            "status": result.get("status"),
            "hub_url": result.get("hub_url"),
            "languages": result.get("languages", []),
            "error": result.get("error")
        }, status_code=200)

    @staticmethod
    async def upload_language_zip_api(request: Request, response: Response):
        """Installation manuelle via upload d'archive ZIP."""
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "L'installation de pack de langue")

        files = request.files
        file_storage = files.get("file")
        form = request.form
        target_module = form.get("module") if form else None
        force = form.get("force", "false").lower() == "true" if form else False

        if not file_storage:
            return response.render_json({"error": "Aucun fichier d'archive ZIP fourni."}, status_code=400)

        lang_service = LanguageService(request.module)
        success, message, metadata = await lang_service.install_language_zip(
            file_storage,
            target_module=target_module,
            options={"force": force}
        )

        if success:
            return response.render_json({
                "status": "success",
                "message": message,
                "metadata": metadata
            }, status_code=200)
        return response.render_json({
            "status": "error",
            "error": message,
            "metadata": metadata
        }, status_code=400)

    @staticmethod
    async def install_from_hub_api(request: Request, response: Response):
        """Télécharge et installe une langue directement depuis le Hub."""
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "L'installation de langue depuis le Hub")

        body = request.json or {}
        download_url = body.get("download_url")
        target_module = body.get("module")
        signature_hash = body.get("signature_hash")

        if not download_url or not target_module:
            return response.render_json({"error": "download_url et module sont obligatoires."}, status_code=400)

        hub_service = HubClientService(request.module)
        success, message = await hub_service.download_and_install_language(
            download_url=download_url,
            target_module=target_module,
            signature_hash=signature_hash
        )

        if success:
            return response.render_json({"status": "success", "message": message}, status_code=200)
        return response.render_json({"status": "error", "error": message}, status_code=400)

    @staticmethod
    async def delete_language_api(request: Request, response: Response):
        """Supprime une langue d'un module."""
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "La suppression d'un pack de langue")

        body = request.json or {}
        module_name = body.get("module") or request.query.get("module")
        lang_code = body.get("code") or request.query.get("code")

        if not module_name or not lang_code:
            return response.render_json({"error": "Paramètres module et code requis."}, status_code=400)

        lang_service = LanguageService(request.module)
        success, message = lang_service.delete_language(module_name, lang_code)

        if success:
            return response.render_json({"status": "success", "message": message}, status_code=200)
        return response.render_json({"status": "error", "error": message}, status_code=400)

    @staticmethod
    async def get_languages_api(request: Request, response: Response):
        """
        Retourne la liste des langues disponibles et la langue active pour les clients (web, mobile, etc.).
        """
        lang_service = LanguageService(request.module)
        available = lang_service.get_available_languages_list()

        # Déterminer la langue active
        current_lang = None
        session_obj = getattr(request, "session", None)
        headers_obj = getattr(request, "headers", None)
        query_obj = getattr(request, "query", None)

        if query_obj and isinstance(query_obj, dict) and query_obj.get("lang"):
            val = query_obj.get("lang")
            if isinstance(val, str):
                current_lang = val.strip().lower()
        elif session_obj and hasattr(session_obj, "get") and session_obj.get("lang"):
            val = session_obj.get("lang")
            if isinstance(val, str):
                current_lang = val.strip().lower()
        elif headers_obj and hasattr(headers_obj, "get") and headers_obj.get("Accept-Language"):
            val = headers_obj.get("Accept-Language")
            if isinstance(val, str):
                current_lang = val.split(",")[0].split("-")[0].strip().lower()

        default_lang = "fr"
        app_obj = getattr(request, "app", None)
        if app_obj and getattr(app_obj, "config", None):
            cfg_lang = getattr(app_obj.config, "LANG", None)
            if isinstance(cfg_lang, str) and cfg_lang:
                default_lang = cfg_lang.strip().lower()

        if not current_lang or not isinstance(current_lang, str):
            current_lang = default_lang

        return response.render_json({
            "success": True,
            "data": {
                "current_lang": str(current_lang),
                "default_lang": str(default_lang),
                "languages": available
            }
        }, status_code=200)

    @staticmethod
    async def get_all_world_languages_api(request: Request, response: Response):
        """
        Retourne la liste complète de toutes les langues du monde (référentiel ISO).
        """
        from core.utils.geo import load_languages
        search = ""
        if getattr(request, "query", None):
            search = (request.query.get("search") or "").strip().lower()

        all_langs = load_languages() or []
        if search:
            all_langs = [
                l for l in all_langs
                if search in l.get("name", "").lower()
                or search in l.get("native_name", "").lower()
                or search in l.get("code", "").lower()
            ]

        return response.render_json({
            "success": True,
            "count": len(all_langs),
            "data": all_langs
        }, status_code=200)

    @staticmethod
    async def get_translations_api(request: Request, response: Response):
        """
        Retourne le dictionnaire de traduction pour un client (mobile, SPA, etc.).
        Paramètres supportés dans la query :
        - lang: code langue (défaut: langue active ou default_lang)
        - module: nom du module ('base', 'melodi_automation', ...) ou 'all' (défaut)
        - filename: fichier ciblé (ex: 'messages') ou None pour fusionner
        """
        lang_service = LanguageService(request.module)

        target_lang = None
        session_obj = getattr(request, "session", None)
        headers_obj = getattr(request, "headers", None)
        query_obj = getattr(request, "query", None)

        if query_obj and query_obj.get("lang"):
            target_lang = query_obj.get("lang").strip().lower()
        elif session_obj and session_obj.get("lang"):
            target_lang = str(session_obj.get("lang")).strip().lower()
        elif headers_obj and headers_obj.get("Accept-Language"):
            raw_accept = headers_obj.get("Accept-Language")
            target_lang = raw_accept.split(",")[0].split("-")[0].strip().lower()

        default_lang = getattr(getattr(request, "app", None), "config", None) and getattr(request.app.config, "LANG", "fr") or "fr"
        if not target_lang:
            target_lang = default_lang

        target_module = request.query.get("module") if request.query else None
        target_filename = request.query.get("filename") if request.query else None

        result = lang_service.get_all_translations(
            lang=target_lang,
            module_name=target_module,
            filename=target_filename
        )

        return response.render_json({
            "success": True,
            "data": result
        }, status_code=200)

    @staticmethod
    async def switch_language_api(request: Request, response: Response):
        """
        Permet au client de changer dynamiquement la langue active de session.
        """
        body = request.json or {}
        lang = body.get("lang") or (request.query.get("lang") if request.query else None)
        if not lang or not isinstance(lang, str):
            return response.render_json({
                "success": False,
                "error": {
                    "code": "MISSING_LANG",
                    "message": "Le paramètre 'lang' est obligatoire."
                }
            }, status_code=400)

        lang = lang.strip().lower()
        try:
            response.set_session("lang", lang)
        except Exception:
            pass
        if isinstance(getattr(request, "session", None), dict):
            request.session["lang"] = lang

        return response.render_json({
            "success": True,
            "data": {
                "current_lang": lang,
                "message": f"Active language set to '{lang}'."
            }
        }, status_code=200)


__all__ = ["LanguagesAPIController"]

