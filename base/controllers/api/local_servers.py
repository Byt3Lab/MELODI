from __future__ import annotations
import os
import zipfile
import tempfile
from core.routing import Request, Response
from base.services.local_server_service import LocalServerService
from core.utils import join_paths, path_exist

class LocalServersAPIController:

    @staticmethod
    def _extract_api_key(request: Request) -> str | None:
        """Extrait la clé API depuis les en-têtes ou les query params."""
        key = request.headers.get("X-Local-Server-Key") or request.headers.get("x-local-server-key")
        if not key:
            auth = request.headers.get("Authorization") or request.headers.get("authorization")
            if auth and auth.startswith("Bearer "):
                token = auth[7:].strip()
                if token.startswith("ml_sec_"):
                    key = token
        if not key:
            key = request.query.get("api_key") or request.params.get("api_key")
        return key.strip() if key else None

    @staticmethod
    async def pair_api(request: Request, response: Response):
        """
        Endpoint d'appairage initial pour le serveur local (accessible publiquement
        lors du wizard d'installation locale, sécurisé par les identifiants admin du Central).
        """
        data = request.json or {}
        client_ip = request.headers.get("X-Forwarded-For") or request.headers.get("Remote-Addr") or "127.0.0.1"
        service = LocalServerService(request.module)
        res, status_code = await service.pair_local_server(data, client_ip=client_ip)
        return response.render_json(res, status_code=status_code)

    @staticmethod
    async def list_servers_api(request: Request, response: Response):
        """Liste tous les serveurs locaux enregistrés (pour l'administration centrale)."""
        service = LocalServerService(request.module)
        status = request.query.get("status")
        servers = await service.list_servers(status=status)
        return response.render_json({"status": "ok", "servers": servers, "count": len(servers)})

    @staticmethod
    async def revoke_server_api(request: Request, response: Response):
        """Révoque l'accès d'un serveur local."""
        server_id = request.params.get("id") or (request.json or {}).get("server_id")
        if not server_id:
            return response.render_json({"status": "error", "message": "ID serveur requis."}, status_code=400)
        service = LocalServerService(request.module)
        success = await service.revoke_server(server_id)
        if success:
            return response.render_json({"status": "ok", "message": "Serveur révoqué avec succès."})
        return response.render_json({"status": "error", "message": "Serveur introuvable."}, status_code=404)

    @staticmethod
    async def regenerate_key_api(request: Request, response: Response):
        """Régénère la clé API d'un serveur local."""
        server_id = request.params.get("id") or (request.json or {}).get("server_id")
        if not server_id:
            return response.render_json({"status": "error", "message": "ID serveur requis."}, status_code=400)
        service = LocalServerService(request.module)
        result = await service.regenerate_api_key(server_id)
        if result:
            return response.render_json({"status": "ok", "message": "Nouvelle clé générée.", "data": result})
        return response.render_json({"status": "error", "message": "Serveur introuvable."}, status_code=404)

    @staticmethod
    async def list_local_modules_api(request: Request, response: Response):
        """
        Expose au Serveur Local la liste des modules éligibles ('type_distribution'='local').
        Sécurisé par la clé API du serveur local.
        """
        api_key = LocalServersAPIController._extract_api_key(request)
        service = LocalServerService(request.module)
        server = await service.authenticate_local_server(api_key)
        if not server:
            return response.render_json({"status": "error", "message": "Non autorisé : clé API invalide ou révoquée."}, status_code=401)

        modules = await service.get_available_local_modules()
        return response.render_json({"status": "ok", "modules": modules, "count": len(modules)})

    @staticmethod
    async def download_local_module_api(request: Request, response: Response):
        """
        Permet au Serveur Local de télécharger l'archive zip d'un module local depuis le Central.
        Sécurisé par la clé API du serveur local.
        """
        api_key = LocalServersAPIController._extract_api_key(request)
        service = LocalServerService(request.module)
        server = await service.authenticate_local_server(api_key)
        if not server:
            return response.render_json({"status": "error", "message": "Non autorisé : clé API invalide ou révoquée."}, status_code=401)

        module_name = request.params.get("module_name") or request.query.get("name")
        if not module_name:
            return response.render_json({"status": "error", "message": "Nom du module requis."}, status_code=400)

        module_dir = join_paths(request.app.config.PATH_DIR_MODULES, module_name)
        if not path_exist(module_dir):
            return response.render_json({"status": "error", "message": f"Module '{module_name}' introuvable."}, status_code=404)

        # Création dynamique de l'archive ZIP en mémoire / temp
        tmp_zip = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
        tmp_zip_path = tmp_zip.name
        tmp_zip.close()

        with zipfile.ZipFile(tmp_zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(module_dir):
                for file in files:
                    if "__pycache__" in root or file.endswith(".pyc"):
                        continue
                    file_path = os.path.join(root, file)
                    rel_path = os.path.relpath(file_path, module_dir)
                    zipf.write(file_path, os.path.join(module_name, rel_path))

        with open(tmp_zip_path, "rb") as f:
            zip_bytes = f.read()

        try:
            os.remove(tmp_zip_path)
        except Exception:
            pass

        response.set_header("Content-Type", "application/zip")
        response.set_header("Content-Disposition", f'attachment; filename="{module_name}.zip"')
        return await response.send_response(zip_bytes)

    @staticmethod
    async def heartbeat_api(request: Request, response: Response):
        """Ping de connectivité envoyé périodiquement par le Serveur Local."""
        api_key = LocalServersAPIController._extract_api_key(request)
        service = LocalServerService(request.module)
        client_ip = request.headers.get("X-Forwarded-For") or request.headers.get("Remote-Addr") or "127.0.0.1"
        server = await service.authenticate_local_server(api_key, client_ip=client_ip)
        if not server:
            return response.render_json({"status": "error", "message": "Clé API non reconnue ou révoquée."}, status_code=401)

        return response.render_json({
            "status": "ok",
            "server_id": server.id,
            "name": server.name,
            "server_time": os.environ.get("TZ") or "UTC"
        })

    @staticmethod
    async def sync_push_api(request: Request, response: Response):
        """Réception d'un lot d'opérations synchronisées depuis le Serveur Local."""
        api_key = LocalServersAPIController._extract_api_key(request)
        service = LocalServerService(request.module)
        client_ip = request.headers.get("X-Forwarded-For") or request.headers.get("Remote-Addr") or "127.0.0.1"
        server = await service.authenticate_local_server(api_key, client_ip=client_ip)
        if not server:
            return response.render_json({"status": "error", "message": "Non autorisé : clé API invalide."}, status_code=401)

        body = request.json or {}
        batch = body.get("batch") or []
        res = await service.receive_sync_batch(server.id, batch, client_ip=client_ip)
        return response.render_json(res)
