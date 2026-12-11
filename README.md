# MELODI — Framework ERP Modulaire & Écosystème Web Asynchrone

Bienvenue dans **MELODI ERP**, un Progiciel de Gestion Intégré (ERP) modulaire, hot-pluggable et 100% asynchrone développé en Python.

Conçu autour d'une architecture découplée et réactive, MELODI permet aux organisations de construire, déployer et faire évoluer des modules métiers indépendants sans jamais modifier le cœur applicatif.

---

## 🎯 Vision et Philosophie

1. **Modularité Hot-Pluggable** : Chaque domaine métier (facturation, trésorerie, vente, CRM, etc.) est un module autonome (`modules/`) possédant ses modèles, contrôleurs, routes et traductions.
2. **Architecture API-First & Multi-Clients** : Priorité absolue à la séparation logique/présentation. Toute fonctionnalité métier est développée comme un service exposé via des endpoints REST JSON (`APIRouter`, `/api/...`) prêts pour les applications mobiles (iOS/Android), clients web et intégrations tierces.
3. **Couplage Faible & Pas de Clés Étrangères Physiques Obligatoires** : Les modules collaborent par identifiants logiques, hooks et événements persistants (`HookManager`, `EventBus`). Un module peut être activé ou désactivé à chaud sans casser la base.
4. **Async Native (Quart / Python 3.10+)** : Tout le cycle d'I/O (requêtes HTTP, requêtes SQL via asyncpg, WebSockets temps réel) tire parti de la boucle d'événements asynchrone `async`/`await`.
5. **Architecture Zero-Bootstrap & Design System Centralisé** : Élimination totale de Bootstrap. Un Design System propriétaire, extensible et accessible assure une ergonomie uniforme et élégante à travers tous les modules.
6. **Internationalisation (i18n) Native** : Support multilingue de premier ordre avec découverte automatique des packs de langue (au minimum Français et Anglais) et sélecteur de langue interactif.
7. **Framework Frontend Réactif Natif (MelodiJS)** : Adoption officielle de MelodiJS (`base/static/melodiJS/`) pour toutes les interfaces interactives. Alliant la simplicité de l'Options API (type Vue.js) à une réactivité fine sans étape de build (`tsc`/ES Modules natifs), MelodiJS pilote l'état client, les formulaires dynamiques, le micro-routage SPA (`MelodiRouter` en mode hash), les PWA mobiles et les terminaux Point de Vente (POS/KDS).

---

## 🚀 Fonctionnalités Majeures de la Plateforme

### 1. Architecture API-First & Exposition Multi-Clients
- **Exposition REST Systématique (`APIRouter`)** : Chaque capacité métier dispose d'un endpoint JSON RESTful en plus de son rendu web d'administration.
- **Support Multi-Clients Natif** : Prêt pour alimenter les applications mobiles (iOS / Android / Flutter), microservices, outils CLI et systèmes partenaires B2B.
- **Double Authentification Compatible** : Prise en charge simultanée de l'authentification par session (navigateur) et par jeton Bearer JWT (clients mobiles et headless).
- **Contrats JSON Standardisés** : Réponses structurées avec enveloppes cohérentes (`success`, `data`, `meta`, `error`).

### 2. Design System Centralisé Style Flutter (`95+ composants ds_*`) & Cache RAM (`@lru_cache`)
- **Architecture Hybride « Bootstrap Grid + MELODI Design System »** : Mise en page responsive rapide avec la grille Bootstrap 12 colonnes (`row`, `col-*`, `d-flex`, `gap-*`) et identité visuelle 100 % pilotée par le Design System MELODI (`.ds-*`, `var(--ds-*)`).
- **Composition Déclarative Façon Flutter (`95+ composants ds_*`)** : Plus de 95 composants prêts à l'emploi (`ds_page_header`, `ds_stat_card`, `ds_segmented_control`, `ds_list_tile`, `ds_info_tile`, `ds_sticky_action_bar`, `ds_stepper`, `ds_kanban_card`, `ds_status_ribbon`, `ds_quick_action_card`, `ds_avatar_group`, `ds_callout`, `ds_secret_field`, `ds_card`, `ds_data_table`, `ds_modal`, `ds_empty_state`, etc.) utilisables :
  - **Directement dans les templates Jinja2** : `{{ ds_page_header(..., actions=[ds_button(...)]) }}` grâce au protocole `Component.__html__()`.
  - **En arbre Python déclaratif** : via `children=[...]`, `actions=[...]`, `footer=[...]`, `trailing=[...]`.
- **Haute Performance par Cache RAM (`@lru_cache`)** : Lecture disque unique et compilation AST/bytecode Jinja2 mise en cache en mémoire vive (`0 I/O disque`), tout en évaluant dynamiquement la langue `t()` à chaque requête HTTP.
- **Unification & Déduplication Automatique des Assets (`AssetManager` & `ContextVar`)** : Même lorsque des composants `ds_*` sont appelés 50 fois à l'intérieur d'un template Jinja2, leurs fichiers CSS et JS sont collectés, triés par priorité et émis **une seule et unique fois** dans la page finale.
- **Catalogue Central de 2 100+ Icônes Vectorielles (`/static_base_icons`)** : Recoloration dynamique (`fill`), redimensionnement à la volée et mise en cache navigateur longue durée (`immutable`).
- **Thématisation Dynamique** : Support multi-thèmes natif (`default`, `light`, `dark`) et cascade de personnalisation.

### 3. Les 4 Architectures de Création de Pages (MPA, MPA + Réactivité, SPA & Hybride Multi-SPA)
MELODI ERP s'adapte à la complexité exacte de chaque écran sans imposer un modèle unique rigide :
1. **Mode MPA pur (Server-Side Rendering)** : Idéal pour l'authentification (`/login`), l'installation, les pages d'erreurs ou les états imprimables, assemblés en arbre Python `ds_*` ou en Jinja2.
2. **Mode MPA + Réactivité locale (Îlots MelodiJS)** : Page serveur enrichie d'un îlot réactif `createApp` ou de composants partagés (`page.require_component`) pour des calculateurs ou filtres en direct sans routeur client.
3. **Mode SPA complet (*Module-as-SPA — Standard par défaut*)** : 1 seule route serveur ultra-rapide (`0 requête SQL`) servant la coquille HTML + navigation instantanée à 60 FPS via `MelodiRouter` (`mode: 'hash'`) + état centralisé `MelodiStore` + appels REST via `melodi.api`.
4. **Mode Hybride MPA + Multi-SPA** : Découpage des très grands modules (ex. le socle `base` ou un module `restaurant` avec Back-Office Manager, Terminal Serveur Mobile et Écran Cuisine KDS) en plusieurs SPAs spécialisées par rôle partageant toutes la même API REST (`/api/<module>/...`).

### 4. Chaîne de Compilation Industrielle TypeScript (`.ts`) & SCSS (`.scss`)
- **100 % TypeScript (`.ts`) obligatoire** pour tous les développements frontend (stores, routeurs, vues SPA, composants MelodiJS) avec vérification de typage stricte (`npm run type-check`).
- **100 % SCSS (`.scss`) obligatoire** pour toutes les feuilles de style.
- **Compilation co-localisée et minifiée (`npm run build`)** : chaque fichier `.ts` et `.scss` est compilé et compressé sur place en `.js` et `.css` standards directement exécutables par le navigateur sans bundler runtime lourd.

### 5. Internationalisation (i18n) Scopée & Packs de Langues Modulaires
- **Architecture de packs par module** (`<module>/langs/<code>/infos.json` et `messages.json`).
- **Helpers de traduction universels et scopés** `t('module.clé', 'Texte par défaut')` et `_('clé')` disponibles dans tous les templates Jinja2 et contrôleurs Python avec support des variables contextuelles (`[variable]`).
- **Sélecteur de langue global** (`/set-language`) et persistance transparente en session sans jamais invalider le cache RAM des composants.
- **Support bilingue complet de référence** : Français (`fr`) et Anglais (`en`).

### 6. Architecture d'Événements, Hooks Transactionnels & Communication Inter-Modules
- **Intégration Inter-Modules Sécurisée (`integration_with_module`)** : Un module ne branche ses écouteurs sur un autre module que si celui-ci est installé, actif et compatible en version.
- **Actions** (Request/Response inter-modules via `HookManager`).
- **Filtres Transactionnels & Intégrité Relationnelle (`before_delete`)** : Simulation programmée des contraintes `RESTRICT`, `CASCADE` et `SET NULL` dans la **même transaction PostgreSQL** sans créer de couplage par clé étrangère physique inter-modules.
- **Événements Persistants** (`core_events`) : Publication asynchrone avec historique, garantissant qu'aucun événement métier n'est perdu lors d'opérations critiques.

### 7. Couche ORM & Accès Données Asynchrone
- Moteur PostgreSQL asynchrone ultra-performant (`asyncpg` + `SQLAlchemy async`).
- Préfixage strict et dynamique des tables, contraintes et index par module (`BaseModuleTables`).
- Migrations automatiques et versionnées à chaud (`run_dev_migrations()`).

### 8. Socle d'Entreprise (« Enterprise-Ready ») & Services Multi-Backends
- **Sécurité & RBAC Granulaire** : Permissions hiérarchiques vérifiées côté serveur (`@require_permission`) et côté client (`window.melodi.user_permission.has_permission()` avec support des wildcards `module.*` et bypass `is_sudo`).
- **Multi-Succursales (`branches`), Multi-Devises & Fiscalité Géographique** : Nativement pris en charge par le module `base`.
- **Stockage de fichiers modulaire** : Backend Local, Amazon S3, Google Cloud Storage.
- **Messagerie Email multi-fournisseurs** : Serveurs SMTP configurables par agence ou globaux.
- **Passerelle de Paiement unifiée** : Gestion multi-devises et multiples processeurs de règlement.
- **WebSockets Temps Réel** : Notifications instantanées et synchronisation multi-terminaux en direct.

### 9. Gestion Centralisée & Hybride des Dépendances Python (`CentralVendorManager`)
- **Isolation Hermétique sans Pollution Système** : Toutes les bibliothèques tierces déclarées par les modules (`depends_python` dans `infos.json`) sont hébergées dans `/vendor/`, laissant l'environnement hôte intact.
- **Stratégie Hybride « Mutualisation par Défaut & Isolation sur Conflit »** : Les versions compatibles sont dédupliquées dans `/vendor/` pour économiser disque et RAM. En cas d'incompatibilité de version entre deux modules, la version conflictuelle est automatiquement isolée dans `/vendor/isolated/<module>/`.
- **Exécution Multi-Versions Simultanée (`ScopedVendorImporter`)** : Deux versions incompatibles d'une même bibliothèque (ex: Pillow 13.0.0 et Pillow 10.4.0) peuvent s'exécuter côte à côte dans le **même processus Python**, grâce à l'interception contextuelle des imports et au swap de namespace dans `sys.modules`.
- **Résolution Transitive Intelligente & Zéro Faux Orphelin** : Construction automatique du graphe de dépendances par analyse des métadonnées PEP-566 (`Requires-Dist`), protégeant les sous-dépendances requises par des bibliothèques parentes.
- **Supervision Complète** : Interface d'administration SPA dédiée (`#vendor`), API REST de statut (`/api/base/modules/vendor/status`) et outil CLI (`scripts/install_module_dependencies.py`).

---

## 🏆 Pourquoi MELODI ERP est un Framework Mature pour les Applications Complexes & Son Écosystème

MELODI ERP ne se limite pas à un simple back-office CRUD : il offre les fondations d'un **véritable système d'exploitation d'entreprise** capable de propulser des applications critiques à grande échelle.

### 1. Les 6 Avantages Clés pour le Développement d'Applications Complexes
1. **Zéro dette de couplage entre domaines métiers** : Grâce aux identifiants logiques, au filtre transactionnel `before_delete` et à `integration_with_module`, une équipe peut développer, mettre à jour ou désinstaller un module complexe (Comptabilité, Paie, Logistique) sans jamais risquer de corrompre les autres modules.
2. **Productivité UI/UX « façon Flutter » sans compromis de vitesse** : Les **95+ composants `ds_*`** permettent d'assembler des interfaces riches (KPIs, Kanban, Steppers, Segmented Controls, ListTiles, Fiches 360°) en quelques lignes Python ou Jinja2, avec compilation mise en cache en RAM (`@lru_cache`) et déduplication automatique des fichiers CSS/JS.
3. **Souplesse des 4 paradigmes de pages (MPA $\leftrightarrow$ SPA)** : Vous combinez librement la légèreté du rendu serveur (**MPA** pour l'authentification ou les états imprimables), la souplesse des **îlots réactifs MelodiJS**, et la fluidité 60 FPS des **SPAs / Multi-SPAs** (`MelodiRouter` + `MelodiStore`) pour les postes de travail intensifs (CRM, Caisse POS, KDS).
4. **Fiabilité industrielle TypeScript & SCSS** : Le typage statique obligatoire (`.ts` $\rightarrow$ `.js` minifié) et les feuilles de style structurées (`.scss` $\rightarrow$ `.css` minifié avec tokens `var(--ds-*)`) éliminent les erreurs de runtime et garantissent un support natif du **Dark Mode** et des thèmes d'organisation.
5. **Omnicanalité native (Web, Mobile, IoT & IA)** : Chaque service métier étant exposé via `APIRouter` (`/api/<module>/...`) avec authentification hybride Session/JWT, vos modules sont immédiatement exploitables par des applications mobiles Flutter/iOS/Android, des terminaux de paiement ou des agents IA.
6. **Écosystème IA natif (`melodi_mcp`)** : MELODI intègre nativement le protocole **Model Context Protocol (MCP)** avec clés d'API dédiées et journaux d'audit, permettant aux assistants IA d'interagir de manière sécurisée et contrôlée avec les outils et données de l'ERP.
7. **Résilience Absolue des Dépendances & Zéro Conflit** : Deux modules métiers peuvent requérir des versions incompatibles d'un même paquet Python sans risque de panne. Le système résout les dépendances transitives, isole les versions divergentes à chaud et permet leur cohabitation simultanée dans le même processus Python.

### 2. Un Écosystème Structuré : Modules de Base, Infrastructure et Modules Métier

L'architecture de MELODI sépare strictement les **modules de base** (capacités fonctionnelles autonomes et réutilisables) des **modules métier** (orchestrateurs sectoriels qui consomment les modules de base sans jamais inverser la dépendance). Pour le détail complet et l'audit architectural, consultez [docs/architecture/overview.md](docs/architecture/overview.md).

| Catégorie | Modules Existants (`modules/`) | Capacités Clés |
| :--- | :--- | :--- |
| **Socle Système (`base/`)** | `base` | Authentification, RBAC, utilisateurs, rôles, layout admin, gestionnaire de modules. |
| **Modules de Base — Référentiels** | `melodi_contacts`, `melodi_branches`, `melodi_geo`, `melodi_currency`, `melodi_taxation` | Annuaire universel de tiers, multi-agences, référentiel géographique, devises/taux, zones et règles fiscales. |
| **Modules de Base — Catalogue, Facturation & Finance** | `melodi_product`, `melodi_invoicing`, `melodi_payment`, `melodi_treasury`, `melodi_accounting`, `melodi_wallet` | Catalogue multi-variantes et tarification (`PricingService`), factures, passerelle et tentatives de paiement, trésorerie, comptabilité (OpCodes), portefeuilles numériques. |
| **Modules d'Infrastructure & Productivité** | `melodi_media`, `melodi_mail`, `melodi_mailbox`, `melodi_notifications`, `melodi_search`, `melodi_query`, `melodi_automation`, `melodi_hub`, `melodi_supervisor_center`, `melodi_supervisor_instance` | Médiathèque anti-N+1, e-mails SMTP/SES/IMAP, notifications temps réel, recherche unifiée, studio SQL, workflows événementiels, distribution et supervision de flotte. |
| **Modules Métier / Verticaux** | *(extensions sectorielles `<editeur>_<nom>`)* | Orchestrateurs sectoriels (commerce/retail, distribution, restauration, éducation, projets, etc.) s'appuyant sur les modules de base. |

> **Modules futurs / à développer :** `melodi_inventory` (stocks et mouvements), `melodi_retail` (vente au détail / POS), `melodi_distribution`, `melodi_manufacturing`, `melodi_restaurant`, `melodi_hotel`, `melodi_human_resources`, `melodi_project_management` (voir [docs/architecture/business-modules.md](docs/architecture/business-modules.md)).

---

## 🛠️ Installation et Démarrage Rapide

### Prérequis
- **Python 3.10+**
- **PostgreSQL** (ou SQLite pour le développement local rapide)
- **Node.js** (optionnel, uniquement pour les extensions spécifiques)

### Guide Pas-à-Pas (Linux / macOS)

1. **Cloner le dépôt et créer l'environnement virtuel** :
```bash
git clone https://github.com/byt3lab/melodi.git
cd melodi
python3 -m venv venv
source venv/bin/activate
```

2. **Installer les dépendances** :
```bash
pip install -r requirements.txt
```

3. **Lancer le serveur de développement** :
```bash
python3 main.py
```
L'ERP est accessible par défaut sur **`http://localhost:8080`** (ou `http://localhost:3000` selon votre configuration).

### 🐳 Déploiement via Docker & Docker Compose

Le projet fournit des fichiers `docker-compose` modulaires permettant d'isoler et d'orchestrer l'application ainsi que ses services dépendants (PostgreSQL et Redis) :

- **`docker-compose.yml`** : Conteneur principal de l'application Web MELODI (propulsé par Hypercorn sur le port `8000`).
- **`docker-compose.postgres.yml`** : Base de données PostgreSQL 16 Alpine (Port `5432` et santé `healthcheck`).
- **`docker-compose-redis.yml`** : Service de cache/file de messages Redis 7 Alpine (Port `6379` sécurisé par mot de passe).

#### 1. Configuration préalable (`.env`)

Assurez-vous de définir vos variables d'environnement dans le fichier `.env` à la racine :

```env
# Port de l'application MELODI
MELODI_PORT=8000

# Base de données PostgreSQL
DB_HOST=postgres
DB_PORT=5432
DB_NAME=melodi
DB_USER=melodi
DB_PASSWORD=votre_mot_de_passe_securise

# Cache Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=votre_redis_password_securise
```

#### 2. Options de déploiement

##### Option A : Déploiement complet de la stack (App + PostgreSQL + Redis)
Pour compiler et démarrer l'application MELODI conjointement avec la base PostgreSQL et le serveur Redis :

```bash
docker compose -f docker-compose.yml -f docker-compose-postgres.yml -f docker-compose-redis.yml up -d --build
```

##### Option B : Déploiement de l'application seule
Si vous disposez déjà de vos propres instances PostgreSQL et Redis distantes :

```bash
docker compose up -d --build
```

##### Option C : Déploiement des services de données uniquement (PostgreSQL + Redis)
Utile pour développer en local avec `python3 main.py` tout en faisant tourner la base et le cache dans Docker :

```bash
docker compose -f docker-compose.postgres.yml -f docker-compose-redis.yml up -d
```

#### 3. Commandes utiles de gestion Docker

```bash
# Vérifier l'état des conteneurs
docker compose -f docker-compose.yml -f docker-compose.postgres.yml -f docker-compose-redis.yml ps

# Consulter les logs de l'application MELODI en temps réel
docker compose logs -f melodi_app

# Arrêter l'ensemble des services
docker compose -f docker-compose.yml -f docker-compose.postgres.yml -f docker-compose-redis.yml down
```

---

## 🏗️ Structure du Projet

```text
MELODI/
├── core/                        # Moteur framework interne (Routing, DB, Hooks, PageBuilder)
├── base/                        # Module socle (Auth, Layout Admin, Design System, i18n, Paramètres)
│   ├── components/              # Usines de composants Design System (ds_*)
│   ├── langs/                   # Packs de langues du module base (fr, en)
│   ├── static/                  # Design System CSS, JS natif, thèmes
│   └── templates/               # Layouts et pages d'administration
├── modules/                     # Répertoire d'accueil des modules métiers indépendants
│   ├── melodi_accounting/       # Comptabilité
│   ├── melodi_automation/       # Automatisation de flux et workflows
│   ├── melodi_barcode/          # Codes-barres (exemple d'isolation d'incompatibilité Python)
│   ├── melodi_hub/              # Synchronisation et gestion de licences Hub
│   ├── melodi_invoicing/        # Facturation et devis
│   ├── melodi_payment/          # Passerelle de paiement
│   ├── melodi_pdf/              # Moteur PDF (exemple de dépendances vendor mutualisées)
│   ├── melodi_product/          # Gestion de catalogue et stocks
│   ├── melodi_retail/           # Point de vente / Vente au détail
│   ├── melodi_treasury/         # Trésorerie d'entreprise
│   ├── melodi_wallet/           # Portefeuilles électroniques
│   └── melodi_website/          # CMS et sites web publics
├── vendor/                      # Magasin centralisé des paquets Python (mutualisés et isolés, hors Git)
├── config/                      # Configurations d'environnement et activation des modules
├── docs/                        # Documentation détaillée pour développeurs
└── tests/                       # Suite de tests automatisés (Pytest / AnyIO)
```

---

## 🧩 Créer un Nouveau Module en 5 Minutes

Pour créer un nouveau module métier dans le respect des standards de MELODI :

1. Créez le dossier `modules/mon_module/`.
2. Ajoutez `infos.json` avec métadonnées, dépendances inter-modules et bibliothèques Python tierces :
```json
{
  "version": "1.0.0",
  "name": "mon_module",
  "title": "Mon Module Métier",
  "description": "Description du module.",
  "depends": ["base"],
  "depends_python": [
    "qrcode>=7.4.2"
  ]
}
```
3. Créez vos packs de langue dans `modules/mon_module/langs/` :
   - `fr/infos.json` & `fr/messages.json`
   - `en/infos.json` & `en/messages.json`
4. Implémentez `module.py` en héritant de `ApplicationModule`.
5. Utilisez systématiquement les composants du Design System (`ds_*`) et le helper `t()` dans vos templates.

Consultez [AGENTS.md](AGENTS.md) pour les règles architecturales détaillées et [docs/design_system.md](docs/design_system.md) pour la documentation complète du Design System.

---

## 🔄 Redémarrage à chaud, Rechargement doux & Supervision Multi-Instances

- **Mini-Superviseur intégré (`scripts/start.py`)** : relance automatiquement le serveur (`main.py` ou `hypercorn`) sur `schedule_restart()` (exit code `42` ou `storage/.restart_requested`) avec génération d'un `boot_ts`/`boot_id` strictement croissant partagé entre tous les workers (Linux, macOS, Windows, Docker).
- **Soft Reload multi-workers (`app.soft_reload()`)** : synchronisation sans coupure des paramètres, thèmes, backends et cache RBAC via `system_config_version` en base de données (`before_request` throttlé hors `/static/`).
- **Orchestration multi-serveurs (`melodi_supervisor_center` & `melodi_supervisor_instance`)** : gestion centralisée sécurisée (OTP usage unique, HMAC-SHA256 + timestamp ±60s + nonces anti-replay, chiffrement Fernet, SHA-256 + anti-Zip-Slip, Rolling Update + Circuit Breaker) des instances MELODI centrales. Une fois pairé, `melodi_supervisor_instance` passe automatiquement `app.supervision_mode = "managed"` et applique les mises à jour via les Action Hooks `base.supervisor_*`.

---

## 🏢 Mode Hébergeur Mutualisé (`hosting.json`)

MELODI ERP propose un **Mode Hébergeur** dédié aux hébergeurs mutualisés (cPanel, Plesk, CloudLinux/Passenger, Docker multi-clients, PaaS) souhaitant déployer MELODI pour leurs clients tout en gardant le contrôle exclusif du scaling et des ressources :

- **Activation déclarative** : déposez un fichier [`hosting.json`](hosting.example.json) à la racine de MELODI (ou pointez vers un fichier externe en lecture seule via `MELODI_HOSTING_CONFIG=/etc/melodi/client.json`).
- **Verrouillage double (API `HTTP 403 HOSTING_LOCKED` + UI `readonly`/`hidden`)** : bloque les opérations de scaling/infrastructure côté client (profil de déploiement, workers, cache Redis, stockage, tâches async, pool DB, mise à jour Core) tout en préservant par défaut la modularité (`modules/`, `vendor/`, redémarrage applicatif).
- **Sécurité anti-contournement (Fail-Closed)** : politique gelée en mémoire et scellée par HMAC-SHA256 au démarrage, refus de démarrage sur JSON invalide ou absence du fichier avec `MELODI_HOSTING_REQUIRED=1`, audit des droits disque (`strict_fs_check`) et script de durcissement [`scripts/harden_hosting.sh`](scripts/harden_hosting.sh).
- 📖 Documentation complète : [docs/10_deployment_local_mode_and_updates.md](docs/10_deployment_local_mode_and_updates.md#10-mode-h%C3%A9bergeur-mutualis%C3%A9-hostingjson).

---

## ✅ Exécution des Tests

```bash
PYTHONPATH=. venv/bin/pytest tests/test_design_system.py tests/test_language_system.py
# Tests E2E Installation (Central & Local), Migrations BD v1->v2, Backups & Core Update :
PYTHONPATH=. venv/bin/pytest tests/test_e2e_central_install_and_migrations.py tests/test_e2e_local_mode_and_core_update.py -v
```

---

## 📚 Documentation Complémentaire

- 🏛️ [Architecture Modulaire Officielle (Modules de Base vs Modules Métier)](docs/architecture/overview.md)
- 🚀 [Déploiement (Central & Local), Migrations BD, Backups & Mises à Jour Core](docs/10_deployment_local_mode_and_updates.md)
- 📦 [Gestion Centralisée & Hybride des Dépendances Vendor](docs/08_dependency_and_vendor_management.md)
- 🔌 [Guide Technique de l'Architecture API-First & Multi-Clients](docs/api_first_architecture.md)
- 🎨 [Documentation Technique du Design System](docs/design_system.md)
- 🌍 [Guide Technique de l'Internationalisation (i18n)](docs/internationalization.md)
- 🤖 [Guide Architectural des Agents & Modules](AGENTS.md)
- 🌐 [Guide HTML Interactif](docs/index.html)

---

## 📜 Licence

Double licence :
- **AGPL v3** : Utilisation communautaire open-source.
- **Licence Commerciale** : Intégrations propriétaires et fermées.

Développé avec passion par **BYT3LAB** (gg.gomsugaetant@gmail.com).
