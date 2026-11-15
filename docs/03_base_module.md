# 🏢 Chapitre 3 : Le Module Base

> **Objectif d'apprentissage :** Explorer le rôle central du module `base/` dans MELODI ERP : comprendre l'architecture du modèle de sécurité (utilisateurs, rôles, permissions), la gestion des paramètres système, les registres de services applicatifs, le client du Hub MELODI et l'intégration modulaire avec les domaines spécialisés découplés (contacts, agences, fiscalité, devises).

---

## 1. Pourquoi un Module "Base" Distinct du Core ?

Une erreur fréquente en génie logiciel consiste à placer les tables utilisateurs et les écrans d'administration directement dans le moteur central (`core/`).

Dans MELODI, la frontière est nette :
- Le **`core/`** est un framework technique réutilisable (gestionnaire de requêtes, cycle de vie, gestionnaire de base de données, vendor manager).
- Le **`base/`** est le **socle applicatif et système** de l'ERP. C'est lui qui fournit le schéma relationnel fondateur :
  - *Qui a le droit d'accéder au système ?* (Utilisateurs & Permissions RBAC).
  - *Quels paramètres généraux régissent la plateforme ?* (Nom d'organisation, devise de référence, langue par défaut, fuseau horaire).
  - *Quels services transverses sont configurés ?* (SMTP, Stockage de fichiers, Thèmes visuels, Langues).
  - *Comment étendre la plateforme ?* (Client du Hub MELODI, installation et activation de modules).

Les domaines métiers spécifiques (Contacts, Agences, Devises, Taxes, Géographie) ont été rigoureusement extraits de `base/` dans leurs propres modules indépendants respectifs (`melodi_contacts`, `melodi_branches`, `melodi_currency`, `melodi_taxation`, `melodi_geo`).

```mermaid
graph TD
    subgraph Base ["Module Base (base/)"]
        AuthSec["Sécurité & Identité<br/>(UserModel, RoleModel, PermissionModel)"]
        Settings["Paramètres & Configuration<br/>(SettingModel, SMTP)"]
        Registries["Registres de Services<br/>(Stockage, Mail, Thèmes, Langues, Hub)"]
    end

    subgraph DecoupledModules ["Domaines Découplés (modules/*)"]
        Contacts["melodi_contacts (Contacts & Carnet)"]
        Branches["melodi_branches (Multi-Agences)"]
        Currency["melodi_currency (Devises & Taux)"]
        Taxation["melodi_taxation (Taxes & Règles)"]
        Geo["melodi_geo (Pays, Régions, Villes)"]
        Media["melodi_media (Médiathèque Numérique)"]
    end

    subgraph BusinessModules ["Modules Métiers (modules/*)"]
        Fleet["melodi_fleet"]
        Billing["melodi_invoicing"]
        Stock["melodi_retail"]
    end

    DecoupledModules -->|Se rattache logiquement à| AuthSec
    BusinessModules -->|Se rattache à| Contacts
    BusinessModules -->|Est soumis à| AuthSec
    BusinessModules -->|Opère au sein d'une| Branches
    BusinessModules -->|Consomme| Registries
```

---

## 2. Le Modèle de Sécurité : Utilisateurs, Rôles & Permissions

L'accès à MELODI repose sur un modèle **RBAC (Role-Based Access Control)** extensible par chaque module.

```mermaid
erDiagram
    BASE_USER ||--o{ BASE_ROLE : "possède un"
    BASE_ROLE ||--o{ BASE_PERMISSION : "contient plusieurs"
    MODULE ||--o{ BASE_PERMISSION : "déclare"

    BASE_USER {
        int id PK
        string username
        string email
        string password_hash
        boolean is_active
        boolean is_admin
    }

    BASE_ROLE {
        int id PK
        string name
        string description
    }

    BASE_PERMISSION {
        string id PK "ex: fleet.vehicles:read"
        string module
        string description
    }
```

### 2.1 Déclaration des Permissions par un Module
Un module ne modifie pas directement les tables de sécurité. Il déclare ses permissions dans sa méthode `_get_permissions()` dans son fichier `module.py` :

```python
from core.module import Permission

class Fleet(ApplicationModule):
    def _get_permissions(self):
        return [
            Permission(self, "vehicles:read", "Consulter la flotte de véhicules"),
            Permission(self, "vehicles:create", "Créer un nouveau véhicule"),
            Permission(self, "vehicles:update", "Modifier la fiche d'un véhicule"),
            Permission(self, "vehicles:delete", "Supprimer un véhicule"),
        ]
```

Ces permissions sont identifiées sous la forme `nom_module.nom_permission` (ex: `fleet.vehicles:read`) et deviennent instantanément assignables aux rôles dans l'interface d'administration de Base.

---

## 3. Le Répertoire des Contacts Découplé (`melodi_contacts`)

Dans un ERP d'entreprise, une même personne ou société peut être successivement un **prospect**, un **client**, puis un **fournisseur**, voire un **partenaire**. Créer des tables séparées `clients` et `suppliers` dans chaque module produit des duplications de données incohérentes.

Cette responsabilité est confiée au module indépendant **`melodi_contacts`** (`modules/melodi_contacts/models/contact_model.py`) :

```python
class ContactModel(Base):
    __tablename__ = ContactTables.CONTACTS

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255))
    phone = Column(String(50))
    category = Column(String(100)) # client, fournisseur, prospect, etc.
    tax_number = Column(String(100))
    city_id = Column(Integer)
```

### Comment les modules métiers et `base` s'y rattachent-ils ?
Un module métier (ex: facturation, flotte, paie) ou le module `base` (pour les informations d'un utilisateur) stocke simplement l'identifiant logique `contact_id` :

```python
# Dans un module métier (ex: fleet_vehicles)
driver_id = Column(Integer, nullable=True) # Stocke l'ID logique d'un contact
```
> **Rappel architectural :** Pas de contrainte physique `FOREIGN KEY (driver_id) REFERENCES base_contacts(id)`. Le couplage est purement logique et respecté par le code métier et les hooks.

---

## 4. Domaines Découplés : Agences, Devises, Fiscalité, Géographie & Médiathèque

Afin de préserver la légèreté de `base/` et de simplifier le processus d'installation, les briques suivantes sont fournies sous forme de modules autonomes :
- **Agences (`melodi_branches`)** : Gestion des succursales, entrepôts, bureaux régionaux et filiales avec leurs configurations locales.
- **Devises (`melodi_currency`)** : Gestion des monnaies, des devises par défaut et des cours/taux de change (`ExchangeRateModel`).
- **Fiscalité (`melodi_taxation`)** : Gestion des zones fiscales (`TaxZoneModel`), taxes (`TaxModel`) et règles de calcul automatisées (`TaxRuleModel`).
- **Référentiel Géographique (`melodi_geo`)** : Données géographiques normalisées des pays (`CountryModel`), régions administratives (`RegionModel`) et villes (`CityModel`).
- **Médiathèque Numérique (`melodi_media`)** : Indexation des fichiers téléversés, gestion des métadonnées, uploads, résolveur d'URLs Anti-N+1 (`MediaResolver`) et interface SPA d'exploration.

---

## 5. Les Registres de Services Applicatifs (`base/services/`)

Le module Base implémente le pattern **Service Registry** pour orchestrer les fournisseurs techniques :

| Service Registry | Rôle Architectural |
| :--- | :--- |
| **`language_service.py`** | Détecte les packs de langues installés par module, gère l'installation de nouveaux packs linguistiques et résout les dictionnaires actifs. |
| **`theme_service.py`** | Détecte les thèmes graphiques disponibles (`base/static/themes/`), active le thème choisi et génère les variables CSS dynamiques. |
| **`storage_service_registry.py`** | Sélectionne le driver de stockage actif (Disque local, AWS S3, Google Cloud Storage) et valide les accès. |
| **`email_service_registry.py`** | Administre les comptes SMTP configurés dans le système et achemine les envois du `MailService`. |
| **`hub_client_service.py`** | Communique avec l'API publique du Hub MELODI pour rechercher, télécharger et mettre à jour des modules et langues tiers. |

---

## 6. L'Intégration avec le Hub MELODI

Le module Base dispose d'une passerelle complète pour étendre l'ERP sans redémarrage manuel du serveur ([base/controllers/api/hub.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/base/controllers/api/hub.py)) :

```mermaid
sequenceDiagram
    participant Admin as Administrateur Web
    participant BaseApi as BaseHubAPIController
    participant HubClient as HubClientService
    participant RemoteHub as Dépôt distant MELODI Hub
    participant FS as Système de Fichiers (/modules)

    Admin->>BaseApi: Rechercher "melodi_fleet"
    BaseApi->>HubClient: search_modules("melodi_fleet")
    HubClient->>RemoteHub: GET /api/v1/packages?query=fleet
    RemoteHub-->>HubClient: Métadonnées, versions, dépendances
    HubClient-->>Admin: Affiche les résultats dans le dashboard

    Admin->>BaseApi: Cliquer sur "Installer"
    BaseApi->>HubClient: install_package("fleet", version="1.0.0")
    HubClient->>RemoteHub: Télécharge l'archive .zip sécurisée
    HubClient->>FS: Décompresse dans modules/melodi_fleet
    HubClient->>BaseApi: Enregistrement et migration automatique
    BaseApi-->>Admin: Notification "Module installé et actif !"
```

---

## 🧭 Prochaine Étape

Vous maîtrisez à présent les fondations fournies par Base. Il est temps de passer à la pratique et de développer votre premier module :  
👉 **[Chapitre 4 : Guide de Création de Module Pas-à-Pas](04_module_creation_guide.md)**
