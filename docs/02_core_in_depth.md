# ⚙️ Chapitre 2 : Le Core en Profondeur

> **Objectif d'apprentissage :** Décortiquer l'infrastructure technique interne du `core/` : comprendre comment le système de routing isole le Web et les APIs, comment la couche base de données gère les sessions asynchrones, et comment le bus d'actions et de hooks permet une extension sans couplage.

---

## 1. Le Système de Routing & Dispatching

MELODI sépare distinctement les flux de requêtes selon leur nature (interface graphique utilisateur versus API programmatique). Cette distinction évite les failles de sécurité et clarifie les contrats de données.

```mermaid
flowchart TD
    Req["Requête HTTP Entrante"] --> Dispatcher{"Analyse du Préfixe d'URL"}
    
    Dispatcher -->|"/admin/..."| AdminDispatch["AdminDispatcher"]
    Dispatcher -->|"/api/admin/..."| ApiAdminDispatch["AdminDispatcher (type='api')"]
    Dispatcher -->|"/api/..."| ApiDispatch["Dispatcher (type='api')"]
    Dispatcher -->|"Autres URLs"| PublicDispatch["Dispatcher (Public Web)"]
    
    AdminDispatch --> Mw1["Middlewares (Auth, Session, Permissions)"]
    ApiDispatch --> Mw2["Middlewares (Bearer Token, Rate Limit)"]
    
    Mw1 --> WebCtrl["Contrôleur Web<br/><i>(Retourne HTML via render_page)</i>"]
    Mw2 --> ApiCtrl["Contrôleur API<br/><i>(Retourne JSON {success, data})</i>"]
```

### 1.1 Les 4 Routeurs Principaux de `Application`

Dans [core/application.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/core/application.py), le noyau instancie quatre routeurs fondamentaux :

1. `self.admin_router` (`AdminRouter(id="admin")`) :
   - Gère l'ensemble des écrans d'administration web rendus en Jinja2.
   - Les URLs sont préfixées par `/admin/<module_name>/...`.
   - Protégé automatiquement par les contrôles d'authentification et de session système.
2. `self.api_admin_router` (`AdminRouter(id="api_admin", type_router="api")`) :
   - Endpoints JSON destinés aux opérations administratives sensibles ou automatisées.
3. `self.api_router` (`Router(id="api", type_router="api")`) :
   - API REST publiques ou applicatives consommables par des applications mobiles (iOS, Android), des scripts ou des partenaires B2B.
4. `self.public_router` (`Router(id="public")`) :
   - Routes publiques du site vitrine, pages d'accueil, formulaires de contact ou portails clients.

### 1.2 Le Cycle d'une Requête : `Request` & `Response`

Lorsqu'un contrôleur est invoqué, il reçoit deux objets créés par le Core :

- **`Request`** ([core/routing/request.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/core/routing/request.py)) :
  - `request.args` : Dictionnaire des paramètres de requête d'URL (`?page=1&status=active`).
  - `request.form` : Données envoyées par un formulaire HTML en `POST`.
  - `await request.json()` : Contenu du payload JSON d'une requête API.
  - `request.session` : Session utilisateur chiffrée (identifiant, utilisateur connecté, langue active `session['lang']`).
  - `request.user` : Objet de l'utilisateur authentifié (le cas échéant).

- **`Response`** ([core/routing/response.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/core/routing/response.py)) :
  - `await response.render_page(page, context)` : Compile et injecte les composants dans le template avec le Design System, les helpers de traduction `t()` et le Layout actif.
  - `response.json(data, status=200)` : Retourne une réponse JSON sérialisée avec les bons en-têtes HTTP.
  - `response.redirect(url)` : Redirige vers une autre route.

---

## 2. La Couche Base de Données Asynchrone (`core/db/`)

MELODI utilise **PostgreSQL** avec le pilote haute performance **`asyncpg`** combiné avec SQLAlchemy pour la modélisation déclarative et la composition de requêtes.

```mermaid
classDiagram
    class Application {
        +DataBase db
        +PrefixTable prefix_table
    }
    class DataBase {
        +get_session() AsyncSession
        +create_all(models)
        +execute(query)
    }
    class BaseModuleTables {
        <<abstract>>
    }
    class ApplicationModule {
        +String prefix_table
    }
    Application --> DataBase
    ApplicationModule ..> BaseModuleTables
```

### 2.1 La Règle des Préfixes de Tables

Pour empêcher tout conflit de noms entre les tables de différents modules, **chaque module possède son propre préfixe unique** :

```python
from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "fleet"
PREFIX_TABLE = get_prefix_table(MODULE_NAME) # Ex: "fleet_"

class FleetTables(BaseModuleTables):
    VEHICLES = f"{PREFIX_TABLE}vehicles"
    MAINTENANCES = f"{PREFIX_TABLE}maintenances"
```

Les modèles SQLAlchemy du module utilisent impérativement ces constantes :

```python
class VehicleModel(Base):
    __tablename__ = FleetTables.VEHICLES
    
    id = Column(String(50), primary_key=True)
    license_plate = Column(String(20), nullable=False)
```

### 2.2 Gestion des Transactions et des Sessions

Pour interagir avec la base de données, n'instanciez jamais de connexions manuelles. Utilisez le context manager asynchrone fourni par `app.db.get_session()` :

```python
async with app.db.get_session() as session:
    # 1. Requête en lecture
    query = select(VehicleModel).where(VehicleModel.license_plate == "AB-123-CD")
    result = await session.execute(query)
    vehicle = result.scalar_one_or_none()

    # 2. Écriture / Modification
    if vehicle:
        vehicle.mileage += 150
        await session.commit() # Valide la transaction atomiquement
```

---

## 3. Le Bus d'Actions et de Hooks (`core/utils/`)

L'un des piliers de l'architecture découplée de MELODI est son système d'événements et d'interceptions. Il se divise en deux mécanismes complémentaires :

```mermaid
graph LR
    subgraph Synchronous ["Actions / Filtres (En ligne)"]
        F1["filter_manager.apply_filter"] -->|"Modifie la valeur à la volée"| F2["Chaîne d'abonnés"]
    end

    subgraph Lifecycle ["Hooks de Cycle de Vie (before/after)"]
        H1["hook_manager.trigger('module.entity.before_delete')"] -->|"Peut annuler ou valider"| H2["Modules Observateurs"]
        H3["hook_manager.trigger('module.entity.after_delete')"] -->|"Nettoie les données dérivées"| H4["Modules Observateurs"]
    end
```

### 3.1 `ActionManager` & `FilterManager`
- Utilisé pour **transformer une donnée** ou injecter du contenu dynamique dans le flux d'exécution.
- *Exemple :* Ajouter des boutons d'actions supplémentaires dans un menu sans toucher au contrôleur d'origine.

```python
# Un module applique un filtre sur une liste
menu_items = await app.filter_manager.apply_filter("admin_sidebar_menu", default_items)
```

### 3.2 `HookManager`
- Utilisé pour notifier les autres modules qu'une opération clé vient d'arriver ou va arriver.
- Les conventions de nommage standard sont :
  - `nom_module.nom_entite.before_create`
  - `nom_module.nom_entite.after_create`
  - `nom_module.nom_entite.before_update`
  - `nom_module.nom_entite.after_update`
  - `nom_module.nom_entite.before_delete`
  - `nom_module.nom_entite.after_delete`

---

## 4. Le PageBuilder & Registry (`core/page_builder/`, `core/component/`)

Au lieu de forcer les modules à concevoir des pages HTML complètes avec des balises d'en-tête, des scripts dupliqués et des feuilles de style disparates, le Core met à disposition le **PageBuilder** :

```mermaid
sequenceDiagram
    participant Ctrl as Contrôleur Web
    participant PB as Page (PageBuilder)
    participant Reg as ComponentRegistry
    participant Resp as Response Engine
    participant Browser as Navigateur

    Ctrl->>PB: Page(title="Tableau de Bord")
    Ctrl->>PB: page.add_component(ds_stat_card(...))
    Ctrl->>PB: page.add_component(ds_table(...))
    Ctrl->>Resp: response.render_page(page)
    Resp->>Reg: Résout les composants et déduplique les CSS/JS
    Resp->>Browser: Envoie HTML finalisé avec Design Tokens
```

- Le `ComponentRegistry` garantit la réutilisation de composants et résout automatiquement les dépendances de scripts et de styles sans injection manuelle de balises `<link>` ou `<script>`.
- Les vues respectent rigoureusement les variables CSS du Design System (`var(--ds-*)`).

---

## 5. Gestionnaire Centralisé de Dépendances Python (`core/module/vendor_manager.py`)

Afin de permettre aux modules d'embarquer leurs propres bibliothèques Python sans polluer l'environnement virtuel système ni risquer de conflits de versions entre modules, le Core intègre le **`CentralVendorManager`**.

```mermaid
graph TD
    Infos["infos.json<br/>depends_python: ['package>=1.0']"] --> CVM["CentralVendorManager"]
    CVM --> Shared["Dépôt Partagé<br/>/vendor/ (Version compatible unique)"]
    CVM --> Isolated["Dépôt Isolé<br/>/vendor/isolated/module_name/<br/>(En cas de conflit de versions)"]
    Shared --> Manifest["/vendor/manifest.json<br/>(Registre des paquets et modules consommateurs)"]
    Isolated --> Manifest
    CVM --> Importer["ScopedVendorImporter (sys.meta_path)"]
    Importer --> PythonRuntime["Exécution Python isolée par module"]
```

### 5.1 Déclaration dans `infos.json`
Les modules déclarent leurs besoins Python sous la clé standard `"depends_python"` :

```json
{
  "name": "melodi_payment",
  "version": "1.0.0",
  "depends_python": [
    "stripe>=10.0.0,<11.0.0",
    "requests>=2.31.0"
  ]
}
```

### 5.2 Résolution Hybride & Isolation Automatique
- **Partage par défaut** : Si plusieurs modules demandent une version compatible d'un paquet, il est installé une seule fois dans `/vendor/`.
- **Isolation en cas de conflit** : Si deux modules exigent des versions mutuellement incompatibles (ex: `stripe==7.0.0` et `stripe>=10.0.0`), la version conflictuelle est installée dans `/vendor/isolated/<module_name>/`.
- **Importation transparente** : Lors du démarrage, `CentralVendorManager.init_environment()` enregistre le dossier `/vendor/` dans `sys.path` et active `ScopedVendorImporter` sur `sys.meta_path` pour intercepter les imports des modules isolés sans altérer le reste de l'application.
- **Dossier `/vendor/`** : Placé à la racine du projet, il est entièrement géré dynamiquement et **ignoré par Git**.

---

## 🧭 Prochaine Étape

Maintenant que le moteur technique vous est familier, découvrez le module central qui apporte l'authentification, les droits et l'interface d'administration :  
👉 **[Chapitre 3 : Le Module Base](03_base_module.md)**
