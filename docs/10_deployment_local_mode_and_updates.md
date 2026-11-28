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
