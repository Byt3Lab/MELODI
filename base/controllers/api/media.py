import json
from core.routing import Request, Response
from base.services.media_service import MediaService
from base.repositories.setting_repository import SettingRepository
from base.services.storage_service_registry import StorageServiceRegistry

class MediaAPIController:
    @staticmethod
    async def list_storage_services_api(request: Request, response: Response):
        """
        GET /api/base/media/storage-services
        Retourne la liste des services de stockage actifs pour sélection côté frontend,
        ainsi que tous les services enregistrés pour le filtrage.
        """
        try:
            base_mod = request.app.module_manager.get_module("base") if hasattr(request.app, "module_manager") else getattr(request, "module", None)
            repo = SettingRepository(base_mod or request.app)
            registry = StorageServiceRegistry.get_instance(request.app)
            active_services = await registry.list_active_services(repo)
            all_services = await registry.list_services_enriched(repo)
            return response.send_json({
                "success": True,
                "data": [s.to_dict() for s in active_services],
                "all": [s.to_dict() for s in all_services]
            })
        except Exception as e:
            response.set_status(500)
            return response.send_json({"success": False, "error": str(e), "data": [], "all": []})

    @staticmethod
    async def list_media_api(request: Request, response: Response):
        """
        GET /api/base/media
        Recherche et liste les médias filtrés et paginés.
        """
        try:
            query = getattr(request, "query", {}) or {}
            page = int(query.get("page", 1))
            per_page = int(query.get("per_page", 20))
            search = query.get("search")
            media_type = query.get("type") or query.get("media_type")
            storage_backend = query.get("storage") or query.get("storage_backend")
            module_name = query.get("module") or query.get("module_name")
            entity_type = query.get("entity_type")
            entity_id = query.get("entity_id")
            sort = query.get("sort", "created_desc")

            base_mod = request.app.module_manager.get_module("base") if hasattr(request.app, "module_manager") else getattr(request, "module", None)
            media_service = MediaService(base_mod or request.app)
            result = await media_service.list_media(
                page=page,
                per_page=per_page,
                search=search,
                media_type=media_type,
                storage_backend=storage_backend,
                module_name=module_name,
                entity_type=entity_type,
                entity_id=entity_id,
                sort=sort
            )

            return response.send_json({
                "success": True,
                "data": result["items"],
                "total": result["total"],
                "page": result["page"],
                "per_page": result["per_page"],
                "total_pages": result["total_pages"]
            })
        except Exception as e:
            import traceback
            traceback.print_exc()
            response.set_status(500)
            return response.send_json({
                "success": False,
                "error": str(e),
                "data": []
            })

    @staticmethod
    async def get_media_api(request: Request, response: Response):
        """
        GET /api/base/media/<media_id>
        Récupère les détails d'un média spécifique.
        """
        try:
            query = getattr(request, "query", {}) or {}
            params = getattr(request, "params", {}) or {}
            media_id = params.get("media_id") or query.get("media_id")

            if not media_id:
                response.set_status(400)
                return response.send_json({"success": False, "error": "media_id est requis"})

            base_mod = request.app.module_manager.get_module("base") if hasattr(request.app, "module_manager") else getattr(request, "module", None)
            media_service = MediaService(base_mod or request.app)
            media = await media_service.get_media_by_id(media_id)
            if not media:
                response.set_status(404)
                return response.send_json({"success": False, "error": "Média non trouvé"})

            return response.send_json({
                "success": True,
                "data": media
            })
        except Exception as e:
            response.set_status(500)
            return response.send_json({"success": False, "error": str(e)})

    @staticmethod
    async def upload_media_api(request: Request, response: Response):
        """
        POST /api/base/media/upload
        Téléverse un ou plusieurs fichiers et enregistre les métadonnées.
        """
        try:
            files_dict = getattr(request, "files", {}) or {}
            form = getattr(request, "form", {}) or {}

            # Extraire les fichiers de 'files', 'file', ou tout autre champ de fichier
            file_list = []
            if hasattr(files_dict, "getlist"):
                file_list = (
                    files_dict.getlist("files")
                    or files_dict.getlist("file")
                    or files_dict.getlist("files[]")
                )
            
            if not file_list:
                for k, f in files_dict.items():
                    if isinstance(f, list):
                        file_list.extend(f)
                    elif f:
                        file_list.append(f)

            # Filtrer les éventuels objets vides
            file_list = [f for f in file_list if getattr(f, "filename", None)]

            if not file_list:
                response.set_status(400)
                return response.send_json({"success": False, "error": "Aucun fichier fourni"})

            title = form.get("title")
            alt_text = form.get("alt_text")
            caption = form.get("caption")
            description = form.get("description")
            module_name = form.get("module_name") or form.get("module")
            entity_type = form.get("entity_type")
            entity_id = form.get("entity_id")
            storage_backend = form.get("storage_backend") or form.get("storage")

            # Récupérer l'utilisateur courant si connecté
            user_id = None
            try:
                user_raw = request.get_session("user_payload") if hasattr(request, "get_session") else None
                if user_raw:
                    user_data = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
                    user_id = user_data.get("user_id")
            except Exception:
                pass

            base_mod = request.app.module_manager.get_module("base") if hasattr(request.app, "module_manager") else getattr(request, "module", None)
            media_service = MediaService(base_mod or request.app)
            uploaded_results = []

            for file_item in file_list:
                res = await media_service.upload_media(
                    file=file_item,
                    title=title,
                    alt_text=alt_text,
                    caption=caption,
                    description=description,
                    module_name=module_name,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    user_id=user_id,
                    storage_backend=storage_backend
                )
                uploaded_results.append(res)

            return response.send_json({
                "success": True,
                "data": uploaded_results if len(uploaded_results) > 1 else (uploaded_results[0] if uploaded_results else None),
                "items": uploaded_results
            })
        except Exception as e:
            import traceback
            traceback.print_exc()
            response.set_status(500)
            return response.send_json({"success": False, "error": str(e)})

    @staticmethod
    async def update_media_api(request: Request, response: Response):
        """
        POST /api/base/media/<media_id>/update
        Mets à jour les métadonnées d'un média (titre, texte alternatif, légende, etc.).
        """
        try:
            query = getattr(request, "query", {}) or {}
            params = getattr(request, "params", {}) or {}

            payload = {}
            if hasattr(request, "json") and request.json:
                payload = request.json
            elif hasattr(request, "form") and request.form:
                payload = dict(request.form)

            media_id = params.get("media_id") or query.get("media_id") or (payload.get("media_id") if isinstance(payload, dict) else None)

            if not media_id:
                response.set_status(400)
                return response.send_json({"success": False, "error": "media_id est requis"})

            base_mod = request.app.module_manager.get_module("base") if hasattr(request.app, "module_manager") else getattr(request, "module", None)
            media_service = MediaService(base_mod or request.app)
            updated_media = await media_service.update_media_metadata(media_id, payload)
            if not updated_media:
                response.set_status(404)
                return response.send_json({"success": False, "error": "Média non trouvé"})

            return response.send_json({
                "success": True,
                "data": updated_media
            })
        except Exception as e:
            response.set_status(500)
            return response.send_json({"success": False, "error": str(e)})

    @staticmethod
    async def delete_media_api(request: Request, response: Response):
        """
        POST /api/base/media/<media_id>/delete
        Supprime un média physiquement du stockage et de la BDD.
        """
        try:
            query = getattr(request, "query", {}) or {}
            params = getattr(request, "params", {}) or {}

            payload = {}
            if hasattr(request, "json") and request.json:
                payload = request.json
            elif hasattr(request, "form") and request.form:
                payload = dict(request.form)

            media_id = params.get("media_id") or query.get("media_id") or (payload.get("media_id") if isinstance(payload, dict) else None)

            if not media_id:
                response.set_status(400)
                return response.send_json({"success": False, "error": "media_id est requis"})

            base_mod = request.app.module_manager.get_module("base") if hasattr(request.app, "module_manager") else getattr(request, "module", None)
            media_service = MediaService(base_mod or request.app)
            success = await media_service.delete_media(media_id)
            if not success:
                response.set_status(404)
                return response.send_json({"success": False, "error": "Média introuvable ou échec de suppression"})

            return response.send_json({
                "success": True,
                "media_id": media_id,
                "message": "Média supprimé avec succès"
            })
        except Exception as e:
            response.set_status(500)
            return response.send_json({"success": False, "error": str(e)})
