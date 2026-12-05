# Communication Inter-Modules

> **Objectif :** Documenter les mécanismes de communication **réellement présents** dans `core/` et `base/`, expliquer comment les utiliser pour maintenir le découplage, et signaler les mécanismes encore absents ou incomplets.

---

## 1. Vue d'Ensemble des Mécanismes Réels

| Mécanisme | Emplacement dans le code | Statut | Nature |
| :--- | :--- | :--- | :--- |
| **`HookManager`** (`action`, `filter`, `event_listener`) | `core/utils/hook_manager.py` | **[Existant]** | Bus central en mémoire (actions 1-à-1, filtres en pipeline, événements fire-and-forget). |
| **`integration_with_module()`** | `core/module/module.py:128-142` | **[Existant]** | Garde d'intégration différée/conditionnelle selon installation, activation et version. |
| **`VirtualFKRegistry`** (`register_virtual_fk`) | `core/db/virtual_fk.py` | **[Existant]** | Simulation transactionnelle de `RESTRICT`, `SET_NULL`, `CASCADE` via Filter Hook `before_delete`. |
| **Registres duck-typés de `base/`** | `base/services/*_registry.py` | **[Existant]** | Registres techniques (`StorageServiceRegistry`, `EmailServiceRegistry`, `CacheServiceRegistry`, etc.). |
| **`EventBus` / `core_events`** | *(absent de `core/`)* | **[À développer]** | Plusieurs modules appellent `app.event_bus.publish(...)` sous garde `hasattr`, aujourd'hui **no-op**. |
| **`ServiceRegistry` formel / Contrats typés** | *(absent de `core/`)* | **[À développer]** | `core/service/service.py` ne contient que `Response` et `Service` minimaux ; pas de registre de contrats typés. |

---

## 2. `HookManager` (`core/utils/hook_manager.py`)

`Application.hook_manager` (`core/application.py:81`) compose **trois sous-gestionnaires** **[Existant]** :

### 2.1 `ActionManager` (`core/utils/action_manager.py`) — Request / Response 1-à-1
Permet à un module d'exposer une **capacité callable** asynchrone à la demande :
- **Enregistrement** : `self.add_action("create_invoice", handler)` (ou `app.hook_manager.action.register(module_name, action_name, func)`).
  - Exige une coroutine `async def` (`inspect.iscoroutinefunction`).
  - Un seul handler autorisé par `(module_name, action_name)` : un doublon lève `ValueError`.
- **Exécution** : `await self.execute_action("melodi_invoicing", "create_invoice", payload)` (ou `app.hook_manager.action.execute(...)`).
  - Lève `ValueError` si l'action n'existe pas.
  - **Usage recommandé** : appel synchrone/direct d'un service d'un autre module sans importer ses classes Python.

### 2.2 `FilterManager` (`core/utils/filter_manager.py`) — Pipeline séquentiel
Permet à plusieurs modules d'**inspecter, enrichir ou bloquer** un `payload` dans un pipeline séquentiel :
- **Enregistrement** : `self.add_filter(target_module, hook_name, async_func)` (ou via `integration_with_module`).
  - Exige `async def`.
  - **Attention** : aucune gestion de priorité dans `FilterManager` ; l'exécution suit strictement l'ordre d'enregistrement (FIFO). **[Existant]**
- **Exécution** : `payload = await self.execute_filter(module_name, hook_name, payload)`.
  - Chaque filtre reçoit le `payload` retourné par le précédent.
  - **Usage principal** : validation et intégrité transactionnelle (`before_delete` avec `session` SQLAlchemy partagée).

### 2.3 `EventListener` (`core/utils/event_listener.py`) — Événements asynchrones en mémoire
Permet à un module d'émettre une notification asynchrone vers 0..N abonnés :
- **Abonnement** : `self.add_event_listener(target_module, event_name, async_callback)`.
- **Émission** : `await self.notify_event_listener(event_name, data)` (ou `app.hook_manager.event_listener.notify(...)`).
- **Comportement réel** : lance chaque callback via `asyncio.create_task(callback(data))` (**fire-and-forget en mémoire**), suivi dans `background_tasks` et annulé à l'arrêt (`Application.cleanup()`). **[Existant]**
- **Limite importante** : contrairement à un `EventBus` persistant, ces événements **ne sont pas persistés en base**, ne participent pas aux transactions SQL et sont perdus si le serveur redémarre pendant l'exécution.

---

## 3. `integration_with_module()` (`core/module/module.py:128-142`)

Méthode fondamentale de `Module` pour brancher une intégration inter-modules **sans casser l'application si le module cible est absent ou inactif** **[Existant]** :

```python
async def integration_with_module(
    self,
    module_name: str,
    func: Callable,
    contraints: str | None = None,  # Note : orthographe réelle "contraints" dans le code
)
```

### Fonctionnement exact vérifié dans le code :
1. Vérifie `module_is_installed(module_name)` et `module_is_active(module_name)`.
2. Vérifie `check_compatibility_module_version(module_name, contraints)` (via `infos.json`).
3. Si valide :
   - Si `module_name` est **déjà chargé**, exécute `func` immédiatement.
   - Sinon, place `func` en file d'attente dans `ModuleManager.run_func_when_module_loaded_list[module_name]` (`core/module/module_manager.py:37-48`), qui est vidée dès que `module_name` termine son `load()` et son `add_module()`.

**[Convention actuelle]** : Tout abonnement (`add_filter`, `add_event_listener`, `register_virtual_fk`) ciblant un autre module doit être encapsulé dans `await self.integration_with_module(...)`.

---

## 4. `VirtualFKRegistry` & Intégrité Transactionnelle (`core/db/virtual_fk.py`)

Pour interdire les `FOREIGN KEY` SQL physiques entre modules tout en préservant l'intégrité référentielle **[Existant]** :

```python
await self.register_virtual_fk(
    target_module="melodi_contacts",
    hook_name="contact.before_delete",
    source_table="melodi_invoicing_invoices",
    source_column="contact_id",
    on_delete="RESTRICT",  # "RESTRICT" | "SET_NULL" | "CASCADE"
)
```

- Enregistre une `VirtualForeignKey` dans `app.virtual_fks`.
- Branche automatiquement un Filter Hook sur `(target_module, hook_name)` via `integration_with_module`.
- À l'exécution, le handler attend un `payload` contenant `"session"` (session SQLAlchemy active) et `"entity_id"` :
  - `RESTRICT` : exécute `SELECT 1 FROM <table> WHERE <col> = :entity_id LIMIT 1` ; si trouvé, positionne `payload["allowed"] = False` et `payload["reason"]`.
  - `SET_NULL` : exécute `UPDATE <table> SET <col> = NULL WHERE <col> = :entity_id` dans la même session.
  - `CASCADE` : exécute `DELETE FROM <table> WHERE <col> = :entity_id` dans la même session.

---

## 5. État Réel de l'`EventBus` et des Services Publics

### 5.1 Absence d'`EventBus` persistant (`core_events`) **[À développer]**
Bien que plusieurs modules (`base/controllers/api/users.py`, `melodi_branches`, `melodi_contacts`, `melodi_product`) appellent :
```python
if hasattr(module.app, "event_bus") and module.app.event_bus:
    await module.app.event_bus.publish(...)
```
**Vérification dans `core/`** : `Application` (`core/application.py`) n'initialise aucun `event_bus`, et aucune table `core_events` ni classe `EventBus` n'existe dans `core/`. Ces appels sont donc actuellement des **no-op**. En attendant l'implémentation d'un `EventBus` persistant avec retries, les événements actifs passent par `HookManager.event_listener` (ex. `melodi_payment`, `melodi_accounting`, `melodi_product`).

### 5.2 Absence de `ServiceRegistry` formel dans `core/` **[À développer]**
- `core/service/service.py` ne définit que `Response` et `Service`.
- `core/component/registry.py` (`Registry`) est dédié uniquement aux zones d'injection UI (`navigation`, `dashboard`, `statusbar`, `views`).
- `ModuleManager.get_modules_providing_service()` (`core/module/module_manager.py:666-709`) tente de découvrir les fournisseurs via `infos.json` (`services`/`provides`), attributs de module et `hook_manager.action.actions` — **bug détecté à la ligne 703** : `ActionManager` stocke `_actions`, pas `actions`.
- Les registres de services opérationnels (`StorageServiceRegistry`, `EmailServiceRegistry`, `CacheServiceRegistry`, etc.) résident dans `base/services/` et valident les providers par *duck typing*.

---

## 6. Règles Pratiques de Découplage

| Besoin | Mécanisme à utiliser | À proscrire |
| :--- | :--- | :--- |
| Appeler une opération d'un autre module | `await self.execute_action(module, action, payload)` | `from modules.autre.services import ...` |
| Valider/bloquer une suppression inter-module | `register_virtual_fk(...)` / `FilterManager` (`before_delete`) | `ForeignKey("autre_table.id")` |
| Réagir à un fait métier passé | `integration_with_module` + `add_event_listener` *(en attendant `EventBus`)* | Modifier le code du module émetteur |
| Exposer des données aux clients/mobiles | `APIRouter` (`/api/<module>/...`) | Accès direct aux modèles depuis l'extérieur |
