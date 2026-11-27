from __future__ import annotations
from core.routing import Request, Response
from base.services.sync_client_service import SyncClientService

class SyncAPIController:

    @staticmethod
    async def status_api(request: Request, response: Response):
        """Retourne l'état de connectivité avec le Serveur Central et le nombre d'éléments en attente."""
        service = SyncClientService(request.module)
        conn_status = await service.check_central_connection()
        pending_count = await service.queue_repo.count_pending()

        return response.render_json({
            "status": "ok",
            "server_mode": getattr(request.app.config, "SERVER_MODE", "central"),
            "online": conn_status.get("online", False),
            "central_url": service.get_central_url(),
            "node_name": getattr(request.app.config, "LOCAL_NODE_NAME", "") or "Serveur Local",
            "node_id": getattr(request.app.config, "LOCAL_NODE_ID", ""),
            "pending_count": pending_count,
            "connection_error": conn_status.get("error")
        })

    @staticmethod
    async def trigger_sync_api(request: Request, response: Response):
        """Déclenche manuellement la synchronisation des opérations locales vers le Central."""
        service = SyncClientService(request.module)
        res = await service.push_pending_sync()
        return response.render_json(res)

    @staticmethod
    async def list_central_modules_api(request: Request, response: Response):
        """Liste les modules disponibles sur le Serveur Central pour installation locale."""
        service = SyncClientService(request.module)
        res = await service.fetch_available_modules_from_central()
        return response.render_json(res)

    @staticmethod
    async def install_central_module_api(request: Request, response: Response):
        """Télécharge et installe un module depuis le Serveur Central."""
        data = request.json or {}
        module_name = data.get("module_name") or request.query.get("name")
        if not module_name:
            return response.render_json({"status": "error", "message": "Nom du module requis."}, status_code=400)

        service = SyncClientService(request.module)
        res = await service.download_and_install_module(module_name)
        if res.get("status") == "ok":
            request.app.reload()
            return response.render_json(res)
        return response.render_json(res, status_code=400)
