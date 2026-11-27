# 🏛️ Chapitre 1 : Architecture, Asynchrone & Cycle de Vie

> **Objectif d'apprentissage :** Comprendre les fondations architecturales de MELODI ERP, les principes du pattern Micro-Kernel (Noyau + Extensions), pourquoi l'asynchronisme en Python est indispensable pour un ERP moderne, et comment l'application s'initialise pas à pas.

---

## 1. Pourquoi une Architecture Micro-Kernel ?

Dans l'ingénierie des progiciels de gestion intégrés (ERP), deux approches traditionnelles s'affrontent :
1. **Le Monolithe classique** : Tout le code métier (Comptabilité, RH, Stock, Ventes) est entremêlé dans une base de code unique. Très simple au départ, cette approche devient catastrophique lorsque l'entreprise grandit : modifier la facturation peut faire planter la gestion des stocks, et désactiver une fonctionnalité est presque impossible.
2. **Les Microservices purs** : Chaque domaine métier est un service réseau indépendant. C'est idéal à très grande échelle, mais cela engendre une complexité d'infrastructure écrasante (latence réseau, cohérence transactionnelle distribuée, gestion de dizaines de conteneurs).

### Le choix de MELODI : Le Micro-Kernel (Noyau Modulaire)

MELODI adopte le pattern architectural **Micro-Kernel** (souvent formalisé par des auteurs comme Frank Buschmann ou Mark Richards).

```mermaid
graph TD
    subgraph Core ["Noyau Central (core/)"]
        App["Application<br/>(Singleton)"]
        Router["Routeurs Web & API"]
        DB["Couche DB Async (asyncpg)"]
        HookMgr["Bus d'Actions & Hooks"]
        TaskMgr["Gestionnaire de Tâches"]
    end

    subgraph Base ["Module Système (base/)"]
        Auth["Authentification & Permissions"]
        Layout["Layout Administrateur"]
        Hub["Hub & Gestionnaire Modules"]
    end

    subgraph Modules ["Modules Métiers Hot-Pluggables (modules/)"]
        M1["melodi_accounting"]
        M2["melodi_invoicing"]
        M3["melodi_fleet (Votre module)"]
    end

    Core --> Base
    Core -.->|Découverte & Lifecycle| Modules
    Base -.->|Fournit l'UI & Auth à| Modules
```

Dans ce paradigme :
- Le **`core/`** est strictement minimaliste et agnostique au métier. Il ne sait ni ce qu'est une facture, ni ce qu'est un client. Il fournit uniquement le moteur : le routage HTTP, la connexion à PostgreSQL, la gestion du cycle de vie, les tâches de fond, le bus d'événements et le gestionnaire central de dépendances `vendor/`.
- Le **`base/`** est le premier module système. Il apporte les fondations fonctionnelles communes : la gestion des utilisateurs, les rôles, les permissions, la disposition graphique générale et l'accès au marché d'applications (Hub).
- Les **domaines spécifiques** (WebSockets, Process Manager, Contacts, Agences, Devises, Fiscalité, Géographie) ont été rigoureusement découplés de `base/` et `core/` dans leurs propres modules indépendants (`melodi_ws`, `melodi_pm`, `melodi_contacts`, `melodi_branches`, `melodi_currency`, `melodi_taxation`, `melodi_geo`).
- Le répertoire **`vendor/`** (à la racine) centralise de façon isolée et partagée les dépendances Python requises par chaque module (`depends_python` dans `infos.json`).
- Les **`modules/`** sont des briques métiers étanches et indépendantes qui s'enfichent dans le noyau via des interfaces déclarées et des hooks.

---

## 2. Le Paradigme Asynchrone : Python, Quart & asyncio

Un ERP passe plus de **80% de son temps à attendre des entrées/sorties (I/O)** :
- Attendre une réponse d'une requête SQL PostgreSQL.
- Attendre l'écriture d'un fichier PDF sur le disque dur ou Amazon S3.
- Attendre l'envoi d'un courriel via un serveur SMTP.
- Attendre une réponse d'un terminal de paiement ou d'un service tiers.

### Modèle Synchrone (Bloquant) vs Modèle Asynchrone (Non-Bloquant)

Dans un framework Python classique synchrone (ex: Flask standard, Django WSGI), lorsqu'un utilisateur télécharge une facture de 50 Mo, le thread du serveur est **gelé**. Si vous avez 4 workers et 4 requêtes lentes en cours, le 5e utilisateur reçoit un `504 Gateway Timeout`.

Dans **MELODI**, tout est basé sur **Quart** (une implémentation compatible Flask reposant sur `asyncio`) et le driver haute performance **`asyncpg`** :

```mermaid
sequenceDiagram
    participant Client A as Client A (Téléchargement)
    participant Loop as Boucle d'Événements (Event Loop)
    participant Client B as Client B (Navigation rapide)
    participant DB as Base de Données

    Client A->>Loop: Requête : Exporter Rapport Financier
    Loop->>DB: Lance requête SQL lourde (await)
    Note over Loop: La boucle NE BLOQUE PAS !<br/>Elle libère le CPU.
    Client B->>Loop: Requête : Voir tableau de bord
    Loop->>Client B: Réponse instantanée 200 OK
    DB-->>Loop: PostgreSQL a terminé les données du rapport
    Loop-->>Client A: Réponse finale du rapport
```

### Règle d'or de développement :
> Toutes les fonctions qui effectuent des opérations d'I/O doivent être déclarées avec `async def` et exécuter leurs appels I/O avec `await`.
> L'utilisation d'appels bloquants comme `time.sleep()`, `requests.get()` ou des accès fichiers synchrones purs dans le flux de traitement de requête est strictement interdite.

---

## 3. Anatomie du Cycle de Vie (Lifecycle de l'Application)

Le démarrage de MELODI est orchestré par la classe [Application](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/core/application.py). Comprendre son cycle de vie permet de savoir à quel moment précis enregistrer vos routes, modèles ou abonnements aux hooks.

```mermaid
stateDiagram-v2
    [*] --> Phase1_Config : 1. Instanciation Application()
    Phase1_Config --> Phase2_Components : 2. Initialisation Composants Noyau
    Phase2_Components --> Phase3_ModuleDiscovery : 3. Découverte des Modules (ModuleManager)
    Phase3_ModuleDiscovery --> Phase4_DependencyResolution : 4. Tri Topologique des Dépendances
    Phase4_DependencyResolution --> Phase5_BeforeServing : 5. Phase 'before_serving'
    Phase5_BeforeServing --> Phase6_Running : 6. Serveur Actif (Écoute HTTP / WS)

    state Phase2_Components {
        InitDB: Connexion DB (asyncpg)
        InitRouters: Création AdminRouter & APIRouter
        InitManagers: HookManager, TaskManager, Storage, Mail
    }

    state Phase5_BeforeServing {
        RunMigrations: Migrations de développement
        RegisterRoutes: Compilation des routes Quart
        StartBackground: Démarrage des tâches de fond et services de modules
    }
```

### Détail des 6 Phases :

#### Phase 1 : Configuration et Environnement
Lors de l'appel `app = Application()`, le noyau charge `core.config.Config`, initialise l'environnement des dépendances vendorisées via `CentralVendorManager`, et résout les variables d'environnement (`.env`), le mode d'exécution (`dev` ou `prod`), et les clés secrètes.

#### Phase 2 : Initialisation des Composants et Managers Noyau
Dans `app._init_components()`, le Core instancie les sous-systèmes techniques :
- La connexion asynchrone à la base de données : `self.db = DataBase(self)`.
- Les routeurs distincts : `admin_router`, `api_admin_router`, `api_router`, `public_router`.
- Le bus d'événements et d'actions : `self.hook_manager`, `self.action_manager`.
- Les gestionnaires transverses : `self.storage`, `self.task_manager`, `self.mail_service`, `self.registry`.

#### Phase 3 & 4 : Découverte et Ordonnancement des Modules
Le `ModuleManager` scanne le dossier `modules/` et analyse chaque fichier `infos.json`. Il résout le graphe de dépendances (ex: si le module *Vente* dépend de *Devise* et de *Base*, *Base* et *Devise* sont initialisés en premier) et prépare l'importation de leurs dépendances Python.

#### Phase 5 : Phase de Préparation au Service (`before_serving`)
Avant que le premier octet réseau ne soit accepté sur le port HTTP :
- Les méthodes `run_dev_migrations()` des modules actifs créent les tables manquantes.
- Les routeurs compilent leurs règles et injectent les contrôleurs dans le moteur HTTP Quart.
- Les workers de tâches en arrière-plan sont démarrés.

#### Phase 6 : Exécution et Prise en Charge des Requêtes
Le serveur démarre son écoute non-bloquante. Chaque requête entrante est traitée sous forme de coroutine indépendante.

---

## 4. Organisation des Répertoires du Projet

Pour maintenir la propreté du système, respectez strictement l'architecture des répertoires :

```text
MELODI/
├── core/                  # Moteur interne du framework (NE PAS TOUCHER)
├── base/                  # Socle applicatif (Auth, Layout admin, Services communs)
├── vendor/                # Dépendances Python centralisées (gérées par CentralVendorManager, ignoré par Git)
├── modules/               # C'est ici que vivent tous vos modules métiers !
│   ├── melodi_contacts/   # Répertoire de contacts, annuaire CRM
│   ├── melodi_branches/   # Multi-agences, filiales, sièges
│   ├── melodi_currency/   # Devises, taux de change
│   ├── melodi_taxation/   # Taxes, zones et règles fiscales
│   ├── melodi_geo/        # Données géographiques (pays, régions, villes)
│   ├── melodi_ws/         # Service temps réel WebSockets
│   ├── melodi_pm/         # Gestionnaire de processus système (supervision)
│   ├── mon_module/        # Votre module personnalisé
│   │   ├── infos.json     # Manifeste et dépendances ("depends_python": [...])
│   │   ├── config.py      # Définition des tables et préfixes
│   │   ├── module.py      # Point d'entrée et cycle de vie
│   │   ├── controllers/   # Contrôleurs Web et API REST
│   │   ├── models/        # Schémas de base de données
│   │   ├── services/      # Logique métier pure
│   │   ├── langs/         # Traductions obligatoires (fr, en)
│   │   ├── static/        # Scripts réactifs MelodiJS (ES modules) & styles
│   │   └── templates/     # Squelettes HTML Jinja2 (avec i18n & skeleton loaders)
├── config/                # Fichiers de configuration système
├── docs/                  # Documentation que vous lisez actuellement
└── storage/               # Fichiers téléversés, caches et exports temporaires
```

---

## 🧭 Prochaine Étape

Maintenant que vous comprenez la philosophie Micro-Kernel et le modèle asynchrone, plongeons dans les rouages internes du Core :  
👉 **[Chapitre 2 : Le Core en Profondeur](02_core_in_depth.md)**
