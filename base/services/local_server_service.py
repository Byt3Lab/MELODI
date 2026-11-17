from __future__ import annotations
import secrets
import json
from datetime import datetime
from typing import Any
from core.service import Service
from base.repositories.local_server_repository import LocalServerRepository
from base.repositories.user_repository import UserRepository
from base.repositories.setting_repository import SettingRepository
from core.utils.password import verify_password
from core.utils.generate import gen_id_by_uuid4
from core.utils.jwt import JwtUtils

class LocalServerService(Service):
    def __init__(self, module=None):
        super().__init__(module)
        self.repo = LocalServerRepository(self.module)

    async def pair_local_server(self, data: dict[str, Any], client_ip: str | None = None) -> dict[str, Any]:
        """
        Associe un nouveau Serveur Local au Serveur Central :
        1. Valide les identifiants administrateur du Central.
        2. Crée un enregistrement de Serveur Local avec une clé API sécurisée.
        3. Renvoie la clé API et les paramètres de base de l'organisation.
        """
        admin_username = data.get("admin_username") or data.get("username")
        admin_password = data.get("admin_password") or data.get("password")
        node_name = (data.get("node_name") or data.get("name") or "").strip()
        node_code = (data.get("node_code") or data.get("code") or "").strip()
        branch_id = data.get("branch_id")

        if not admin_username or not admin_password:
            return {"status": "error", "message": "Identifiants administrateur du serveur central requis."}, 401

        if not node_name:
            return {"status": "error", "message": "Le nom du serveur local est requis (ex: Caisse Principale)."}, 400

        # 1. Vérification des identifiants admin sur le Central
        user_repo = UserRepository(self.module)
        user = await user_repo.get_user_by_username_or_email(admin_username)

        if not user or not getattr(user, "is_active", False):
            return {"status": "error", "message": "Compte administrateur introuvable ou inactif sur le serveur central."}, 401

        if not getattr(user, "is_sudo", False) and not getattr(user, "is_admin", False):
            return {"status": "error", "message": "Seul un compte administrateur peut associer un serveur local."}, 403

        if not verify_password(admin_password, user.password):
            return {"status": "error", "message": "Mot de passe administrateur incorrect sur le serveur central."}, 401

        # 2. Génération de code unique si non fourni
        if not node_code:
            import re
            clean_code = re.sub(r'[^a-zA-Z0-9]', '', node_name.upper())[:6] or "NODE"
            node_code = f"LOC-{clean_code}-{secrets.token_hex(2).upper()}"
        else:
            existing_code = await self.repo.get_by_code(node_code)
            if existing_code:
                node_code = f"{node_code}-{secrets.token_hex(2).upper()}"

        # 3. Génération de la clé API sécurisée permanente
        api_key = f"ml_sec_{secrets.token_urlsafe(32)}"
        server_id = gen_id_by_uuid4(prefix="srv_loc_")

        # Génération du token JWT associé
        jwt_token = ""
        try:
            jwt_token = JwtUtils.encode(payload={"sub": server_id, "code": node_code, "role": "local_server"}, expires_in_hours=24 * 365)
        except Exception:
            jwt_token = api_key

        server_data = {
            "id": server_id,
            "name": node_name,
            "code": node_code,
            "api_key": api_key,
            "jwt_token": jwt_token,
            "status": "active",
            "branch_id": branch_id,
            "ip_address": client_ip,
            "last_heartbeat_at": datetime.now(),
            "installed_modules": json.dumps(data.get("installed_modules", [])),
            "notes": data.get("notes") or f"Appairé par l'admin {admin_username} le {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }

        created = await self.repo.create(server_data)

        # 4. Récupération des informations d'organisation pour le serveur local
        setting_repo = SettingRepository(self.module)
        org_name = await setting_repo.get_setting("org_name", default="MELODI")
        currency = await setting_repo.get_setting("currency", default="XAF")
        lang = await setting_repo.get_setting("lang", default="fr")
        time_zone = await setting_repo.get_setting("time_zone", default="UTC")
        country = await setting_repo.get_setting("country", default="CM")

        return {
            "status": "ok",
            "message": "Serveur local associé avec succès au Serveur Central.",
            "server": {
                "id": created.id,
                "name": created.name,
                "code": created.code,
                "api_key": api_key,
                "jwt_token": jwt_token,
            },
            "org_config": {
                "org_name": org_name,
                "currency": currency,
                "lang": lang,
                "time_zone": time_zone,
                "country": country
            }
        }, 200

    async def authenticate_local_server(self, api_key: str | None, client_ip: str | None = None) -> Any:
        """Vérifie l'authenticité d'une clé API de serveur local."""
        if not api_key:
            return None
        server = await self.repo.get_by_api_key(api_key.strip())
        if not server or server.status != "active":
            return None

        # Mettre à jour l'empreinte de présence
        await self.repo.update_last_seen(server.id, ip_address=client_ip, is_sync=False)
        return server

    async def list_servers(self, status: str | None = None) -> list[dict[str, Any]]:
        servers = await self.repo.list_all(status=status)
        result = []
        for s in servers:
            result.append({
                "id": s.id,
                "name": s.name,
                "code": s.code,
                "status": s.status,
                "branch_id": s.branch_id,
                "ip_address": s.ip_address,
                "last_sync_at": s.last_sync_at.isoformat() if s.last_sync_at else None,
                "last_heartbeat_at": s.last_heartbeat_at.isoformat() if s.last_heartbeat_at else None,
                "installed_modules": json.loads(s.installed_modules) if s.installed_modules else [],
                "created_at": s.created_at.isoformat() if s.created_at else None,
            })
        return result

    async def revoke_server(self, server_id: str) -> bool:
        updated = await self.repo.update(server_id, {"status": "revoked"})
        return bool(updated)

    async def regenerate_api_key(self, server_id: str) -> dict[str, Any] | None:
        new_key = f"ml_sec_{secrets.token_urlsafe(32)}"
        updated = await self.repo.update(server_id, {"api_key": new_key, "status": "active"})
        if not updated:
            return None
        return {"id": server_id, "api_key": new_key, "name": updated.name}

    async def get_available_local_modules(self) -> list[dict[str, Any]]:
        """
        Retourne la liste des modules disponibles sur le Serveur Central
        qui sont explicitement conçus pour s'exécuter sur un Serveur Local (type_distribution='local').
        """
        all_modules = self.app.module_manager.list_modules()
        local_modules = []

        for m in all_modules:
            infos = m.get("infos") or {}
            type_dist = str(infos.get("type_distribution", "")).lower().strip()
            # On inclut les modules marqués 'local' ou 'universal'
            if type_dist in ("local", "universal"):
                local_modules.append({
                    "name": m.get("name"),
                    "title": infos.get("title") or infos.get("name") or m.get("name"),
                    "description": infos.get("description", ""),
                    "version": infos.get("version", "1.0.0"),
                    "author": infos.get("author", ""),
                    "type_distribution": type_dist,
                    "icon": infos.get("icon") or f"/static_base_icons?name=extension&fill=4f46e5"
                })

        return local_modules

    async def receive_sync_batch(self, server_id: str, batch: list[dict[str, Any]], client_ip: str | None = None) -> dict[str, Any]:
        """
        Traite un lot d'opérations synchronisées depuis un serveur local (ex: ventes de caisse).
        """
        processed = 0
        errors = []

        for item in batch:
            event_type = item.get("event_type")
            entity_type = item.get("entity_type")
            entity_id = item.get("entity_id")
            payload = item.get("payload")
            if isinstance(payload, str):
                try:
                    payload = json.loads(payload)
                except Exception:
                    pass

            # Déclencher le hook d'intégration pour les modules écouteurs sur le Central
            try:
                if hasattr(self.app, "hook_manager") and self.app.hook_manager:
                    await self.app.hook_manager.action.execute(
                        "base",
                        "local_server_sync_event",
                        {
                            "server_id": server_id,
                            "event_type": event_type,
                            "entity_type": entity_type,
                            "entity_id": entity_id,
                            "payload": payload,
                            "timestamp": datetime.now().isoformat()
                        }
                    )
                processed += 1
            except Exception as e:
                errors.append({"entity_id": entity_id, "error": str(e)})

        # Mettre à jour l'horodatage de synchronisation
        await self.repo.update_last_seen(server_id, ip_address=client_ip, is_sync=True)

        return {
            "status": "ok",
            "processed": processed,
            "failed": len(errors),
            "errors": errors
        }
