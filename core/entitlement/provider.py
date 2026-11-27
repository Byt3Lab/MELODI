from abc import ABC, abstractmethod
from typing import Any, Optional


class ModuleEntitlementProvider(ABC):
    """
    Contrat technique permettant à un module d'implémenter son propre
    système de validation des droits commerciaux pour une organisation.

    Ce contrat sépare strictement la couche technique (permissions, sécurité RBAC, routes)
    des règles commerciales définies de manière autonome par l'éditeur du module.
    """

    @abstractmethod
    async def check_access(
        self,
        organization_id: str,
        feature: str,
        context: Optional[dict[str, Any]] = None
    ) -> bool:
        """
        Vérifie si l'organisation spécifiée dispose du droit d'utiliser
        une fonctionnalité commerciale donnée.

        :param organization_id: Identifiant de l'organisation cliente.
        :param feature: Identifiant technique de la fonctionnalité commerciale (ex: 'advanced_reports', 'sms_notifications').
        :param context: Contexte d'exécution optionnel (utilisateur, paramètres, métadonnées).
        :return: True si l'accès est autorisé, False sinon.
        """
        pass

    @abstractmethod
    async def get_subscription(
        self,
        organization_id: str
    ) -> Optional[dict[str, Any]]:
        """
        Retourne les détails de l'offre ou de l'abonnement actif pour l'organisation.
        Peut retourner None si aucun abonnement n'est actif ou si le module est gratuit.

        Exemple de retour :
        {
            "plan_id": "pro",
            "plan_name": "Offre Professionnelle",
            "status": "active",
            "valid_until": "2027-12-31T23:59:59Z",
            "is_trial": False,
            "metadata": {...}
        }
        """
        pass

    @abstractmethod
    async def get_available_features(
        self,
        organization_id: str
    ) -> list[str]:
        """
        Retourne la liste complète des fonctionnalités débloquées pour l'organisation.
        """
        pass
