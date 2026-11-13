from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, TYPE_CHECKING
from core.utils.url import _url

if TYPE_CHECKING:
    from core import Application
    from base.repositories.setting_repository import SettingRepository


REQUIRED_STORAGE_BACKEND_METHODS = ["save", "get_public_url", "read", "get_metadata", "update", "delete"]


def validate_storage_backend(backend: Any) -> tuple[bool, List[str]]:
    """
    Vérifie la conformité d'un objet backend avec le contrat StorageInterface sans créer
    de dépendance rigide entre modules (supporte héritage ou duck typing).
    Retourne (is_valid, missing_methods).
    """
    if backend is None:
        return False, ["backend est None"]

    missing = []
    for method in REQUIRED_STORAGE_BACKEND_METHODS:
        attr = getattr(backend, method, None)
        if attr is None or not callable(attr):
            missing.append(method)

    return (len(missing) == 0, missing)


def resolve_storage_icon(icon: str | None) -> str:
    """
    Résout l'icône d'un service :
    - URL externe (http://, https://) ou chemin absolu/relatif (/static/...) -> conservé tel quel.
    - Nom d'icône système (ex: 'folder_open', 'cloud_upload') -> converti en /static_base_icons?name=<icon>.
    """
    if not icon:
        return _url("icons", {"name": "extension", "fill": "#64748b"})
    icon = icon.strip()
    if icon.startswith("http://") or icon.startswith("https://") or icon.startswith("/"):
        return icon
    return _url("icons", {"name": icon})


@dataclass
class StorageServiceDescriptor:
    id: str
    name: str
    description: str
    icon: str
    config_url: str
    module: str = "base"
    enabled: bool = False
    is_default: bool = False
    backend: Optional[Any] = None
    backend_type: str = "native"  # "native", "custom_instance", "custom_module"
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def resolved_icon(self) -> str:
        return resolve_storage_icon(self.icon)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "icon": self.icon,
            "resolved_icon": self.resolved_icon,
            "config_url": self.config_url,
            "module": self.module,
            "enabled": self.enabled,
            "is_default": self.is_default,
            "backend_type": self.backend_type,
            "extra": self.extra,
        }


class StorageServiceRegistry:
    """
    Registre central des services de stockage pour MELODI.
    Permet l'enregistrement programmatique dynamique de fournisseurs de stockage
    (Local, AWS S3, Google Cloud Storage, et modules tiers) via les hooks d'actions.
    """

    _instance: Optional[StorageServiceRegistry] = None

    def __init__(self, app: Application | None = None):
        self.app = app
        self._services: Dict[str, StorageServiceDescriptor] = {}
        self._ensure_default_services()

    def _ensure_default_services(self):
        """Assure que les services de stockage natifs (local, s3, gcstorage) sont toujours enregistrés."""
        if "local" not in self._services:
            self.register_service({
                "id": "local",
                "name": "Stockage Local",
                "description": "Stockage physique direct des fichiers et médias sur le disque du serveur.",
                "icon": "folder_open",
                "config_url": "/admin/base/settings/storage/local",
                "module": "base"
            })
        if "s3" not in self._services:
            self.register_service({
                "id": "s3",
                "name": "Amazon S3",
                "description": "Stockage d'objets cloud haute disponibilité Amazon Web Services S3.",
                "icon": "cloud_upload",
                "config_url": "/admin/base/settings/storage/s3",
                "module": "base"
            })
        if "gcstorage" not in self._services:
            self.register_service({
                "id": "gcstorage",
                "name": "Google Cloud Storage",
                "description": "Stockage d'objets sécurisé haute performance Google Cloud Storage (GCS).",
                "icon": "cloud",
                "config_url": "/admin/base/settings/storage/gcs",
                "module": "base"
            })

    @classmethod
    def get_instance(cls, app: Application | None = None) -> StorageServiceRegistry:
        if cls._instance is None:
            cls._instance = StorageServiceRegistry(app)
        elif app and cls._instance.app is None:
            cls._instance.app = app
        cls._instance._ensure_default_services()
        return cls._instance

    @staticmethod
    def normalize_id(service_id: Any) -> str:
        if not service_id or not isinstance(service_id, str):
            return ""
        clean = service_id.strip().lower()
        if clean in ["aws", "amazon"]:
            return "s3"
        if clean in ["gcs", "google"]:
            return "gcstorage"
        return clean

    def register_service(self, data: Dict[str, Any] | StorageServiceDescriptor) -> StorageServiceDescriptor:
        """
        Enregistre un nouveau service de stockage.
        Accepte un dictionnaire ou un StorageServiceDescriptor.
        Données requises : id/name, title/name, description, config_url.
        """
        if isinstance(data, StorageServiceDescriptor):
            norm_id = self.normalize_id(data.id)
            data.id = norm_id
            self._services[norm_id] = data
            return data

        raw_id = data.get("id") or data.get("code") or data.get("name")
        if not raw_id:
            raise ValueError("L'identifiant du service de stockage ('id') est obligatoire.")

        service_id = self.normalize_id(str(raw_id))
        title = data.get("name") or data.get("title") or service_id.capitalize()
        desc = data.get("description") or f"Service de stockage {title}"
        icon = data.get("icon") or "folder_open"
        config_url = data.get("config_url") or f"/admin/{data.get('module', 'base')}/settings/storage"
        module_name = data.get("module") or "base"
        backend = data.get("backend")
        extra = data.get("extra") or {}

        if backend is not None:
            backend_type = "custom_instance"
        elif module_name and module_name != "base" and service_id not in ["local", "s3", "gcstorage"]:
            backend_type = "custom_module"
        else:
            backend_type = "native"

        descriptor = StorageServiceDescriptor(
            id=service_id,
            name=title,
            description=desc,
            icon=icon,
            config_url=config_url,
            module=module_name,
            backend=backend,
            backend_type=backend_type,
            extra=extra
        )

        self._services[service_id] = descriptor
        return descriptor

    def unregister_service(self, service_id: str) -> bool:
        """Désenregistre un service de stockage du registre."""
        norm_id = self.normalize_id(service_id)
        if norm_id in self._services:
            del self._services[norm_id]
            return True
        return False

    def get_service(self, service_id: str) -> Optional[StorageServiceDescriptor]:
        norm_id = self.normalize_id(service_id)
        return self._services.get(norm_id)

    def list_services(self) -> List[StorageServiceDescriptor]:
        return list(self._services.values())

    async def get_active_service_ids(self, repo: SettingRepository | None = None) -> List[str]:
        """Retourne la liste des identifiants de stockages actuellement activés."""
        if repo:
            raw_active = await repo.get_setting("active_storage_services")
            if raw_active:
                try:
                    parsed = json.loads(raw_active)
                    if isinstance(parsed, list) and len(parsed) > 0:
                        return [self.normalize_id(s) for s in parsed]
                except Exception:
                    pass

        # Si non configuré, vérifier l'ancien mode_storage
        legacy_mode = None
        if repo:
            legacy_mode = await repo.get_setting("mode_storage")
        if not legacy_mode and self.app and hasattr(self.app, "config"):
            legacy_mode = getattr(self.app.config, "TYPE_STORAGE", None)

        if legacy_mode:
            norm_legacy = self.normalize_id(legacy_mode)
            if norm_legacy:
                return [norm_legacy]

        # Par défaut : 'local' est actif
        return ["local"]

    async def get_default_service_id(self, repo: SettingRepository | None = None) -> str:
        """Retourne l'identifiant du service par défaut."""
        if repo:
            default_val = await repo.get_setting("default_storage_backend")
            if default_val:
                norm = self.normalize_id(default_val)
                if norm:
                    return norm

        # Repli sur mode_storage hérité
        if repo:
            legacy_mode = await repo.get_setting("mode_storage")
            if legacy_mode:
                norm = self.normalize_id(legacy_mode)
                if norm:
                    return norm

        if self.app and hasattr(self.app, "config"):
            cfg_default = getattr(self.app.config, "TYPE_STORAGE", "local")
            norm = self.normalize_id(cfg_default)
            if norm:
                return norm

        return "local"

    async def list_services_enriched(self, repo: SettingRepository | None = None) -> List[StorageServiceDescriptor]:
        """Retourne tous les services enregistrés enrichis de leur statut 'enabled' et 'is_default'."""
        active_ids = await self.get_active_service_ids(repo)
        default_id = await self.get_default_service_id(repo)

        enriched: List[StorageServiceDescriptor] = []
        for s in self._services.values():
            s_copy = StorageServiceDescriptor(
                id=s.id,
                name=s.name,
                description=s.description,
                icon=s.icon,
                config_url=s.config_url,
                module=s.module,
                enabled=(s.id in active_ids),
                is_default=(s.id == default_id),
                backend=s.backend,
                backend_type=s.backend_type,
                extra=s.extra
            )
            enriched.append(s_copy)

        return enriched

    async def list_active_services(self, repo: SettingRepository | None = None) -> List[StorageServiceDescriptor]:
        """Retourne uniquement les services activés."""
        all_services = await self.list_services_enriched(repo)
        active = [s for s in all_services if s.enabled]
        # Si aucun actif trouvé, assurer au moins local si disponible
        if not active and "local" in self._services:
            local_s = self._services["local"]
            active.append(StorageServiceDescriptor(
                id=local_s.id,
                name=local_s.name,
                description=local_s.description,
                icon=local_s.icon,
                config_url=local_s.config_url,
                module=local_s.module,
                enabled=True,
                is_default=True,
                backend=local_s.backend,
                backend_type=local_s.backend_type,
                extra=local_s.extra
            ))
        return active
