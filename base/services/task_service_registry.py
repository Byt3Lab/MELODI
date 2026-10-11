from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from core import Application
    from base.repositories.setting_repository import SettingRepository

logger = logging.getLogger("base.task_registry")


def resolve_task_icon(icon: str | None) -> str:
    if not icon:
        return "/static_base_icons?name=memory&fill=%234f46e5"
    icon = icon.strip()
    if icon.startswith("http://") or icon.startswith("https://") or icon.startswith("/"):
        return icon
    return f"/static_base_icons?name={icon}"


@dataclass
class TaskServiceDescriptor:
    id: str
    name: str
    description: str
    icon: str
    config_url: str
    module: str = "base"
    enabled: bool = False
    backend_type: str = "native"  # "native", "taskiq", "celery", "custom_module"
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def resolved_icon(self) -> str:
        return resolve_task_icon(self.icon)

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


class TaskServiceRegistry:
    """
    Registre centralisé des moteurs de tâches d'arrière-plan du système MELODI.
    Règle d'architecture : UN SEUL moteur de tâches peut être actif à la fois (single active backend).
    """

    _instance: Optional["TaskServiceRegistry"] = None

    def __init__(self, app: Optional[Application] = None):
        self.app = app
        self._services: Dict[str, TaskServiceDescriptor] = {}

    @classmethod
    def get_instance(cls, app: Optional[Application] = None) -> "TaskServiceRegistry":
        if cls._instance is None:
            cls._instance = cls(app)
        elif app is not None and cls._instance.app is None:
            cls._instance.app = app
        return cls._instance

    @staticmethod
    def normalize_id(service_id: str) -> str:
        if not service_id:
            return "internal"
        sid = service_id.strip().lower()
        if sid in ["asyncio", "in_memory"]:
            return "internal"
        return sid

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
    ) -> TaskServiceDescriptor:
        norm_id = self.normalize_id(id)
        descriptor = TaskServiceDescriptor(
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
        logger.info(f"Moteur de tâches enregistré: '{norm_id}' ({name}) par le module '{module}'")
        return descriptor

    def unregister_service(self, id: str) -> bool:
        norm_id = self.normalize_id(id)
        if norm_id in self._services:
            del self._services[norm_id]
            logger.info(f"Moteur de tâches retiré: '{norm_id}'")
            return True
        return False

    def get_service(self, id: str) -> Optional[TaskServiceDescriptor]:
        return self._services.get(self.normalize_id(id))

    def list_services(self) -> List[TaskServiceDescriptor]:
        return list(self._services.values())

    async def get_active_service_id(self, repo: SettingRepository) -> str:
        """
        Récupère l'identifiant du moteur de tâches actuellement actif.
        Un seul moteur peut être actif à la fois.
        """
        active = await repo.get_setting("active_task_backend")
        if not active:
            active = await repo.get_setting("task_backend")
        norm = self.normalize_id(active or "internal")
        if norm in self._services:
            return norm
        return "internal"

    async def set_active_service(self, repo: SettingRepository, service_id: str) -> bool:
        """
        Définit l'unique moteur de tâches actif du système.
        Désactive automatiquement le moteur précédemment sélectionné.
        """
        norm_id = self.normalize_id(service_id)
        if norm_id not in self._services:
            logger.warning(f"Tentative d'activation d'un moteur de tâches inconnu: {norm_id}")
            return False

        await repo.set_setting("active_task_backend", norm_id)
        await repo.set_setting("task_backend", norm_id)

        if self.app and hasattr(self.app, "config"):
            self.app.config.TASK_BACKEND = norm_id

        # Recharger le backend dans l'instance singleton core.task_manager
        if self.app and hasattr(self.app, "task_manager"):
            try:
                settings = await repo.get_all_settings()
                redis_host = settings.get("redis_host", "localhost")
                redis_port = int(settings.get("redis_port", 6379)) if str(settings.get("redis_port", "")).isdigit() else 6379
                redis_password = settings.get("redis_password") or None
                redis_db = int(settings.get("redis_db", 0)) if str(settings.get("redis_db", "")).isdigit() else 0
                broker_url = settings.get("taskiq_broker_url") or settings.get("celery_broker_url") or None

                if hasattr(self.app.task_manager, "set_active_backend"):
                    self.app.task_manager.set_active_backend(norm_id)
                if hasattr(self.app.task_manager, "reload_backend"):
                    self.app.task_manager.reload_backend(
                        name=norm_id,
                        redis_host=redis_host,
                        redis_port=redis_port,
                        redis_password=redis_password,
                        redis_db=redis_db,
                        broker_url=broker_url
                    )
            except Exception as e:
                logger.error(f"Erreur lors du rechargement du moteur de tâches vers '{norm_id}': {e}")

        logger.info(f"Moteur de tâches actif basculé exclusivement sur : '{norm_id}'")
        return True

    async def list_services_enriched(self, repo: SettingRepository) -> List[TaskServiceDescriptor]:
        """
        Retourne la liste des services avec état d'activation exclusif.
        Exactement UN SEUL service a enabled=True.
        """
        active_id = await self.get_active_service_id(repo)
        enriched = []
        for s in self.list_services():
            is_active = (s.id == active_id)
            enriched.append(TaskServiceDescriptor(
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
