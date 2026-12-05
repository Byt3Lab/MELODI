# Vue d'Ensemble de l'Architecture — MELODI ERP

> **Statut documentaire :** Référence architecturale officielle de **MELODI ERP**.  
> **Légende des constats :**
> - **[Existant]** : vérifié dans le code source actuel.
> - **[Convention actuelle]** : règle déjà appliquée dans le projet.
> - **[Recommandation]** : règle proposée pour aligner ou renforcer l'architecture.
> - **[À développer]** : fonctionnalité absente ou incomplète dans le code actuel.

---

## 1. Positionnement Architectural

**MELODI ERP** repose sur une architecture **Micro-Kernel modulaire et asynchrone** en Python (`Quart` + `asyncio` + `asyncpg` + ORM custom) **[Existant]** (`core/application.py`).

L'ensemble du système est structuré en **quatre couches distinctes** :

```mermaid
graph TD
    subgraph Business ["4. Modules Métier / Verticaux (modules/)"]
        Biz1["Orchestrateurs sectoriels<br/>(ex. melodi_retail, melodi_distribution,<br/>melodi_restaurant, melodi_hotel...)"]
    end

    subgraph BaseModules ["3. Modules de Base & Infrastructure (modules/)"]
        Found["Capacités métier de base :<br/>melodi_contacts, melodi_product, melodi_invoicing,<br/>melodi_payment, melodi_accounting, melodi_treasury,<br/>melodi_wallet, melodi_currency, melodi_taxation,<br/>melodi_branches, melodi_geo"]
        Infra["Infrastructure :<br/>melodi_media, melodi_mail, melodi_notifications,<br/>melodi_search, melodi_query, melodi_automation,<br/>melodi_hub, melodi_supervisor_*"]
    end

    subgraph Base ["2. Module Système Central (base/)"]
        BaseSys["Auth, RBAC, Utilisateurs, Rôles,<br/>Layout Admin, Gestion des modules, Registres"]
    end

    subgraph Core ["1. Noyau Micro-Kernel (core/)"]
        CoreSys["Application, ModuleManager, HookManager,<br/>Router, DB/Migration, VirtualFKRegistry,<br/>CentralVendorManager, PageBuilder"]
    end

    Business --> BaseModules
    Business --> Base
    BaseModules --> Base
    Base --> Core
```

### Rôle de chaque couche

| Couche | Emplacement | Responsabilité principale | Statut |
| :--- | :--- | :--- | :--- |
| **1. Noyau (Core)** | `core/` | Moteur technique agnostique au métier : cycle de vie, routage HTTP/API, base de données asynchrone, `HookManager`, `VirtualFKRegistry`, `CentralVendorManager`, `PageBuilder`. | **[Existant]** |
| **2. Socle Système (`base`)** | `base/` | Premier module système chargé avant tous les autres (`core/application.py`). Fournit l'authentification, les utilisateurs, les rôles/permissions RBAC, le layout d'administration et l'interface de gestion des modules. | **[Existant]** |
| **3. Modules de Base & Infrastructure** | `modules/melodi_*` | Briques fonctionnelles réutilisables (référentiels, finance, catalogue, facturation, paiement) et services techniques transverses (médias, mail, recherche, workflows). | **[Existant]** (avec écarts documentés) |
| **4. Modules Métier / Verticaux** | `modules/<editeur>_<nom>` | Orchestration de processus métier complets pour un secteur ou un domaine applicatif en s'appuyant sur les modules de base. | **[Recommandation]** / **[À développer]** |

---

## 2. Pourquoi Séparer « Modules de Base » et « Modules Métier » ?

Dans un ERP extensible, mélanger les briques fondamentales et les processus sectoriels crée un couplage fatal :
- Si la logique de vente au détail (`retail`) est codée dans le catalogue (`melodi_product`) ou dans la facturation (`melodi_invoicing`), ces briques deviennent inutilisables pour un autre secteur (éducation, restauration, hôtellerie, distribution).
- Inversement, si un module métier réimplémente ses propres tables de produits, de factures ou de paiements, le système duplique les données et perd toute cohérence comptable et financière.

La séparation **Modules de Base / Modules Métier** poursuit quatre objectifs **[Recommandation]** :
1. **Réutilisabilité transversale** : un module de base (`melodi_product`, `melodi_invoicing`, `melodi_payment`, `melodi_contacts`) sert indifféremment le commerce, l'éducation, la restauration ou la gestion de projets.
2. **Orchestration claire** : le module métier décide *quand* et *pourquoi* invoquer une capacité ; le module de base fournit *comment* cette capacité s'exécute.
3. **Activation/désactivation maîtrisée** : un module métier peut être activé ou retiré sans remettre en cause le socle financier ou référentiel.
4. **Évolution sans régression** : chaque équipe peut faire évoluer un vertical métier sans modifier le cœur ni les modules de base.

---

## 3. Cartographie de la Documentation d'Architecture

| Document | Contenu |
| :--- | :--- |
| [modular-architecture.md](modular-architecture.md) | Les 2 catégories de modules, règle fondamentale de dépendance et critères de classification. |
| [base-modules.md](base-modules.md) | Inventaire complet des modules de base et d'infrastructure existants vs modules cibles à développer. |
| [business-modules.md](business-modules.md) | Rôle des modules métier, inventaire des verticaux existants (`byt3lab_*`) et modules métier futurs. |
| [module-responsibilities.md](module-responsibilities.md) | Fiches de responsabilité (10 points) et frontières fonctionnelles critiques (produit/prix/stock, facture/paiement/comptabilité, etc.). |
| [inter-module-communication.md](inter-module-communication.md) | Analyse réelle de `HookManager`, `integration_with_module`, `VirtualFKRegistry`, et état de `EventBus` / contrats de services. |
| [dependency-management.md](dependency-management.md) | Format `infos.json`, résolution des dépendances, versions, cycles, désactivation et `CentralVendorManager`. |
| [module-lifecycle.md](module-lifecycle.md) | Découverte, chargement, `init()`/`load()`/`_run()`, activation, désactivation et désinstallation. |
| [architectural-rules.md](architectural-rules.md) | Règles d'or, autonomie vs indépendance totale, et audit des écarts constatés dans le code actuel. |
| [examples/retail-workflow.md](examples/retail-workflow.md) | Scénario complet pas-à-pas d'une vente au détail (`melodi_retail` cible). |
