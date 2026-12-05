# Les Modules de Base & d'Infrastructure

> **Rappel :** Ce document distingue systématiquement les modules **réellement présents** dans `modules/` (**[Existant]**) des modules **proposés ou absents** (**[À développer]**).

---

## 1. Définition d'un Module de Base

Un module de base fournit une **brique fonctionnelle atomique, autonome et réutilisable** dans tout contexte métier :
- Il possède ses propres modèles de données et ses propres services.
- Il expose des interfaces publiques (API REST, Action Hooks, Filter Hooks, Événements).
- Il ne contient aucune logique spécifique à un secteur vertical (retail, école, restaurant, etc.).
- Il ne dépend d'aucun module métier.

---

## 2. Inventaire des Modules de Base Existants (`modules/`)

L'analyse du répertoire `modules/` identifie **12 modules fonctionnels de base** **[Existant]** :

| Module | Version (`infos.json`) | Dépendances déclarées (`infos.json`) | Capacité fonctionnelle réelle |
| :--- | :--- | :--- | :--- |
| **`melodi_geo`** | `1.0.0` | `['base']` | Référentiel géographique : pays, régions, villes, zones géographiques (`CountryModel`, `RegionModel`, `CityModel`, `GeographicZoneModel`). |
| **`melodi_currency`** | `1.0.0` | `['base']` | Devises monétaires et taux de change (`CurrencyModel`, `ExchangeRateModel`), actions `get_currencies_and_rates`, `convert_amount`. |
| **`melodi_taxation`** | `1.0.0` | `['base', 'melodi_geo']` | Moteur fiscal : zones de taxation, taxes et règles de TVA (`TaxModel`, `TaxZoneModel`, `TaxRuleModel`). |
| **`melodi_branches`** | `1.0.0` | `['base', 'melodi_geo', 'melodi_currency']` | Multi-agences, succursales, catégories et rattachement utilisateurs (`BranchModel`, `UserBranchModel`). |
| **`melodi_contacts`** | `1.0.0` | `['base', 'melodi_geo']` | Répertoire universel des contacts, clients, fournisseurs, adresses et canaux (`ContactModel`, `ContactAddressModel`, `ContactChannelModel`). |
| **`melodi_product`** | `0.1.0` | *(aucune)* | Catalogue produits/services agnostique, déclinaisons, unités de mesure (UoM), **tarification multi-agences/volumes et promotions** (`PricingService`). |
| **`melodi_invoicing`** | `0.1.0` | `['melodi_treasury']` | Cycle de vie des factures clients/fournisseurs et lignes de facture (`InvoiceModel`, `InvoiceLineModel`, `InvoicingService`). |
| **`melodi_payment`** | `0.1.0` | `['base']` | Infrastructure de paiement universelle : paiements, tentatives, remboursements et registre de providers (`PaymentService`, `RefundService`). |
| **`melodi_treasury`** | `0.1.0` | *(aucune)* | Suivi des flux de liquidités : caisses physiques et comptes bancaires (`TreasuryJournalModel`, `TreasuryTransactionModel`). |
| **`melodi_accounting`** | `0.1.0` | *(aucune)* | Comptabilité générale : plans comptables, exercices, journaux, écritures, OpCodes et file d'attente événementielle (`AccountingService`). |
| **`melodi_wallet`** | `0.1.0` | `['melodi_treasury', 'melodi_invoicing']` | Portefeuilles numériques, ledger transactionnel, limites, dépôts/retraits/transferts et paiement de factures. |
| **`melodi_mailbox`** | `1.0.0` | `['base', 'melodi_media']` | Client de messagerie IMAP/SMTP multi-comptes avec OAuth2 et pièces jointes. |

---

## 3. Inventaire des Modules d'Infrastructure Existants (`modules/`)

En complément, **9 modules techniques/infrastructure** fournissent des services transverses **[Existant]** :

| Module | Version | Dépendances déclarées | Rôle technique |
| :--- | :--- | :--- | :--- |
| **`melodi_media`** | `1.0.0` | `['base']` | Médiathèque unifiée, stockage multi-backend et `MediaResolver` anti-N+1. |
| **`melodi_mail`** | `1.0.0` | `['base']` | Configuration des serveurs d'e-mails (SMTP, AWS SES, Postfix) et action `send_email`. |
| **`melodi_notifications`** | `1.0.0` | `['base']` | Centre de notifications In-App temps réel (`notify`, `notify_many`, `mark_read`). |
| **`melodi_search`** | `1.0.0` | `['base']` | Moteur de recherche unifié multi-sources avec facettes (`register_source`, `index_document`). |
| **`melodi_query`** | `1.0.0` | `['base']` | Explorateur de schéma et studio d'exécution SQL en lecture seule. |
| **`melodi_automation`** | `0.1.0` | `['base']` | Moteur de workflows et d'automatisations déclenchées par événements. |
| **`melodi_hub`** | `1.0.0` | `[]` | Distribution de modules, releases, marketplace et télémétrie. |
| **`melodi_supervisor_center`** | `1.0.0` | `['base']` | Orchestrateur central sécurisé de flotte d'instances MELODI. |
| **`melodi_supervisor_instance`** | `1.0.0` | `['base']` | Agent embarqué sur une instance pour la supervision et les mises à jour. |

---

## 4. Modules de Base Proposés / Absents du Code Actuel

Plusieurs noms de modules de référence ou documents antérieurs doivent être clarifiés par rapport au code réel **[À développer]** :

| Module cible / cité | État réel dans `modules/` | Couverture actuelle & Recommandation |
| :--- | :--- | :--- |
| **`melodi_party`** | **Absent** | Le rôle de référentiel universel des personnes/organisations est aujourd'hui assuré par **`melodi_contacts`**. **[Recommandation]** : conserver `melodi_contacts` comme référentiel unique des tiers sans créer de doublon `melodi_party`. |
| **`melodi_inventory`** | **Absent** | Aucun module dédié aux stocks, entrepôts et mouvements n'existe dans `modules/`. **[À développer]** : créer `melodi_inventory` comme module de base autonome. |
| **`melodi_pricing`** | **Absent** | La gestion des prix, volumes et promotions est actuellement intégrée dans **`melodi_product`** (`PricingService`, `ProductPriceModel`, `PromotionModel`). **[Recommandation]** : documenter cette frontière clairement et n'extraire `melodi_pricing` que si la complexité tarifaire le justifie. |
| **`melodi_invoice`** | **Absent** | Le module existant porte le nom **`melodi_invoicing`**. |
| **`melodi_document`** | **Absent** | La gestion des fichiers et médias est assurée par **`melodi_media`**. Un module `melodi_document` dédié (ged, versioning, signature, génération PDF unifiée) reste **[À développer]** si nécessaire. |
| **`melodi_ws` / `melodi_pm` / `melodi_eco` / `melodi_mcp`** | **Absents** | Cités dans d'anciens documents ou dans des appels `integration_with_module` / `try-except` (`melodi_wallet`, `melodi_invoicing`, `melodi_treasury`), mais absents de `modules/`. |

---

## 5. Règles d'Évolution des Modules de Base

1. **Un module de base ne connaît pas ses consommateurs** : `melodi_invoicing` expose `create_invoice`, mais ne décide jamais qu'une vente retail ou qu'une inscription scolaire doit générer une facture.
2. **Pas d'imports directs entre modules de base** : même entre deux modules de base (ex. `melodi_invoicing` et `melodi_treasury`), les échanges doivent passer par `integration_with_module` et les hooks, pas par des imports Python directs de modèles ou services. *(Voir les écarts relevés dans [architectural-rules.md](architectural-rules.md)).*
3. **Dépendances déclarées dans `infos.json`** : toute dépendance fonctionnelle requise entre deux modules de base doit être explicitement déclarée dans `"depends"`.
