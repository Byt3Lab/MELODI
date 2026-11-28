# Guide de Développement — MELODI ERP

Bienvenue dans le projet **MELODI** ! Ce document est conçu pour vous aider à comprendre rapidement l'architecture du projet, configurer votre environnement de développement, et créer vos propres modules d'extension hot-pluggables.

---

## 1. Architecture Générale

MELODI est un ERP (Enterprise Resource Planning) asynchrone modulaire codé en Python. Son architecture repose sur une séparation stricte entre le cœur et les fonctionnalités métier :

```mermaid
graph TD
    subgraph Core Engine [Cœur du système : core/]
        A[Application wrapper] --> B[Database Manager wrapper]
        A --> C[Router / Web server]
        A --> D[Module Manager]
        A --> E[Events / Hooks / Actions]
    end
    
    subgraph System Module [Module Système : base/]
        F[Authentication]
        G[RBAC & Permissions]
        H[Admin Layout / Branding]
        I[System Settings]
    end
    
    subgraph Plug & Play Modules [Dossier : modules/]
        J[Suku Module]
        K[Votre Nouveau Module...]
    end
    
    D -->|Charge & Active| System Module
    D -->|Charge & Active| Plug & Play Modules
```

### Structure des dossiers
*   `core/` : Le moteur du framework (gestion de la BDD via `asyncpg` et SQLAlchemy, routage web avec Quart, manager de WebSocket, bus d'événements). **Règle : Ne pas modifier sauf demande explicite.**
*   `base/` : Le module de base fournissant la structure par défaut (authentification, gestion des utilisateurs, des agences, devises, templates d'administration).
*   `modules/` : L'emplacement de vos modules métier personnalisés (chaque sous-dossier y est hot-pluggable).
*   `config/` : Les fichiers de configuration locale (`db_conf.json`, `prefix_table.txt`, etc.).
*   `storage/` : Le dossier de stockage (logs, uploads, backups).

---

## 2. Technologies Utilisées

*   **Backend** : Python 3.10+ (Programmation asynchrone asynchrone native via `async`/`await`).
*   **Web Framework** : [Quart](https://quart.palletsprojects.com/) (un framework asynchrone compatible avec l'API Flask).
*   **Base de Données** : PostgreSQL via le driver asynchrone `asyncpg`, géré par SQLAlchemy (sans ORM lourd pour les requêtes standard, utilisation directe des sessions asynchrones).
*   **Frontend** : Rendu côté serveur en Jinja2 + HTML / CSS / JS moderne.

---

## 3. Guide de Démarrage Rapide

### Prérequis
*   Python 3.10 ou supérieur
*   Base de données PostgreSQL vide

### Installation
1.  Cloner le dépôt du projet.
2.  Créer et activer un environnement virtuel Python :
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```
3.  Installer les dépendances :
    ```bash
    pip install -r requirements.txt
    ```
4.  Lancer le serveur de développement :
    ```bash
    chmod +x dev.sh
    ./dev.sh
    ```
5.  Ouvrir votre navigateur à l'adresse `http://localhost:3000` et suivre l'assistant d'installation graphique pour configurer la base de données, l'agence siège social et le compte administrateur.

---

## 4. Comment créer votre propre module ?

Chaque module doit se situer dans le dossier `modules/` et respecter une arborescence minimale. Prenons l'exemple d'un module nommé **`suku`** :

### Structure recommandée d'un module
```
modules/suku/
├── infos.json             # Métadonnées du module
├── module.py              # Point d'entrée logique du module
├── controllers/           # Contrôleurs web et API
│   ├── __init__.py
│   └── web.py
├── models/                # Modèles de base de données
│   ├── __init__.py
│   └── suku_model.py
├── static/                # Fichiers statiques (JS, CSS, images)
│   └── icon.png
└── templates/             # Fichiers HTML
    └── suku/
        └── dashboard.html
    └── melodijs/
```

### Étape 1 : Créer le fichier `infos.json`
Ce fichier permet au gestionnaire de modules de détecter et de charger votre module.

```json
{
    "name": "Suku",
    "version": "1.0.0",
    "description": "Module de gestion Suku",
    "author": "Votre Nom",
    "type_distribution": "cloud",
    "depends": {
        "modules": [
            "base >= 1.0.0"
        ]
    }
}
```

### Étape 2 : Créer le point d'entrée `module.py`
Le point d'entrée doit hériter d'une classe de base `ApplicationModule` et instancier un objet global `module`.

```python
from core.module import ApplicationModule
from modules.suku.controllers.web import suku_dashboard

class Suku(ApplicationModule):
    async def load(self):
        # 1. Enregistrer les contributions au menu de navigation d'administration
        self.register_navigation(
            id="suku_root",
            label="Suku",
            icon_url="/static/suku/icon.png",
            url="/admin/suku",
            priority=80,
            children=[
                {"label": "Vue d'ensemble", "url": "/admin/suku"},
                {"label": "Paramètres", "url": "/admin/suku/settings"},
            ]
        )

        # 2. Monter les routes web d'administration (se montent sous /admin/suku)
        self.admin_router.add_route("/", suku_dashboard, methods=["GET"])
        self.admin_router.add_route("", suku_dashboard, methods=["GET"])

# L'instance unique du module exportée obligatoirement sous le nom 'module'
module = Suku(
    name="suku", router_name="suku_router"
)
```

### Étape 3 : Créer un Contrôleur Web (`controllers/web.py`)
Les gestionnaires de route sont définis de manière asynchrone (`async def`) et reçoivent les objets `Request` et `Response` en arguments :

```python
from core.routing import Request, Response

async def suku_dashboard(request: Request, response: Response):
    # La méthode render_template de response préfixe automatiquement le dossier du module
    return await response.render_template(
        "dashboard",
        message="Bienvenue sur le module Suku !"
    )
```

---

## 5. Bonnes Pratiques & Conventions de Code

*   **Toujours Asynchrone** : N'utilisez jamais de fonctions bloquantes synchrones comme `time.sleep()`. Utilisez `await asyncio.sleep()`. Toutes les méthodes de route doivent être déclarées avec `async def`.
*   **Nommage des Tables SQL** : Le système ajoute automatiquement le préfixe de l'organisation configuré au moment de l'installation pour éviter les collisions de tables. Pour cela, utilisez toujours la configuration de votre module dans vos définitions de modèles.
*   **Sécurité** : Pour les vérifications de droits au sein des routes web d'administration, assurez-vous d'utiliser les décorateurs de permissions fournis par le module `base`.

---

## 6. Description des Classes du Cœur (`core/`)

Cette section détaille les principales classes du dossier `core/`, leur rôle et des exemples de leur utilisation au sein de vos modules.

### Gestion de l'Application & Configuration

#### `Application`
* **Rôle** : Chef d'orchestre principal du framework. Elle initialise et détient les références de tous les gestionnaires (`db`, `websocket_manager`, `module_manager`, `hook_manager`, `registry`, etc.), gère le cycle de vie de l'application (construction, exécution, migrations) et orchestre le démarrage du serveur web.
* **Utilisation** : Disponible sous `request.app` dans vos contrôleurs.

#### `Config`
* **Rôle** : Gère la lecture et l'écriture des fichiers de configuration (comme la connexion SQL dans `db_conf.json`, l'état d'installation, la clé secrète JWT).
* **Utilisation** :
  ```python
  if request.app.config.is_installed():
      db_uri = request.app.config.get_db_uri()
  ```

### Base de Données (`core/db/`)

#### `DataBase`
* **Rôle** : Wrapper de connexion PostgreSQL via `asyncpg` et SQLAlchemy. Permet d'obtenir des sessions asynchrones ou d'exécuter des requêtes brutes de façon asynchrone.
* **Utilisation** :
  ```python
  # Exécuter une requête SQL brute asynchrone
  res = await request.app.db.execute("SELECT name FROM users WHERE id = $1;", user_id)
  ```

#### `Repository`
* **Rôle** : Classe de base pour implémenter le pattern Repository (séparation de la logique de requêtage). Elle est liée à un module et fournit des raccourcis d'accès à la base de données.
* **Utilisation** :
  ```python
  from core.db import Repository
  
  class SukuRepository(Repository):
      async def get_items(self):
          return await self.db.execute("SELECT * FROM ...")
  ```

#### `Migration`
* **Rôle** : Gère l'application des schémas SQL et des scripts de migration Python pour chaque module de manière ordonnée et transactionnelle.
* **Fonctionnement et Conventions** :
  * **Ordre de chargement** : Les modules sont triés topologiquement selon leurs dépendances déclarées dans `infos.json` (le module `base` migre toujours en premier).
  * **Fichiers de migration** : Doivent être placés dans le dossier `migrations/` du module et nommés sous le format `v{version}_nom.sql` (ex: `v1_init.sql`, `v2_add_field.sql`).
  * **Scripts compagnons Python** : Si un script Python du même nom existe (ex: `v2_add_field.py`), sa méthode asynchrone `async def migrate(options)` est appelée avant l'exécution du SQL. Utilisez-le pour migrer des données complexes via `options["migration"].execute_safe_query(...)`.
  * **Transactions** : Chaque script est exécuté dans une transaction isolée. En cas d'erreur, un `session.rollback()` automatique est exécuté et le module concerné est désactivé.
* **Règles d'or en Production (Zero-Downtime)** :
  * **Idempotence** : Écrire des requêtes qui ne provoquent pas d'erreur si exécutées plusieurs fois (`CREATE TABLE IF NOT EXISTS`, `ADD COLUMN IF NOT EXISTS`).
  * **Rétrocompatibilité** : Ne jamais supprimer ou renommer une colonne directement. Ajouter la nouvelle colonne (nullable ou avec une valeur `DEFAULT`), migrer les données dans un script Python, adapter le code applicatif, puis supprimer l'ancienne colonne dans une future mise à jour.

#### `Service`
* **Rôle** : Encapsule la logique métier d'un domaine ou d'une entité (ex: `UserService`, `ModuleService`). Les services manipulent les données, font appel aux repositories et sont indépendants des détails du protocole HTTP (comme `Request` ou `session`).
* **Utilisation** :
  ```python
  from core.service import Service

  class MonService(Service):
      async def faire_action(self, data):
          # Logique métier pure
          res = await self.module.repo.save(data)
          return self.response(data=res, status_code=200, message="Succès")
  ```

### Architecture des Modules (`core/module/`)

#### `ApplicationModule`
* **Rôle** : Classe de base pour le point d'entrée (`module.py`) d'un module métier. Elle gère l'enregistrement dans la navigation, la synchronisation des permissions, et l'enregistrement de routes.
* **Utilisation** : Hériter de cette classe dans le point d'entrée de votre module.
* **Intégration avec d'autres modules (`integration_with_module`)** :
  Permet d'enregistrer et d'exécuter de façon asynchrone une fonction de callback (`func`) spécifique lorsque le module ciblé (`module_name`) est installé, actif, chargé et compatible avec les éventuelles contraintes de version spécifiées (`contraints`).
  ```python
  # Exemple au chargement du module :
  async def setup_suku_integration():
      # Logique d'intégration (enregistrement d'actions, de filtres, etc.)
      pass

  await self.integration_with_module(
      module_name="suku",
      func=setup_suku_integration,
      contraints=">=1.0.0"
  )
  ```


#### `ModuleManager`
* **Rôle** : Détecte, charge, active, désactive et ordonne le chargement des différents modules présents dans `modules/`.
* **Utilisation** : `await request.app.module_manager.on_module("suku")`.

### Routage & HTTP (`core/routing/`)

#### `Router` / `AdminRouter`
* **Rôle** : Enregistrent les routes HTTP et les associent à des contrôleurs.
  * **`Router`** (utilisé pour les routes publiques ou API) prend en charge le routage dynamique via des paramètres de route convertis en regex (ex: `<int:item_id>`).
  * **`AdminRouter`** (utilisé pour l'espace d'administration) ne prend en charge que des correspondances d'URL statiques exactes pour des raisons de performance et de sécurité (pas de paramètres de route ou regex).
* **Utilisation** :
  * Route dynamique (avec `Router`) :
    ```python
    self.router.add_route("/items/<int:item_id>", controller_func, methods=["GET"])
    ```
  * Route statique d'administration (avec `AdminRouter`) :
    ```python
    self.admin_router.add_route("/items", controller_func, methods=["GET"])
    ```

#### `Request`
* **Rôle** : Wrapper asynchrone de la requête Quart. Il facilite l'accès aux paramètres d'URL, query params, corps JSON, fichiers, ainsi qu'aux objets injectés comme `request.app` et `request.module`.
* **Utilisation** :
  ```python
  item_id = request.params.get("item_id")
  ```

#### `Response`
* **Rôle** : Gère la création des réponses HTTP envoyées au client (rendu de templates Jinja2 avec préfixage automatique du module, redirection, cookies, sessions, JSON).
* **Utilisation** :
  ```python
  return await response.render_template("dashboard", context={...})
  ```

#### `Dispatcher` / `AdminDispatcher`
* **Rôle** : Intercepte les requêtes HTTP, résout le contrôleur correspondant via le routeur, prépare le contexte local (`request.app`, `request.module`, `response.module`), exécute la chaîne de middlewares et invoque le contrôleur.
* **Fonctionnalité clé** : Prend en charge de multiples formats de contrôleurs : appel direct de fonctions/méthodes statiques ou exécution d'un contrôleur implémentant la méthode `.handler(request, response)`.
* **Utilisation** : Géré de façon transparente en interne par le moteur web de MELODI lors du dispatching des requêtes de l'espace public ou de l'administration.

### Temps Réel & Événements

#### `WebSocketManager`
* **Rôle** : Gère les connexions persistantes (WebSockets), la publication/souscription sur des salons (topics) et la diffusion de messages en temps réel.
* **Utilisation** :
  ```python
  await request.app.websocket_manager.broadcast("notifications", {"alert": "Message!"})
  ```

#### `HookManager`
* **Rôle** : Système d'événements et de hooks pour la communication découplée inter-modules. Il regroupe trois sous-systèmes :
  * **`action`** (`ActionManager`) : Enregistre et exécute des actions asynchrones uniques associées à un module (relation 1-à-1).
  * **`filter`** (`FilterManager`) : Exécute des fonctions de filtrage en pipeline (chaque filtre reçoit et retourne le payload modifié pour le filtre suivant).
  * **`event_listener`** (`EventListener`) : Publie des événements asynchrones à des écouteurs avec exécution concurrente en arrière-plan.
* **Utilisation** :
  * **Actions (ActionManager)** :
    ```python
    # Enregistrer une action unique pour un module
    request.app.hook_manager.action.register("mon_module", "action_nom", callback_async)
    # Exécuter l'action
    resultat = await request.app.hook_manager.action.execute("mon_module", "action_nom", payload)
    ```
  * **Filtres (FilterManager)** :
    ```python
    # Enregistrer un callback de modification/filtrage
    request.app.hook_manager.filter.register("mon_module", "filtrer_data", filtre_async)
    # Appliquer la chaîne de filtres
    donnees_filtrees = await request.app.hook_manager.filter.execute("mon_module", "filtrer_data", donnees_initiales)
    ```
  * **Événements (EventListener)** :
    ```python
    # Écouter un événement particulier
    request.app.hook_manager.event_listener.add("mon_module", "on_changement", callback_async)
    # Notifier les écouteurs (les callbacks s'exécutent en tâche de fond de manière non bloquante)
    await request.app.hook_manager.event_listener.notify("mon_module", "on_changement", donnees)
    ```
    
  * **Note sur l'intégration sécurisée** : Pour enregistrer des actions, des filtres ou écouter des événements d'un autre module facultatif, utilisez toujours `await self.integration_with_module(module_name, func, contraints)` depuis votre module (voir la section [ApplicationModule](#applicationmodule)).

### Services Utilitaires

#### `Registry`
* **Rôle** : Registre d'injection de composants UI/frontend (widgets, scripts JS, styles CSS) pour modifier dynamiquement les layouts globaux de l'ERP.
* **Utilisation** : `request.app.registry.register("admin_layout_header_js", "/static/suku/js/suku.js")`.

#### `Storage`
* **Rôle** : Gère l'accès en lecture/écriture sécurisé au dossier `storage/` (uploads de fichiers, génération de rapports).
* **Utilisation** : `await request.app.storage.save_upload(file, folder="invoices")`.

#### `Cache`
* **Rôle** : Système de cache mémoire rapide clé-valeur (principalement utilisé pour le RBAC).
* **Utilisation** : `request.app.cache.get("user_roles")`.

---

## 7. Le Module Système Base

Le module **`base`** est la fondation applicative de l'ERP MELODI. Il gère les fonctionnalités système indispensables : l'authentification, le système de contrôle d'accès basé sur les rôles (RBAC), la gestion multi-agences (Branches), le carnet d'adresses (Contacts), la configuration globale de l'organisation, le multi-devises et la fiscalité (Taxes).

### Modèles de Données & Rôles
Le module `base` contient les modèles SQLAlchemy suivants (`base/models/`) :

*   **`UserModel`** (`base_users`) : Représente les comptes d'accès à l'application. Gère le nom d'utilisateur, le mot de passe hashé, l'état d'activité, le drapeau administrateur suprême (`is_sudo`), la langue préférée et le fuseau horaire. Il est lié à un contact physique/moral unique via `contact_id`.
*   **`ContactModel`** (`base_contacts`) : Gère les informations d'identité (individus ou entreprises). Contient les adresses email, téléphones, notes, sites web et gère les liaisons d'employés et d'entreprises.
*   **`ContactAddressModel`** (`base_contact_addresses`) : Gère les adresses physiques typées (facturation, livraison, bureau) associées à un contact.
*   **`ContactChannelModel`** (`base_contact_channels`) : Gère les canaux de communication alternatifs (WhatsApp, Skype, Slack, etc.).
*   **`ContactCategoryModel`** (`base_contact_categories`) & **`ContactCategoryRel`** (`base_contact_category_rel`) : Étiquettes et classifications dynamiques pour les contacts (ex: Client, Fournisseur).
*   **`ContactCompanyRelModel`** (`base_contact_company_rel`) : Table d'association gérant les relations d'emploi entre contacts physiques (personnes) et contacts moraux (entreprises), incluant le poste (`job_title`).
*   **`RoleModel`** (`base_roles`) : Définit les groupes ou profils d'utilisateurs (ex: Administrateur, Comptable, Vendeur).
*   **`PermissionModel`** (`base_permissions`) : Liste les habilitations granulaires de l'application, structurées par module, ressource et action (ex: `base.user.create`).
*   **`RolePermissionModel`** (`base_role_permissions`) : Table de jointure associant les permissions aux rôles.
*   **`UserRoleModel`** (`base_user_roles`) : Table de jointure assignant des rôles aux utilisateurs.
*   **`RoleInheritanceModel`** (`base_role_inheritance`) : Gère la hiérarchie des rôles, permettant à un rôle parent d'hériter automatiquement de toutes les permissions de ses rôles enfants.
*   **`BranchModel`** (`base_company_branches`) : Représente les structures de l'organisation (siège, succursales, dépôts). Gère l'adresse, la devise locale, le fuseau horaire, la zone fiscale, et la hiérarchie d'agences (`parent_branch_id`).
*   **`BranchCategoryModel`** & **`BranchCategoryRelModel`** : Catégorise les agences pour les filtres applicatifs.
*   **`UserBranchModel`** (`base_user_branches`) : Associe les utilisateurs aux agences auxquelles ils ont accès, en désignant leur agence par défaut (`is_default`).
*   **`CurrencyModel`** (`base_currencies`) : Enregistre les devises utilisables (code ISO, nom, symbole).
*   **`ExchangeRateModel`** (`base_exchange_rates`) : Table des taux de change croisés pour les conversions monétaires multi-devises.
*   **`TaxModel`** (`base_taxes`) : Définit les taxes du système (nom, code, taux/pourcentage).
*   **`TaxZoneModel`** (`base_tax_zones`) : Définit les régions géographiques ou contextes légaux d'application fiscale (ex: Zone CEMAC, Exportation). Gère la conformité légale (facture immuable, arrondi).
*   **`TaxRuleModel`** (`base_tax_rules`) : Associe une taxe à une zone fiscale et à une catégorie de produit (ex: standard, réduit).
*   **`SettingModel`** (`base_settings`) : Table clé-valeur persistante stockant la configuration générale de l'ERP (Branding, informations de l'organisation, options système).
*   **`SmtpAccountModel`** (`base_smtp_accounts`) : Paramètres d'envoi d'emails système (hôte, port, identifiants, chiffrement) avec gestion de quota mensuel pour limiter l'utilisation.

### Schéma UML des Relations (ERD)

```mermaid
classDiagram
    class UserModel {
        +String user_id
        +String username
        +String contact_id
        +String password
        +Boolean is_sudo
        +Boolean is_active
        +String language_code
    }
    class ContactModel {
        +String contact_id
        +Boolean is_person
        +String first_name
        +String last_name
        +String email
        +String phone
    }
    class RoleModel {
        +String role_id
        +String name
        +String slug
    }
    class PermissionModel {
        +String permission_id
        +String module_name
        +String resource_name
        +String action_name
    }
    class BranchModel {
        +String branch_id
        +String code
        +String name
        +String currency_code
        +String tax_zone_id
    }
    class TaxZoneModel {
        +String tax_zone_id
        +String name
        +String country_code
    }
    class CurrencyModel {
        +String code
        +String name
        +String symbol
    }

    UserModel "1" --> "0..1" ContactModel : est lié à
    UserModel "1" --* "0..*" UserRoleModel : possède
    RoleModel "1" --* "0..*" UserRoleModel : est assigné à
    RoleModel "1" --* "0..*" RolePermissionModel : contient
    PermissionModel "1" --* "0..*" RolePermissionModel : est associée à
    RoleModel "1" --> "0..*" RoleInheritanceModel : hérite / est parent de
    
    UserModel "1" --* "0..*" UserBranchModel : a accès à
    BranchModel "1" --* "0..*" UserBranchModel : contient
    BranchModel "1" --> "1" CurrencyModel : utilise
    BranchModel "1" --> "0..1" TaxZoneModel : est associé à
    
    ContactModel "1" --* "0..*" ContactAddressModel : possède
    ContactModel "1" --* "0..*" ContactChannelModel : possède
```

### Rôles des Templates HTML (`base/templates/base/`)

#### Pages d'Administration
*   **`admin_dashboard.html`** : Le tableau de bord principal de l'administration accueillant les widgets dynamiques enregistrés par les modules.
*   **`admin_branches.html`** : Liste et filtre les agences (branches) configurées dans le système.
*   **`admin_edit_branch.html`** & **`admin_view_branch.html`** : Édition/création d'une agence et fiche de visualisation détaillée.
*   **`admin_contacts.html`**, **`admin_edit_contact.html`**, **`admin_view_contact.html`** : Gestion globale du carnet d'adresses (individus ou entreprises).
*   **`admin_users.html`** & **`admin_view_user.html`** : Administration des comptes utilisateurs (activation, profils, assignation de rôles).
*   **`admin_roles.html`** & **`admin_edit_role.html`** : Gestion des rôles applicatifs et matrice d'attribution des permissions granulaires.
*   **`admin_modules.html`**, **`admin_add_module.html`**, **`update_module.html`** : Centre de contrôle des modules de l'ERP (installation, activation/désactivation, mise à jour, import).
*   **`admin_settings.html`** : Panneau global des paramètres système.
*   **`admin_settings_org.html`** : Configuration des informations de l'organisation.
*   **`admin_settings_currencies.html`** & **`admin_settings_exchange_rates.html`** : Gestion des devises actives et saisie des taux de change.
*   **`admin_smtp_settings.html`** : Configuration des comptes de messagerie SMTP pour l'envoi d'emails.
*   **`admin_taxes.html`** : Gestion des taxes, des zones fiscales et configuration des règles fiscales d'application.
*   **`admin_widgets.html`** : Interface d'agencement des widgets sur le tableau de bord.
*   **`admin_logs.html`** & **`admin_sessions.html`** : Affichage des logs système et des sessions utilisateur actives.

#### Pages Publiques & Authentification
*   **`home.html`** & **`home_welcome.html`** : Pages d'accueil par défaut de l'ERP MELODI (portail d'accès ou vitrine publique).
*   **`login.html`** : Formulaire de connexion sécurisé.
*   **`logout.html`** : Page de confirmation de déconnexion.
*   **`register.html`** : Formulaire d'inscription pour la création de nouveaux comptes.
*   **`forget_password.html`** & **`reset_password.html`** : Récupération et réinitialisation de mot de passe par email.
*   **`profile.html`** : Espace personnel de l'utilisateur connecté.
*   **`404.html`** & **`404_admin.html`** : Pages d'erreur 404.
*   **`update.html`** : Page d'attente/notification lors des mises à jour système.

#### Composants Communs & Filtres Standardisés (`components/`)
*   **`layout_base.html`**, **`layout.html`** & **`layout_admin.html`** : Structures HTML enveloppantes (layouts globaux).
*   **`header.html`** & **`footer.html`** : En-tête et pied de page de l'espace public.
*   **`layout_admin_header.html`**, **`layout_admin_sidebar.html`**, **`layout_admin_scripts.html`** : Blocs structurels de l'espace d'administration (barre supérieure, menu latéral dynamique, scripts).
*   **`filters/branch_filter.html`** : Composant autonome d'agence d'exploitation (Architecture API-First). Découplé des données Jinja, il charge automatiquement les agences depuis `GET /api/base/branches` avec cache `sessionStorage` (5 min), gère l'agence active de session via `GET/POST /api/base/session/branch`, supporte les modes `select`, `card` et `modal` (popup), et émet l'événement global `melodi:branch-changed`.
*   **`filters/geo_filter.html`** : Composant autonome géographique API-First. Découplé des données Jinja, il charge automatiquement en cascade les Pays, Régions et Villes depuis `/api/base/geo/*` avec cache `sessionStorage` (5 min), supporte le filtrage par portée (`scope`: `"country"`, `"region"`, `"city"`, `"location"`) et émet l'événement global `melodi:geo-changed`.
*   **`paginations/pagination.html`** : Composant universel de pagination conservant la chaîne de requête d'URL (`query_params`) et supportant le mode AJAX/événement `melodi:page-changed`.

#### Composants de Filtrage du Module Produit (`modules/melodi_product/templates/filters/`)
*   **`product_filter.html`** : Filtre par produit/variant (SKU). Émet `melodi:product-changed`.
*   **`category_filter.html`** : Filtre par catégorie de produits. Émet `melodi:category-changed`.
*   **`product_template_filter.html`** : Filtre par modèle de produit (Template). Émet `melodi:product-template-changed`.
*   **`brand_filter.html`** : Filtre par marque constructeur. Émet `melodi:brand-changed`.

##### Utilisation Python dans les contrôleurs (ex: `melodi_product` ou modules tiers) :
```python
from base.components import render_branch_filter, render_geo_filter, render_pagination
from modules.melodi_product.components import (
    render_product_filter,
    render_category_filter,
    render_product_template_filter,
    render_brand_filter,
)

# 1. Filtre d'agence autonome API-First (aucun besoin de transmettre `branches` !)
branch_filter = render_branch_filter(
    style_type="modal",  # 'select' | 'inline' | 'card' | 'modal'
    mode="event",       # 'submit' | 'event' | 'fetch'
)

# 2. Filtre géographique autonome API-First (avec sélection de scope)
geo_filter = render_geo_filter(
    scope="location",   # 'country' | 'region' | 'city' | 'location'
    style_type="modal", # 'block' | 'card' | 'modal' | 'popup'
    mode="event",       # 'submit' | 'event' | 'fetch'
    show_target_level=True,
)

# 3. Composant de pagination
pagination = render_pagination(
    current_page=page,
    total_pages=total_pages,
    total_items=total_items,
    query_params=request.query
)
```

##### Interception des événements JavaScript personnalisés côté client :
```javascript
// Écouter le changement de sélection d'agence
document.addEventListener('melodi:branch-changed', function(e) {
    console.log('Nouvelle agence sélectionnée :', e.detail.branch_id);
    // e.detail contient : { branch_id, paramName, element }
});

// Écouter le changement du filtre géographique
document.addEventListener('melodi:geo-changed', function(e) {
    console.log('Changement géo :', e.detail);
    // e.detail contient : { country_id, region_id, city_id, branch_id, target_level }
});

// Récupérer le résultat JSON d'une requête fetch automatique
document.addEventListener('melodi:branch-fetched', function(e) {
    console.log('Données obtenues via fetch :', e.detail.response);
});
```

#### Pages d'Installation (`install/`)
*   **`install.html`** : L'assistant graphique d'installation initiale (PostgreSQL, agence siège et compte super-utilisateur).

---

## 8. Rôles et Utilisation des Scripts

Le projet MELODI dispose d'une série de scripts pour automatiser la gestion du cycle de vie de l'application. Ces scripts se divisent en deux groupes : les raccourcis à la racine du projet (scripts Shell/PowerShell) et les scripts d'implémentation en Python (`scripts/`).

### Raccourcis de Gestion Système (Racine)

| Raccourci Linux (`.sh`) | Raccourci Windows (`.ps1`) | Rôle & Description |
| :--- | :--- | :--- |
| `dev.sh` | `dev.ps1` | Lance le serveur de développement via `python3 main.py`. |
| `install.sh` | `install.ps1` | Crée l'environnement virtuel `venv` et installe les dépendances du fichier `requirements.txt`. |
| `install_postgresql.sh` | `install_postgresql.ps1` | Installe et configure automatiquement une base de données PostgreSQL locale. |
| `start.sh` | `start.ps1` | Démarre l'application en mode production (lance `scripts/start.py`). |
| `stop.sh` | `stop.ps1` | Arrête proprement l'application en mode production (lance `scripts/stop.py`). |
| `restart.sh` | `restart.ps1` | Redémarre l'application (lance `scripts/restart.py`). |
| `install_service.sh` | `install_service.ps1` | Enregistre l'application en tant que service système d'arrière-plan (`systemd` ou Windows Service). |
| `delete_service.sh` | `delete_service.ps1` | Désinstalle et supprime le service système de l'OS. |
| `deploy.sh` | `deploy.ps1` | Exécute les routines de déploiement en production (lance `scripts/deploy.py`). |

### Logique d'Implémentation Python (`scripts/`)

*   **`install.py`** : Prépare l'environnement système et installe les dépendances requises via `pip install -r requirements.txt`.
*   **`start.py`** : Détecte si l'application est configurée comme service. Si oui, démarre le service de l'OS. Sinon, invoque directement `start_server.py`.
*   **`start_server.py`** : Démarre le serveur web. Sur Linux, il utilise le serveur ASGI **Hypercorn** avec un nombre d'ouvriers optimisé (`2 × cœurs CPU + 1`) pour permettre des redémarrages sans coupure. Sur Windows, il exécute `main.py`.
*   **`stop.py`** : Arrête proprement le serveur ou le service système de l'application selon l'OS (utilise `pkill` ou `taskkill` si le service n'est pas installé).
*   **`restart.py`** : Redémarre proprement l'application ou son service.
*   **`install_module_dependencies.py`** : Parcourt tous les modules complémentaires (dossier `modules/`) et installe leurs dépendances de manière isolée dans un sous-dossier `vendor/` propre à chaque module s'il contient un fichier `requirements.txt`.
*   **`install_service.py`** : Crée et configure les fichiers nécessaires à l'enregistrement du service système (ex: fichier `.service` sur Linux).
*   **`delete_service.py`** : Supprime la configuration et le fichier de service système de la machine.
*   **`utils.py`** : Fonctions d'aide partagées (notamment pour tester l'état d'installation d'un service).

---

## 9. Exemples Concrets de Création de Modules

Pour vous aider à démarrer, voici trois exemples concrets de modules illustrant les fonctionnalités clés du moteur MELODI (Registry, WebSockets, et Système d'Événements/Hooks).

### Exemple 1 : Module Widget Dashboard (`stats_widget`)
*Objectif : Enregistrer un widget personnalisé affichant des statistiques sur le tableau de bord d'administration.*

1.  **`modules/stats_widget/infos.json`** :
    ```json
    {
        "name": "Stats Widget",
        "version": "1.0.0",
        "description": "Affiche un widget de statistiques système",
        "author": "Dev",
        "depends": {
            "modules": ["base >= 1.0.0"]
        }
    }
    ```
2.  **`modules/stats_widget/module.py`** :
    ```python
    from core.module import ApplicationModule

    class StatsWidgetModule(ApplicationModule):
        async def load(self):
            # Enregistrement du widget sur le Dashboard
            self.register_dashboard_widget(
                title="Statistiques Système",
                component=self.render_stats_widget,
                dimensions={"w": 6, "h": 2},
                priority=100
            )

        def render_stats_widget(self) -> str:
            # Rendu HTML brut ou template
            return """
            <div class="p-4 bg-white rounded-lg shadow-sm border border-gray-100">
                <h3 class="text-sm font-semibold text-gray-500">Utilisateurs Actifs</h3>
                <p class="text-2xl font-bold text-indigo-600 mt-2">1,248</p>
                <span class="text-xs text-green-500 font-medium">↑ +12% cette semaine</span>
            </div>
            """

    module = StatsWidgetModule(name="stats_widget", router_name="stats_widget_router")
    ```

---

### Exemple 2 : Module de Chat en Temps Réel (`live_chat`)
*Objectif : Utiliser l'architecture WebSocket pour créer une communication bidirectionnelle en temps réel.*

1.  **`modules/live_chat/infos.json`** :
    ```json
    {
        "name": "Live Chat",
        "version": "1.0.0",
        "description": "Module de chat collaboratif temps réel",
        "author": "Dev",
        "depends": {
            "modules": ["base >= 1.0.0"]
        }
    }
    ```
2.  **`modules/live_chat/module.py`** :
    ```python
    from core.module import ApplicationModule

    class LiveChatModule(ApplicationModule):
        async def load(self):
            # Le décorateur enregistre automatiquement la fonction pour les clients WebSockets
            @self.register_ws_function("send_message")
            async def handle_send_message(params: dict, client) -> dict:
                username = params.get("username", "Anonyme")
                content = params.get("message", "")
                
                payload = {
                    "event": "new_chat_message",
                    "username": username,
                    "message": content
                }
                
                # Diffusion du message à tous les clients connectés au canal "chat_room"
                await self.app.websocket_manager.broadcast("chat_room", payload)
                return {"status": "success"}

    module = LiveChatModule(name="live_chat", router_name="live_chat_router")
    ```

---

### Exemple 3 : Module d'Audit de Sécurité par Hooks (`security_audit`)
*Objectif : S'abonner aux événements d'authentification du module `base` pour logger les connexions.*

1.  **`modules/security_audit/infos.json`** :
    ```json
    {
        "name": "Security Audit",
        "version": "1.0.0",
        "description": "Audite et logue les événements d'authentification",
        "author": "SecTeam",
        "depends": {
            "modules": ["base >= 1.0.0"]
        }
    }
    ```
2.  **`modules/security_audit/module.py`** :
    ```python
    from core.module import ApplicationModule
    from core.utils.log import log

    class SecurityAuditModule(ApplicationModule):
        async def load(self):
            # S'abonner à l'événement de connexion de l'utilisateur émis par le module 'base'
            self.add_event_listener(
                target_module="base",
                event_name="user_logged_in",
                listener=self.audit_user_login
            )

        async def audit_user_login(self, data: dict):
            user_id = data.get("user_id")
            username = data.get("username")
            ip_address = data.get("ip")
            
            # Enregistrement du log de sécurité
            log(
                message=f"AUDIT: Connexion réussie pour {username} (ID: {user_id}) depuis l'adresse IP {ip_address}",
                module_name=self.dirname,
                options={"level": "warning"}
            )

    module = SecurityAuditModule(name="security_audit", router_name="security_audit_router")
    ```

---

## 10. Extension des Permissions, Rôles et Catégories d'Agences via Hook Actions & i18n

Le module `base` expose des actions enregistrées (`extend_permissions`, `extend_roles`, `extend_agency_categories` ainsi que l'action unifiée `extend_configuration`) qui permettent aux modules tiers d'étendre dynamiquement les permissions, les rôles métier et les catégories d'agences lors du chargement de l'application.

> **Règle d'or i18n & modularité** : Toutes les entités étendues doivent impérativement déclarer leurs codes de traduction (`title_key`, `description_key`). Tout appel inter-module doit obligatoirement être encapsulé dans la méthode sécurisée `await self.integration_with_module("base", self._integrate_with_base)` (§12.4 de AGENTS.md).

### Les Hook Actions Exposées par le Module `base`

1. **`extend_permissions`** : Enregistre ou met à jour des permissions système.
   * `permission_name` ou `name` (str, requis) : Nom de l'habilitation (ex: `vehicles:read`).
   * `title_key` (str, requis) : Code de traduction i18n du titre/nom (ex: `fleet.perm_vehicles_read_title`).
   * `description_key` (str, requis) : Code de traduction i18n de la description (ex: `fleet.perm_vehicles_read_desc`).
   * `module_name` (str, optionnel) : Module propriétaire (par défaut le dirname du module appelant).
   * `title` (str, optionnel) : Libellé de repli si la traduction est introuvable.
   * `description` (str, optionnel) : Description de repli.

2. **`extend_roles`** : Enregistre ou met à jour des rôles métier préconfigurés et assigne leurs permissions.
   * `slug` (str, requis) : Identifiant unique du rôle (ex: `fleet_manager`).
   * `title_key` (str, requis) : Code de traduction i18n du titre du rôle (ex: `fleet.role_fleet_manager_title`).
   * `description_key` (str, requis) : Code de traduction i18n de la description (ex: `fleet.role_fleet_manager_desc`).
   * `permissions` (list[str], optionnel) : Liste des IDs de permissions associées par défaut (ex: `["fleet.vehicles:read", "fleet.vehicles:write"]`).
   * `name` (str, optionnel) : Nom de repli.
   * `description` (str, optionnel) : Description de repli.

3. **`extend_agency_categories`** (alias `extend_branch_categories`) : Enregistre des types/catégories d'agences/succursales supplémentaires.
   * `slug` (str, requis) : Identifiant unique de la catégorie d'agence (ex: `garage`).
   * `title_key` (str, requis) : Code de traduction i18n du titre (ex: `fleet.branch_category_garage_title`).
   * `description_key` (str, requis) : Code de traduction i18n de la description (ex: `fleet.branch_category_garage_desc`).
   * `icon` (str, optionnel) : Classe d'icône ou identifiant d'icône (ex: `bi-wrench-adjustable`).
   * `name` (str, optionnel) : Nom d'affichage de repli.
   * `description` (str, optionnel) : Description de repli.

4. **`extend_configuration`** : Action unifiée combinant l'extension simultanée de `permissions`, `roles`, `agency_categories` et `contact_categories`.

### Exemple de Code Recommandé

Voici l'implémentation standardisée d'un module de logistique (`fleet`) qui étend ses permissions, ses rôles métier et ses types d'agences :

```python
from core.module import ApplicationModule

class FleetModule(ApplicationModule):
    async def load(self):
        # 1. Enregistrement de l'intégration sécurisée avec le module base
        await self.integration_with_module("base", self._integrate_with_base)

    async def _integrate_with_base(self):
        """Déclaration des permissions, rôles et catégories d'agences avec clés i18n."""
        
        # 1. Extension des permissions
        await self.execute_action(
            target_module="base",
            action_name="extend_permissions",
            payload=[
                {
                    "permission_name": "vehicles:read",
                    "title_key": "fleet.perm_vehicles_read_title",
                    "description_key": "fleet.perm_vehicles_read_desc",
                    "title": "Consulter les véhicules",
                    "description": "Consulter la liste et les détails des véhicules"
                },
                {
                    "permission_name": "vehicles:write",
                    "title_key": "fleet.perm_vehicles_write_title",
                    "description_key": "fleet.perm_vehicles_write_desc",
                    "title": "Gérer les véhicules",
                    "description": "Créer, modifier et supprimer des véhicules"
                }
            ]
        )

        # 2. Extension des rôles métier
        await self.execute_action(
            target_module="base",
            action_name="extend_roles",
            payload=[
                {
                    "slug": "fleet_manager",
                    "title_key": "fleet.role_fleet_manager_title",
                    "description_key": "fleet.role_fleet_manager_desc",
                    "name": "Gestionnaire de flotte",
                    "description": "Responsable du parc automobile et des affectations",
                    "permissions": ["fleet.vehicles:read", "fleet.vehicles:write"]
                }
            ]
        )

        # 3. Extension des catégories d'agences
        await self.execute_action(
            target_module="base",
            action_name="extend_agency_categories",
            payload=[
                {
                    "slug": "garage",
                    "title_key": "fleet.branch_category_garage_title",
                    "description_key": "fleet.branch_category_garage_desc",
                    "name": "Garage de maintenance",
                    "description": "Atelier dédié aux réparations mécaniques",
                    "icon": "bi-wrench-adjustable"
                }
            ]
        )

module = FleetModule(name="fleet", router_name="fleet_router")
```

---

## 11. Sécurisation des Routes et Gestion des Droits (RBAC)

Le système de contrôle d'accès basé sur les rôles (RBAC) de MELODI s'applique à la fois côté serveur (protection des points d'accès HTTP/API) et côté client (affichage conditionnel d'éléments d'interface graphique dans les templates).

### A. Sécuriser une Route avec le Décorateur `@require_permission`

Pour protéger vos contrôleurs web et API, utilisez le décorateur `@require_permission` importé de `core.routing` (ou `core.routing.decorator`).

#### Fonctionnement interne :
1.  **Vérification de session** : Le décorateur s'assure d'abord que le client possède une session utilisateur active (chargée depuis `request.get_session("user_payload")`). En cas d'échec :
    *   **Espace Web** : Redirige vers `/admin/login`.
    *   **Espace API** : Renvoie une réponse JSON d'erreur `401 Unauthorized`.
2.  **Super-Utilisateur** : Si l'utilisateur est un administrateur suprême (`is_sudo: True`), toutes les vérifications sont ignorées et l'accès est immédiatement accordé.
3.  **Vérification des droits en cache** : Les permissions de l'utilisateur sont lues depuis le cache mémoire rapide de l'application via son `user_id`.
4.  **Résolution par Wildcard** : Si la permission demandée (ex: `base.users:create`) n'est pas explicitement assignée à l'utilisateur, le décorateur vérifie si l'utilisateur possède un droit global wildcard (ex: `base.users:*`).
5.  **Refus d'accès** : Si l'autorisation échoue, le client reçoit une erreur `403 Forbidden` (page HTML d'accès refusé pour le Web, réponse JSON d'erreur pour l'API).

#### Exemple d'utilisation :

```python
from core.routing import Request, Response, require_permission

class VehicleController:
    
    @require_permission("fleet.vehicles:read")
    async def list_vehicles(request: Request, response: Response):
        # Accessible uniquement si l'utilisateur dispose de fleet.vehicles:read ou fleet.vehicles:*
        return await response.render_template("list")

    @require_permission("fleet.vehicles:write")
    async def create_vehicle(request: Request, response: Response):
        # Accessible uniquement pour les droits d'écriture
        return await response.render_json({"status": "created"})
```

---

### B. Contrôle d'Affichage Côté Template avec `has_permission`

Le module `base` enregistre un processeur de contexte global (`context_processor`) dans Jinja2 qui injecte plusieurs variables et fonctions utiles dans tous les templates rendus par l'ERP.

La fonction utilitaire **`has_permission(permission: str) -> bool`** en fait partie. Elle permet de masquer ou d'afficher dynamiquement des sections d'interface (liens de menu, boutons d'action, formulaires) selon les droits de l'utilisateur connecté.

#### Exemple d'utilisation dans un template HTML (`Jinja2`) :

```html
<div class="header-actions">
    <!-- Le bouton de création n'est visible que si l'utilisateur a le droit d'écriture -->
    {% if has_permission('fleet.vehicles:write') %}
        <a href="/admin/fleet/vehicles/add" class="btn btn-primary">
            <i class="bi bi-plus-lg"></i> Nouveau Véhicule
        </a>
    {% endif %}
</div>

<table>
    <!-- ... lignes du tableau ... -->
    {% if has_permission('fleet.vehicles:read') %}
        <td><a href="/admin/fleet/vehicles/view">Consulter</a></td>
    {% endif %}
</table>
```

#### Variables de contexte supplémentaires disponibles :
En plus de `has_permission`, le processeur de contexte de `base` injecte automatiquement :
*   `current_user` : Le dictionnaire complet des données de l'utilisateur connecté (ou `None`).
*   `user_is_authenticated` : Un booléen indiquant si l'utilisateur est authentifié.
*   `user_role` : Le rôle principal de l'utilisateur (ex: `admin`).
*   `user_is_sudo` : Un booléen indiquant si l'utilisateur est un super-administrateur.

---

## 12. Internationalisation et Traductions (Langs)

MELODI intègre un système natif de traduction asynchrone basé sur des fichiers JSON. Chaque module peut posséder ses propres dictionnaires de traduction.

### A. Structure des fichiers
Pour ajouter des langues à votre module, créez un dossier `langs/` contenant des sous-dossiers pour chaque code langue (ex: `fr`, `en`) et des fichiers JSON :

```text
modules/suku/
└── langs/
    ├── fr/
    │   └── messages.json
    └── en/
        └── messages.json
```

**Exemple de fichier `messages.json` (fr) :**
```json
{
    "welcome": "Bienvenue sur le tableau de bord !",
    "save_success": "Enregistrement effectué avec succès."
}
```

### B. Chargement et Utilisation dans le Module

Pour utiliser les traductions dans votre module :
1.  **Initialisation** : Dans la méthode `init()` ou `load()` de votre module, initialisez les traductions :
    ```python
    self.init_translation(default_lang="fr")
    ```
2.  **Traduction de clés** : Utilisez la méthode `self.translate` pour charger des clés d'un fichier :
    ```python
    # Récupérer des clés spécifiques sous forme de dictionnaire
    tr = self.translate(filename="messages", keys=["welcome", "save_success"], lang="fr")
    print(tr["welcome"]) # Affiche : Bienvenue sur le tableau de bord !
    ```

---

## 13. Gestion du Stockage et des Fichiers (Storage)

Le service `Storage` de MELODI implémente le pattern Strategy. Il permet d'interagir avec différents backends de stockage (S3, GCS, local) via une interface unifiée.

Le service est accessible de façon globale via `request.app.storage`.

### Principales opérations

*   **Sauvegarder un fichier** (`save`) :
    ```python
    # Récupérer un fichier depuis une requête HTTP (Quart/Werkzeug)
    files = await request.files
    file_obj = files.get("avatar")

    if file_obj:
        # Enregistre le fichier dans le sous-dossier 'avatars' du stockage actif
        file_info = request.app.storage.save(
            file=file_obj,
            path_dir="avatars",
            visibility="public" # ou 'private'
        )
        # file_info contient des métadonnées comme le nom de fichier généré sécurisé
        filename = file_info.get("filename")
    ```
*   **Lire le contenu d'un fichier** (`read`) :
    ```python
    file_data = request.app.storage.read(filename="photo.jpg", path_dir="avatars")
    ```
*   **Supprimer un fichier** (`delete`) :
    ```python
    request.app.storage.delete(filename="photo.jpg", path_dir="avatars")
    ```

---

## 14. Création et Enregistrement de Middlewares

Les middlewares de MELODI permettent d'intercepter les requêtes HTTP, de manipuler le contexte local (comme charger le profil utilisateur) ou d'interrompre l'exécution (redirection, erreur HTTP).

### A. Définir un Middleware
Un middleware est une fonction asynchrone acceptant une requête (`Request`) et une réponse (`Response`). Il doit retourner `None` pour continuer la chaîne d'exécution, ou renvoyer une réponse modifiée pour interrompre le traitement.

```python
# Exemple de middleware d'authentification basique
from core.routing import Request, Response

async def simple_log_middleware(request: Request, response: Response):
    print(f"Requête reçue pour : {request.path}")
    # Retourner None pour passer au middleware ou contrôleur suivant
    return None
```

### B. Enregistrer et associer les Middlewares
Dans le point d'entrée `module.py` de votre module :

```python
class SukuModule(ApplicationModule):
    async def load(self):
        # 1. Enregistrer le dictionnaire de middlewares auprès de l'application
        self.register_middlewares({
            "log_request": simple_log_middleware
        })
```

Les middlewares enregistrés peuvent être consultés ou chaînés par le dispatcher web lors de la résolution des contrôleurs de route.

---

## 15. Tâches en Arrière-plan (Background Tasks)

Dans une application asynchrone, les opérations longues (comme l'envoi de mails, la génération lourde de fichiers ou des appels d'API externes) ne doivent pas bloquer le cycle de requête-réponse. MELODI permet de déléguer ces opérations à des tâches s'exécutant en tâche de fond de manière non bloquante.

### Utilisation de `run_background_task`
Vous pouvez enregistrer une tâche en arrière-plan depuis n'importe quelle méthode de votre module en appelant `self.run_background_task(func, *args, **kwargs)` :

```python
# Définition de la fonction longue (asynchrone ou non)
async def send_welcome_email_async(email: str, name: str):
    # Logique d'envoi d'email
    await asyncio.sleep(5) # Simulation
    print(f"Email envoyé à {name}")

class UserModule(ApplicationModule):
    async def register_user(self, request, response):
        # ... logique de création de compte ...
        
        # Lancement de l'envoi d'email en arrière-plan
        self.run_background_task(send_welcome_email_async, email="test@example.com", name="Jean")
        
        # Le client reçoit la réponse immédiatement sans attendre la fin de l'envoi de l'email
        return await response.render_json({"status": "user_created"})
```

---

## 16. Manipulation avancée des Requêtes et Réponses

Les objets `Request` et `Response` de MELODI enveloppent et étendent les objets natifs de Quart. Voici comment récupérer les données entrantes et formater les réponses.

### A. L'Objet `Request`

*   **Paramètres de route dynamiques** : `request.params.get("param_name")` (pour les routes de type `/items/<id>` résolues par le `Router` public).
*   **Query params (URL ?key=value)** : `request.query.get("key")`.
*   **Données de formulaire POST** : `request.form.get("field_name")`.
*   **Payload JSON (API)** : `request.json.get("key")` ou `request.get_json()`.
*   **Session utilisateur** : `request.get_session("key")`.
*   **Cookies** : `request.get_cookie("key")`.
*   **Fichiers uploadés** : `request.files.get("input_name")` (renvoie un objet fichier Werkzeug).
*   **En-têtes HTTP** : `request.headers.get("Header-Name")`.

### B. L'Objet `Response`
*   **Rendre une page structurée (Page Builder)** : `return await response.render_page(page)`. Permet de rendre des pages construites à l'aide de composants réutilisables (voir Section 17).
*   **Renvoyer du JSON** : `return response.render_json({"key": "value"}, status_code=200)`.
*   **Rediriger** : `return response.redirect("/admin/login")`.
*   **Manipuler la session** :
    *   Définir : `response.set_session("key", value)`
    *   Supprimer : `response.delete_session("key")`
*   **Manipuler les cookies** :
    *   Définir : `response.set_cookie("key", value, max_age=3600)`
    *   Supprimer : `response.delete_cookie("key")`
*   **Envoyer un fichier en téléchargement** : `return await response.send_file("/chemin/vers/fichier.pdf")`.

---

## 17. Système de Rendu de Pages (Page Builder)

Pour créer des interfaces d'administration modulaires, flexibles et homogènes, MELODI introduit un constructeur de pages basé sur des composants.

### A. Les Concepts Clés

1. **`Component`** : Représente un fragment de template HTML réutilisable (associé à un contexte de données local). Les composants peuvent être imbriqués en utilisant des zones d'ancrage (slots).
2. **`Page`** : Orchestre le titre de la page, le composant racine (souvent le layout de base) et le contexte global fusionné.
3. **`Response.render_page(page)`** : La méthode du contrôleur chargée d'évaluer la structure, de résoudre les contextes dynamiques et de retourner le HTML final au client.

### B. Exemple de Rendu dans un Contrôleur

Plutôt que de rendre un template monolithique, vous assemblez des composants de manière déclarative :

```python
from core.routing import Request, Response
from core.page_builder import Page, Component
from base.components import admin_layout

async def admin_settings(request: Request, response: Response):
    # 1. Instancier le composant contenant la vue spécifique
    content = Component(module_name="base", name="admin_settings", context={"theme": "dark"})
    
    # 2. L'envelopper dans le layout d'administration par défaut (sidebar + header + scripts)
    layout = admin_layout(content)
    
    # 3. Créer l'objet Page avec son titre et son layout
    page = Page("Paramètres Système", layout)
    
    # 4. Effectuer le rendu via l'objet Response
    return await response.render_page(page)
```

### C. Gestion Automatique du Contexte dans les Pages

Lors de l'appel à `response.render_page(page)`, le moteur fusionne plusieurs sources de données pour former le contexte Jinja2 final :

1. **Le Contexte de l'Organisation (Global)** :
   * `org_name` : Nom configuré de l'entreprise.
   * `org_logo_path` : Chemin du logo avec un paramètre automatique de cache-busting (`&v=mtime`) pour forcer le rechargement immédiat du logo lors de sa mise à jour.
2. **Le Contexte Utilisateur & Requête (Dynamique)** :
   * `current_user` : Dictionnaire de l'utilisateur connecté ou `None`.
   * `user_is_authenticated` : Booléen (`True`/`False`).
   * `user_role` : Rôle actif (ex. `'admin'`).
   * `user_permissions` : Permissions de l'utilisateur.
   * `has_permission(permission_name)` : Fonction Jinja de vérification de droits.
   * `request` : L'objet requête Quart actif (essentiel dans les templates de navigation pour tester `request.path` afin d'activer les onglets sélectionnés).
3. **Le Registry** :
   * `registry` : Permet l'injection dynamique de contributions graphiques (sidebar menus, widgets de tableau de bord) par d'autres modules.

---

## 18. Abstraction du Moteur de Tâches (`TaskManager` & `@task`)

MELODI intègre un moteur d'exécution de tâches asynchrones en arrière-plan totalement abstrait. Les modules métier déclarent et lancent des tâches sans jamais dépendre directement de Celery, Redis ou d'une file d'attente spécifique.

### A. Déclaration d'une Tâche (`@task`)

Utilisez le décorateur `@task` pour enregistrer une fonction comme tâche exécutable par MELODI :

```python
from core.tasks import task

@task("commerce.recalculate_stock")
async def recalculate_stock(product_id: int):
    # Logique métier asynchrone
    await db.execute("UPDATE products SET stock = stock - 1 WHERE id = $1", product_id)
    return {"product_id": product_id, "status": "updated"}
```

> **Contrainte de Sérialisation** : Les arguments transmis à une tâche doivent être JSON-sérialisables (`str`, `int`, `float`, `bool`, `dict`, `list`, `UUID`). Ne jamais transmettre d'objets complexes comme `Request`, une session BDD ou un fichier ouvert.

### B. Lancement d'une Tâche en Arrière-plan (`dispatch`)

Dans un contrôleur ou un service métier :

```python
from core.tasks import TaskStatus

# Dispatch asynchrone non bloquant
task_id = await app.task_manager.dispatch(
    "commerce.recalculate_stock",
    product_id=123
)

# Interrogation du statut et du résultat
status = await app.task_manager.get_status(task_id)  # QUEUED, RUNNING, SUCCESS, FAILED, CANCELLED, RETRY
result = await app.task_manager.get_result(task_id)
```

### C. Exécution Immédiate / En Ligne (`execute`)

Pour exécuter une tâche de manière directe et synchrone sans passer par la file d'attente :

```python
result = await app.task_manager.execute("commerce.recalculate_stock", product_id=123)
```

### D. Configuration des Backends d'Exécution (`TASK_BACKEND`)

L'administrateur sélectionne le moteur via l'interface `/admin/settings/tasks` ou via la variable `TASK_BACKEND` dans l'environnement :

1. **`internal` (Par défaut)** : Moteur natif basé sur `asyncio.Queue` et des workers asynchrones internes. Aucune dépendance externe (ni Celery, ni Redis requis).
2. **`celery`** : Encapsule Celery et Redis pour les environnements distribués à forte charge.
3. **`custom`** : Permet à un module tiers d'enregistrer son propre backend :
   ```python
   task_manager.register_backend("mon_moteur", MonTaskBackend())
   ```

---

## Déploiement (Serveur Central & Serveur Local), Migrations BD & Backups

- **Modes d'exécution** (choisis lors de l'installation `/install` et persistés dans `config/core_server_mode.config`) :
  - **Central** (`server_mode=central`) : PostgreSQL via `asyncpg`.
  - **Local** (`server_mode=local`) : SQLite embarqué (`storage/melodi_local.db`), appairage au Central (`/api/base/local-servers/pair`) et distribution de modules depuis le Central (`SyncClientService` / `#/install`).
- **Migrations BD versionnées (`core/db/migration.py`)** :
  - Scripts `migrations/v{N}_*.sql` (+ compagnons `v{N}_*.py` et `v{N}_data.json`) exécutés de manière transactionnelle et ordonnés topologiquement selon `"depends"` (`list` ou `dict`).
  - Suivi dans `{PREFIX_TABLE}schema_migrations` avec support PostgreSQL et SQLite.
- **Sauvegardes & Rollback (`base/services/backup_service.py`)** :
  - Sauvegarde de module, sauvegarde complète du Core (`core/`, `base/`, `scripts/` et fichiers racines), et sauvegarde de base de données (PostgreSQL `pg_dump` et SQLite `sqlite3.backup` `.db.gz`).
- Pour le guide détaillé, consultez [docs/10_deployment_local_mode_and_updates.md](docs/10_deployment_local_mode_and_updates.md).










