from __future__ import annotations

from quart import send_file
from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.services.backup_service import BackupService


class BackupsAPIController:
    """Contrôleur API REST pour les sauvegardes de versions (modules, core, base de données) et le rollback."""

    @staticmethod
    def _get_actor(request: Request) -> str:
        user = getattr(request, "user", None)
        return str(getattr(user, "username", None) or getattr(user, "email", None) or "admin")

    @staticmethod
    @require_permission("base.modules:read")
    async def list_backups(request: Request, response: Response):
        try:
            query = getattr(request, "query", None) or {}
            target_type = query.get("target_type") or None
            target_name = query.get("target_name") or None
            svc = BackupService(request.app)
            items = svc.list_backups(target_type=target_type, target_name=target_name)
            return response.send_json({"success": True, "data": items})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.modules:write")
    async def create_backup(request: Request, response: Response):
        from core.deployment.hosting import is_hosting_locked, hosting_locked_response
        if is_hosting_locked(request.app, "backups"):
            return hosting_locked_response(response, request.app, "backups", "La création de sauvegarde")
        try:
            body = getattr(request, "json", None) or {}
            target_type = str(body.get("target_type") or "module").strip().lower()
            target_name = str(body.get("target_name") or "").strip()
            note = str(body.get("note") or "").strip()
            include_db = bool(body.get("include_db", False))
            actor = BackupsAPIController._get_actor(request)

            svc = BackupService(request.app)
            if target_type == "module":
                if not target_name:
                    return response.send_json({"success": False, "error": "Le nom du module est requis."}, status=400)
                manifest = await svc.create_module_backup(
                    module_name=target_name,
                    note=note,
                    include_db=include_db,
                    created_by=actor,
                )
            elif target_type == "core":
                manifest = await svc.create_core_backup(
                    note=note,
                    include_db=include_db,
                    created_by=actor,
                )
            elif target_type == "database":
                manifest = await svc.create_database_backup(
                    note=note,
                    created_by=actor,
                )
            else:
                return response.send_json({"success": False, "error": f"Type inconnu : {target_type}"}, status=400)

            return response.send_json({
                "success": True,
                "message": "Sauvegarde créée avec succès.",
                "data": manifest,
            })
        except FileNotFoundError as e:
            return response.send_json({"success": False, "error": str(e)}, status=404)
        except ValueError as e:
            return response.send_json({"success": False, "error": str(e)}, status=400)
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.modules:write")
    async def restore_backup(request: Request, response: Response):
        from core.deployment.hosting import is_hosting_locked, hosting_locked_response
        if is_hosting_locked(request.app, "backups"):
            return hosting_locked_response(response, request.app, "backups", "La restauration de sauvegarde")
        try:
            params = getattr(request, "params", None) or {}
            body = getattr(request, "json", None) or {}
            backup_id = params.get("backup_id") or body.get("backup_id")
            if not backup_id:
                return response.send_json({"success": False, "error": "backup_id requis."}, status=400)

            create_safety = bool(body.get("create_safety_backup", True))
            actor = BackupsAPIController._get_actor(request)

            svc = BackupService(request.app)
            res = await svc.restore_backup(
                backup_id=str(backup_id),
                create_safety_backup=create_safety,
                created_by=actor,
            )
            return response.send_json({"success": True, "message": res.get("message"), "data": res})
        except FileNotFoundError as e:
            return response.send_json({"success": False, "error": str(e)}, status=404)
        except ValueError as e:
            return response.send_json({"success": False, "error": str(e)}, status=400)
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.modules:write")
    async def toggle_pin(request: Request, response: Response):
        try:
            params = getattr(request, "params", None) or {}
            backup_id = params.get("backup_id")
            if not backup_id:
                return response.send_json({"success": False, "error": "backup_id requis."}, status=400)
            svc = BackupService(request.app)
            manifest = svc.toggle_pin(str(backup_id))
            return response.send_json({"success": True, "data": manifest})
        except FileNotFoundError as e:
            return response.send_json({"success": False, "error": str(e)}, status=404)
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.modules:write")
    async def delete_backup(request: Request, response: Response):
        from core.deployment.hosting import is_hosting_locked, hosting_locked_response
        if is_hosting_locked(request.app, "backups"):
            return hosting_locked_response(response, request.app, "backups", "La suppression de sauvegarde")
        try:
            params = getattr(request, "params", None) or {}
            backup_id = params.get("backup_id")
            if not backup_id:
                return response.send_json({"success": False, "error": "backup_id requis."}, status=400)
            svc = BackupService(request.app)
            svc.delete_backup(str(backup_id))
            return response.send_json({"success": True, "message": "Sauvegarde supprimée."})
        except PermissionError as e:
            return response.send_json({"success": False, "error": str(e)}, status=403)
        except FileNotFoundError as e:
            return response.send_json({"success": False, "error": str(e)}, status=404)
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.modules:read")
    async def download_backup(request: Request, response: Response):
        try:
            params = getattr(request, "params", None) or {}
            backup_id = params.get("backup_id")
            if not backup_id:
                return response.send_json({"success": False, "error": "backup_id requis."}, status=400)
            svc = BackupService(request.app)
            archive_path, manifest = svc.get_backup_file_path(str(backup_id))
            return await send_file(str(archive_path), as_attachment=True, attachment_filename=manifest["filename"])
        except FileNotFoundError as e:
            return response.send_json({"success": False, "error": str(e)}, status=404)
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)
