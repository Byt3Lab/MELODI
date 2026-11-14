from typing import Optional, Any
from .provider import ModuleEntitlementProvider


class EntitlementManager:
    """
    Gestionnaire centralisé des providers de droits commerciaux des modules.

    Principe fondamental : MELODI Core ne décide jamais lui-même des règles commerciales
    et n'impose aucune licence centralisée.
    - Si un module n'enregistre AUCUN provider, le module est considéré comme 100% accessible et gratuit.
    - Si un module enregistre un ModuleEntitlementProvider, le gestionnaire lui délègue les vérifications.
    """

    def __init__(self, app=None):
        self.app = app
        self._providers: dict[str, ModuleEntitlementProvider] = {}

    def register_provider(self, module_name: str, provider: ModuleEntitlementProvider) -> None:
        """
        Enregistre un provider de droits commerciaux pour un module donné.
        """
        if not isinstance(provider, ModuleEntitlementProvider):
            raise TypeError(f"Le provider pour '{module_name}' doit être une instance de ModuleEntitlementProvider.")
        self._providers[module_name] = provider

    def unregister_provider(self, module_name: str) -> None:
        """
        Désenregistre le provider d'un module.
        """
        self._providers.pop(module_name, None)

    def get_provider(self, module_name: str) -> Optional[ModuleEntitlementProvider]:
        """
        Retourne le provider associé à un module, ou None s'il n'en a pas déclaré.
        """
        return self._providers.get(module_name)

    def has_provider(self, module_name: str) -> bool:
        """
        Indique si un module a enregistré un provider de droits commerciaux.
        """
        return module_name in self._providers

    async def check_access(
        self,
        module_name: str,
        organization_id: str,
        feature: str,
        context: Optional[dict[str, Any]] = None
    ) -> bool:
        """
        Vérifie si une organisation a accès à une fonctionnalité d'un module.
        Si aucun provider n'est déclaré pour ce module, retourne True (accès libre par défaut).
        """
        provider = self.get_provider(module_name)
        if not provider:
            return True
        return await provider.check_access(organization_id, feature, context)

    async def get_subscription(
        self,
        module_name: str,
        organization_id: str
    ) -> Optional[dict[str, Any]]:
        """
        Retourne les informations d'abonnement pour une organisation, ou None.
        """
        provider = self.get_provider(module_name)
        if not provider:
            return None
        return await provider.get_subscription(organization_id)

    async def get_available_features(
        self,
        module_name: str,
        organization_id: str
    ) -> list[str]:
        """
        Retourne les fonctionnalités débloquées pour une organisation.
        Si aucun provider, retourne une liste vide (toutes fonctionnalités accessibles sans restriction).
        """
        provider = self.get_provider(module_name)
        if not provider:
            return []
        return await provider.get_available_features(organization_id)
