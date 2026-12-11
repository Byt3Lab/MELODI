# MELODI AI Agent Guidelines (Index)

Ce document est le point d'entrée synthétique pour les agents IA travaillant sur **MELODI ERP**. Pour préserver la fenêtre de contexte, les spécifications détaillées sont découpées en guides thématiques ciblés : **ne lisez que le(s) guide(s) pertinent(s) pour votre tâche**.

---

## 1. Vue d'ensemble & Périmètres

- **Backend** : Python 3.10+, Quart (async), PostgreSQL (`asyncpg` + ORM custom `core.orm`).
- **Frontend** : TypeScript (`.ts`) et SCSS (`.scss`) obligatoires, compilés et minifiés en `.js` / `.css` co-localisés via `npm run build:check` (`tsc --noEmit && npm run build`). Squelettes HTML Jinja2 + hydratation réactive **MelodiJS** + grille **Bootstrap** + composants **MELODI Design System** (`.ds-*`, `var(--ds-*)`).
- **Dossiers clés** :
  - `core/` : moteur de la plateforme (routage, DB, event bus, hooks, vendor manager). **Ne pas modifier** sauf demande explicite.
  - `base/` : module système central (auth, utilisateurs, rôles, layout admin, gestion des modules).
    - ⚠️ **`base/static/melodiJS/` est STRICTEMENT EN LECTURE SEULE** — ne jamais modifier, renommer ou altérer ces fichiers.
  - `modules/<editeur>_<nom>/` : modules d'infrastructure, modules de base (capacités réutilisables : `melodi_contacts`, `melodi_product`, `melodi_invoicing`, `melodi_payment`, `melodi_accounting`, etc.) et modules métier/verticaux (orchestrateurs sectoriels).
  - **Règle d'architecture modulaire** : les **modules métier** utilisent les **modules de base** ; les **modules de base ne dépendent jamais des modules métier** (voir [docs/architecture/overview.md](docs/architecture/overview.md)).
  - `vendor/` : dépendances Python gérées dynamiquement par `CentralVendorManager` (ignoré par Git).
  - `tests/` : suite `unittest` **strictement réservée** aux tests de `core/` et du module système `base/`, à exécuter impérativement avec `venv/bin/python`. Les tests des modules vivent dans `modules/<editeur>_<nom>/tests/`.

---

## 2. Règles Non-Négociables

1. **Nommage normalisé des modules (`<editeur>_<nom>`)** : tout module dans `modules/` (hors `base/`) **DOIT** suivre `^[a-z][a-z0-9]*_[a-z][a-z0-9_]*$` (éditeur sans `_` avant le premier `_`, nom du module ensuite).
2. **Découplage strict & `integration_with_module`** : un module ne importe/modifie jamais directement les modèles, services ou contrôleurs d'un autre module métier. Toute intégration externe passe par `await self.integration_with_module(module_name, func, contraints)` + Actions/Filters/Events.
3. **Clés Étrangères Virtuelles (`VirtualFK`)** : aucune `FOREIGN KEY` SQL physique inter-modules. Toute suppression d'entité référençable passe par un Filter Hook `before_delete` dans une transaction atomique (`RESTRICT`, `CASCADE`, `SET_NULL`).
4. **Async par défaut** : toutes les opérations I/O (DB, HTTP, fichiers, hooks) utilisent `async` / `await`.
5. **API-First & Module-as-SPA** : exposer la logique via `APIRouter` (`/api/...`) avant ou avec `WebRouter`. Les pages d'interface sont des SPAs MelodiJS (`MelodiRouter` + `MelodiStore`) servies sur un squelette Jinja2 avec squelettes de chargement (zéro FOUC).
6. **TypeScript & SCSS obligatoires** : interdiction stricte d'écrire manuellement du `.js` ou du `.css` pur. Toujours éditer les `.ts` / `.scss` et compiler via `npm run build:check`.
7. **UI Hybride** : mise en page via utilitaires Bootstrap (`row`, `col-*`, `d-flex`, `gap-*`) + composants visuels exclusivement MELODI Design System (`.ds-card`, `.ds-btn`, `.ds-input`, `.ds-table`, `var(--ds-*)`) + icônes centrales (`/static_base_icons`).
8. **Conception Mobile-First obligatoire** : toujours concevoir et développer les interfaces pour mobile en premier (styles de base, empilement vertical, grilles `col-12` par défaut, ergonomie tactile) avant d'adapter progressivement vers les écrans PC/desktop via les breakpoints (`col-md-*`, `col-lg-*`, media queries `@media (min-width: ...)`) afin de faciliter le design et garantir un rendu responsive natif.
9. **Helper URL universel `_url`** : utiliser `_url(scope, options)` (Python, Jinja2, JS/TS `window._url`) pour tout asset statique ou icône (jamais d'URLs statiques brutes sans versioning).
10. **Internationalisation immédiate (`i18n`)** : tout libellé HTML doit utiliser `{{ t('cle', 'Fallback') }}` et disposer des packs `langs/fr/` et `langs/en/`.
11. **Vérification obligatoire** : toute modification frontend/API doit être validée (`npm run build:check`, tests `venv/bin/python -m unittest ...`, vérification API/UI).
12. **Navigation Admin & Permissions RBAC obligatoires** : tout appel à `self.register_navigation(...)` **DOIT** déclarer explicitement `required_permission` (sur l'entrée parente **et** sur chaque entrée dans `children`, en particulier pour les routes SPA avec hash `#/...` non résolues par le routeur), et les contrôleurs d'administration associés **DOIVENT** être protégés par `@require_permission(...)` afin qu'aucun menu inaccessible ne soit affiché dans la barre latérale.
13. **Localisation stricte des tests par module** : tous les fichiers de tests d'un module **DOIVENT** être écrits dans le dossier `modules/<editeur>_<nom>/tests/` du module concerné (avec un `__init__.py`), et **JAMAIS** dans le dossier global `tests/`. Le dossier racine `tests/` est **exclusivement réservé** aux tests de `core/` et du module système `base/`.
14. **Utilisation prioritaire des services et sous-systèmes du Core (`core/`)** : pour garantir la cohérence, la portabilité et la modularité de la plateforme, les modules **DOIVENT** utiliser systématiquement les services fournis par `core/` dès qu'ils existent (notamment `app.storage` pour tout stockage/upload/lecture/suppression de fichiers — les fournisseurs externes s'enregistrant dans `StorageServiceRegistry` —, `app.error_tracker` pour le suivi universel des bugs, `app.db`, `app.cache`, l'Event Bus, `core.orm`, `core.routing`, `_url`, etc.) au lieu de réimplémenter des accès bas niveau directs (ex. écriture directe sur le disque local via `open()`/`os.remove()` en contournant `app.storage`).
15. **Système universel de Bug Tracking (`app.error_tracker`, `MelodiError` & Hooks)** : pour assurer le suivi, la déduplication, la remontée protégée vers `melodi_hub` (15–30j aléatoire, 0 appel si aucun bug) et la correction des bugs clients en production sans fuite de PII, tout module **DOIT** : (a) utiliser `MelodiBusinessError` (`reportable=False`) pour les erreurs métier attendues et `MelodiTechnicalError`/`MelodiIntegrationError` pour les anomalies techniques ; (b) ne jamais avaler silencieusement une erreur technique (`await self.app.error_tracker.capture_exception(...)` ou action Core `error_tracker.capture_exception`), avec un `code` préfixé par `<module_slug>.` et zéro PII dans `context` ; (c) personnaliser son tracking exclusivement via les hooks natifs du Core (`error_tracker.collect_context`, `error_tracker.before_capture`, `error_tracker.captured` / `error_tracker.captured.<module_slug>`) sans réimplémenter de backend ou de transport réseau (voir [error_tracking.md](docs/agent_guides/error_tracking.md)).

---

## 3. Index des Guides Thématiques (Chargement à la demande)

| Domaine de la tâche | Guide à lire | Contenu principal |
|---|---|---|
| **Backend, Modules, DB & API-First** | [backend_and_modules.md](docs/agent_guides/backend_and_modules.md) | Structure `modules/<editeur>_<nom>`, `infos.json`, Vendor Python, préfixes SQL, `APIRouter`, `ApplicationModule`, navigation, template minimal |
| **Frontend SPA, MelodiJS, TS & SCSS** | [frontend_spa.md](docs/agent_guides/frontend_spa.md) | Design System (`.ds-*`), icônes `/static_base_icons`, composants Flutter `ds_*` (`@lru_cache`), i18n, PageBuilder, SPA (`MelodiRouter`/`MelodiStore`), TS, SCSS, `libs/`, `_url` |
| **Hooks, Événements & Virtual FKs** | [hooks_and_vfk.md](docs/agent_guides/hooks_and_vfk.md) | Jointures logiques, `before_delete` & `VirtualFKRegistry`, Actions/Filters/Events, `integration_with_module`, Event Bus persistant, contrats de payload, transactions |
| **Bug Tracking Universel & Erreurs** | [error_tracking.md](docs/agent_guides/error_tracking.md) | Pourquoi & comment utiliser `app.error_tracker`, `MelodiError`, scrubber PII, Actions/Filters/Events `error_tracker.*`, remontée 15-30j vers `melodi_hub` |
| **Anti-patterns, Pièges & Checklist** | [checklist_and_pitfalls.md](docs/agent_guides/checklist_and_pitfalls.md) | Pratiques interdites, pièges fréquents, checklist de validation et workflow standard |
| **Rédaction de documentation** | [documentation_standard.md](docs/agent_guides/documentation_standard.md) | Méthode en 4 passes et critères qualité pour documenter le projet |

---

## 4. Commandes de Vérification Standard

```bash
# 1. Vérification TypeScript + Compilation TS & SCSS co-localisée
npm run build:check

# 2. Exécution des tests Python (toujours via venv/)
# Tests core/ et base/ :
venv/bin/python -m unittest tests/test_base_modules_spa.py -v
# Tests d'un module spécifique :
venv/bin/python -m unittest discover -s modules/<editeur>_<nom>/tests -v
```

---

## 5. Documentation Architecture & Référence (`docs/`)

- **Architecture Modulaire Officielle (`docs/architecture/`)** : [overview.md](docs/architecture/overview.md) · [modular-architecture.md](docs/architecture/modular-architecture.md) · [base-modules.md](docs/architecture/base-modules.md) · [business-modules.md](docs/architecture/business-modules.md) · [module-responsibilities.md](docs/architecture/module-responsibilities.md) · [inter-module-communication.md](docs/architecture/inter-module-communication.md) · [dependency-management.md](docs/architecture/dependency-management.md) · [module-lifecycle.md](docs/architecture/module-lifecycle.md) · [architectural-rules.md](docs/architecture/architectural-rules.md) · [retail-workflow.md](docs/architecture/examples/retail-workflow.md)
- **Guides & Manuels (`docs/`)** : [01_introduction_architecture.md](docs/01_introduction_architecture.md) · [02_core_in_depth.md](docs/02_core_in_depth.md) · [03_base_module.md](docs/03_base_module.md) · [04_module_creation_guide.md](docs/04_module_creation_guide.md) · [05_inter_module_communication.md](docs/05_inter_module_communication.md) · [06_subsystems_reference.md](docs/06_subsystems_reference.md) · [07_core_api_reference.md](docs/07_core_api_reference.md) · [08_dependency_and_vendor_management.md](docs/08_dependency_and_vendor_management.md) · [09_infrastructure_and_business_modules.md](docs/09_infrastructure_and_business_modules.md) · [10_deployment_local_mode_and_updates.md](docs/10_deployment_local_mode_and_updates.md) · [api_first_architecture.md](docs/api_first_architecture.md) · [design_system.md](docs/design_system.md) · [melodijs_framework.md](docs/melodijs_framework.md)
