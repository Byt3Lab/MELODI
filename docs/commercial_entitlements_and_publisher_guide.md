# 📜 Guide des Droits Commerciaux, Monétisation et Guide Éditeur MELODI

> **Référence d'architecture :** Ce document détaille la nouvelle architecture économique et de distribution de l'écosystème MELODI. Il s'adresse aux développeurs de modules, aux éditeurs de logiciels indépendants (ISV) et aux administrateurs système.

---

## 1. 🌟 Nouvelle orientation stratégique

MELODI passe d'un modèle de licence centralisée obligatoire à un **écosystème ouvert, décentralisé et multi-éditeurs**.

### 1.1 Principes fondamentaux

1. **Souveraineté des éditeurs :** Chaque éditeur de module est 100 % libre de définir son modèle économique :
   - Module 100 % gratuit / open-source
   - Achat unique (licence perpétuelle)
   - Abonnement périodique (mensuel, trimestriel, annuel)
   - Facturation à l'usage ou par utilisateur/siège
   - Modèle Freemium (fonctionnalités de base gratuites, options avancées payantes)
   - Facturation gérée en externe sur le portail propre de l'éditeur
2. **Découplage strict des responsabilités :**
   - **Installation :** Mécanique technique (présence physique du code dans `modules/`).
   - **Activation technique :** Décision de l'administrateur de l'instance (`ModuleRegistry` / `base_modules`).
   - **Autorisation (RBAC) :** Matrice de rôles et permissions des utilisateurs gérée par `core/security/`.
   - **Droits commerciaux (Entitlements) :** Décision exclusive de l'éditeur du module via son propre fournisseur de droits (`ModuleEntitlementProvider`).
3. **MELODI Hub = Plateforme de distribution et de découverte :** MELODI Hub ne valide plus de licences commerciales et ne bloque plus les instances. Il assure la publication, la modération technique, la gestion des releases, des dépendances, de la documentation et la vitrine commerciale déclarative.
4. **`melodi_payment` est facultatif :** Les modules payants ne sont pas obligés d'installer ni d'utiliser `melodi_payment` ; ils peuvent utiliser Stripe, PayPal, CinetPay, LemonSqueezy, un ERP tiers, ou aucun prestataire automatisé.

---

## 2. 📝 Déclaration commerciale dans `infos.json`

Le manifeste `infos.json` d'un module s'enrichit d'une section facultative `"commercial"`.

### 2.1 Exemple 1 : Module gratuit / Communautaire

Si le module est entièrement gratuit, la section `"commercial"` peut être omise ou déclarée ainsi :

```json
{
  "name": "melodi_notes",
  "display_name": "Bloc-notes Collaboratif",
  "version": "1.0.0",
  "author": "Byt3Lab Community",
  "category": "productivity",
  "commercial": {
    "enabled": false,
    "model": "free"
  },
  "depends": []
}
```

### 2.2 Exemple 2 : Module Freemium avec facturation externe

```json
{
  "name": "school_management",
  "display_name": "Gestion Scolaire & Universitaire",
  "version": "2.1.0",
  "author": "EduTech Global",
  "category": "education",
  "commercial": {
    "enabled": true,
    "model": "freemium",
    "pricing_url": "https://edutech.example.com/pricing/school",
    "billing_provider": "external",
    "terms": "Version de base gratuite. Module SMS et Bulletins avancés sur abonnement."
  },
  "documentation_url": "https://docs.edutech.example.com/school",
  "support_url": "https://edutech.example.com/support",
  "depends": ["base"]
}
```

### 2.3 Exemple 3 : Module par abonnement avec intégration `melodi_payment`

```json
{
  "name": "advanced_crm",
  "display_name": "CRM & Automatisation Commerciale",
  "version": "1.4.0",
  "author": "DevStudio",
  "category": "crm",
  "commercial": {
    "enabled": true,
    "model": "subscription",
    "billing_provider": "melodi_payment",
    "pricing_url": "https://devstudio.example.com/crm",
    "terms": "15 000 XAF par mois ou 150 000 XAF par an par organisation."
  },
  "depends": ["base"]
}
```

---

## 3. 🛡️ Implémentation du `ModuleEntitlementProvider`

Pour contrôler l'accès commercial à ses fonctionnalités, l'éditeur sous-classe `ModuleEntitlementProvider` défini dans `core.entitlement`.

### 3.1 Contrat de l'interface

```python
from core.entitlement import ModuleEntitlementProvider

class MyModuleEntitlementProvider(ModuleEntitlementProvider):
    """Fournisseur de droits commerciaux propre au module."""

    async def check_access(self, organization_id: str | None, feature: str, context: dict | None = None) -> bool:
        """
        Vérifie si l'organisation courante est autorisée à utiliser une fonctionnalité commerciale.
        Retourne True si l'accès est accordé, False sinon.
        """
        ...

    async def get_subscription(self, organization_id: str | None) -> dict | None:
        """
        Retourne les détails de l'abonnement ou de l'acquisition commerciale de l'organisation.
        """
        ...

    async def get_available_features(self, organization_id: str | None) -> list[str]:
        """
        Retourne la liste des fonctionnalités débloquées pour l'organisation.
        """
        ...
```

### 3.2 Exemple concret d'implémentation (Freemium)

```python
# modules/school_management/services/entitlement_service.py
from core.entitlement import ModuleEntitlementProvider

class SchoolEntitlementProvider(ModuleEntitlementProvider):
    def __init__(self, module):
        self.module = module
        self.app = module.app

    async def check_access(self, organization_id: str | None, feature: str, context: dict | None = None) -> bool:
        # 1. Fonctionnalités du tronc commun gratuites pour tous
        free_features = {"students", "classes", "teachers", "attendance"}
        if feature in free_features:
            return True

        # 2. Fonctionnalités premium (ex: SMS, facturation des frais scolaires, rapports d'audit)
        # Vérification dans la table locale du module ou via un appel API à l'éditeur
        async with self.app.db.get_session() as session:
            sub = await self._get_active_sub(session, organization_id)
            if not sub or sub.status != "active":
                return False

            if feature == "sms_notifications" and not sub.has_sms_addon:
                return False

            return True

    async def get_subscription(self, organization_id: str | None) -> dict | None:
        # Renvoie les métadonnées de souscription affichables dans l'interface
        return {
            "plan": "pro",
            "status": "active",
            "expires_at": "2027-12-31T23:59:59Z",
            "max_students": 1500
        }

    async def get_available_features(self, organization_id: str | None) -> list[str]:
        return ["students", "classes", "teachers", "attendance", "tuition_fees", "sms_notifications"]
```

### 3.3 Enregistrement dans `module.py`

Dans le point d'entrée du module (`module.py`), enregistrez le provider via `self.register_entitlement_provider(...)` :

```python
# modules/school_management/module.py
from core.module.application_module import ApplicationModule
from .services.entitlement_service import SchoolEntitlementProvider

class SchoolManagementModule(ApplicationModule):
    async def load(self):
        # Enregistrement du fournisseur de droits commerciaux auprès de l'EntitlementManager
        self.entitlement_provider = SchoolEntitlementProvider(self)
        self.register_entitlement_provider(self.entitlement_provider)
```

---

## 4. 🔒 Protection des routes avec `@require_entitlement`

Pour sécuriser l'accès à une API ou un point de terminaison web soumis à un droit commercial, utilisez le décorateur `@require_entitlement`.

```python
from core.routing import APIRouter, require_entitlement, require_permission

api = APIRouter(prefix="/api/school/v1")

@api.post("/sms/send")
@require_permission("school.sms.send")              # Contrôle d'autorisation RBAC utilisateur
@require_entitlement("sms_notifications")           # Contrôle de droit commercial éditeur
async def send_sms_campaign(req, res):
    # Ce code ne s'exécute que si l'utilisateur A la permission ET que l'organisation A l'accès commercial
    return res.render_json({"status": "sent"})
```

### Comportement en cas de refus

Si le fournisseur de droits commerciaux refuse l'accès (`check_access` renvoie `False`) :
- La requête est interrompue immédiatement.
- Une réponse HTTP **402 Payment Required** est renvoyée :
```json
{
  "error": "Commercial entitlement required for feature 'sms_notifications' on module 'school_management'",
  "code": "ENTITLEMENT_REQUIRED",
  "module": "school_management",
  "feature": "sms_notifications",
  "status_code": 402
}
```
- **Bypass Sudo :** Les opérations de maintenance effectuées sous super-utilisateur (`is_sudo=True`) contournent la vérification pour éviter les blocages lors des migrations ou scripts de réparation.

---

## 5. 💳 Gestion des paiements (Optionnelle)

Un éditeur dispose de plusieurs options pour gérer la facturation :

1. **Portail Externe de l'Éditeur :**
   L'éditeur fournit une `pricing_url`. L'utilisateur souscrit directement sur le site de l'éditeur (ex: SaaS Stripe Checkout). L'éditeur fournit à l'organisation une clé d'activation ou transmet un webhook à l'instance pour activer le droit dans la table locale du module.
2. **Utilisation facultative de `melodi_payment` :**
   Si l'instance cliente dispose du module `melodi_payment`, le module éditeur peut interagir avec lui en utilisant le pattern sécurisé obligatoire :
   ```python
   await self.integration_with_module("melodi_payment", self._setup_payment_integration)
   ```
   Ce lien n'est jamais imposé par le Core ni par le Hub.

---

## 6. 🌐 Publication et distribution sur MELODI Hub

MELODI Hub est la plateforme ouverte de distribution des modules de l'écosystème.

### 6.1 Espaces éditeurs et gouvernance

- Chaque éditeur déclare une organisation (`HubOrganizationModel`).
- L'administration de MELODI Hub valide l'organisation (modération de conformité et sécurité).
- Seuls les membres autorisés de l'organisation peuvent soumettre des modules ou publier des releases pour leur organisation.
- Un éditeur ne peut jamais altérer les modules d'un autre éditeur.

### 6.2 Fiche produit et vitrine commerciale

Sur la page de détail d'un module du Hub (`/melodi_hub/module/<slug>`) :
- L'acheteur voit l'éditeur, le statut de vérification, la documentation et le support.
- Le modèle économique déclaré est affiché clairement (*Gratuit*, *Abonnement*, *Achat unique*, *Freemium*).
- Un lien direct dirige vers la grille tarifaire et les offres de l'éditeur (`pricing_url`).
- L'archive ZIP du module peut être téléchargée pour installation sans dépendre d'une commande de licence préalable.

---

## 7. 🔄 Guide de migration depuis l'ancien système

### 7.1 Ce qui a été supprimé ou nettoyé (Zéro rétrocompatibilité requise)

| Ancien mécanisme | Statut | Justification |
|---|---|---|
| Modèles `HubLicenseModel`, `HubLicenseOrderModel`, `HubLicenseModuleSubscriptionModel` | **Supprimés** | Purge complète des tables obsolètes de licences centrales (`melodi_hub_licenses`, `melodi_hub_license_orders`, `melodi_hub_license_modules`). |
| Contrôleurs API et Web de licences Hub (`/v1/license/*`, `/licenses`, etc.) | **Supprimés** | Suppression totale des routes d'achat, de commande, de vérification et d'assignation de licence centralisée. |
| Dépendance obligatoire de Hub à `melodi_wallet` et `melodi_product` | **Supprimée** | Le Hub est une infrastructure de distribution pure ; les modules de paiement/wallet/product ne sont plus couplés. |
| `base.is_module_authorized` bloquant | **Neutre** | Renvoie toujours `True` afin de ne jamais empêcher l'exécution d'un module installé par l'administrateur. |
| Badges "LICENCE FREE / EXPIRED" dans l'UI Base | **Remplacés** | Remplacés par l'indicateur d'édition standard "ÉDITION COMMUNITY / ACTIVE". |

### 7.2 Ce qui est conservé

- Le format d'archive ZIP et la signature sha256 des modules sont inchangés.
- Les fonctionnalités de synchronisation et de vérification des versions et des mises à jour (`/v1/updates/check`, `/v1/sync/push`, `/v1/sync/pull`) continuent de fonctionner à l'identique.
- La gestion des éditeurs, des organisations, des releases et des catégories du Hub.

### 7.3 Ce qui a été ajouté

1. `core.entitlement.ModuleEntitlementProvider` : interface abstraite pour la logique commerciale propre à chaque module.
2. `core.entitlement.EntitlementManager` : gestionnaire centralisant les providers sans imposer de modèle.
3. `@require_entitlement` : décorateur de route pour vérifier les droits commerciaux avec retour HTTP 402 standardisé.
4. Champs commerciaux dans `HubModuleModel` : `commercial_model`, `commercial_pricing_url`, `commercial_billing_provider`, `commercial_metadata`, `commercial_terms`, `documentation_url`, `support_url`.
5. Vitrine commerciale et formulaire de déclaration éditeur dans l'interface publique de MELODI Hub.
