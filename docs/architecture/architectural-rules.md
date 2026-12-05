# Règles Architecturales, Autonomie & Audit des Écarts

> **Objectif :** Formaliser les règles d'or d'architecture modulaire de MELODI ERP, clarifier la notion d'autonomie, et documenter en toute transparence les écarts constatés dans le code source actuel.

---

## 1. Autonomie des Modules vs Absence Totale de Dépendances

Il est crucial de ne pas confondre **autonomie fonctionnelle** et **isolement absolu** :

- **Autonomie fonctionnelle** signifie qu'un module possède :
  1. Une responsabilité claire et non dupliquée.
  2. Ses propres données (tables SQL préfixées) et ses propres services.
  3. Des interfaces publiques explicites (API, Actions, Filters, Événements).
- **Dépendances maîtrisées** : un module peut légitimement dépendre de `core/`, de `base/`, et d'autres **modules de base** (ex. `melodi_contacts` $\rightarrow$ `melodi_geo`, ou `melodi_branches` $\rightarrow$ `melodi_geo` + `melodi_currency`), à condition que ces dépendances soient :
  - **déclarées** dans `infos.json` (`depends`),
  - **orientées** dans le bon sens (jamais base $\rightarrow$ métier),
  - **acycliques**,
  - **découplées** au niveau du code (pas d'import direct de modèles/services d'un autre module).

---

## 2. Les 10 Règles Architecturales Non-Négociables

1. **Catégorisation claire** : Tout module est soit un **module de base / infrastructure** (capacité générique réutilisable), soit un **module métier** (orchestrateur sectoriel). **[Recommandation]**
2. **Sens unique des dépendances** : Un module métier peut dépendre de modules de base ; un module de base **ne dépend jamais** d'un module métier. **[Recommandation]**
3. **Nommage normalisé** : `modules/<editeur>_<nom>/` conforme à `^[a-z][a-z0-9]*_[a-z][a-z0-9_]*$`. **[Convention actuelle / Existant]**
4. **Zéro import Python inter-modules** : Ne jamais écrire `from modules.<autre_module>...`. Passer par `execute_action`, `execute_filter`, `notify_event_listener` et `integration_with_module`. **[Convention actuelle]**
5. **Zéro clé étrangère SQL physique inter-modules** : Stocker des identifiants logiques (`contact_id`, `branch_id`, `product_id`) + index SQL, et utiliser `register_virtual_fk()` / `before_delete`. **[Convention actuelle / Existant]**
6. **Pas de duplication de capacités** : Ne pas recréer de gestion de contacts, devises, taxes, factures, paiements ou médias dans un module métier. **[Recommandation]**
7. **Dépendances explicites dans `infos.json`** : Toute dépendance requise doit figurer dans `"depends"`. **[Convention actuelle]**
8. **Intégrations optionnelles protégées** : Toute intégration avec un module tiers non garanti actif passe par `await self.integration_with_module(...)`. **[Convention actuelle / Existant]**
9. **API-First & Async** : Toute opération I/O est `async`/`await` et les capacités sont exposées via `APIRouter` (`/api/<module>/...`) avant/avec l'UI SPA. **[Convention actuelle]**
10. **Traçabilité des écarts** : Si un besoin impose un contournement temporaire, le documenter explicitement plutôt que de masquer le couplage. **[Recommandation]**

---

## 3. Audit Réel des Écarts dans le Code Actuel

L'inspection du code source révèle plusieurs écarts par rapport à l'architecture cible. Ils sont documentés ici pour guider les refactorings futurs **[Existant]** :

### 3.1 Imports Python directs entre modules (8 modules concernés)
| Module source | Imports directs détectés (`from modules.*`) | Recommandation |
| :--- | :--- | :--- |
| `melodi_accounting` | `melodi_geo` (`CountryModel`, `CityModel`, `RegionModel`), `melodi_branches` (`BranchModel`, `BranchCategoryModel`, `BranchRepository`) — sans les déclarer dans `infos.json`. | Remplacer par actions/hooks sur `melodi_geo` et `melodi_branches` (ou déclarer et découpler via `integration_with_module`). |
| `melodi_automation` | `melodi_media` (`MediaModel` dans `nodes/builtin/integration_nodes.py:325`). | Passer par `execute_action("melodi_media", "get_media_info" / "resolve_media_batch", ...)`. |
| `melodi_branches` | `melodi_geo` (`CityModel`, `RegionModel`), `melodi_contacts` (`ContactRepository` dans `controllers/api.py:7`). | Passer par `HookManager` / actions. |
| `melodi_hub` | `melodi_branches` (`UserBranchModel`, `BranchModel` dans `controllers/web.py:933`). | Passer par `execute_action("melodi_branches", "get_branches", ...)`. |
| `melodi_invoicing` | `melodi_contacts` (`ContactModel`), `melodi_branches` (`BranchModel`), `melodi_currency` (`CurrencyModel`), `melodi_treasury` (`TreasuryJournalModel`, `TreasuryService`), et `melodi_economic` *(inexistant, sous `try/except`)*. | Remplacer par actions + `integration_with_module` ; supprimer les imports vers `melodi_economic` inexistant. |
| `melodi_product` | `melodi_geo` (`CountryModel`, `RegionModel`, `CityModel`, `GeoRepository`), `melodi_branches` (`BranchModel`, `BranchRepository`) — sans les déclarer dans `infos.json`. | Remplacer par identifiants logiques + actions/hooks. |
| `melodi_treasury` | `melodi_branches` (`BranchModel`), et `melodi_economic` *(inexistant, sous `try/except`)*. | Utiliser `execute_action("melodi_branches", ...)` ; nettoyer `melodi_economic`. |
| `melodi_wallet` | `melodi_branches` (`BranchModel`), et `integration_with_module("melodi_mcp")` *(inexistant)*. | Utiliser `execute_action("melodi_branches", ...)` ; nettoyer ou conditionner `melodi_mcp`. |

### 3.2 Clés étrangères SQL physiques inter-modules (4 modules concernés)
Des `ForeignKey(...)` pointant vers `BaseTables.*` (dont les tables appartiennent en réalité à `melodi_geo`, `melodi_branches`, `melodi_contacts`) ont été détectées dans :
- `melodi_accounting/models/accounting.py:202` (`BaseTables.COMPANY_BRANCHES`)
- `melodi_contacts/models/contact_model.py:37,43,49` (`BaseTables.GEO_*`)
- `melodi_invoicing/models/models.py:33` (`BaseTables.CONTACTS`)
- `melodi_product/models/product_model.py:439..594` (`BaseTables.GEO_*`, `BaseTables.COMPANY_BRANCHES`)

**Recommandation** : Migrer progressivement ces colonnes vers des identifiants scalaires indexés sans `ForeignKey` physique, accompagnés de `register_virtual_fk()`.

### 3.3 Lacunes du `core/` à combler **[À développer]**
1. **`EventBus` persistant (`core_events`) absent** : les appels `app.event_bus.publish(...)` déjà présents dans `base/`, `melodi_branches`, `melodi_contacts`, `melodi_product` sont actuellement des no-op.
2. **Détection de cycles dans `ModuleManager._load_module()`** : risque de `RecursionError` si deux modules actifs forment un cycle dans `depends`.
3. **Registre de contrats de services typés** : `ModuleManager.get_modules_providing_service()` a un bug (`hook_manager.action.actions` au lieu de `_actions`), et `HookManager` n'a pas de validation de schéma de payload ni de priorités sur les filtres/écouteurs.
4. **Déchargement à chaud & nettoyage** : `off_module()` nécessite `app.reload()` ; `remove_module()` n'appelle pas `off_module()`.
