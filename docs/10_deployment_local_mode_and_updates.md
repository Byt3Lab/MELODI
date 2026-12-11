# 10. Déploiement (Central & Local), Migrations BD, Backups & Mises à Jour

Ce chapitre détaille l'architecture multi-nœuds de **MELODI ERP** (Serveur Central PostgreSQL et Serveurs Locaux SQLite), la distribution des modules, le moteur de migrations versionnées de base de données (`v1 → v2`), la gestion complète des sauvegardes (`BackupService`) ainsi que la mise à jour du Core.

---

## 1. Modes d'Exécution : Serveur Central vs Serveur Local

MELODI ERP supporte deux modes d'exécution choisis directement lors de l'installation (`/install`) et persistés dans `config/core_server_mode.config` :

| Caractéristique | Serveur Central (`central`) | Serveur Local (`local`) |
| :--- | :--- | :--- |
| **Démarrage** | Standard (`./start.sh`, `python3 main.py`, Docker) | Standard (`./start.sh`, `python3 main.py`, Docker) |
| **Base de données** | PostgreSQL (`postgresql+asyncpg://`) | SQLite embarqué (`sqlite+aiosqlite:///storage/melodi_local.db`) |
| **Modules autorisés** | `core`, `central`, `cloud`, `universal` | `core`, `local`, `universal` |
| **Rôle** | Master / Cloud, administration centrale, distribution des modules locaux | Terminal Edge / POS / Offline-First, synchronisation vers le Central |

> [!NOTE]
> Un module de type `local` (ex. caisse POS) est rejeté sur un Serveur Central, et un module `central`/`cloud` est rejeté sur un Serveur Local via `ModuleManager.check_module_distribution_compatibility()`.

---

## 2. Installation Interactive (Central & Local)

Le démarrage est identique pour les deux modes (`./start.sh`, `python3 main.py`, ou conteneur Docker). Le choix entre **Serveur Central** et **Serveur Local** s'effectue directement sur l'écran `/install`.

### 2.1 Installation du Serveur Central
1. Démarrer le serveur normalement (`./start.sh`, `python3 main.py`, ou Docker) et ouvrir `/install`.
2. Choisir la langue, le fuseau horaire, sélectionner **Serveur Central (Master ERP)** puis cliquer sur **Continuer** :
   - **Étape 1 — Diagnostics** (`/install/step1`) : vérification Python 3.10+, permissions `config/`, `storage/`, `modules/`.
   - **Étape 2 — Base de Données PostgreSQL** (`/install/step2`) : validation de connexion (`asyncpg`) et création éventuelle de la base.
   - **Étape 3 — Administrateur & Initialisation** (`/install/step3`) : création du compte super-administrateur et des tables de `base`.
3. Redémarrer le processus serveur (automatique sous `scripts/start.py` / Docker) : l'écran d'attente interroge `/api/base/ping` et redirige automatiquement vers `/install/finish` puis `/admin/login`.

### 2.2 Installation du Serveur Local & Appairage Central
1. Démarrer le serveur normalement (`./start.sh`, `python3 main.py`, ou Docker) et ouvrir `/install`.
2. Choisir la langue, le fuseau horaire, sélectionner **Serveur Local (Caisse / POS / Offline)** puis cliquer sur **Continuer** (redirection vers `/install/local`).
3. **Étape 1 — Appairage avec le Serveur Central** :
   - Renseigner l'URL du Serveur Central (ex. `http://localhost:3000`), les identifiants d'un administrateur du Central, le nom et le code du nœud (ex. `POS-01`).
   - Le Central génère une clé API (`ml_sec_*`) et un jeton JWT dédiés via `POST /api/base/local-servers/pair`.
4. **Étape 2 — Administrateur Local & Base SQLite** :
   - Créer le compte administrateur local. L'endpoint `POST /api/base/install/local/finish` génère `storage/melodi_local.db`, enregistre `server_mode = local` et la configuration d'appairage.
5. **Étape 3 — Redémarrage** :
   - Le serveur redémarre automatiquement sous `scripts/start.py` / Docker (ou manuellement si lancé via `python3 main.py`) : l'interface interroge `/api/base/ping` puis redirige vers `/admin`.
   - La barre supérieure affiche le badge `Serveur Local (POS)` et le statut de synchronisation temps réel (`GET /api/admin/base/local/sync/status`, déclenchement manuel via `POST /api/admin/base/local/sync/trigger`).

---

## 3. Distribution de Modules : Serveur Central → Serveur Local

Les modules de type `local` ou `universal` présents dans `modules/` sur le Serveur Central sont automatiquement exposés aux nœuds locaux appairés :
- **Côté Central** (`LocalServersAPIController`) :
  - `GET /api/base/local-servers/modules` : liste les modules éligibles (authentifié par `X-Local-Server-Key`).
  - `GET /api/base/local-servers/modules/<module_name>/download` : génère et télécharge l'archive `.zip` du module.
- **Côté Local** (`SyncClientService` & SPA Modules `#/install`) :
  - L'onglet par défaut **`🏢 Modules du Serveur Central`** interroge `GET /api/admin/base/local/modules`.
  - Un clic sur **Installer depuis le Central** appelle `POST /api/admin/base/local/modules/install`, télécharge l'archive, résout les dépendances Python (`CentralVendorManager`) et exécute les migrations SQLite locales.

---

## 4. Cycle de Vie des Modules (`v1 → v2`) & Migrations de Base de Données

Le gestionnaire [`Migration`](../core/db/migration.py) assure des migrations incrémentales, ordonnées par dépendances et transactionnelles pour chaque module.

### 4.1 Structure du dossier `migrations/`
```text
modules/<mon_module>/
├── infos.json
├── module.py
└── migrations/
    ├── v1_init.sql         # Script SQL initial (version 1)
    ├── v1_data.json        # Placeholders optionnels {+cle+}
    ├── v2_add_note.py      # Script Python optionnel exécuté AVANT v2_add_note.sql
    └── v2_add_note.sql     # Script SQL de mise à jour (version 2)
```

### 4.2 Fonctionnement lors de l'installation et de la mise à jour
1. **Table de suivi `{PREFIX_TABLE}schema_migrations`** : créée automatiquement si absente, elle enregistre `(module_name, current_version, last_update)`.
2. **Tri topologique (`_sort_modules_topologically`)** : les modules sont triés selon leurs dépendances `"depends"` dans `infos.json` (format liste `["base", "mod_a>=1.0.0"]` ou dictionnaire `{"modules": [...]}`).
3. **Exécution ordonnée et idempotente** : seuls les scripts dont la version numérique (`v1`, `v2`, `001`, etc.) est strictement supérieure à `current_version` sont exécutés.
4. **Script compagnon Python (`.py`)** : s'il existe, `await migrate(options)` est exécuté dans la **même session transactionnelle** (`await options["migration"].execute_safe_query(...)`). S'il retourne `False` ou lève une exception, la transaction est annulée (`rollback()`), le module est désactivé (`off_module`), et la version en base reste inchangée.
5. **Compatibilité PostgreSQL & SQLite** : en mode SQLite, les scripts `.sql` multi-instructions sont découpés automatiquement par `;`.
6. **Désinstallation** : `ModuleService.remove_module()` supprime l'entrée du module dans `ml_schema_migrations`.

---

## 5. Gestion des Dépendances (Modules & Python)

- **Dépendances inter-modules (`depends`)** :
  - `ModuleManager.check_module_readiness(module_name)` vérifie l'état (`ready`, `missing`, `inactive`, `incompatible`) et bloque l'activation d'un module tant que ses dépendances requises ne sont pas actives.
  - La désactivation d'un module enfant (`off_module`) ne désactive jamais ses dépendances parentes ; en revanche, un module parent ne peut pas être désactivé tant qu'un module dépendant reste actif.
- **Dépendances Python (`depends_python`)** :
  - Résolues automatiquement lors de l'installation ou de la mise à jour (`v1 → v2`) via `CentralVendorManager` (mutualisation dans `/vendor/`, isolation sur conflit dans `/vendor/isolated/<module>/`, supervision dans `#/vendor`).

---

## 6. Système de Backup Complet & Rollback (`#/backups`)

Le service [`BackupService`](../base/services/backup_service.py) (exposé via `/api/base/backups/*` et l'interface `/admin/base/modules#/backups`) gère trois types de sauvegardes avec vérification d'intégrité **SHA-256**, épinglage (`pinned`) et rétention automatique :

1. **Sauvegarde de Module (`target_type: "module"`)** : archive ZIP du dossier `modules/<nom>/`, avec option `+ BDD`.
2. **Sauvegarde Complète du Core (`target_type: "core"`)** :
   - Archive l'ensemble du Core : dossiers `core/`, `base/`, `scripts/` ainsi que les fichiers racines utiles (`main.py`, `requirements.txt`, `Dockerfile`, `docker-compose.yml`, `*.sh`, `*.ps1`, etc.), en excluant les répertoires runtime/indésirables (`storage/`, `config/`, `modules/`, `vendor/`, `venv/`, `node_modules/`, `.git/`, `__pycache__/`).
   - La version est lue depuis `base/infos.json`.
3. **Sauvegarde de Base de Données (`target_type: "database"`)** :
   - **Serveur Central (PostgreSQL)** : export compressé `.sql.gz` via `pg_dump` et restauration via `psql`.
   - **Serveur Local (SQLite)** : snapshot à chaud compressé `.db.gz` via l'API `sqlite3.Connection.backup()` et restauration atomique du fichier `.db`.
4. **Restauration sécurisée** : avant toute restauration (`POST /api/base/backups/<id>/restore`), une sauvegarde de sécurité automatique de l'état courant est créée pour permettre un retour avant/arrière (*rollback / roll-forward*).

---

## 7. Mise à Jour du Core MELODI (`/admin/base/update`)

La mise à jour du Core s'effectue soit depuis le Hub (`POST /api/base/hub/update-remote-core`), soit par téléversement d'une archive ZIP (`POST /api/base/update-core`) via `ModuleService.extract_and_update_core_zip()` :
- Vérification de l'empreinte SHA-256 (si fournie) et contrôle de version (`new_version > current_version`, ou `allow_upgrade=true`).
- Création d'une sauvegarde complète préalable via `BackupService.create_core_backup()`.
- Remplacement de `core/`, `base/`, `scripts/` et des fichiers racines **sans jamais altérer** `modules/`, `config/`, `storage/` ou `vendor/`.
- Réinstallation automatique des dépendances si le hash de `requirements.txt` a changé.
- **Conteneur Docker** : la mise à jour du Core in-place est bloquée (`HTTP 403`) sous Docker ; utiliser MELODI Launcher pour mettre à jour l'image.

---

## 8. Tests Automatisés de Référence

Pour valider l'ensemble de ces mécanismes en intégration continue :

```bash
venv/bin/pytest \
  tests/test_e2e_central_install_and_migrations.py \
  tests/test_e2e_local_mode_and_core_update.py \
  tests/test_install_service_3steps.py \
  tests/test_server_mode_and_launchers.py \
  tests/test_local_server_api_integration.py \
  tests/test_update_system_e2e.py \
  tests/test_backup_and_server_status.py \
  -v
```

---

## 9. Modes de Déploiement & Scalabilité à 4 Niveaux (`#/deployment`)

MELODI ERP intègre un moteur de profils de déploiement ([`core/deployment/profiles.py`](../core/deployment/profiles.py)) qui garantit un socle minimal d'infrastructure pour chaque palier de montée en charge.

### 9.1 Matrice des 4 niveaux

| Niveau (`MELODI_DEPLOYMENT_PROFILE`) | Workers / Instances | Base de données | Cache | Stockage fichiers | Secrets | Tâches async | Redémarrages |
|---|---|---|---|---|---|---|---|
| **1. `basic`** (Basique) | `>= 1` | SQLite ou PostgreSQL | Mémoire, Fichier ou Redis | Local ou module externe | Disque ou ENV | `internal` ou externe | Locaux (`scripts/start.py`) |
| **2. `basic_plus`** (Basique Plus) | `>= 2` | **PostgreSQL obligatoire** | **Distribué obligatoire** (Redis) | Local autorisé | Disque partagé ou ENV (ENV recommandé) | `internal` ou externe | Locaux (`scripts/start.py`) |
| **3. `advanced`** (Avancé) | `>= 2` / nœud (multi-nœuds) | **PostgreSQL obligatoire** | **Distribué obligatoire** (Redis) | **Local interdit** (module de stockage externe requis) | **ENV obligatoire** (`MELODI_SECRET_KEY`, `MELODI_JWT_SECRET_KEY`) | `taskiq` recommandé | **Synchronisés** : Superviseur externe OU **Redis Pub/Sub natif** (`melodi:cluster:restart`) |
| **4. `ultimate`** (Ultime / Cluster) | `>= 2` réplicas | **PostgreSQL obligatoire** | **Distribué obligatoire** (Redis) | **Local interdit** (module de stockage externe requis) | **ENV obligatoire** | **Broker externe obligatoire** (`taskiq` / custom) | **Orchestrateur cluster** (runtime immuable, pas de ZIP/`pip install` à chaud) |

> **Séparation modulaire du stockage** : le module système `base` ne contient aucun code spécifique S3 ou GCS. Pour les modes `advanced` et `ultimate`, un module externe dédié doit être installé et enregistré dans `StorageServiceRegistry`.

### 9.2 Garde-fous de démarrage, variables d'environnement et probes

- **Refus de démarrage strict en production (`MELODI_ENV=prod`)** : si la configuration ne respecte pas le profil actif, `Application.build()` refuse de démarrer en affichant le diagnostic complet. En cas d'urgence uniquement, définir `MELODI_SKIP_PROFILE_CHECK=1`.
- **Variables d'environnement clés** :
  - `MELODI_DEPLOYMENT_PROFILE` : `basic` | `basic_plus` | `advanced` | `ultimate` (verrouille le profil côté UI si défini).
  - `MELODI_RESTART_SYNC_MODE` : `redis_pubsub` | `supervisor` (en mode `advanced`).
  - `MELODI_WORKERS` : nombre de workers Hypercorn (défaut `1` en `basic`, `2` dès `basic_plus`).
  - `MELODI_HYPERCORN_BACKLOG` : taille du backlog TCP Hypercorn (défaut `2048`).
  - `MELODI_HYPERCORN_KEEP_ALIVE` : durée HTTP keep-alive en secondes (défaut `15`).
  - `MELODI_DISABLE_UVLOOP` : `1` pour forcer la boucle `asyncio` standard au lieu de `uvloop` (Linux/macOS ; `uvloop` est activé automatiquement en production lorsqu'il est installé).
  - `MELODI_DISABLE_ORJSON` : `1` pour revenir au sérialiseur `json` standard au lieu du provider `orjson` (Rust).
  - `MELODI_SECRET_KEY` & `MELODI_JWT_SECRET_KEY` : clés partagées obligatoires en `advanced` et `ultimate`.
  - `MELODI_DB_POOL_SIZE`, `MELODI_DB_MAX_OVERFLOW`, `MELODI_DB_POOL_RECYCLE`, `MELODI_DB_COMMAND_TIMEOUT` : tuning du pool `asyncpg` (`pool_pre_ping=True` activé par défaut).
- **Probes de santé (Load Balancer / Kubernetes)** :
  - `GET /healthz` : liveness probe légère (`200 OK`).
  - `GET /readyz` : readiness probe vérifiant PostgreSQL (`SELECT 1`) et Redis (si requis par le profil), protégée par un micro-cache de 2 secondes (`200 OK` / `503 Service Unavailable`).
- **Interface d'administration & API** :
  - UI : `/admin/settings#/deployment` (diagnostic temps réel et liens de remédiation).
  - API : `GET /api/base/settings/deployment-profile`, `POST /api/base/settings/deployment-profile/validate`, `POST /api/base/settings/deployment-profile` (`HTTP 422` si non conforme, `HTTP 409` si verrouillé par ENV).

### 9.3 Plan de test interactif & benchmark

```bash
# Menu interactif complet (profils, API, non-régression, frontend, live, benchmark HTTP)
python3 run.py --s test_suite

# Exécution automatisée complète + génération des rapports HTML & Markdown dans storage/test_reports/
python3 run.py --s test_suite --all

# Tests live + benchmark de charge sur une instance active
python3 run.py --s test_suite --suite live,load --url http://127.0.0.1:5000 --requests 200 --concurrency 20
```

---

## 10. Mode Hébergeur Mutualisé (`hosting.json`)

Pour les **hébergeurs mutualisés** (cPanel, Plesk, CloudLinux/Passenger, Docker multi-clients, PaaS) qui déploient MELODI ERP pour leurs clients tout en gardant le contrôle exclusif du scaling et des ressources, MELODI intègre une couche dédiée : [`core/deployment/hosting.py`](../core/deployment/hosting.py).

### 10.1 Activation & Résolution (Fail-Closed)

MELODI recherche automatiquement la politique hébergeur au démarrage dans l'ordre suivant :
1. Variable d'environnement `MELODI_HOSTING_CONFIG` (recommandé en production, ex. `/etc/melodi/tenants/client_42.json` en lecture seule).
2. `<racine>/hosting.json` (à côté de `main.py`, hors de `config/`).
3. `<racine>/hosting.config` (alias).

- **Comportement fail-closed** :
  - Si un fichier existe mais contient du JSON invalide ou est vide, MELODI **refuse de démarrer** (`HostingConfigError`).
  - Si `MELODI_HOSTING_REQUIRED=1` est défini dans l'environnement et que le fichier a été supprimé ou mis à `"enabled": false`, MELODI **refuse de démarrer**.
  - Une fois chargée au démarrage, la politique est **gelée en mémoire** (`@dataclass(frozen=True)`, `MappingProxyType` + sceau HMAC-SHA256 sur clé aléatoire de boot). Toute tentative de falsification en mémoire bascule immédiatement tous les verrous en **fail-closed**.

### 10.2 Exemple de fichier `hosting.json` (voir [`hosting.example.json`](../hosting.example.json))

```json
{
  "enabled": true,
  "provider": {
    "name": "MonHebergeur Cloud",
    "support_url": "https://support.monhebergeur.com",
    "message": "La mise à l'échelle et l'infrastructure de cette instance sont gérées par votre hébergeur."
  },
  "ui_mode": "readonly",
  "strict_fs_check": false,
  "enforce": {
    "deployment_profile": "basic",
    "max_workers": 1,
    "db_pool_size": 3,
    "db_max_overflow": 2,
    "restart_sync_mode": "local",
    "restart_trigger_file": ""
  },
  "locks": {
    "deployment_profile": true,
    "workers": true,
    "cache": true,
    "storage": true,
    "tasks": true,
    "database": true,
    "core_update": true,
    "restart": false,
    "module_upload": false,
    "vendor_install": false,
    "backups": false
  }
}
```

- **Par défaut** (même avec un fichier minimal `{"enabled": true}`) : seules les opérations de **scaling & infrastructure** (`deployment_profile`, `workers`, `cache`, `storage`, `tasks`, `database`, `core_update`) sont verrouillées (`HTTP 403` + `code: "HOSTING_LOCKED"` côté API, boutons désactivés ou masqués côté UI selon `ui_mode: "readonly" | "hidden"`).
- **Modularité préservée** : `modules/`, `vendor/`, `restart` et `backups` restent libres par défaut pour que le client puisse installer des modules et leurs dépendances dans la limite du quota disque de son forfait (verrouillables à la carte ou via `"lock_all": true`).
- **Support Phusion Passenger / cPanel** : définir `"restart_trigger_file": "tmp/restart.txt"` dans `enforce` pour que `schedule_restart()` touche ce fichier au lieu de tuer le processus.

### 10.3 Durcissement OS recommandé (`scripts/harden_hosting.sh`)

Pour empêcher tout module tiers de modifier le Core ou `hosting.json`, l'hébergeur applique la séparation **Lecture Seule (RO) / Lecture-Écriture (RW)** au niveau OS :

```bash
sudo ./scripts/harden_hosting.sh /var/www/client1 melodi melodi
```

- **RO (`root:melodi`)** : racine, `core/`, `base/`, `scripts/`, `main.py`, `hosting.json`.
- **RW (`melodi:melodi`)** : `storage/`, `config/`, `modules/`, `vendor/`.
- Définir `MELODI_HOSTING_REQUIRED=1` et `PYTHONDONTWRITEBYTECODE=1` dans le service systemd / Docker / Passenger.
- Option `"strict_fs_check": true` : refuse de démarrer si `hosting.json`, `core/`, `base/` ou `main.py` sont encore modifiables par le processus MELODI.

### 10.4 Limites Système & Base de Données (Responsabilité Hébergeur)

Le Mode Hébergeur verrouille le scaling **côté applicatif (UI & API)**. Pour isoler complètement chaque client contre tout abus matériel ou exécution de sous-processus (`fork`/`subprocess`) depuis un module tiers, l'hébergeur applique les limites standards au niveau infrastructure :

| Ressource | Mécanisme côté hébergeur | Exemple |
|---|---|---|
| **Processus / threads** | systemd `TasksMax`, Docker `--pids-limit`, CloudLinux LVE `NPROC` | `--pids-limit=64` |
| **RAM & CPU** | cgroups v2 (`MemoryMax`, `CPUQuota`), Docker `--memory`/`--cpus`, LVE | `--memory=512m --cpus=1` |
| **Espace disque (`modules/`, `vendor/`, `storage/`)** | Quota disque filesystem / taille de volume client | Quota du forfait client |
| **Connexions PostgreSQL** | Rôle SQL dédié par client | `ALTER ROLE client_42 CONNECTION LIMIT 5;` |
| **Modules tiers non vérifiés** | Option `"module_upload": true` dans `hosting.json` | Bloque les `.zip` arbitraires (Hub officiel uniquement) |

### 10.5 API & Tests dédiés

- `GET /api/base/settings/hosting` : expose la politique publique (`enabled`, `ui_mode`, `provider`, `locks`, `enforce`).
- Suite de tests unitaires & sécurité anti-contournement :
  ```bash
  venv/bin/python -m unittest tests/test_hosting_mode.py -v
  ```
