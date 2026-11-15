# MELODI Base — Directives du Module Système (`base/`)

Le répertoire `/base` constitue le module système fondamental de MELODI. Il gère l'authentification, les utilisateurs, le contrôle d'accès basé sur les rôles (RBAC), la gestion des médias, la configuration système et l'installateur minimaliste de l'application.

> [!NOTE]
> Les domaines métiers spécifiques tels que les agences (`melodi_branches`), les contacts (`melodi_contacts`), les devises (`melodi_currency`), la fiscalité (`melodi_taxation`), la géographie (`melodi_geo`), les websockets (`melodi_ws`) et la supervision de processus (`melodi_pm`) ont été découplés dans des modules dédiés.

---

## 1. Composants et Modèles Principaux

### 1. Authentification & Utilisateurs (`base/services/user_service.py`, `base/models/user_model.py`)
- **`UserModel`** : Représente les utilisateurs du système (`user_id`, `username`, `email`, `is_sudo`, `is_active`, `password`).
- **Rôle Sudo (`is_sudo`)** : L'utilisateur super-administrateur créé lors de l'installation possède les droits d'accès totaux sur l'ensemble de l'ERP.

### 2. RBAC & Permissions (`base/models/role_model.py`, `base/models/permission_model.py`)
- **`RoleModel`**, **`PermissionModel`**, **`RolePermissionModel`**, **`UserRoleModel`**, **`RoleInheritanceModel`**.
- **Cache RBAC** : Initialisé par `app.init_rbac_cache()` et accessible via `app.cache.get("user_permissions")`.
- **Convention des permissions** : `domaine.ressource:action` (ex: `base.users:read`, `base.settings:write`).

### 3. Gestionnaire de Médias (Découplé dans `modules/melodi_media/`)
- La gestion complète de la médiathèque (indexation, métadonnées, uploads, résolveur Anti-N+1, UI SPA) a été extraite dans le module autonome **`melodi_media`** (`modules/melodi_media/`).
- Pour résoudre les URLs de médias en batch ou interagir avec la médiathèque, consommer le module `melodi_media` via ses hooks d'actions (`get_media_info`, `get_media_url`, `resolve_media_batch`) ou son service `MediaResolver` (`modules.melodi_media.services.media_resolver`).
  ```python
  from modules.melodi_media.services.media_resolver import MediaResolver

  # Exemple d'injection batch d'URLs publiques dans une liste de produits ou d'utilisateurs
  await MediaResolver.resolve(
      self.app,
      users_list,
      fields={"avatar_media_id": "avatar_url"}
  )
  ```
- **Règle** : Ne jamais exécuter de requêtes SQL unitaires dans les boucles de rendu HTML pour obtenir les URLs des fichiers.

### 4. Installateur & Configuration (`base/services/install_service.py`)
- Gère la séquence d'installation initiale épurée au strict nécessaire : initialisation de la base de données PostgreSQL, création des tables de base (`BaseModel`), création du compte super-administrateur, écriture des paramètres système essentiels (`org_name`, `lang`, `timezone`, `secret_key`), et verrouillage de l'installation (`install.lock`).

---

## 2. Directives de Développement dans `base/`

1. **Séparation des responsabilités** :
   - `base/controllers/web/` : Contrôleurs pour le rendu des pages HTML d'administration.
   - `base/controllers/api/` : Contrôleurs d'API JSON (`/api/admin/base/...`).
   - `base/services/` : Logique métier de gestion des utilisateurs, rôles et médias.
   - `base/repositories/` : Requêtes SQL asynchrones isolées (`UserRepository`, `RoleRepository`, `SettingRepository`, `SmtpRepository`).

2. **Accès au Payload Utilisateur** :
   Dans les contrôleurs, récupérer le payload de session de l'utilisateur connecté via :
   ```python
   user_raw = request.get_session("user_payload")
   user_payload = json.loads(user_raw) if user_raw else {}
   ```

3. **Mise à jour du Cache RBAC & Extension inter-modules** :
   - Après toute modification de rôle, de permission ou d'affectation d'utilisateur à un rôle, appeler impérativement `await request.module.app.init_rbac_cache()`.
   - **Hook actions d'extension exposées par `base`** :
     - `extend_permissions` : enregistrement de permissions avec codes `title_key` et `description_key`.
     - `extend_roles` : enregistrement de rôles avec codes `title_key`, `description_key` et permissions associées.
     - `extend_configuration` : action unifiée d'orchestration.
   - Les modules tiers doivent obligatoirement utiliser `await self.integration_with_module("base", self._integrate_with_base)` pour invoquer ces hook actions.
