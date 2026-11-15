# MELODI Core — Directives Framework Engine (`core/`)

Le répertoire `core/` contient le moteur de l'application MELODI ERP. Il fournit les abstractions fondamentales pour le routing, le chargement des modules, l'accès à la base de données, la gestion des médias, la sécurité et la communication événementielle.

> [!CAUTION]
> **Règle d'or du Core** : Le code sous `core/` ne doit **jamais** être modifié lors du développement de fonctionnalités métier standard, sauf instruction explicite ou refactoring du framework validé.

---

## 1. Composants et Abstractions Principales

### `Application` (`core/application.py`)
- **Rôle** : Chef d'orchestre de l'application ERP. Il détient les instances globales : `config`, `db`, `module_manager`, `admin_router`, `api_router`, `public_router`, `hook_manager`, `storage`, `mail_service`, `task_manager`, `cache`, `component_registry` et orchestre l'environnement de dépendances via `CentralVendorManager`.
- **Méthodes clés** :
  - `build()` : Initialise et charge le module `base` puis l'ensemble des modules applicatifs.
  - `init_rbac_cache()` : Charge les rôles, permissions et agences dans `self.cache`.
  - `register_routers()` : Enregistre les dispatchers de routes auprès du serveur Web.

### `Module` et `ApplicationModule` (`core/module/`)
- **Rôle** : Classes de base dont héritent tous les modules du projet.
- **Règles d'utilisation** :
  - Chaque module métier doit hériter de `ApplicationModule` (ou `Module`).
  - Implémenter la méthode `async def load(self)` pour enregistrer les routes, permissions, hooks et navigations lors du démarrage.
  - Utiliser `self.router`, `self.admin_router`, `self.api_router`, `self.api_admin_router` pour déclarer les endpoints.

### `DataBase` (`core/db/database.py`)
- **Rôle** : Wrapper de connexion PostgreSQL asynchrone via `asyncpg` et `SQLAlchemy 2.0`.
- **Règles d'utilisation** :
  - Obtenir une session via `async with app.db.get_session() as session:`.
  - Utiliser `await session.execute(...)` pour exécuter les requêtes SQLAlchemy.
  - Utiliser `await app.db.create_all(Models)` pour créer de nouvelles tables ORM.
  - Pour les altérations de colonnes sur des tables existantes, exécuter un SQL brut : `await app.db.execute("ALTER TABLE ... ADD COLUMN IF NOT EXISTS ...", query_type="write")`.

### `BaseModel` & `Mapped` (`core/orm/model.py`)
- **Rôle** : Classe de base des entités ORM.
- **Convention** :
  - Utiliser la syntaxe déclarative SQLAlchemy 2.0 : `id: Mapped[str] = mapped_column(String(100), primary_key=True)`.
  - Toujours spécifier la propriété `__tablename__`.

### `Storage` (`core/file_management/storage.py`)
- **Rôle** : Façade multi-backend pour la gestion des fichiers (Local, AWS S3, Google Cloud Storage, Custom API).
- **Règles** :
  - Sauvegarde : `await app.storage.save(file, path_dir="uploads")`.
  - Obtenir l'URL publique : `app.storage.get_public_url(filename, path_dir)`.

### `HookManager` (`core/utils/hook_manager.py`)
- **Rôle** : Bus de communication découplé entre modules.
- **Support** :
  - **Événements** (`event_listener`) : Publication/Abonnement asynchrone non-bloquant.
  - **Filtres** (`filter`) : Modification/Transformation à la volée de payloads.
  - **Actions** (`action`) : Exécution à la demande d'actions transversales.

### `WebSocketManager` (`core/websocket/`)
- **Rôle** : Client HTTP et émetteur d'événements temps réel communiquant avec le service autonome externe `melodi_websocket`.
- **Utilisation** : Émission d'événements vers les clients connectés via `await app.websocket_manager.broadcast(event, data)` ou `send_to_user(...)`.

---

## 2. Erreurs Fréquentes à Éviter dans le Core

1. **Imports Bloquants & Fonctions Synchrones** :
   Ne jamais introduire d'appels réseau synchrones (`requests.get`) ou d'I/O bloquants dans le Core.
2. **RuntimeError: Not within a request context** :
   Dans les tâches d'arrière-plan ou handlers WebSocket, ne jamais essayer d'accéder directement à `request.args` ou `request.form` sans contexte de requête HTTP.
3. **Hardcoding de Tables SQL** :
   Toujours utiliser `PrefixTable` ou les constantes de configuration du module pour le nommage des tables SQL.
