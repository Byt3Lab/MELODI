from __future__ import annotations

from core.routing import Request, Response, require_permission
from base.services.error_tracking_service import ErrorTrackingService


class BaseErrorTrackingAPIController:
    """
    Contrôleur API pour la gestion locale du tracking de bugs (admin)
    et la capture des erreurs frontend (client).
    """

    @staticmethod
    @require_permission("base.settings:read")
    async def list_errors_api(request: Request, response: Response):
        svc = ErrorTrackingService(request.module)
        q = request.query or {}
        data = await svc.list_events(
            module_slug=q.get("module_slug") or q.get("module"),
            severity=q.get("severity"),
            sync_status=q.get("sync_status") or q.get("status"),
            source=q.get("source"),
            query=q.get("q") or q.get("search"),
            limit=int(q.get("limit", 50) or 50),
            offset=int(q.get("offset", 0) or 0),
        )
        return response.render_json(data, status_code=200)

    @staticmethod
    @require_permission("base.settings:read")
    async def get_status_api(request: Request, response: Response):
        svc = ErrorTrackingService(request.module)
        status = await svc.get_sync_status()
        return response.render_json(status, status_code=200)

    @staticmethod
    @require_permission("base.settings:read")
    async def get_error_detail_api(request: Request, response: Response):
        event_id = (request.params or {}).get("event_id")
        if not event_id:
            return response.render_json({"error": "Identifiant d'erreur requis."}, status_code=400)
        svc = ErrorTrackingService(request.module)
        item = await svc.get_event(event_id)
        if not item:
            return response.render_json({"error": "Événement d'erreur introuvable."}, status_code=404)
        return response.render_json({"item": item}, status_code=200)

    @staticmethod
    @require_permission("base.settings:write")
    async def update_error_status_api(request: Request, response: Response):
        event_id = (request.params or {}).get("event_id")
        body = request.json or request.form or {}
        new_status = body.get("sync_status") or body.get("status")
        if not event_id or not new_status:
            return response.render_json({"error": "Identifiant et nouveau statut requis."}, status_code=400)
        svc = ErrorTrackingService(request.module)
        try:
            updated = await svc.update_event_status(event_id, str(new_status))
        except ValueError as e:
            return response.render_json({"error": str(e)}, status_code=400)
        if not updated:
            return response.render_json({"error": "Événement d'erreur introuvable."}, status_code=404)
        return response.render_json({"status": "ok", "item": updated}, status_code=200)

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_error_api(request: Request, response: Response):
        event_id = (request.params or {}).get("event_id")
        if not event_id:
            return response.render_json({"error": "Identifiant d'erreur requis."}, status_code=400)
        svc = ErrorTrackingService(request.module)
        res = await svc.delete_event(event_id)
        if not res.get("deleted"):
            return response.render_json({"error": "Événement d'erreur introuvable."}, status_code=404)
        return response.render_json({"status": "ok", **res}, status_code=200)

    @staticmethod
    @require_permission("base.settings:write")
    async def purge_errors_api(request: Request, response: Response):
        body = request.json or request.form or {}
        mode = str(body.get("mode", "synced"))
        older_than_days = int(body.get("older_than_days", 30) or 30)
        svc = ErrorTrackingService(request.module)
        try:
            res = await svc.purge_events(mode=mode, older_than_days=older_than_days)
        except ValueError as e:
            return response.render_json({"error": str(e)}, status_code=400)
        return response.render_json({"status": "ok", **res}, status_code=200)

    @staticmethod
    @require_permission("base.settings:write")
    async def update_settings_api(request: Request, response: Response):
        body = request.json or request.form or {}
        svc = ErrorTrackingService(request.module)
        if "enabled" in body:
            raw = body["enabled"]
            val = raw if isinstance(raw, bool) else str(raw).strip().lower() in ("true", "1", "yes", "on")
            await svc.set_enabled(val)
        if "auto_sync" in body:
            raw = body["auto_sync"]
            val = raw if isinstance(raw, bool) else str(raw).strip().lower() in ("true", "1", "yes", "on")
            await svc.set_auto_sync_enabled(val)
        status = await svc.get_sync_status()
        return response.render_json({"status": "ok", **status}, status_code=200)

    @staticmethod
    @require_permission("base.settings:write")
    async def send_now_api(request: Request, response: Response):
        svc = ErrorTrackingService(request.module)
        result = await svc.send_pending_to_hub(manual=True)
        http_status = 200 if result.get("status") in ("ok", "skipped") else 400
        return response.render_json(result, status_code=http_status)

    @staticmethod
    async def capture_client_error_api(request: Request, response: Response):
        """Reçoit les erreurs JS frontend non gérées (avec nettoyage PII par Core)."""
        body = request.json or {}
        message = str(body.get("message") or "").strip()
        if not message:
            return response.render_json({"error": "Message d'erreur requis."}, status_code=400)
        tracker = getattr(request.app, "error_tracker", None)
        if tracker is None:
            return response.render_json({"status": "disabled"}, status_code=200)
        error_id = await tracker.capture_client_error(
            message=message,
            module=str(body.get("module") or "base").strip(),
            error_type=str(body.get("error_type") or "ClientError").strip()[:100],
            stacktrace=str(body.get("stacktrace") or ""),
            url=str(body.get("url") or ""),
            context=body.get("context") if isinstance(body.get("context"), dict) else {},
        )
        return response.render_json({"status": "ok", "error_id": error_id}, status_code=200)
