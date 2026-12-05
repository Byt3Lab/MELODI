# Gestion des Dépendances

> **Objectif :** Documenter comment les dépendances entre modules et les dépendances Python tierces sont déclarées dans `infos.json`, vérifiées par `core/`, et quelles limites existent aujourd'hui.

---

## 1. Déclaration dans `infos.json`

Chaque module déclare ses métadonnées et dépendances dans `modules/<editeur>_<nom>/infos.json` **[Existant]** :

```json
{
  "version": "1.0.0",
  "name": "melodi_branches",
  "title": "MELODI Branches",
  "description": "Gestion multi-agences et succursales",
  "depends": ["base", "melodi_geo", "melodi_currency"],
  "depends_python": ["httpx>=0.25.0"],
  "type_distribution": "universal"
}
```

### Champs réellement lus par `core/` (`core/module/module_manager.py` & `vendor_manager.py`) **[Existant]**

| Champ | Lu par `core/` ? | Usage réel |
| :--- | :--- | :--- |
| `version` | **Oui** | Vérifié par `check_compatibility()`, `integration_with_module()` et le versioning d'assets (`core/utils/url.py`). |
| `depends` | **Oui** | Liste de chaînes (ou format legacy `{"modules": [...]}`). Supporte les contraintes de version (`"mod >= 1.0.0"`) et le suffixe optionnel `?` (`"mod? >= 1.0.0"`). |
| `depends_python` | **Oui** | Liste PEP-508 lue par `CentralVendorManager` (`core/module/vendor_manager.py`) avec repli sur `requirements.txt`. |
| `type_distribution` | **Oui** | `"central"`, `"local"`, `"cloud"`, `"universal"` — comparé à `app.config.SERVER_MODE`. |
| `services` / `provides` | **Oui** | Lu par `ModuleManager.get_modules_providing_service()`. |
| `commercial` | **Oui** | Lu par `ModuleManager.get_module_commercial_infos()`. |
| `optional_depends` | **Non** | **Non lu par `core/`** *(aucun `infos.json` du dépôt ne l'utilise)*. Les dépendances optionnelles utilisent `?` dans `depends` ou `integration_with_module()`. **[À développer]** |
| `category` / `type` | **Non** | Pure métadonnée informative non exploitée par `ModuleManager`. **[À développer]** |

---

## 2. Contraintes de Version et Vérification

### 2.1 Opérateurs supportés **[Existant]**
`ModuleManager.parse_module_name()` (`core/module/module_manager.py:723-765`) et `check_compatibility()` (`767-820`, via `packaging.version.parse`) supportent uniquement :
- `==` (version exacte)
- `>=` (version minimale)
- `<=` (version maximale)

Tout autre opérateur (`>`, `<`, `!=`, `~=`) lève une `ValueError` **[Existant]**.

### 2.2 Vérification avant activation (`check_module_readiness`) **[Existant]**
`ModuleManager.check_module_readiness(module_name)` (`core/module/module_manager.py:385-529`) analyse récursivement le graphe des dépendances et retourne un diagnostic structuré :
- `blockers` : dépendances manquantes (`missing_dependencies`), versions incompatibles, incompatibilité `type_distribution`.
- `warnings` : dépendances inactives (`inactive_dependencies`) ou dépendances optionnelles (`?`) absentes.
- `python_dependencies` : état de résolution via `CentralVendorManager`.

---

## 3. Ordre de Chargement, Cycles et Modules Manquants

### 3.1 Au démarrage (`ModuleManager._load_module`) **[Existant]**
- Le module `base` est chargé en premier dans `Application.build()` (`core/application.py:620-659`).
- Ensuite, `ModuleManager.load_modules()` parcourt les modules actifs (`modules_on` persisté en base) et charge les dépendances à la demande par **récursion DFS** dans `_load_module()` (`core/module/module_manager.py:217-257`).
- Pour les migrations de base de données, `Migration._sort_modules_topologically()` (`core/db/migration.py:124-164`) effectue un **tri topologique DFS** explicite.

### 3.2 Gestion des dépendances manquantes ou incompatibles **[Existant]**
- Si une dépendance **obligatoire** est non installée, inactive ou incompatible en version lors de `_load_module()`, le chargement du module courant est **interrompu** (`return`).
- Si une dépendance porte le suffixe **optionnel `?`**, elle est simplement ignorée (`continue`) si absente ou inactive.

### 3.3 Gestion des dépendances circulaires — Écart Critique **[Existant / À développer]**
- Dans `Migration._sort_modules_topologically()` (`core/db/migration.py:150-151`), `temp_mark` détecte les cycles et interrompt la branche silencieusement.
- **Écart dans `ModuleManager._load_module()`** : `self.add_module()` n'est appelé qu'à la **fin** de `_load_module()` (ligne 289), *après* la récursion sur les dépendances (ligne 255). Pendant la récursion, `isLoad()` reste donc `False`. Une dépendance circulaire entre deux modules actifs provoque ainsi une **`RecursionError`** au démarrage. **[À développer]** : ajouter un ensemble `visiting` pour détecter et rejeter explicitement les cycles.

---

## 4. Activation et Désactivation des Dépendances

### Activation (`on_module` / `on_module_with_dependencies`) **[Existant]**
- `on_module(name)` active récursivement les dépendances listées dans `depends` et échoue si une dépendance est incompatible ou absente. *(Note : contrairement à `_load_module()`, `on_module()` n'ignore pas encore le flag `is_optional` `?`)*.
- `on_module_with_dependencies(name)` exécute d'abord `check_module_readiness()`, active les dépendances non optionnelles inactives, puis active le module cible.
- L'API d'administration (`base/controllers/api/modules.py`) déclenche ensuite `request.app.reload()`.

### Désactivation (`off_module`) **[Existant]**
- `ModuleManager.off_module(name)` appelle `get_depends_by(name)` (`core/module/module_manager.py:367-372, 604-614`).
- Si un autre module **actif et chargé** dépend de `name`, la désactivation est **bloquée** (retourne `None` silencieusement ; aucune désactivation en cascade n'est effectuée).
- **Limite** : `off_module()` retire le module de `modules_on` (en base) et de `app.registry`, mais ne décharge pas à chaud ses routes, hooks ou entrées `VirtualFKRegistry` en mémoire — un redémarrage (`app.reload()`) reste nécessaire.

---

## 5. Dépendances Python Tierces (`CentralVendorManager`)

Défini dans `core/module/vendor_manager.py` **[Existant]** :
- Les paquets déclarés dans `depends_python` sont installés dans `/vendor/` (ignoré par Git) et suivis dans `/vendor/manifest.json`.
- **Mutualisation par défaut** : les versions compatibles sont partagées dans `/vendor/`.
- **Isolation sur conflit** : si deux modules exigent des versions incompatibles d'un même paquet, le module conflictuel est isolé dans `/vendor/isolated/<module>/` et `ScopedVendorImporter` (en tête de `sys.meta_path`) résout l'import dynamiquement selon la pile d'appels.
