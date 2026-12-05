# 🎓 MELODI ERP - Guide d'Apprentissage & Documentation Officielle

Bienvenue dans la documentation officielle et le guide d'apprentissage de **MELODI ERP**. 

Ce manuel a été conçu comme un **cours complet d'ingénierie logicielle**, vous prenant par la main dès les premiers principes fondamentaux jusqu'à la maîtrise avancée du framework et la création de vos propres modules métiers prêts pour la production.

---

## 🗺️ Parcours d'Apprentissage Recommandé

Pour tirer le meilleur parti de cette documentation, suivez les chapitres dans l'ordre pédagogique suivant :

```mermaid
flowchart TD
    A["01. Architecture & Fondations<br/><i>(Micro-Kernel, Asynchrone, Cycle de vie)</i>"] --> B["02. Le Core en Profondeur<br/><i>(Routing, Base de données, Hooks, Dispatchers)</i>"]
    B --> C["03. Le Module Base<br/><i>(Auth, Organisation, Registries, Layout)</i>"]
    C --> D["04. Création d'un Module de A à Z<br/><i>(Tutoriel pas-à-pas : MELODI Fleet)</i>"]
    D --> E["05. Communication Inter-Modules<br/><i>(Découplage strict, Jointures logiques sans FK)</i>"]
    E --> F["06. Sous-Systèmes Avancés<br/><i>(Tâches async, Mail, Storage, WebSockets)</i>"]
    F --> G["07. Référence Complète de l'API Core<br/><i>(Classes, Méthodes, Signatures, Exemples)</i>"]
    G --> H["08. Dépendances & Vendor<br/><i>(CentralVendorManager, /vendor/, depends_python)</i>"]
    H --> I["09. Modules Découplés<br/><i>(melodi_ws, melodi_pm, contacts, agences...)</i>"]
    
    style A fill:#e1f5fe,stroke:#0288d1,stroke-width:2px;
    style D fill:#e8f5e9,stroke:#388e3c,stroke-width:2px;
    style G fill:#fff3e0,stroke:#f57c00,stroke-width:2px;
    style H fill:#f3e5f5,stroke:#8e24aa,stroke-width:2px;
    style I fill:#e8eaf6,stroke:#3f51b5,stroke-width:2px;
```

---

## 📚 Les Volumes de la Documentation

| Volume | Titre | Description & Objectifs Pédagogiques |
| :--- | :--- | :--- |
| **01** | [Architecture & Cycle de Vie](01_introduction_architecture.md) | Comprendre le paradigme Micro-Kernel, l'exécution asynchrone non-bloquante avec Quart/asyncio, et l'orchestration du démarrage de l'application. |
| **02** | [Le Core en Profondeur](02_core_in_depth.md) | Exploration des rouages internes : les routeurs (`Router`, `AdminRouter`), le moteur de base de données asynchrone, les sessions, et le bus d'actions/hooks. |
| **03** | [Le Module Base](03_base_module.md) | Analyse du socle opérationnel : Utilisateurs, Rôles, Permissions, Contacts universels, Agences géographiques, et Registres de services. |
| **04** | [Guide de Création de Module (Tutoriel Pas-à-Pas)](04_module_creation_guide.md) | Tutoriel fil rouge guidé pour concevoir un module complet de gestion de flotte automobile (*MELODI Fleet*) : Modèles, Services, API REST, UI Jinja2, et I18n. |
| **05** | [Communication Inter-Modules & Découplage](05_inter_module_communication.md) | La règle d'or architecturale : Pourquoi aucune clé étrangère physique n'est requise entre modules, relations logiques et interception de cycle de vie par hooks. |
| **06** | [Sous-Systèmes d'Infrastructure](06_subsystems_reference.md) | Fonctionnement des tâches de fond (`tasks`), de l'envoi d'emails transactionnels (`mail`), du stockage hybride de fichiers (`file_management`) et des services découplés (`melodi_ws`, `melodi_pm`). |
| **07** | [Référence Complète de l'API Core](07_core_api_reference.md) | Dictionnaire technique exhaustif : chaque classe, gestionnaire et méthode avec son rôle en ingénierie logicielle, sa signature exacte et un snippet d'exemple. |
| **08** | [Gestion des Dépendances & Vendor](08_dependency_and_vendor_management.md) | Gestion centralisée des dépendances Python par module via `CentralVendorManager`, dossier `/vendor/`, isolation automatique des conflits et métadonnées `depends_python`. |
| **09** | [Modules d'Infrastructure & Métier Découplés](09_infrastructure_and_business_modules.md) | Organisation des 7 modules autonomes extraits du noyau et de base : `melodi_ws`, `melodi_pm`, `melodi_contacts`, `melodi_branches`, `melodi_currency`, `melodi_taxation`, `melodi_geo`. |
| **10** | [Déploiement (Central & Local), Migrations BD, Backups & Mises à Jour](10_deployment_local_mode_and_updates.md) | Installation Serveur Central (PostgreSQL) et Serveur Local (SQLite + appairage), distribution de modules Central → Local, migrations BD `v1 → v2`, `BackupService` complet et mise à jour du Core. |

---

## 🏛️ Référence d'Architecture Modulaire (`docs/architecture/`)

La spécification architecturale officielle distinguant **modules de base** (capacités réutilisables) et **modules métier** (orchestrateurs sectoriels), basée sur l'audit réel du code source, est disponible dans `docs/architecture/` :

| Document | Sujet |
| :--- | :--- |
| [Vue d'ensemble](architecture/overview.md) | Vision globale en 4 couches (`core/`, `base/`, modules de base, modules métier) |
| [Architecture Modulaire](architecture/modular-architecture.md) | Catégories de modules, règle de dépendance et arbre de décision |
| [Modules de Base](architecture/base-modules.md) | Inventaire des 12 modules de base et 9 modules d'infrastructure existants vs cibles |
| [Modules Métier](architecture/business-modules.md) | Concept de module métier, rôle d'orchestration et exemples sectoriels futurs |
| [Responsabilités & Frontières](architecture/module-responsibilities.md) | Fiches 10 points et frontières critiques (produit/prix/stock, facture/paiement/compta) |
| [Communication Inter-Modules](architecture/inter-module-communication.md) | `HookManager`, `integration_with_module`, `VirtualFKRegistry`, état réel de `EventBus` |
| [Gestion des Dépendances](architecture/dependency-management.md) | `infos.json`, versions, cycles, `CentralVendorManager` et limites actuelles |
| [Cycle de Vie des Modules](architecture/module-lifecycle.md) | Découverte, chargement, `init()`/`load()`/`_run()`, activation et désactivation |
| [Règles Architecturales & Audit](architecture/architectural-rules.md) | Autonomie vs indépendance, règles d'or et audit des écarts dans le code |
| [Exemple : Vente Retail](architecture/examples/retail-workflow.md) | Scénario pas-à-pas d'une vente au détail (`melodi_retail` cible) |

---

## 📖 Guides Spécifiques & Standards du Projet

En complément de ces manuels d'ingénierie, référez-vous aux standards opérationnels suivants :
- ⚡ [Standard Framework Frontend Réactif MelodiJS](melodijs_framework.md) : Moteur réactif client, Options API type Vue.js, micro-routage SPA `MelodiRouter`, `MelodiStore` et isolation des délimiteurs `[['[[', ']]']]`.
- 🎨 [Standard Design System & UI](design_system.md) : Conception d'interfaces ergonomiques, composants natifs et respect des tokens CSS sans Bootstrap.
- 🌐 [Standard Architecture API-First](api_first_architecture.md) : Découplage des services, contrats de données JSON unifiés et compatibilité multi-clients (Web, Mobile, B2B).
- 🌍 [Standard Internationalisation (i18n)](internationalization.md) : Moteur de traduction multilingue, interpolation contextuelle `[variable]` et manipulation de packs de langues.

---

## 💡 Principes Fondamentaux de Conception dans MELODI

1. **Découplage Absolu des Métiers** : Un module métier ne doit jamais importer directement les modèles, services ou contrôleurs d'un autre module tiers.
2. **Relations Logiques plutôt que Contraintes SQL Dures** : Deux modules collaborent via des identifiants logiques et des hooks d'événements, éliminant les blocages de clés étrangères (`FOREIGN KEY`) lors des migrations ou désinstallations.
3. **Asynchrone par Défaut** : Toutes les entrées/sorties (base de données, fichiers, réseau, courriels) utilisent `async/await` pour garantir une haute concurrence sans bloquer la boucle d'événements.
4. **Zéro Bootstrap & Design System Natif** : L'ensemble de la couche de présentation repose sur le Design System natif de MELODI (`var(--ds-*)`), garantissant accessibilité, performance et isolation des thèmes.
5. **Réactivité Client avec MelodiJS** : Le rendu serveur Jinja2 fournit instantanément le squelette HTML5 et les traductions (`{{ t(...) }}`), tandis que **MelodiJS** (`[['[[', ']]']]`) prend le relais côté navigateur pour la réactivité fluide, éliminant le code Vanilla JS impératif.

---

Prêt à débuter ? Commencez dès maintenant par le premier chapitre :  
👉 **[Chapitre 1 : Architecture, Asynchrone et Cycle de Vie](01_introduction_architecture.md)**
