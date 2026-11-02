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

### 2. Design System Centralisé & Moteur UI Natif (Zero-Bootstrap)
- **Tokens CSS Sémantiques** (`base/static/design_system/tokens.css`) : Pilotage des couleurs, typographies, espacements, ombres et rayons de courbure via variables CSS `--ds-*`.
- **Moteur de Composants Réutilisables** (`core/page_builder/` & `base/components/`) : Plus de 80 composants prêts à l'emploi (Boutons, Modales, Tables de données, Onglets, Tiroirs Offcanvas, Accordéons, Cartes KPI, Alertes, etc.).
- **JavaScript Vanille Dédié** (`base/static/base.js`) : Implémentation native et légère sans dépendance externe pour les fenêtres modales, collapse/accordéons, onglets, menus déroulants et alertes, avec couche de compatibilité `window.bootstrap`.
- **Thématisation Dynamique** : Support multi-thèmes natif (`default`, `light`, `dark`) et cascade de personnalisation.
- **Gestionnaire d'Assets Intelligent (`AssetManager`)** : Déclaration modulaire des feuilles de style et scripts avec déduplication stricte des balises `<link>` et `<script>`.

### 3. Framework Frontend Réactif Natif (MelodiJS) & Micro-Routage SPA
- **Réactivité Fine & Options API (type Vue.js)** : Composants déclaratifs (`createApp`, `Component`), gestion de l'état (`data`), propriétés calculées (`computed`), écouteurs (`watch`), méthodes et hooks de cycle de vie (`mounted`, `updated`, etc.).
- **Directives Complètes** : `v-if`, `v-else-if`, `v-else`, `v-for`, `v-model` (two-way binding sur inputs/selects/checkboxes), `v-show`, `:attribut`, et gestionnaires d'événements `@click` avec modificateurs natifs (`.stop`, `.prevent`).
- **Isolation des Délimiteurs (`[['[[', ']]']]`)** : Élimination totale des conflits avec la syntaxe de templating Jinja2 `{{ ... }}`.
- **Zéro Étape de Build Côté ERP** : Chargement direct via les modules ES natifs du navigateur, garantissant une architecture 100% hot-pluggable et légère.
- **Micro-Routage SPA & Mode PWA (`MelodiRouter`)** : Navigation fluide sans rechargement de page en mode hash (`mode: 'hash'`) avec support des transitions animées et des guards de navigation (`beforeEach`).
- **Gestionnaire d'État Global (`MelodiStore`)** : Partage d'état réactif transverse accessible nativement dans tous les composants via `$store`.

### 4. Internationalisation (i18n) & Packs de Langues Modulaires
- **Architecture de packs par module** (`<module>/langs/<code>/infos.json` et `messages.json`).
- **Helpers de traduction universels** `t('clé')` et `_('clé')` disponibles dans tous les templates Jinja2 et contrôleurs Python avec cascade de repli (Langue active $\rightarrow$ Fichier dédié $\rightarrow$ `messages.json` $\rightarrow$ Module de base $\rightarrow$ Valeur par défaut).
- **Sélecteur de langue global** (`/set-language`) et persistance transparente en session.
- **Support bilingue complet de référence** : Français (`fr`) et Anglais (`en`).

### 5. Architecture d'Événements & Communication Inter-Modules
- **Actions** (Request/Response synchrone inter-modules via `HookManager`).
- **Filtres** (Transformation pipeline d'objets ou de valeurs).
- **Événements Persistants** (`core_events`) : Publication asynchrone avec historique, garantissant qu'aucun événement métier n'est perdu lors d'opérations critiques.

### 6. Couche ORM & Accès Données Asynchrone
- Moteur PostgreSQL asynchrone ultra-performant.
- Préfixage strict et automatique des tables par module (`BaseModuleTables`).
- Migrations automatiques et versionnées à chaud (`run_dev_migrations()`).

### 7. Services Multi-Backends
- **Stockage de fichiers modulaire** : Backend Local, Amazon S3, Google Cloud Storage.
- **Messagerie Email multi-fournisseurs** : Serveurs SMTP configurables par agence ou globaux.
- **Passerelle de Paiement unifiée** : Gestion multi-devises et multiples processeurs de règlement.
- **Gestionnaire de Tâches en arrière-plan** : Backend de tâches internes asynchrones avec support Redis.
- **WebSockets Temps Réel** : Suivi des événements d'administration et statuts système en direct.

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
│   ├── melodi_hub/              # Synchronisation et gestion de licences Hub
│   ├── melodi_invoicing/        # Facturation et devis
│   ├── melodi_payment/          # Passerelle de paiement
│   ├── melodi_product/          # Gestion de catalogue et stocks
│   ├── melodi_retail/           # Point de vente / Vente au détail
│   ├── melodi_treasury/         # Trésorerie d'entreprise
│   ├── melodi_wallet/           # Portefeuilles électroniques
│   └── melodi_website/          # CMS et sites web publics
├── config/                      # Configurations d'environnement et activation des modules
├── docs/                        # Documentation détaillée pour développeurs
└── tests/                       # Suite de tests automatisés (Pytest / AnyIO)
```

---

## 🧩 Créer un Nouveau Module en 5 Minutes

Pour créer un nouveau module métier dans le respect des standards de MELODI :

1. Créez le dossier `modules/mon_module/`.
2. Ajoutez `infos.json` avec métadonnées et dépendances :
```json
{
  "version": "1.0.0",
  "name": "mon_module",
  "title": "Mon Module Métier",
  "description": "Description du module.",
  "depends": ["base"]
}
```
3. Créez vos packs de langue dans `modules/mon_module/langs/` :
   - `fr/infos.json` & `fr/messages.json`
   - `en/infos.json` & `en/messages.json`
4. Implémentez `module.py` en héritant de `ApplicationModule`.
5. Utilisez systématiquement les composants du Design System (`ds_*`) et le helper `t()` dans vos templates.

Consultez [AGENTS.md](AGENTS.md) pour les règles architecturales détaillées et [docs/design_system.md](docs/design_system.md) pour la documentation complète du Design System.

---

## ✅ Exécution des Tests

```bash
PYTHONPATH=. venv/bin/pytest tests/test_design_system.py tests/test_language_system.py
```

---

## 📚 Documentation Complémentaire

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
