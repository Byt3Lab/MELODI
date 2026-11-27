from __future__ import annotations
import httpx
import json
import shutil
import tempfile
from typing import Any
from core.service import Service
from base.repositories.sync_queue_repository import SyncQueueRepository
from base.services.module_service import ModuleService
from core.utils import get_config

class TempDownloadedZipStorage:
    def __init__(self, filename: str, filepath: str):
        self.filename = filename
        self._temp_filepath = filepath

    async def save(self, dest_path: str):
        shutil.copy2(self._temp_filepath, dest_path)


class SyncClientService(Service):
    def __init__(self, module=None):
        super().__init__(module)
        self.queue_repo = SyncQueueRepository(self.module)

    def get_central_url(self) -> str:
        url = getattr(self.app.config, "CENTRAL_SERVER_URL", "") or get_config("central_server_url") or ""
        return str(url).strip().rstrip("/")

    def get_api_key(self) -> str:
        key = getattr(self.app.config, "LOCAL_API_KEY", "") or get_config("local_api_key") or ""
        return str(key).strip()

    def get_headers(self) -> dict[str, str]:
        key = self.get_api_key()
        token = getattr(self.app.config, "LOCAL_JWT_TOKEN", "") or get_config("local_jwt_token") or ""
        headers = {
            "Content-Type": "application/json",
            "X-Local-Server-Key": key
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def check_central_connection(self) -> dict[str, Any]:
        """Teste si le serveur central est joignable."""
        central_url = self.get_central_url()
        if not central_url:
            return {"online": False, "error": "URL du serveur central non configurée."}

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.post(
                    f"{central_url}/api/base/local-servers/heartbeat",
                    headers=self.get_headers(),
                    json={"node_id": getattr(self.app.config, "LOCAL_NODE_ID", "")}
                )
                if res.status_code == 200:
                    return {"online": True, "data": res.json()}
                elif res.status_code in (401, 403):
                    return {"online": False, "error": "Clé API invalide ou révoquée par le serveur central."}
                else:
                    return {"online": False, "error": f"Réponse serveur central: HTTP {res.status_code}"}
        except Exception as e:
            return {"online": False, "error": str(e)}

    async def push_pending_sync(self, limit: int = 50) -> dict[str, Any]:
        """Envoie les opérations locales en attente vers le serveur central."""
        pending_items = await self.queue_repo.get_pending(limit=limit)
        if not pending_items:
            return {"status": "ok", "pushed": 0, "message": "Aucune opération en attente."}

        central_url = self.get_central_url()
        if not central_url:
            return {"status": "error", "message": "URL du serveur central non configurée."}

        item_ids = [item.id for item in pending_items]
        await self.queue_repo.mark_syncing(item_ids)

        batch_payload = []
        for item in pending_items:
            batch_payload.append({
                "queue_id": item.id,
                "event_type": item.event_type,
                "entity_type": item.entity_type,
                "entity_id": item.entity_id,
                "payload": item.payload,
                "created_at": item.created_at.isoformat() if item.created_at else None
            })

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                res = await client.post(
                    f"{central_url}/api/base/local-servers/sync-push",
                    headers=self.get_headers(),
                    json={"batch": batch_payload}
                )
                if res.status_code == 200:
                    await self.queue_repo.mark_synced(item_ids)
                    return {"status": "ok", "pushed": len(item_ids), "result": res.json()}
                else:
                    err_msg = f"Erreur Central (HTTP {res.status_code})"
                    for i_id in item_ids:
                        await self.queue_repo.mark_failed(i_id, err_msg)
                    return {"status": "error", "message": err_msg}
        except Exception as e:
            err_msg = f"Échec de connexion au Central : {str(e)}"
            for i_id in item_ids:
                await self.queue_repo.mark_failed(i_id, err_msg)
            return {"status": "error", "message": err_msg}

    async def fetch_available_modules_from_central(self) -> dict[str, Any]:
        """Interroge le Serveur Central pour récupérer les modules locaux téléchargeables."""
        central_url = self.get_central_url()
        if not central_url:
            return {"status": "error", "message": "URL du serveur central non configurée.", "modules": []}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(
                    f"{central_url}/api/base/local-servers/modules",
                    headers=self.get_headers()
                )
                if res.status_code == 200:
                    data = res.json()
                    modules = data.get("modules") or data.get("data") or []
                    return {"status": "ok", "modules": modules}
                return {"status": "error", "message": f"HTTP {res.status_code}", "modules": []}
        except Exception as e:
            return {"status": "error", "message": str(e), "modules": []}

    async def download_and_install_module(self, module_name: str) -> dict[str, Any]:
        """Télécharge un module depuis le Serveur Central et l'installe sur le Serveur Local."""
        central_url = self.get_central_url()
        if not central_url:
            return {"status": "error", "message": "Serveur central non configuré."}

        url = f"{central_url}/api/base/local-servers/modules/{module_name}/download"
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                res = await client.get(url, headers=self.get_headers())
                if res.status_code != 200:
                    return {"status": "error", "message": f"Téléchargement échoué (HTTP {res.status_code})"}

                with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
                    tmp.write(res.content)
                    tmp_path = tmp.name

                file_storage = TempDownloadedZipStorage(f"{module_name}.zip", tmp_path)
                module_service = ModuleService(self.module)
                success, msg = await module_service.extract_and_install_zip(file_storage, {"allow_update": True})
                if success:
                    return {"status": "ok", "message": msg}
                return {"status": "error", "message": msg}
        except Exception as e:
            return {"status": "error", "message": str(e)}
