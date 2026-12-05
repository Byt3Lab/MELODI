# Cycle de Vie d'un Module

> **Objectif :** Décrire exactement comment `core/` découvre, charge, initialise, exécute, active, désactive et désinstalle un module.

---

## 1. Diagramme d'État du Cycle de Vie

```mermaid
stateDiagram-v2
    [*] --> Decouvert : Scan modules/<editeur>_<nom>
    Decouvert --> Active : on_module() / modules_on (DB)
    Active --> Charge : _load_module() + init() + load()
    Charge --> EnExecution : _run() (montage routeurs & static)
    EnExecution --> Desactive : off_module() + app.reload()
    Desactive --> Active : on_module() + app.reload()
    Desactive --> Desinstalle : ModuleService.remove_module()
    Active --> Desinstalle : ModuleService.remove_module()
```

---

## 2. Phases de Chargement au Démarrage (`Application.build`) **[Existant]**

Orchestré par `core/application.py:620-659` et `core/module/module_manager.py` :

1. **Chargement du socle `base`** :
   - `base_module.init(app=self, dirname="base")`
   - `self.module_manager.add_module(base_module, "base")`
   - `await base_module.load()`
2. **Découverte (`load_list_modules_installs`)** (`module_manager.py:97-110`) :
   - Scanne `modules/`, ignore `base` et les non-répertoires.
   - Filtre les noms selon la regex `^[a-z][a-z0-9]*_[a-z][a-z0-9_]*$` (`is_valid_module_name()`).
3. **Chargement des modules actifs (`load_modules` -> `_load_module`)** (`module_manager.py:158-299`) :
   - Vérifie `isOn(name)` (liste `modules_on` persistée en base) et `isInstall(name)`.
   - Résout les paquets Python via `vendor_manager.resolve_module_dependencies(..., auto_install=False)`.
   - Importe `modules.<name>.module` et récupère l'instance `mod.module` (héritant de `Module` / `ApplicationModule`).
   - Vérifie `type_distribution` via `check_module_distribution_compatibility()`.
   - Charge récursivement les dépendances `depends`.
   - Appelle `module_instance.init(app, dirname=name)` : crée les 4 routeurs (`router`, `admin_router`, `api_router`, `api_admin_router`), initialise `prefix_table` et `Translation`.
   - Appelle `module_instance.load()` (synchrone ou `async def` détecté via `inspect.iscoroutinefunction`).
   - Synchronise `permissions` et `roles` vers `base` via `hook_manager.action.execute("base", "sync_permissions" | "sync_roles", ...)`.
   - Enregistre le module dans `self.modules` et `self.modules_infos` (`add_module()`), puis exécute les callbacks en attente dans `run_func_when_module_loaded_list[name]` (`integration_with_module`).
4. **Exécution (`run_modules` -> `_run`)** (`module_manager.py:301-307`, `module.py:200-222`) :
   - Monte les 4 routeurs sous `url_prefix=self.dirname` sur `app.api_router`, `app.api_admin_router`, `app.admin_router`, `app.public_router`.
   - Monte le dossier `static/` du module.
5. **Migrations & Service (`before_serving`)** :
   - `Migration` exécute les migrations selon le tri topologique des dépendances.

---

## 3. Activation, Désactivation et Désinstallation **[Existant]**

### 3.1 Activation
- `ModuleManager.on_module(name)` ou `on_module_with_dependencies(name)` (`module_manager.py:318-359, 531-565`) :
  - Valide la présence de `module.py` et `infos.json`, la compatibilité `type_distribution` et les dépendances.
  - Ajoute `name` à `self.modules_on` et sauvegarde en base (`save_modules_on_db()`).
  - Le contrôleur admin (`base/controllers/api/modules.py:221-264`) appelle `request.app.reload()` pour charger routes et hooks.

### 3.2 Désactivation
- `ModuleManager.off_module(name)` (`module_manager.py:361-383`) :
  - Vérifie `get_depends_by(name)` : si un module actif et chargé dépend de `name`, la désactivation est refusée (retourne `None`).
  - Retire `name` de `self.modules_on`, sauvegarde en base et appelle `app.registry.unregister(name)`.
  - Le contrôleur admin (`base/controllers/api/modules.py:580-590`) appelle `request.app.reload()`.
  - **Limite actuelle** : pas de déchargement dynamique à chaud des hooks, `VirtualFKRegistry` ou `sys.modules` sans `app.reload()`. **[À développer]**

### 3.3 Désinstallation
- Implémentée dans `base/services/module_service.py:12-40` (`ModuleService.remove_module`) :
  - Supprime le dossier `modules/<module_name>` (`shutil.rmtree`).
  - Désenregistre les dépendances vendorisées (`vendor_manager.unregister_module`).
  - Supprime le suivi des migrations (`migration.remove_tracking_migration_for_module`).
  - **Limite actuelle** : `remove_module()` n'appelle pas `off_module()` au préalable et ne supprime pas les tables SQL du module. **[À développer]**
