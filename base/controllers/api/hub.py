from urllib.parse import urlparse
from core.routing import Request, Response
from base.services.hub_client_service import HubClientService, DEFAULT_HUB_URL
from core.utils import is_core_update_blocked

class BaseHubAPIController:

    @staticmethod
    async def get_hub_config_api(request: Request, response: Response):
        service = HubClientService(request.module)
        hub_url = await service.get_hub_url()
        return response.render_json({
            "success": True,
            "hub_url": hub_url,
            "default_hub_url": DEFAULT_HUB_URL,
        })

    @staticmethod
    async def save_hub_config_api(request: Request, response: Response):
        json_body = request.json or {}
        form = request.form or {}
        raw_hub_url = (json_body.get("hub_url") or form.get("hub_url") or "").strip()

        if not raw_hub_url:
            return response.render_json(
                {"success": False, "error": "L'URL du serveur Hub est obligatoire."},
                status_code=400,
            )

        candidate = raw_hub_url
        if "://" not in candidate:
            candidate = "https://" + candidate
        parsed = urlparse(candidate)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return response.render_json(
                {"success": False, "error": "Format d'URL du serveur Hub invalide (ex: https://melodi.byt3lab.com)."},
                status_code=400,
            )

        service = HubClientService(request.module)
        updated_url = await service.set_hub_url(candidate)

        check_result = await service.check_updates()
        if check_result.get("status") == "error":
            return response.render_json({
                "success": True,
                "connected": False,
                "message": f"URL du Hub enregistrée ({updated_url}), mais la connexion a échoué.",
                "hub_url": updated_url,
                "default_hub_url": DEFAULT_HUB_URL,
                "connection_error": check_result.get("error"),
            }, status_code=200)

        return response.render_json({
            "success": True,
            "connected": True,
            "message": f"Serveur Hub mis à jour et connecté avec succès : {updated_url}",
            "hub_url": updated_url,
            "default_hub_url": DEFAULT_HUB_URL,
        })

    @staticmethod
    async def check_updates_api(request: Request, response: Response):
        target_platform = request.query.get("target_platform") or request.query.get("platform")
        if request.method == "POST":
            json_body = request.json or {}
            target_platform = json_body.get("target_platform") or json_body.get("platform") or target_platform

        service = HubClientService(request.module)
        updates_data = await service.check_updates(target_platform=target_platform)
        return response.render_json(updates_data)

    @staticmethod
    async def get_module_details_api(request: Request, response: Response):
        slug = request.query.get("slug") or request.query.get("id") or request.params.get("slug")
        if not slug:
            return response.render_json({"error": "Paramètre module slug requis"}, status_code=400)
        service = HubClientService(request.module)
        details = await service.fetch_module_details(slug)
        return response.render_json(details)

    @staticmethod
    async def report_bug_api(request: Request, response: Response):
        data = request.json or {}
        form = request.form or {}
        payload = {
            "title": data.get("title") or form.get("title"),
            "description": data.get("description") or form.get("description"),
            "module_slug": data.get("module_slug") or form.get("module_slug"),
            "log_extract": data.get("log_extract") or form.get("log_extract"),
            "contact_email": data.get("contact_email") or form.get("contact_email")
        }
        service = HubClientService(request.module)
        res = await service.report_bug(payload)
        return response.render_json(res)

    @staticmethod
    async def submit_testimonial_api(request: Request, response: Response):
        data = request.json or {}
        form = request.form or {}
        payload = {
            "author_name": data.get("author_name") or form.get("author_name"),
            "author_role": data.get("author_role") or form.get("author_role"),
            "author_company": data.get("author_company") or form.get("author_company"),
            "content": data.get("content") or form.get("content"),
            "rating": data.get("rating") or form.get("rating", 5),
            "module_slug": data.get("module_slug") or data.get("module_id") or form.get("module_slug")
        }
        service = HubClientService(request.module)
        res = await service.submit_testimonial(payload)
        return response.render_json(res)

    @staticmethod
    async def install_remote_module_api(request: Request, response: Response):
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "L'installation de module depuis le Hub")

        json_body = request.json or {}
        form = request.form or {}
        download_url = json_body.get("download_url") or form.get("download_url")
        module_hash = (
            json_body.get("module_hash")
            or json_body.get("hash")
            or json_body.get("signature_hash")
            or form.get("module_hash")
            or form.get("hash")
            or form.get("signature_hash")
        )
        allow_update = str(json_body.get("allow_update", form.get("allow_update", "true"))).lower() == "true"
        allow_upgrade = str(json_body.get("allow_upgrade", form.get("allow_upgrade", "true"))).lower() == "true"
        allow_backup = str(json_body.get("allow_backup", form.get("allow_backup", "true"))).lower() == "true"
        skip_reload = str(json_body.get("skip_reload", form.get("skip_reload", "false"))).lower() == "true"
        module_slug = (json_body.get("module_slug") or form.get("module_slug") or "").strip()

        service = HubClientService(request.module)
        if not download_url and module_slug:
            details = await service.fetch_module_details(module_slug)
            mod_info = (details or {}).get("module") if isinstance(details, dict) else None
            if mod_info and mod_info.get("download_url"):
                download_url = mod_info.get("download_url")
                if not module_hash:
                    module_hash = mod_info.get("signature_hash")

        if not download_url:
            return response.render_json({"success": False, "error": "URL de téléchargement du module manquante."}, status_code=400)

        success, message = await service.download_and_install_module(
            download_url=download_url,
            module_hash=module_hash,
            options={"allow_update": allow_update, "allow_upgrade": allow_upgrade, "allow_backup": allow_backup}
        )

        if success:
            if not skip_reload:
                request.app.reload()
            return response.render_json({"success": True, "message": message, "restarting": not skip_reload}, status_code=200)
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def update_remote_core_api(request: Request, response: Response):
        from base.services.supervision_guard import is_supervision_managed, managed_mode_blocked_response
        from core.deployment.hosting import is_hosting_locked, hosting_locked_response
        if is_supervision_managed(request.app):
            return managed_mode_blocked_response(response, "La mise à jour du Core depuis le Hub")
        if is_hosting_locked(request.app, "core_update"):
            return hosting_locked_response(response, request.app, "core_update", "La mise à jour du Core depuis le Hub")

        if is_core_update_blocked(request.app):
            error_msg = request.module.t(
                "base.docker_core_update_blocked",
                "La mise à jour du Core est désactivée dans un conteneur Docker. Veuillez passer par MELODI Launcher pour mettre à jour MELODI et relancer Docker."
            )
            return response.render_json({"success": False, "error": error_msg}, status_code=403)

        json_body = request.json or {}
        form = request.form or {}
        download_url = json_body.get("download_url") or form.get("download_url")
        module_hash = (
            json_body.get("module_hash")
            or json_body.get("hash")
            or json_body.get("signature_hash")
            or form.get("module_hash")
            or form.get("hash")
            or form.get("signature_hash")
        )
        allow_upgrade = str(json_body.get("allow_upgrade", form.get("allow_upgrade", "false"))).lower() == "true"
        allow_backup = str(json_body.get("allow_backup", form.get("allow_backup", "true"))).lower() == "true"

        if not download_url:
            return response.render_json({"success": False, "error": "URL de téléchargement du Core manquante."}, status_code=400)

        service = HubClientService(request.module)
        success, message = await service.download_and_update_core(
            download_url=download_url,
            module_hash=module_hash,
            options={"allow_upgrade": allow_upgrade, "allow_backup": allow_backup}
        )

        if success:
            request.app.reload()
            return response.render_json({"success": True, "message": message}, status_code=200)
        return response.render_json({"success": False, "error": message}, status_code=400)

    @staticmethod
    async def generate_token_api(request: Request, response: Response):
        json_body = request.json or {}
        form = request.form or {}
        api_key = json_body.get("api_key") or form.get("api_key")

        if not api_key:
            return response.render_json({"error": "La clé API est obligatoire."}, status_code=400)

        service = HubClientService(request.module)
        result = await service.generate_jwt_token(api_key)

        if result.get("status") == "success":
            return response.render_json(result, status_code=200)
        return response.render_json(result, status_code=400)

    @staticmethod
    async def get_telemetry_status_api(request: Request, response: Response):
        from base.services.telemetry_service import TelemetryService
        service = TelemetryService(request.module)
        status = await service.get_status()
        preview = await service.collect_payload()
        return response.render_json({
            "success": True,
            "data": {
                "status": status,
                "preview": preview,
            },
        })

    @staticmethod
    async def toggle_telemetry_api(request: Request, response: Response):
        from base.services.telemetry_service import TelemetryService
        body = request.json or {}
        form = request.form or {}
        raw_enabled = body.get("enabled") if "enabled" in body else form.get("enabled")
        if isinstance(raw_enabled, bool):
            enabled = raw_enabled
        else:
            enabled = str(raw_enabled).strip().lower() in ("true", "1", "yes", "on")

        service = TelemetryService(request.module)
        await service.set_enabled(enabled)
        status = await service.get_status()
        return response.render_json({
            "success": True,
            "message": (
                "Télémétrie anonymisée activée."
                if enabled
                else "Télémétrie anonymisée désactivée."
            ),
            "data": status,
        })

    @staticmethod
    async def send_telemetry_now_api(request: Request, response: Response):
        from base.services.telemetry_service import TelemetryService
        service = TelemetryService(request.module)
        result = await service.send_report(force=True)
        status = await service.get_status()
        if result.get("status") == "success":
            return response.render_json({
                "success": True,
                "message": result.get("message"),
                "data": status,
            }, status_code=200)
        st = result.get("status")
        code = 403 if st == "blocked" else (429 if st == "cooldown" else 400)
        return response.render_json({
            "success": False,
            "error": result.get("error") or result.get("message") or "Échec de l'envoi télémétrique.",
            "data": status,
        }, status_code=code)

__all__ = ["BaseHubAPIController"]
