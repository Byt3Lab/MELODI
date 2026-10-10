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
        return response.render_json({"modules": modules_data}, status_code=200)

    @staticmethod
    async def upload_language_zip_api(request: Request, response: Response):
        """Installation manuelle via upload d'archive ZIP."""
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


__all__ = ["LanguagesAPIController"]
