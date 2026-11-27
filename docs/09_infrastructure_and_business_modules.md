# 📦 Chapitre 9 : Modules d'Infrastructure & Métier Découplés

> **Objectif d'apprentissage :** Comprendre l'organisation et le fonctionnement des 8 modules autonomes extraits du `core/` et de `base/` : les deux modules d'infrastructure (`melodi_ws` et `melodi_pm`) et les six modules de gestion et référentiels (`melodi_contacts`, `melodi_branches`, `melodi_currency`, `melodi_taxation`, `melodi_geo` et `melodi_media`).

---

## 1. Vue d'Ensemble du Découplage

Dans la version cible MVP de MELODI, la frontière de responsabilité est strictement respectée :
- **`core/`** ne contient que le moteur technique agnostique (routage, base de données, hooks, vendor manager).
- **`base/`** ne gère que les fondations système (utilisateurs, rôles RBAC, médias, paramètres de base et installeur minimal).
- **`modules/`** héberge l'ensemble des fonctionnalités sous forme de modules hot-pluggables.

```mermaid
graph TD
    subgraph Core ["Noyau Central (core/)"]
        Router["Router / Dispatcher"]
        DB["Async DB (asyncpg)"]
        VendorMgr["CentralVendorManager (/vendor/)"]
        HookMgr["Hook & Event Bus"]
    end

    subgraph Base ["Module Système (base/)"]
        Auth["Authentification & RBAC"]
        Layout["Layout Administrateur"]
        Installer["Installeur Minimal"]
    end

    subgraph InfraModules ["Modules d'Infrastructure (modules/)"]
        WS["melodi_ws (WebSockets temps réel)"]
        PM["melodi_pm (Supervision de processus)"]
    end

    subgraph DomainModules ["Modules Métier Découplés (modules/)"]
        Contacts["melodi_contacts (Annuaire CRM)"]
        Branches["melodi_branches (Multi-agences)"]
        Currency["melodi_currency (Devises & Taux)"]
        Taxation["melodi_taxation (Taxes & Règles)"]
        Geo["melodi_geo (Pays, Régions, Villes)"]
        Media["melodi_media (Médiathèque Numérique)"]
    end

    Core --> Base
    Base -.-> InfraModules
    Base -.-> DomainModules
```

---

## 2. Modules d'Infrastructure

### 2.1 `melodi_ws` — Courtier WebSockets Temps Réel
- **Rôle** : Fournir une communication bidirectionnelle asynchrone non-bloquante avec les clients connectés.
- **Dépendance Python déclarée** : `"depends_python": ["httpx>=0.25.0"]`.
- **Service principal** : `WebSocketService` (`modules/melodi_ws/services/ws_service.py`).
- **Actions Hook exposées** :
  - `melodi_ws.emit(channel, data)` : Diffusion sur un canal temps réel.
  - `melodi_ws.send_to(client_id, data)` : Envoi ciblé à un client.
- **Endpoints API** :
  - `GET /api/melodi_ws/status` : État du serveur et canaux actifs.
  - `POST /api/melodi_ws/test-ping` : Envoi d'un ping de test.

### 2.2 `melodi_pm` — Superviseur de Processus (Process Manager)
- **Rôle** : Monitoring CPU/RAM, inspection des workers et redémarrage gracieux des services d'arrière-plan.
- **Dépendance Python déclarée** : `"depends_python": ["psutil>=5.9.0"]`.
- **Service principal** : `ProcessManagerService` (`modules/melodi_pm/services/pm_service.py`).
- **Endpoints API** :
  - `GET /api/melodi_pm/status` : Métriques système globales.
  - `GET /api/melodi_pm/workers` : Liste des workers et processus enfants.
  - `POST /api/melodi_pm/reload` : Déclenchement d'un rechargement contrôlé.

---

## 3. Modules Référentiels & Métier

### 3.1 `melodi_contacts` — Répertoire Universel de Contacts
- **Rôle** : Annuaire mutualisé pour prospects, clients, fournisseurs et partenaires sans duplication entre modules.
- **Modèle principal** : `ContactModel` (`modules/melodi_contacts/models/contact_model.py`).
- **Règle inter-module** : Les autres modules (facturation, caisse, utilisateurs) stockent uniquement l'identifiant logique `contact_id` (sans clé étrangère physique PostgreSQL).
- **Intégrité transactionnelle** : Hook filtre obligatoire `contact.before_delete` avec session partagée pour simuler les comportements `RESTRICT`, `CASCADE` ou `SET NULL`.

### 3.2 `melodi_branches` — Gestion Multi-Agences & Filiales
- **Rôle** : Modélisation des succursales, entrepôts, points de vente et sièges régionaux, et affectation des utilisateurs.
- **Modèles** : `BranchModel`, `BranchCategoryModel`, `UserBranchModel`.
- **Rattachements logiques** : Devises (`currency_code`), zone fiscale (`tax_zone_id`), ville (`city_id`) via identifiants scalaires.

### 3.3 `melodi_currency` — Devises & Taux de Change
- **Rôle** : Référentiel des monnaies internationales, gestion des symboles et tables de conversion des devises.
- **Modèles** : `CurrencyModel`, `ExchangeRateModel`.
- **Actions Hook** :
  - `convert_amount(amount, from_currency, to_currency)` : Calcul du montant converti en fonction du cours actif.

### 3.4 `melodi_taxation` — Zones et Règles Fiscales
- **Rôle** : Moteur de calcul des taxes (TVA, prélèvements) en fonction de la localisation géographique de la transaction.
- **Modèles** : `TaxModel`, `TaxZoneModel`, `TaxRuleModel`.
- **Service** : Calcul dynamique des taux applicables par ligne de facture ou panier.

### 3.5 `melodi_geo` — Référentiel Géographique Mondial
- **Rôle** : Données géographiques standardisées pour les pays, régions administratives, subdivisions et villes.
- **Modèles** : `CountryModel`, `RegionModel`, `CityModel`, `GeographicZoneModel`.
- **Utilisation** : Consommé par `melodi_branches`, `melodi_contacts` et `melodi_taxation` via des relations logiques.

### 3.6 `melodi_media` — Médiathèque Numérique & Résolveurs Anti-N+1
- **Rôle** : Indexation universelle des fichiers multimédias téléversés, stockage multi-backend, gestion des métadonnées et exploration SPA.
- **Modèles** : `MediaModel` (`ml_base_media`).
- **Services** : `MediaService` (opérations CRUD, téléchargements, quotas) et `MediaResolver` (résolution batch d'URLs publiques pour éviter les requêtes N+1).
- **Communication** : Expose les actions de hooks `get_media_info`, `get_media_url`, et `resolve_media_batch`.

### 3.7 `melodi_supervisor_center` & `melodi_supervisor_instance` — Supervision & Déploiement Multi-Instances (Central)
- **Rôle** : Orchestration centralisée et sécurisée de plusieurs déploiements MELODI de type `central` (sur un même serveur ou sur plusieurs serveurs). Les serveurs de type `local` (POS/Edge) restent gérés par leur serveur central via `LocalServerService`.
- **`melodi_supervisor_center`** : Registre de flotte, clusters optionnels, catalogue d'artefacts `.zip` vérifiés (SHA-256 + anti-Zip-Slip), déploiements progressifs (**Rolling Update** + **Circuit Breaker** basé sur `boot_ts`), révocation d'instances et journal d'audit.
- **`melodi_supervisor_instance`** : Agent embarqué qui s'enrôle par jeton OTP (TTL 15 min), bascule automatiquement `app.supervision_mode = "managed"` (verrouillant en `403` les routes admin locales de mise à jour de modules, Core, langues, Hub et redémarrage), puis exécute les mises à jour exclusivement via les Action Hooks privilégiés de `base` (`base.supervisor_*`).
- **Sécurité Zero-Trust** : Chiffrement Fernet au repos des secrets, signature **HMAC-SHA256** + fenêtre temporelle ±60s + nonces anti-replay sur chaque requête agent, signature HMAC des manifestes, et HTTPS obligatoire en production.

---

## 4. Tableau Récapitulatif

| Module | Type | Dépendance Python (`infos.json`) | Rôle Principal |
| :--- | :--- | :--- | :--- |
| **`melodi_ws`** | Infrastructure | `httpx>=0.25.0` | Serveur et diffusion d'événements temps réel. |
| **`melodi_pm`** | Infrastructure | `psutil>=5.9.0` | Supervision et métriques des processus système. |
| **`melodi_supervisor_center`** | Infrastructure | (aucune) | Orchestrateur central sécurisé de flotte multi-instances MELODI (`central`). |
| **`melodi_supervisor_instance`** | Infrastructure | (aucune) | Agent sécurisé d'instance (`managed`) consommant les Action Hooks `base.supervisor_*`. |
| **`melodi_contacts`** | Référentiel / CRM | (aucune) | Carnet de contacts universel multi-rôles. |
| **`melodi_branches`** | Organisation | (aucune) | Multi-agences, filiales et affectations d'utilisateurs. |
| **`melodi_currency`** | Économie | (aucune) | Devises et cours de change dynamiques. |
| **`melodi_taxation`** | Économie | (aucune) | Zones fiscales, taxes et règles de calcul. |
| **`melodi_geo`** | Référentiel | (aucune) | Pays, régions, villes et zones géographiques. |
| **`melodi_media`** | Contenu / Assets | (aucune) | Indexation, gestion de fichiers et résolveurs d'URLs Anti-N+1. |

---

## 🧭 Retour au Sommaire
👉 **[Retour au Guide Général](README.md)**
