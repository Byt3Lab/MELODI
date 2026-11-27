from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, TYPE_CHECKING
from core.utils.url import _url

if TYPE_CHECKING:
    from core import Application
    from base.repositories.setting_repository import SettingRepository

logger = logging.getLogger("base.process_manager_registry")


def resolve_pm_icon(icon: str | None) -> str:
    if not icon:
        return _url("icons", {"name": "developer_board", "fill": "#4f46e5"})
    icon = icon.strip()
    if icon.startswith("http://") or icon.startswith("https://") or icon.startswith("/"):
        return icon
    return _url("icons", {"name": icon})


@dataclass
class ProcessManagerServiceDescriptor:
    id: str
    name: str
    description: str
    icon: str
    config_url: str
    module: str = "base"
    enabled: bool = False
    backend_type: str = "native"  # "native", "custom_module"
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def resolved_icon(self) -> str:
        return resolve_pm_icon(self.icon)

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
            "backend_type": self.backend_type,
            "extra": self.extra,
        }


class ProcessManagerServiceRegistry:
    """
    Registre centralisé des services Process Manager (supervision de processus et cycle de vie).
    Règle d'architecture : UN SEUL superviseur peut être actif à la fois (single active backend).
    """

    _instance: Optional["ProcessManagerServiceRegistry"] = None

    def __init__(self, app: Optional[Application] = None):
        self.app = app
        self._services: Dict[str, ProcessManagerServiceDescriptor] = {}

    @classmethod
    def get_instance(cls, app: Optional[Application] = None) -> "ProcessManagerServiceRegistry":
        if cls._instance is None:
            cls._instance = cls(app)
        elif app is not None and cls._instance.app is None:
            cls._instance.app = app
        return cls._instance

    @staticmethod
    def normalize_id(service_id: str) -> str:
        if not service_id:
            return "native"
        return service_id.strip().lower()

    def register_service(
        self,
        id: str,
        name: str,
        description: str,
        icon: str,
        config_url: str,
        module: str = "base",
        backend_type: str = "native",
        extra: Optional[Dict[str, Any]] = None,
    ) -> ProcessManagerServiceDescriptor:
        norm_id = self.normalize_id(id)
        descriptor = ProcessManagerServiceDescriptor(
            id=norm_id,
            name=name,
            description=description,
            icon=icon,
            config_url=config_url,
            module=module,
            backend_type=backend_type,
            extra=extra or {},
        )
        self._services[norm_id] = descriptor
        logger.info(f"Service Process Manager enregistré: '{norm_id}' ({name}) par le module '{module}'")
        return descriptor

    def unregister_service(self, id: str) -> bool:
        norm_id = self.normalize_id(id)
        if norm_id in self._services:
            del self._services[norm_id]
            logger.info(f"Service Process Manager retiré: '{norm_id}'")
            return True
        return False

    def get_service(self, id: str) -> Optional[ProcessManagerServiceDescriptor]:
        return self._services.get(self.normalize_id(id))

    def list_services(self) -> List[ProcessManagerServiceDescriptor]:
        return list(self._services.values())

    async def get_active_service_id(self, repo: SettingRepository) -> str:
        """
        Récupère l'identifiant du backend Process Manager actuellement actif.
        Un seul superviseur peut être actif à la fois.
        """
        active = await repo.get_setting("active_process_manager_backend")
        if not active:
            active = await repo.get_setting("process_manager_mode") or await repo.get_setting("sidecar_mode")
        norm = self.normalize_id(active or "native")
        if norm in self._services:
            return norm
        return "native"

    async def set_active_service(self, repo: SettingRepository, service_id: str) -> bool:
        """
        Définit l'unique backend Process Manager actif du système.
        Désactive automatiquement le superviseur précédemment sélectionné.
        """
        norm_id = self.normalize_id(service_id)
        if norm_id not in self._services:
            logger.warning(f"Tentative d'activation d'un service Process Manager inconnu: {norm_id}")
            return False

        await repo.set_setting("active_process_manager_backend", norm_id)
        await repo.set_setting("process_manager_mode", norm_id)
        await repo.set_setting("sidecar_mode", norm_id)

        if self.app and hasattr(self.app, "config"):
            self.app.config.PROCESS_MANAGER_MODE = norm_id
            self.app.config.SIDECAR_MODE = norm_id

        logger.info(f"Service Process Manager actif basculé exclusivement sur : '{norm_id}'")
        return True

    async def list_services_enriched(self, repo: SettingRepository) -> List[ProcessManagerServiceDescriptor]:
        """
        Retourne la liste des services avec état d'activation exclusif.
        Exactement UN SEUL service a enabled=True.
        """
        active_id = await self.get_active_service_id(repo)
        enriched = []
        for s in self.list_services():
            is_active = (s.id == active_id)
            enriched.append(ProcessManagerServiceDescriptor(
                id=s.id,
                name=s.name,
                description=s.description,
                icon=s.icon,
                config_url=s.config_url,
                module=s.module,
                enabled=is_active,
                backend_type=s.backend_type,
                extra=s.extra.copy(),
            ))
        return enriched
