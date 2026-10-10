import mimetypes
from core.routing import Request, Response
from core.page_builder import Page, Component
from base.components import admin_layout
from core.file_management.storage import Storage
from base.repositories.setting_repository import SettingRepository
from base.services.storage_service_registry import StorageServiceRegistry

class MediaWebController:
    @staticmethod
    async def admin_media(request: Request, response: Response):
        """
        GET /admin/base/media
        Page d'administration principale de la Médiathèque style WordPress.
        """
        base_mod = request.app.module_manager.get_module("base") if hasattr(request.app, "module_manager") else getattr(request, "module", None)
        repo = SettingRepository(base_mod or request.app)
        registry = StorageServiceRegistry.get_instance(request.app)
        active_services = await registry.list_active_services(repo)
        all_services = await registry.list_services_enriched(repo)

        content = Component(
            module_name=request.module.dirname,
            name="admin_media",
            context={
                "active_storage_services": [s.to_dict() for s in active_services],
                "all_storage_services": [s.to_dict() for s in all_services]
            }
        )
        page = Page("Médiathèque | Administration", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def serve_media(request: Request, response: Response):
        """
        GET /media/<path:relative_path>
        Serviteur HTTP pour le mode local / développement (Nginx prend le relais en production).
        """
        try:
            # Récupérer le chemin relatif complet à partir des paramètres de route
            relative_path = request.params.get("relative_path") or request.params.get("path") or ""
            if not relative_path:
                return await response.abort(400, "Missing file path")

            # Séparer le nom de fichier et le dossier parent
            parts = relative_path.strip("/").split("/")
            filename = parts[-1]
            path_dir = "/".join(parts[:-1]) if len(parts) > 1 else ""

            storage = Storage(request.app)
            file_bytes = storage.read(filename, path_dir)

            mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
            
            res = await response.make_response(file_bytes, 200, {"Content-Type": mime_type})
            res.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            return res
        except FileNotFoundError:
            return await response.abort(404, "File not found")
        except Exception as e:
            import traceback
            traceback.print_exc()
            return await response.abort(500, str(e))
