# Guide de Création de Modules MELODI pour les Agents IA

Ce document est le guide de référence ultime destiné aux agents IA (et développeurs) pour la création de nouveaux modules métier dans l'ERP MELODI. Il s'inspire du fonctionnement du module `base` et respecte strictement l'architecture asynchrone et modulaire du projet.

---

## 1. Philosophie et Architecture

Dans MELODI, un **module** est une brique métier indépendante et enfichable (hot-pluggable). L'architecture impose un découplage fort :
- **AUCUNE DÉPENDANCE FORTE** : Un module ne doit jamais importer directement les modèles, contrôleurs ou services d'un autre module métier.
- **COMMUNICATION EXCLUSIVE PAR HOOKS** : Toute interaction entre modules (partage de données, exécution de tâches, modification à la volée) doit obligatoirement passer par le système de hooks (Actions, Filtres, Événements).
- **TOUT EST ASYNCHRONE** : Le moteur repose sur Quart et `asyncpg`. Toutes les opérations I/O (base de données, réseau, système de fichiers) doivent utiliser `async`/`await`.

---

## 2. Structure Standard d'un Module

Chaque nouveau module doit être créé dans le dossier `modules/<nom_du_module>/` et suivre cette arborescence stricte :

```text
modules/nom_du_module/
├── infos.json               # Métadonnées du module (version, nom, description)
├── config.py                # Configuration du module (préfixes de tables SQL)
├── module.py                # Point d'entrée principal (classe héritant de ApplicationModule)
├── controllers/             # Contrôleurs web et API
│   ├── web.py               # Routes d'administration et pages publiques
│   └── api.py               # Routes API (JSON)
├── models/                  # Modèles de base de données (SQLAlchemy Declarative)
│   └── models.py
├── repositories/            # (Optionnel) Couche d'accès aux données (Requêtes SQL/ORM complexes)
├── services/                # (Optionnel) Logique métier du module
├── static/                  # Fichiers statiques (CSS, JS, images) spécifiques au module
└── templates/               # Templates Jinja2 (HTML)
    └── nom_du_module/       # Dossier au nom du module pour éviter les collisions
```

### 2.1 Le fichier `infos.json`
Indispensable pour que le gestionnaire de modules reconnaisse votre module.
```json
{
    "version": "1.0",
    "name": "nom_du_module",
    "title": "Titre Lisible du Module",
    "description": "Description de ce que fait le module."
}
```

### 2.2 Le fichier `config.py` et le nommage des tables SQL
Pour éviter les collisions entre les tables de différents modules dans la base de données, les noms de tables doivent **toujours** être préfixés dynamiquement. Créez un fichier `config.py` en vous inspirant de la logique de `base/config.py` :

```python
from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "nom_du_module"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)

class MonModuleTables(BaseModuleTables):
    """Centralisation dynamique des tables SQL du module."""
    MA_TABLE = f"{PREFIX_TABLE}ma_table"
    UNE_AUTRE_TABLE = f"{PREFIX_TABLE}une_autre_table"
```
Vous utiliserez ensuite ces constantes dans vos modèles SQLAlchemy (ex: `__tablename__ = MonModuleTables.MA_TABLE`).

---

## 3. Le Point d'Entrée : `module.py`

Le fichier `module.py` doit définir une classe qui hérite de `ApplicationModule`. C'est ici que l'on déclare l'initialisation, les routes, la navigation et les hooks.

```python
from core.module import ApplicationModule, Permission
from core.routing import Router
from modules.mon_module.controllers.api import MonModuleAPIController
from modules.mon_module.controllers.web import MonModuleWebController

class MonModule(ApplicationModule):
    def _get_permissions(self):
        # Déclarer les permissions spécifiques au module
        return [
            Permission(self, "mon_module:read", "Consulter les données"),
            Permission(self, "mon_module:write", "Modifier les données")
        ]

    async def run_dev_migrations(self):
        """Création automatique des tables en mode développement."""
        from modules.mon_module.models.models import MaTableModele
        await self.app.db.create_all([MaTableModele])

    async def load(self):
        """Fonction d'initialisation appelée lors du chargement du module."""
        # 1. Charger les permissions
        self.permissions = self._get_permissions()

        # 2. Migrations de développement
        if self.app.server.app.debug:
            await self.run_dev_migrations()

        # 3. Enregistrement des Hooks (très important)
        self._register_actions()
        self._register_event_listeners()

        # 4. Enregistrement des Routes
        self.admin_router.add_route("/mon_module", MonModuleWebController.dashboard, methods=["GET"])
        self.api_router.add_route("/data", MonModuleAPIController.get_data, methods=["GET"])

        # 5. Enregistrement de la Navigation
        self.register_navigation(
            id="mon_module_root",
            label="Mon Module",
            icon="name=widgets&fill=white",
            url="/admin/mon_module",
            priority=50,
            children=[
                {"label": "Sous-menu 1", "icon": "name=list&fill=white", "url": "/admin/mon_module/list"}
            ]
        )

    def _register_actions(self):
        """Déclare les actions exposées aux autres modules."""
        self.add_action("get_custom_data", self.action_get_custom_data)

    def _register_event_listeners(self):
        """S'abonne aux événements émis par d'autres modules."""
        self.add_event_listener("base", "on_user_created", self.on_user_created)

    # --- Implémentations des Hooks ---
    async def action_get_custom_data(self, payload: dict):
        return {"status": "ok", "data": "Voici vos données"}

    async def on_user_created(self, data: dict):
        # S'exécute en arrière-plan (task asyncio)
        print(f"Un utilisateur a été créé : {data}")

module = MonModule(
    name="nom_du_module", 
    router_name="nom_du_module"
)
```

---

## 4. Communication Inter-Modules : Les Hooks

C'est la règle d'or : **Les modules communiquent entre eux exclusivement via des hooks**. L'application fournit un `HookManager` accessible via `self.app.hook_manager`.

Il existe trois types de hooks :

### 4.1. Les Actions (`ActionManager`)
Utilisées pour **demander des données ou exécuter une fonction spécifique** dans un autre module de manière synchrone (en attendant le résultat).

- **Fournir une action (dans le module cible)** :
  ```python
  # Dans load() ou _register_actions()
  self.add_action("get_currencies", self.get_currencies)

  async def get_currencies(self, payload: dict):
      return [{"code": "EUR"}, {"code": "USD"}]
  ```

- **Consommer une action (depuis votre module)** :
  ```python
  # Appel direct via le HookManager de l'application
  try:
      currencies = await self.app.hook_manager.action.execute("base", "get_currencies", {})
  except ValueError as e:
      # L'action ou le module n'existe pas
      currencies = []
  ```

### 4.2. Les Filtres (`FilterManager`)
Utilisés pour **modifier un objet (payload) à la volée** (mode pipeline). La valeur retournée par le filtre devient le payload pour le filtre suivant.

- **Créer un filtre (dans un module d'extension)** :
  ```python
  # Dans load()
  self.app.hook_manager.filter.register("base", "format_user_name", self.mon_filtre)

  async def mon_filtre(self, payload: str):
      return payload.upper()
  ```

- **Exécuter un filtre (dans le module émetteur)** :
  ```python
  nom = "Jean Dupont"
  # Si des filtres sont enregistrés, 'nom' sera modifié
  nom = await self.app.hook_manager.filter.execute("base", "format_user_name", nom)
  ```

### 4.3. Les Événements (`EventListener`)
Utilisés pour **le Pub/Sub (Fire-and-Forget)**. Les événements déclenchent des tâches en arrière-plan (`asyncio.create_task`) sans bloquer l'exécution. Idéal pour déclencher des actions consécutives (ex: envoyer un e-mail après une création).

- **Émettre un événement (Notifier)** :
  ```python
  # Le module "facturation" vient de créer une facture
  await self.app.hook_manager.event_listener.notify(
      "facturation", 
      "on_invoice_created", 
      {"invoice_id": 123, "amount": 500}
  )
  ```

- **Écouter un événement (S'abonner)** :
  ```python
  # Dans load() d'un autre module
  self.add_event_listener("facturation", "on_invoice_created", self.on_invoice_created)

  async def on_invoice_created(self, data: dict):
      print(f"Facture {data['invoice_id']} créée, envoi d'email...")
  ```

---

## 5. Bonnes Pratiques & Pièges à Éviter (Pour l'Agent IA)

1. **Erreurs de Contexte (Not within a request context)** :
   - Méfiez-vous de `request.args` ou `session` dans les WebSockets ou les tâches d'arrière-plan (comme les callbacks d'événements). Ces contextes n'ont pas de requête HTTP active.
   
2. **Requêtes Base de Données** :
   - Utilisez le wrapper `self.app.db`.
   - Exemple simple : `res = await self.app.db.execute("SELECT * FROM m_table WHERE id = $1;", my_id)`
   - Ne jamais utiliser d'ORM bloquant. Tout doit utiliser `core.orm` et être `awaité` via des sessions asynchrones.

3. **Design et UI** :
   - MELODI valorise fortement l'esthétique. Les interfaces rendues par `render_template` (Jinja2) doivent utiliser du HTML/CSS moderne, des animations subtiles, des palettes de couleurs élégantes, et éviter les rendus "génériques" ou fades.

4. **Aucune importation absolue inter-modules** :
   - L'import suivant est **INTERDIT** : `from modules.base.models import UserModel` (Sauf nécessité absolue dictée par le framework, et même dans ce cas, préférez l'injection via hook).
   - L'import de la partie `core` est toujours autorisé (ex: `from core.module import ...`).

## Résumé du Workflow IA pour créer un module :
1. Créer le dossier `modules/nom_module`.
2. Générer `infos.json`.
3. Coder `models/models.py` avec les tables requises.
4. Créer les `controllers/web.py` et `controllers/api.py`.
5. Assembler le tout dans `module.py` (héritage `ApplicationModule`, migrations dev, enregistrement des routes/menus/hooks).
6. Interagir avec les autres modules via `self.app.hook_manager.action.execute(...)`.
