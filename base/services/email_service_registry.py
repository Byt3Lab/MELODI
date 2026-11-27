from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, TYPE_CHECKING
from core.utils.url import _url

if TYPE_CHECKING:
    from core import Application
    from base.repositories.setting_repository import SettingRepository


REQUIRED_EMAIL_PROVIDER_METHODS = ["connect", "disconnect", "send", "send_many", "verify_connection"]


def validate_email_provider(provider: Any) -> tuple[bool, List[str]]:
    """
    Vérifie la conformité d'un objet provider avec le contrat MailProvider sans créer
    de dépendance rigide entre modules (supporte héritage ou duck typing).
    Retourne (is_valid, missing_methods).
    """
    if provider is None:
        return False, ["provider est None"]

    missing = []
    for method in REQUIRED_EMAIL_PROVIDER_METHODS:
        attr = getattr(provider, method, None)
        if attr is None or not callable(attr):
            missing.append(method)

    return (len(missing) == 0, missing)


def resolve_email_icon(icon: str | None) -> str:
    """
    Résout l'icône d'un service :
    - URL externe (http://, https://) ou chemin absolu/relatif (/static/...) -> conservé tel quel.
    - Nom d'icône système (ex: 'email', 'dns', 'cloud') -> converti en /static_base_icons?name=<icon>.
    """
    if not icon:
        return _url("icons", {"name": "email", "fill": "#64748b"})
    icon = icon.strip()
    if icon.startswith("http://") or icon.startswith("https://") or icon.startswith("/"):
        return icon
    return _url("icons", {"name": icon})


@dataclass
class EmailServiceDescriptor:
    id: str
    name: str
    description: str
    icon: str
    config_url: str
    module: str = "base"
    enabled: bool = False
    is_default: bool = False
    provider: Optional[Any] = None
    provider_type: str = "native"  # "native", "custom_instance", "custom_module"
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def resolved_icon(self) -> str:
        return resolve_email_icon(self.icon)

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
            "provider_type": self.provider_type,
            "extra": self.extra,
        }


class EmailServiceRegistry:
    """
    Registre central des services de transport d'e-mails pour MELODI.
    Permet l'enregistrement dynamique de fournisseurs d'e-mails
    (SMTP multi-comptes, Amazon SES, Postfix, et modules tiers) via les hooks d'actions.
    """

    _instance: Optional[EmailServiceRegistry] = None

    def __init__(self, app: Application | None = None):
        self.app = app
        self._services: Dict[str, EmailServiceDescriptor] = {}

    @classmethod
    def get_instance(cls, app: Application | None = None) -> EmailServiceRegistry:
        if cls._instance is None:
            cls._instance = EmailServiceRegistry(app)
        elif app and cls._instance.app is None:
            cls._instance.app = app
        return cls._instance

    @staticmethod
    def normalize_id(service_id: str) -> str:
        clean = (service_id or "").strip().lower()
        if clean in ["amazon_ses", "aws_ses", "amazon-ses", "aws"]:
            return "ses"
        if clean in ["sendmail", "local_postfix", "postfix_local"]:
            return "postfix"
        if clean in ["multi_smtp", "smtp_accounts"]:
            return "smtp"
        return clean

    def register_service(self, data: Dict[str, Any] | EmailServiceDescriptor) -> EmailServiceDescriptor:
        """
        Enregistre un nouveau service d'e-mail.
        Accepte un dictionnaire ou un EmailServiceDescriptor.
        Données requises : id/name, title/name, description, config_url.
        """
        if isinstance(data, EmailServiceDescriptor):
            norm_id = self.normalize_id(data.id)
            data.id = norm_id
            self._services[norm_id] = data
            return data

        raw_id = data.get("id") or data.get("code") or data.get("name")
        if not raw_id:
            raise ValueError("L'identifiant du service d'e-mail ('id') est obligatoire.")

        service_id = self.normalize_id(str(raw_id))
        title = data.get("name") or data.get("title") or service_id.capitalize()
        desc = data.get("description") or f"Service d'e-mail {title}"
        icon = data.get("icon") or "email"
        config_url = data.get("config_url") or f"/admin/{data.get('module', 'base')}/settings/email"
        module_name = data.get("module") or "base"
        provider = data.get("provider")
        extra = data.get("extra") or {}

        if provider is not None:
            provider_type = "custom_instance"
        elif module_name and module_name != "base" and service_id not in ["smtp", "ses", "postfix"]:
            provider_type = "custom_module"
        else:
            provider_type = "native"

        descriptor = EmailServiceDescriptor(
            id=service_id,
            name=title,
            description=desc,
            icon=icon,
            config_url=config_url,
            module=module_name,
            provider=provider,
            provider_type=provider_type,
            extra=extra
        )

        self._services[service_id] = descriptor
        return descriptor

    def unregister_service(self, service_id: str) -> bool:
        """Désenregistre un service d'e-mail du registre."""
        norm_id = self.normalize_id(service_id)
        if norm_id in self._services:
            del self._services[norm_id]
            return True
        return False

    def get_service(self, service_id: str) -> Optional[EmailServiceDescriptor]:
        norm_id = self.normalize_id(service_id)
        return self._services.get(norm_id)

    def list_services(self) -> List[EmailServiceDescriptor]:
        return list(self._services.values())

    async def get_active_service_ids(self, repo: SettingRepository | None = None) -> List[str]:
        """Retourne la liste des identifiants des services d'e-mail activés."""
        if repo:
            raw_active = await repo.get_setting("active_email_services")
            if raw_active:
                try:
                    parsed = json.loads(raw_active)
                    if isinstance(parsed, list) and len(parsed) > 0:
                        return [self.normalize_id(s) for s in parsed]
                except Exception:
                    pass

        # Vérifier mode_email hérité
        legacy_mode = None
        if repo:
            legacy_mode = await repo.get_setting("mode_email")
        if not legacy_mode and self.app and hasattr(self.app, "config"):
            legacy_mode = getattr(self.app.config, "EMAIL_MODE", None)

        if legacy_mode:
            norm_legacy = self.normalize_id(legacy_mode)
            return [norm_legacy]

        # Par défaut : 'smtp' est actif
        return ["smtp"]

    async def get_default_service_id(self, repo: SettingRepository | None = None) -> str:
        """Retourne l'identifiant du service d'e-mail par défaut."""
        if repo:
            default_val = await repo.get_setting("default_email_backend")
            if default_val:
                return self.normalize_id(default_val)

        # Repli sur mode_email hérité
        if repo:
            legacy_mode = await repo.get_setting("mode_email")
            if legacy_mode:
                return self.normalize_id(legacy_mode)

        if self.app and hasattr(self.app, "config"):
            cfg_default = getattr(self.app.config, "EMAIL_MODE", "smtp")
            return self.normalize_id(cfg_default)

        return "smtp"

    async def list_services_enriched(self, repo: SettingRepository | None = None) -> List[EmailServiceDescriptor]:
        """Retourne tous les services enrichis de leur statut 'enabled' et 'is_default'."""
        active_ids = await self.get_active_service_ids(repo)
        default_id = await self.get_default_service_id(repo)

        enriched: List[EmailServiceDescriptor] = []
        for s in self._services.values():
            s_copy = EmailServiceDescriptor(
                id=s.id,
                name=s.name,
                description=s.description,
                icon=s.icon,
                config_url=s.config_url,
                module=s.module,
                enabled=(s.id in active_ids),
                is_default=(s.id == default_id),
                provider=s.provider,
                provider_type=s.provider_type,
                extra=s.extra
            )
            enriched.append(s_copy)

        return enriched

    async def list_active_services(self, repo: SettingRepository | None = None) -> List[EmailServiceDescriptor]:
        """Retourne uniquement les services activés."""
        all_services = await self.list_services_enriched(repo)
        active = [s for s in all_services if s.enabled]
        if not active and "smtp" in self._services:
            smtp_s = self._services["smtp"]
            active.append(EmailServiceDescriptor(
                id=smtp_s.id,
                name=smtp_s.name,
                description=smtp_s.description,
                icon=smtp_s.icon,
                config_url=smtp_s.config_url,
                module=smtp_s.module,
                enabled=True,
                is_default=True,
                provider=smtp_s.provider,
                provider_type=smtp_s.provider_type,
                extra=smtp_s.extra
            ))
        return active
