from __future__ import annotations

from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.services.server_status_service import ServerStatusService


class SystemStatusAPIController:
    """Contrôleur API REST pour l'aperçu de l'état du serveur (psutil + PostgreSQL)."""

    @staticmethod
    @require_permission("base.settings:read")
    async def get_status(request: Request, response: Response):
        try:
            svc = ServerStatusService(request.app)
            data = await svc.get_status()
            return response.send_json({"success": True, "data": data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)
