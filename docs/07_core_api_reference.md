# 📖 Chapitre 7 : Référence Complète de l'API Core

> **Objectif d'apprentissage :** Disposer d'un dictionnaire technique exhaustif des classes, gestionnaires, fonctions et interfaces du noyau de MELODI ERP (`core/`). Pour chaque composant : son rôle architectural, ses signatures précises, ses paramètres et un exemple d'utilisation fonctionnel.

---

## Sommaire de l'API Reference

1. [Application (`core.application.Application`)](#1-coreapplicationapplication)
2. [Module & ApplicationModule (`core.module.ApplicationModule`)](#2-coremoduleapplicationmodule)
3. [Système de Routing (`core.routing`)](#3-système-de-routing-corerouting)
4. [Couche Base de Données (`core.db` & `core.orm`)](#4-couche-base-de-données-coredb--coreorm)
5. [Bus d'Actions & Hooks (`core.utils.hook_manager`, `action_manager`)](#5-bus-dactions--hooks-coreutilshook_manager-action_manager)
6. [Registre de Composants & Widgets (`core.component.Registry`)](#6-registre-de-composants--widgets-corecomponentregistry)
7. [Stockage de Fichiers (`core.file_management.Storage`)](#7-stockage-de-fichiers-corefile_managementstorage)
8. [Gestionnaire de Tâches Asynchrones (`core.tasks.TaskManager`)](#8-gestionnaire-de-tâches-asynchrones-coretaskstaskmanager)
9. [Service de Messagerie Courriel (`core.mail.MailService`)](#9-service-de-messagerie-courriel-coremailmailservice)
10. [Moteur d'Internationalisation (`core.utils.translation`)](#10-moteur-dinternationalisation-coreutilstranslation)
11. [PageBuilder (`core.page_builder`)](#11-pagebuilder-corepage_builder)
12. [Gestionnaire Vendor & Dépendances (`core.module.vendor_manager.CentralVendorManager`)](#12-gestionnaire-vendor--dépendances-coremodulevendor_managercentralvendormanager)

---

## 1. `core.application.Application`

### Rôle Architectural
L'orchestrateur central de l'application (singleton système). Il détient l'ensemble des instances des routeurs, de la base de données, des gestionnaires de cycle de vie et des services techniques.

### Attributs Majeurs
| Attribut | Type | Description |
| :--- | :--- | :--- |
| `app.db` | `DataBase` | Instance du gestionnaire de base de données PostgreSQL. |
| `app.config` | `Config` | Configuration runtime et environnement (.env). |
| `app.admin_router` | `AdminRouter` | Routeur des interfaces d'administration web. |
| `app.api_router` | `Router` | Routeur des endpoints API REST publics / applicatifs. |
| `app.api_admin_router` | `AdminRouter` | Routeur des APIs administratives protégées. |
| `app.hook_manager` | `HookManager` | Bus d'événements et hooks de cycle de vie. |
| `app.module_manager` | `ModuleManager` | Gestionnaire de découverte et chargement des modules. |
| `app.task_manager` | `TaskManager` | Gestionnaire d'exécution des tâches en arrière-plan. |
| `app.storage` | `Storage` | Couche d'abstraction de stockage de fichiers. |
| `app.mail_service` | `MailService` | Service d'expédition de courriels multi-fournisseurs. |

### Méthodes Clés
- `app.init()` : Initialise les sous-systèmes techniques.
- `app.server.before_serving(coroutine)` : Enregistre une fonction asynchrone à exécuter avant le démarrage de l'écoute réseau.
- `app.restart()` : Déclenche l'arrêt gracieux et le redémarrage du processus applicatif.

### Exemple d'utilisation
```python
from core.application import Application

app = Application()
print(f"Environnement actif : {app.env}")
print(f"Base de données connectée : {app.db is not None}")
```

---

## 2. `core.module.ApplicationModule`

### Rôle Architectural
Classe mère abstraite dont doit hériter tout module applicatif de MELODI ERP. Elle fournit l'intégration au cycle de vie, la gestion des traductions, l'accès aux routeurs et la déclaration des permissions.

### Méthodes Clés
- `t(key: str, default: str | None = None, context: dict | None = None, lang: str | None = None, filename: str | None = None, module: str | None = None) -> str`
  Traduit une clé linguistique avec interpolation sécurisée des balises `[variable]`.
- `_get_permissions() -> list[Permission]`
  Méthode à surcharger pour déclarer la liste des permissions exposées par le module.
- `run_dev_migrations()`
  Méthode asynchrone exécutée lors de `before_serving` pour créer les tables ou appliquer des modifications de schéma de développement.
- `register_routes()`
  Méthode asynchrone pour enregistrer les routes web et API.
- `register_navigation()`
  Méthode pour ajouter des entrées dans le menu d'administration.
- `integration_with_module(module_name: str, func: Callable, constraints: str | None = None)`
  Exécute conditionnellement une routine d'intégration uniquement si un module cible est installé et actif.

### Classes Complémentaires
- **`Permission(module: Module, permission_name: str, description: str | None = None)`** :
  Encapsule un droit d'accès sous l'identifiant `nom_module.nom_permission`.
- **`ContactCategory(module: Module, slug: str, name: str, icon: str | None, color: str | None)`** :
  Déclare une catégorie d'acteur dans le répertoire universel des contacts.

### Exemple d'utilisation
```python
from core.module import ApplicationModule, Permission

class InvoicingModule(ApplicationModule):
    def _get_permissions(self):
        return [
            Permission(self, "invoices:read", "Consulter les factures"),
            Permission(self, "invoices:create", "Émettre une nouvelle facture")
        ]

    async def run_dev_migrations(self):
        from modules.invoicing.models import InvoiceModel
        await self.app.db.create_all([InvoiceModel])
```

---

## 3. Système de Routing (`core.routing`)

### 3.1 `Router` & `AdminRouter`
Gère la table des routes HTTP, les méthodes autorisées et l'assignation des middlewares.

#### Méthodes Clés
- `add_route(path: str, handler: Callable, methods: list[str] = ["GET"], name: str | None = None)`
  Enregistre un point de terminaison HTTP.
- `use(middleware: Callable)`
  Assigne un middleware s'exécutant avant le handler de route.

```python
# Exemple dans module.py
self.admin_router.add_route("/fleet/dashboard", FleetWebController.index, methods=["GET"])
self.api_router.add_route("/fleet/vehicles", FleetAPIController.get_vehicles, methods=["GET"])
```

### 3.2 `Request`
Encapsule la requête HTTP entrante.

| Propriété / Méthode | Type | Description |
| :--- | :--- | :--- |
| `request.args` | `dict` | Paramètres de requête de l'URL (`?key=value`). |
| `request.form` | `dict` | Données de formulaire soumis en POST/PUT. |
| `await request.json()` | `coroutine -> dict` | Corps de requête JSON parsé. |
| `request.session` | `dict` | Données de session sécurisée de l'utilisateur. |
| `request.user` | `Any` | Entité utilisateur connectée (ou `None`). |
| `request.app` | `Application` | Référence directe vers le singleton `Application`. |

### 3.3 `Response`
Génère la réponse HTTP transmise au client.

#### Méthodes Clés
- `await response.render_page(page: Page, context: dict | None = None) -> str` : Compile et renvoie une vue HTML complète avec layout et Design System.
- `response.json(data: dict | list, status: int = 200) -> Response` : Renvoie une réponse JSON sérialisée.
- `response.redirect(url: str, status: int = 302) -> Response` : Effectue une redirection HTTP.

---

## 4. Couche Base de Données (`core.db` & `core.orm`)

### 4.1 `core.db.DataBase`
Gestionnaire de connexion asynchrone à PostgreSQL via SQLAlchemy et `asyncpg`.

#### Méthodes Clés
- `get_session() -> AsyncSession` (Context Manager Asynchrone) :
  Ouvre une transaction asynchrone sécurisée.
- `await create_all(models: list)` :
  Crée de manière idempotente les tables PostgreSQL associées aux modèles listés.
- `await execute(query)` :
  Exécute une requête SQL brute ou une expression SQLAlchemy.

```python
async with app.db.get_session() as session:
    result = await session.execute(select(VehicleModel).where(VehicleModel.id == 1))
    vehicle = result.scalar_one_or_none()
```

### 4.2 `core.prefix_table.get_prefix_table` & `BaseModuleTables`
Garantit l'étanchéité des tables SQL par préfixage automatique.

```python
from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

PREFIX = get_prefix_table("crm") # "crm_"

class CRMTables(BaseModuleTables):
    LEADS = f"{PREFIX}leads"
```

---

## 5. Bus d'Actions & Hooks (`core.utils.hook_manager`, `action_manager`)

### 5.1 `HookManager`
Bus d'événements découplé pour la synchronisation asynchrone de cycle de vie.

#### Méthodes Clés
- `register(hook_name: str, callback: Callable)` : Enregistre une fonction écouteur sur un événement.
- `await trigger(hook_name: str, *args, **kwargs)` : Déclenche l'événement et invoque séquentiellement tous les abonnés enregistrés.

```python
# Émission
await app.hook_manager.trigger("base.contact.before_delete", contact)

# Écoute
app.hook_manager.register("base.contact.before_delete", verifier_usage_contact)
```

### 5.2 `FilterManager`
Transformateur de flux permettant aux modules de modifier une valeur en temps réel.

#### Méthodes Clés
- `register_filter(name: str, callback: Callable)`
- `await apply_filter(name: str, initial_value: Any, *args, **kwargs) -> Any`

---

## 6. Registre de Composants & Widgets (`core.component.Registry`)

Permet d'injecter des blocs dynamiques (ex: graphiques, résumés financiers) sur des dashboards partagés.

#### Méthodes Clés
- `register(widget: Any, location: str = "dashboard")` : Enregistre un composant widget à un emplacement défini.
- `get_components(location: str) -> list` : Récupère la liste des widgets actifs pour un emplacement.

---

## 7. Stockage de Fichiers (`core.file_management.Storage`)

Couche d'abstraction pour la manipulation des fichiers numériques de l'ERP.

#### Méthodes Clés
- `await upload(file_data: bytes | BinaryIO, path: str) -> str` : Enregistre un fichier vers l'espace de stockage actif.
- `get_url(path: str) -> str` : Génère l'URL d'accès ou de téléchargement du fichier.
- `await delete(path: str) -> bool` : Supprime le fichier spécifié.
- `await exists(path: str) -> bool` : Vérifie l'existence du fichier.

---

## 8. Gestionnaire de Tâches Asynchrones (`core.tasks.TaskManager`)

Exécution déportée de routines longues hors du cycle de requête HTTP.

#### Méthodes Clés
- `await run_task(task_func: Callable, *args, **kwargs) -> str` :
  Lance la tâche en arrière-plan et renvoie immédiatement son identifiant unique (`task_id`).
- `get_status(task_id: str) -> dict` :
  Consulte l'avancement d'une tâche (`running`, `completed`, `failed`).

---

## 9. Service de Messagerie Courriel (`core.mail.MailService`)

Expédition asynchrone de courriels transactionnels avec pièces jointes.

#### Méthodes Clés
- `await send_message(message: Message) -> bool` : Transmet le message au fournisseur actif configuré dans Base.

#### Classes Associées :
- `Message(to: list[str], subject: str, body: str, html: str | None, attachments: list[Attachment])`
- `Attachment.from_path(path: str, filename: str)`

---

## 10. Moteur d'Internationalisation (`core.utils.translation`)

### Méthodes et Fonctions Clés
- `interpolate(text: str, context: dict | None = None) -> str` :
  Remplace les balises de variables `[variable]` par leur valeur textuelle respective.
- `t(key: str, default: str | None = None, context: dict | None = None, lang: str | None = None, filename: str | None = None, module: str | None = None) -> str` :
  Recherche la clé dans le dictionnaire de langue actif et applique l'interpolation contextuelle.
- `_(key: str, default: str | None = None, context: dict | None = None) -> str` :
  Alias rapide de `t()`.

```python
from core.utils.translation import t

message = t(
    "order_confirmation",
    default="Merci [client], votre commande [order_id] est confirmée.",
    context={"client": "Alice", "order_id": "CMD-2026-09"}
)
```

---

## 11. PageBuilder (`core.page_builder`)

Moteur déclaratif d'assemblage d'interface utilisateur côté serveur.

### `Page(title: str, layout: str = "admin")`
#### Méthodes Clés
- `add_component(component: Any)` : Ajoute un bloc visuel (en-tête, carte, formulaire, tableau) dans l'arbre de rendu de la page.
- `set_title(title: str)` : Définit le titre de la page affiché dans le navigateur et le fil d'Ariane.

---

## 12. Gestionnaire Vendor & Dépendances (`core.module.vendor_manager.CentralVendorManager`)

Gestionnaire centralisé des paquets Python externes déclarés par les modules dans `infos.json` sous `"depends_python"`.

#### Méthodes Clés
- `init_environment()` : Active le répertoire `/vendor/` dans `sys.path` et enregistre le chargeur dynamique `ScopedVendorImporter` sur `sys.meta_path`.
- `install_module_dependencies(module_name: str, depends: list[str])` : Résout et installe les paquets soit dans le dossier partagé `/vendor/`, soit dans un isolat `/vendor/isolated/<module_name>/` en cas de conflit de version.
- `get_manifest()` : Retourne la cartographie complète des paquets installés, versions actives et modules consommateurs.

---

## 🏁 Félicitations !

Vous disposez désormais de l'intégralité du savoir architectural et technique pour maîtriser MELODI ERP et bâtir des modules robustes et élégants.

Pour revoir les principes ou naviguer entre les volumes :  
👉 **[Retour au Sommaire Général](README.md)**
