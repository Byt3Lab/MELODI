# Architecture Modulaire — Modules de Base vs Modules Métier

> **Objectif :** Définir comment structurer MELODI ERP autour de deux grandes catégories de modules, comment classer un nouveau module et quelle règle de dépendance gouverne leurs relations.

---

## 1. Les Deux Grandes Catégories de Modules

Dans `core/module/module_manager.py`, tous les modules applicatifs vivent dans `modules/<editeur>_<nom>/` et héritent de `Module` ou `ApplicationModule` (`core/module/application_module.py`). **[Existant]**

Sur le plan architectural, le `core/` ne distingue pas encore techniquement « module de base » et « module métier » dans `infos.json` (le champ `category` dans `infos.json` est purement descriptif et n'est pas lu par `ModuleManager`). **[Existant]** / **[À développer]**

Pour garantir la pérennité de l'ERP, l'architecture repose néanmoins sur **deux catégories fonctionnelles strictes** **[Recommandation]** :

### A. Les Modules de Base (Capacités & Référentiels)
Un **module de base** est un composant autonome qui fournit une **capacité fonctionnelle précise, générique et réutilisable** dans plusieurs contextes métier.

Caractéristiques obligatoires :
- Possède une responsabilité fonctionnelle unique et clairement délimitée.
- Gère ses propres tables, règles métier internes et services.
- Est agnostique au secteur d'activité qui l'utilise.
- Expose ses capacités via des **routes API**, des **Action Hooks** (`add_action`), des **Filter Hooks** (`add_filter`) et des **événements** (`notify_event_listener`). **[Existant]**
- Ne dépend **jamais** d'un module métier et ignore quels modules métier le consomment. **[Recommandation]**
- Évite de dupliquer une capacité déjà portée par un autre module de base.

### B. Les Modules Métier (Orchestrateurs & Verticaux)
Un **module métier** utilise les capacités des modules de base pour mettre en œuvre des **processus métier complets** propres à un domaine d'activité (commerce de détail, éducation, restauration, distribution, etc.).

Caractéristiques obligatoires :
- Regroupe les workflows, écrans et règles propres à un métier.
- **Orchestre** les modules de base sans réimplémenter leurs responsabilités (ne recrée pas de catalogue produit, de moteur de facture ou de plan comptable).
- Décide *quand* et *comment* appeler les modules de base (ex. : déclencher une facture à la validation d'une commande, ou encaisser un paiement).
- Peut être activé ou désactivé indépendamment, sous réserve de ses dépendances déclarées.

> **Note sur les modules d'infrastructure :** Des modules techniques comme `melodi_media`, `melodi_mail`, `melodi_notifications`, `melodi_search`, `melodi_query`, `melodi_automation`, `melodi_hub` et `melodi_supervisor_*` fournissent des capacités techniques transverses **[Existant]**. Ils obéissent aux mêmes règles de découplage que les modules de base : aucun module technique ne doit dépendre d'un module métier.

---

## 2. Règle Fondamentale de Dépendance

```text
Les modules métier utilisent les modules de base.
Les modules de base ne dépendent JAMAIS des modules métier.
```

```mermaid
graph LR
    subgraph Metier ["Modules Métier (Orchestrateurs)"]
        Retail["melodi_retail (futur)"]
        Distrib["melodi_distribution (futur)"]
    end

    subgraph BaseMod ["Modules de Base"]
        Product["melodi_product"]
        Invoicing["melodi_invoicing"]
        Payment["melodi_payment"]
        Contacts["melodi_contacts"]
        Treasury["melodi_treasury"]
        Currency["melodi_currency"]
        Geo["melodi_geo"]
    end

    Retail --> Product
    Retail --> Invoicing
    Retail --> Payment
    Retail --> Contacts
    Distrib --> Product
    Distrib --> Invoicing

    Invoicing --> Treasury
    Contacts --> Geo
```

### Dépendances entre modules de base
Un module de base **peut** dépendre d'un autre module de base lorsque cela est fonctionnellement justifié, à **trois conditions** **[Recommandation]** :
1. **Explicite** : la dépendance est déclarée dans `infos.json` (`"depends": [...]`).
2. **Justifiée** : elle évite la duplication (ex. `melodi_contacts` s'appuie sur `melodi_geo` pour les pays/régions/villes ; `melodi_branches` s'appuie sur `melodi_geo` et `melodi_currency`). **[Existant]**
3. **Acyclique** : le graphe des dépendances entre modules de base doit former un DAG (graphe orienté acyclique). *Attention : `ModuleManager._load_module()` ne détecte pas encore les cycles au chargement et provoquerait une `RecursionError`.* **[Existant]**

---

## 3. Arbre de Décision : Comment Classer un Nouveau Module ?

Avant de créer `modules/<editeur>_<nom>/`, posez-vous les questions suivantes :

1. **La capacité est-elle générique et réutilisable par au moins deux secteurs différents ?** (ex. gérer des adresses, des factures, des paiements, des stocks, des documents)
   - **Oui** → C'est un **module de base** (ou d'infrastructure si purement technique).
   - **Non** → Passez à la question 2.
2. **Le module orchestre-t-il plusieurs briques autour d'un parcours utilisateur ou d'un secteur spécifique ?** (ex. gestion d'une école, caisse de magasin, prise de commande restaurant)
   - **Oui** → C'est un **module métier**.
3. **La fonctionnalité existe-t-elle déjà partiellement dans un module de base ?**
   - **Oui** → Étendez le module de base via ses hooks/registres ou complétez-le de manière générique, plutôt que de dupliquer la fonctionnalité dans un module métier.

---

## 4. Arborescence Standard d'un Module

Tout module dans `modules/` (hors `base/`) doit respecter le nommage `^[a-z][a-z0-9]*_[a-z][a-z0-9_]*$` vérifié par `ModuleManager.is_valid_module_name()` (`core/module/module_manager.py:848-863`) **[Existant]** :

```text
modules/<editeur>_<nom>/
├── infos.json          # Métadonnées, version, depends, depends_python
├── config.py           # Configuration & noms de tables préfixés
├── module.py           # Classe ApplicationModule (load, actions, filters, navigation)
├── controllers/        # api.py (APIRouter) & web.py (AdminRouter / PublicRouter)
├── models/             # Modèles SQLAlchemy / ORM (sans FK physique inter-module)
├── repositories/       # Accès aux données
├── services/           # Logique métier pure
├── hooks/              # (Optionnel) Déclarations structurées actions/events
├── langs/              # Packs i18n (fr/ et en/ obligatoires)
├── static/             # TypeScript (.ts -> .js) & SCSS (.scss -> .css)
└── templates/          # Squelettes Jinja2 (SPA + skeleton loaders)
```
