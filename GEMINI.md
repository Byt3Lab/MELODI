# MELODI ERP — Directives & Contexte pour Agent IA

Ce document constitue le guide de référence et les règles architecturales obligatoires pour tout agent IA travaillant sur le projet **MELODI ERP**.

---

## 1. Identité & Philosophie du Projet

**MELODI** est une plateforme ERP (Enterprise Resource Planning) moderne, hautement modulaire, extensible et entièrement développée en Python.

### Philosophie d'Architecture : Core-Module
- **Core (`core/`)** : Moteur de l'application (Routing, Gestionnaire de modules, ORM/DB, WebSockets, Storage, Événements/Hooks, Page Builder). **Règle absolue : Ne jamais modifier le Core sans instruction explicite du développeur.**
- **Base (`base/`)** : Module système par défaut (Authentification, Utilisateurs, Rôles/RBAC, Structure Organisationnelle/Agences, Paramètres, Gestionnaire de Médias, Installation).
- **Modules (`modules/`)** : Extensions métier hot-pluggables et indépendantes (`melodi_hub`, `melodi_retail`, `melodi_accounting`, `melodi_product`, `melodi_invoicing`, `melodi_treasury`, `melodi_wallet`, `suku`).

---

## 2. Stack Technique Réelle

- **Backend** : Python 3.10+ (Asynchronisme natif via `async`/`await`).
- **Framework Web** : [Quart](https://quart.palletsprojects.com/) (Framework ASGI compatible Flask).
- **Serveur ASGI** : Hypercorn (géré via `core/server/server.py`).
- **Base de Données** : PostgreSQL via le driver asynchrone `asyncpg` et SQLAlchemy 2.0 (Sessions asynchrones `AsyncSession`).
- **Moteur de Templates** : Jinja2 (`render_template` / `render_template_string`).
- **Frontend** : HTML5, Vanilla CSS / CSS Custom Properties, JavaScript ES6+, Bootstrap 5, Icônes SVG dynamiques (`/static_base_icons`).
- **Stockage Fichiers** : Système de stockage multi-backend via la façade `Storage` (Local, AWS S3, Google Cloud Storage, API distante).
- **Services Auxiliaires** : Sidecar Process (`core/melodi_sidecar`), Service WebSocket natif (`core/melodi_websocket`).

---

## 3. Déroulement du Boot et Cycle de Vie

```
main.py / dev.sh
    ↓
Application.init() [core/application.py]
    ↓
Vérification de la base de données & installation (app_is_installed)
    ↓
Chargement du module 'base'
    ↓
Chargement asynchrone des modules métier (ModuleManager.load_modules())
    ↓
Synchronisation RBAC & Démarrage des sous-services (Sidecar, WebSocket)
    ↓
Lancement du serveur Hypercorn
```

---

## 4. Principes Architecturales Majeurs

1. **Tout doit être Asynchrone** :
   - Tous les handlers de routes doivent être définis avec `async def`.
   - Les appels à la base de données (`await session.execute()`), les lectures/écritures de fichiers et les requêtes HTTP distantes (`httpx.AsyncClient`) doivent impérativement utiliser `await`.
   - **Interdiction formelle** d'utiliser des fonctions bloquantes synchrones comme `time.sleep()`. Utiliser `asyncio.sleep()`.

2. **Accès Base de Données & ORM** :
   - Pas de heavy ORM pour l'exécution directe des requêtes complexes.
   - Accès via `async with app.db.get_session() as session:` et requêtes `select(...)` de SQLAlchemy.
   - Les tables utilisent une convention de préfixe dynamique gérée par `PrefixTable` (`prefix_table.py`).
   - La création de nouvelles tables utilise `await app.db.create_all(Models)`.
   - La modification de colonnes d'une table existante s'effectue via des requêtes raw SQL `ALTER TABLE {table_name} ADD COLUMN IF NOT EXISTS ...`.

3. **Découplage Inter-Modules (Architecture Hook/Event)** :
   - Ne pas importer directement le code métier d'un module tiers.
   - Utiliser le système d'événements et de filtres (`HookManager`) :
     - **Événements** : `self.add_event_listener(...)` et `self.notify_event_listener(...)`.
     - **Filtres / Hooks** : `self.add_filter(...)` et `self.execute_filter(...)`.
     - **Actions** : `self.add_action(...)` et `self.execute_action(...)`.

4. **Gestion des Médias et Anti-N+1** :
   - Séparation stricte entre les métadonnées (`MediaModel` -> `media_id`, `filename`, `path_dir`) et le fichier physique géré par `Storage`.
   - Ne jamais faire de requêtes SQL unitaires dans des boucles de templates pour résoudre les URLs des médias.
   - Utiliser toujours le service **`MediaResolver`** (`base/services/media_resolver.py`) pour résoudre les URLs par lot en 1 seule requête SQL :
     ```python
     await MediaResolver.resolve(self.app, products, {"image_media_id": "image_url"})
     ```

5. **Gestion du Type de Distribution** :
   - La propriété `type_distribution` (`"central"` vs `"local"`) est définie au niveau des métadonnées des modules (`infos.json` / modèles).
   - Les modules configurés en `type_distribution == 'local'` ne peuvent pas être activés ni chargés sur une instance de distribution centrale/cloud.

---

## 5. Règles Impératives pour les Agents IA

1. **Inspecter avant de coder** : Toujours vérifier les modèles, services et helpers existants avant de créer de nouvelles fonctions.
2. **Respecter la hiérarchie MVC / Service Pattern** :
   - `models/` : Définition des entités SQLAlchemy.
   - `repositories/` : Requêtes SQL d'accès aux données.
   - `services/` : Logique métier et orchestration.
   - `controllers/` ou `routes/` : Handlers HTTP/API fins déléguant la logique aux services.
3. **Préserver la compatibilité de signature** : Si une signature de méthode de service est modifiée, rechercher et mettre à jour l'ensemble des appels dans le projet.
4. **Permissions & Sécurité RBAC** :
   - Les permissions suivent le format `nom_module.action` (ex: `base.users:read`, `melodi_retail.sales:create`).
   - Vérifier les autorisations ou l'état `is_sudo` de l'utilisateur via le payload de session.
5. **Esthétique UI & Composants** :
   - Conserver l'esthétique moderne, les dégradés subtils, le dark mode / glassmorphism et les icônes SVG.
   - Toujours donner aux boutons et éléments interactifs des IDs et classes uniques.
6. **Vérification systématique** :
   - Vérifier la syntaxe Python (`python3 -m py_compile ...`).
   - Redémarrer le serveur via `./restart.sh --port 3000 --env dev` ou `./dev.sh` et valider les endpoints via `curl` ou des tests.

---

## 6. Commandes du Projet

- **Lancer le serveur de développement** : `./dev.sh --port 3000` ou `./restart.sh --port 3000 --env dev`
- **Exécuter les tests** : `pytest` ou `python3 -m pytest tests/`
- **Installer les dépendances** : `pip install -r requirements.txt`
- **Fichiers de déploiement Docker** : `Dockerfile`, `docker-compose.yml`
