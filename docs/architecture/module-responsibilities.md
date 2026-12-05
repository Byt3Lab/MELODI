# Responsabilités et Frontières Fonctionnelles des Modules

> **Objectif :** Définir précisément ce que chaque module possède, expose et **ne doit jamais faire**, et clarifier les frontières sensibles pour éviter tout chevauchement de responsabilités.

---

## 1. Frontières Fonctionnelles Critiques

### 1.1 Produit, Prix et Stock
| Dimension | Propriétaire actuel (**[Existant]**) | Frontière & Recommandation |
| :--- | :--- | :--- |
| **Produit (Catalogue)** | `melodi_product` (`ProductTemplateModel`, `ProductModel`, variantes, UoM, catégories, marques) | Décrit *ce qui est vendu/acheté/géré* (SKU, attributs, unités). Ne stocke ni quantités en entrepôt, ni historique de ventes. |
| **Prix & Promotions** | `melodi_product` (`PricingService`, `ProductPriceModel`, `ProductVolumePriceModel`, `PromotionModel`) | Actuellement hébergé dans `melodi_product` **[Existant]**. Doit calculer un prix selon l'agence, le volume ou la promotion sans connaître le processus de vente (`retail`, `distribution`, etc.). Si la tarification devient complexe (grilles B2B, contrats), extraire `melodi_pricing` **[Recommandation]**. |
| **Stock & Mouvements** | **Aucun module de base** | Le stock (quantités par entrepôt/agence, réservations, entrées/sorties, inventaires) **n'appartient ni à `melodi_product`, ni à un module métier**. Il doit être porté par un module de base `melodi_inventory` **[À développer]**. |

### 1.2 Facture, Paiement et Comptabilité
| Dimension | Propriétaire actuel (**[Existant]**) | Frontière stricte |
| :--- | :--- | :--- |
| **Facture** | `melodi_invoicing` (`InvoiceModel`, `InvoiceLineModel`, `InvoicingService`) | Gère la créance/dette commerciale, les lignes, totaux, taxes, statuts (brouillon, validée, payée, annulée). **Ne décide pas** quand une vente ou scolarité génère une facture. |
| **Paiement** | `melodi_payment` (`PaymentModel`, `PaymentAttemptModel`, `RefundModel`, `PaymentService`) | Gère l'exécution technique et le suivi d'un règlement (intentions, tentatives, providers externes, remboursements). **Ne connaît pas** les règles métier de la facture ou de la commande. |
| **Trésorerie** | `melodi_treasury` (`TreasuryJournalModel`, `TreasuryTransactionModel`) | Suit les flux de liquidités réels sur les caisses physiques et comptes bancaires. |
| **Comptabilité** | `melodi_accounting` (`AccountModel`, `JournalEntryModel`, `JournalItemModel`, `OperationCodeModel`) | Traduit les événements financiers en écritures comptables en partie double (débit/crédit) via des `OpCodes` et règles comptables. **Ne gère pas** les factures ni les encaissements opérationnels. |

### 1.3 Portefeuille (`melodi_wallet`) et Paiement (`melodi_payment`)
- **`melodi_wallet`** gère un **compte de valeur interne** (solde, ledger de dépôts/retraits/transferts entre portefeuilles, limites, PIN de sécurité). **[Existant]**
- **`melodi_payment`** orchestre les **transactions de paiement** (y compris via des providers externes : carte, mobile money, espèces, ou potentiellement un provider *wallet*). **[Existant]**
- **Écart constaté** : `melodi_wallet` déclare actuellement une dépendance directe sur `melodi_invoicing` et expose une action `pay_invoice` **[Existant]**. **[Recommandation]** : à terme, `melodi_wallet` devrait agir comme un **moyen/provider de paiement** enregistré auprès de `melodi_payment` (ou via action générique), sans dépendre directement de `melodi_invoicing`.

### 1.4 Partenaire (`melodi_contacts`) et Client / Utilisateur (`base`)
- **`base`** gère les **comptes utilisateurs authentifiés** (`users`, rôles, permissions RBAC) — identité technique d'accès au système. **[Existant]**
- **`melodi_contacts`** gère les **tiers / partenaires** (`ContactModel`, adresses, canaux, catégories : client, fournisseur, prospect, contact) — identité métier universelle (le rôle de `melodi_party`). **[Existant]**
- Un module métier (`melodi_retail`, `melodi_distribution`, etc.) ne recrée pas de table globale de personnes : il référence `contact_id` (et éventuellement `user_id` si le tiers a un accès portail) par identifiant logique.

### 1.5 Fonctionnalité Générique vs Processus Métier
- **Fonctionnalité générique (Module de base)** : *"Calculer le prix d'un produit X pour une quantité Y"*, *"Créer une facture avec ces lignes"*, *"Enregistrer un paiement de montant M"*.
- **Processus métier (Module métier)** : *"Lorsqu'un caissier valide un panier : vérifier le stock, appliquer la remise fidélité du magasin, encaisser en caisse ou en mobile money, émettre un ticket ou une facture si le client le demande, puis décrémenter le stock"*.

---

## 2. Fiches de Responsabilités des Modules Principaux

### 2.1 `base` (Module Système Central)
1. **Objectif** : Fournir le socle d'exécution applicatif (authentification, RBAC, layout, gestion des modules).
2. **Périmètre** : Utilisateurs, rôles, permissions, sessions/JWT, paramètres système, UI admin, registres de services techniques.
3. **Responsabilités propres** : Sécurité d'accès, cycle de vie admin des modules, fourniture des registries (`StorageServiceRegistry`, `EmailServiceRegistry`, etc.).
4. **Hors périmètre** : Données comptables, catalogue produits, facturation, CRM/contacts (désormais dans `melodi_contacts`).
5. **Données possédées** : Tables `base_*` (utilisateurs, rôles, permissions, configs système, migrations).
6. **Services/Interfaces** : Décorateurs `@require_permission`, action hooks `base.sync_permissions`, `base.sync_roles`, `base.supervisor_*`, registres `base/services/*_registry.py`.
7. **Événements/Hooks** : Émet `user.created`, `user.updated` (via `event_bus` conditionnel).
8. **Dépendances obligatoires** : `core/` uniquement.
9. **Dépendances facultatives** : Aucune.
10. **Consommateurs** : Tous les modules (`modules/*`).

### 2.2 `melodi_contacts` (Module de Base — Référentiel Tiers)
1. **Objectif** : Centraliser l'annuaire des personnes, entreprises, clients, fournisseurs et partenaires.
2. **Périmètre** : Fiches contacts, adresses postales, canaux de communication, catégories de contacts.
3. **Responsabilités propres** : Unicité et cycle de vie des fiches tiers, recherche et catégorisation.
4. **Hors périmètre** : Soldes clients, factures, commandes, authentification utilisateur.
5. **Données possédées** : `ContactModel`, `ContactAddressModel`, `ContactChannelModel`, `ContactCategoryModel`, `ContactCategoryRel`.
6. **Services/Interfaces** : API `/api/melodi_contacts/*`, actions `list_contacts`, `get_contact`, `create_contact`, `update_contact`.
7. **Événements/Hooks** : `contact.created`, `contact.updated`, `contact.deleted` (appels `event_bus.publish` sous garde).
8. **Dépendances obligatoires** : `base`, `melodi_geo` (`infos.json`).
9. **Dépendances facultatives** : Aucune déclarée.
10. **Consommateurs** : `melodi_invoicing`, futurs `melodi_retail`, `melodi_distribution`, modules métier sectoriels.

### 2.3 `melodi_product` (Module de Base — Catalogue & Tarification actuelle)
1. **Objectif** : Gérer le catalogue agnostique des produits/services, leurs déclinaisons, unités et règles de prix.
2. **Périmètre** : Modèles produits, variantes, attributs, marques, catégories, UoM, grilles tarifaires, prix par volume et promotions.
3. **Responsabilités propres** : Définition des articles et calcul tarifaire via `PricingService`.
4. **Hors périmètre** : Quantités en stock, mouvements d'entrepôt, paniers d'achat, commandes clients/fournisseurs.
5. **Données possédées** : 16 modèles dans `models/product_model.py` (`ProductTemplateModel`, `ProductModel`, `ProductPriceModel`, `PromotionModel`, etc.).
6. **Services/Interfaces** : `PricingService`, actions `get_product_price`, `get_products_catalog`, `get_product_by_id`, `get_product_by_sku`, `create_or_update_product`, `get_categories`, `register_product_type`, `get_product_types`.
7. **Événements/Hooks** : `on_product_created`, `on_product_updated` (`notify_event_listener`), appels `event_bus.publish` (`product.price_changed`, `product.deleted`).
8. **Dépendances obligatoires** : Aucune déclarée dans `infos.json` *(écart : importe en dur `melodi_geo` et `melodi_branches`)*.
9. **Dépendances facultatives** : Aucune déclarée.
10. **Consommateurs** : Futurs `melodi_retail`, `melodi_distribution`, `melodi_inventory`, modules métier sectoriels.

### 2.4 `melodi_invoicing` (Module de Base — Facturation)
1. **Objectif** : Gérer le cycle de vie des factures clients et fournisseurs.
2. **Périmètre** : En-têtes de factures, lignes de factures, calcul des totaux/taxes, génération PDF (stub), vérification publique.
3. **Responsabilités propres** : Numérotation, intégrité des montants facturés, statut de facturation.
4. **Hors périmètre** : Gestion des stocks, prise de commande commerciale, exécution technique des paiements par carte/mobile money, règles d'échéancier scolaire.
5. **Données possédées** : `InvoiceModel`, `InvoiceLineModel`.
6. **Services/Interfaces** : `InvoicingService`, actions `create_invoice`, `add_line`, `update_line`, `delete_line`, routes `/pdf/<invoice_id>`, `/verify/<invoice_id>`.
7. **Événements/Hooks** : Enregistre aussi des `event_listener` pour `create_invoice`, `add_line`, `update_line`, `delete_line`.
8. **Dépendances obligatoires** : `melodi_treasury` (`infos.json`) *(écart : importe aussi `melodi_contacts`, `melodi_branches`, `melodi_currency` et `melodi_economic` inexistant)*.
9. **Dépendances facultatives** : Aucune déclarée.
10. **Consommateurs** : `melodi_wallet`, futurs `melodi_retail`, `melodi_distribution`, modules métier sectoriels.

### 2.5 `melodi_payment` (Module de Base — Paiements)
1. **Objectif** : Fournir une infrastructure de paiement universelle et extensible multi-providers.
2. **Périmètre** : Paiements, tentatives (`PaymentAttemptModel`), remboursements (`RefundModel`), registre des fournisseurs de paiement.
3. **Responsabilités propres** : Machine à états d'un paiement (`created`, `processing`, `succeeded`, `failed`, `cancelled`, `expired`, `refunded`), orchestration des providers.
4. **Hors périmètre** : Gestion de factures, gestion des soldes de portefeuille interne, logique de caisse retail.
5. **Données possédées** : `PaymentModel`, `PaymentAttemptModel`, `RefundModel`.
6. **Services/Interfaces** : `PaymentService`, `PaymentServiceRegistry`, `ProviderService`, `RefundService` ; API `/payments/*`, `/methods`, `/providers` ; actions `payment.create`, `payment.process`, `payment.verify`, `payment.cancel`, `payment.refund`, `payment.register_service`, etc.
7. **Événements/Hooks** : `payment.created`, `payment.processing`, `payment.succeeded`, `payment.failed`, `payment.cancelled`, `payment.expired`, `payment.refund.created`, `payment.refunded`, `payment.partially_refunded` via `notify_event_listener`.
8. **Dépendances obligatoires** : `base` (`infos.json`).
9. **Dépendances facultatives** : Providers externes via `register_service`.
10. **Consommateurs** : `melodi_wallet`, futurs `melodi_retail`, `melodi_invoicing`, modules métier sectoriels.

### 2.6 `melodi_accounting` & `melodi_treasury` (Modules de Base — Finance)
- **`melodi_treasury`** : Gère les journaux de caisse/banque (`TreasuryJournalModel`) et mouvements de liquidités (`TreasuryTransactionModel`). Expose `create_journal`, `create_transaction`.
- **`melodi_accounting`** : Gère le plan comptable, les exercices, pièces et écritures comptables, les `OperationCodeModel` et une file d'attente `AccountingQueueModel`. Expose `register_opcode`, `post_operation_code`, `create_journal_entry`, `get_account_balance`, `register_accounting_event`. Consomme dynamiquement des événements via `event_listener.add(...)` pour générer les écritures sans couplage aux modules émetteurs.

### 2.7 `melodi_wallet` (Module de Base — Portefeuilles)
1. **Objectif** : Gérer des portefeuilles numériques avec ledger auditable, plafonds et sécurité PIN.
2. **Périmètre** : Création de wallets, dépôts, retraits, transferts, soldes, limites par agence.
3. **Responsabilités propres** : Cohérence du ledger interne et des soldes de portefeuilles.
4. **Hors périmètre** : Facturation, passerelles bancaires externes.
5. **Données possédées** : `WalletModel`, `WalletTransactionModel`, `WalletTransferModel`, `WalletBalanceModel`, `WalletLimitModel`, `WalletSecurityModel`, `WalletBranchConfigModel`.
6. **Services/Interfaces** : Actions `create_wallet`, `get_wallet_balance`, `deposit_funds`, `withdraw_funds`, `transfer_funds`, `pay_invoice`, `set_wallet_pin`.
7. **Dépendances** : `melodi_treasury`, `melodi_invoicing` (`infos.json`). *(Écart : importe `BranchModel` de `melodi_branches` et tente `integration_with_module("melodi_mcp")` inexistant).*

### 2.8 Modules Métier / Verticaux (Concept)
- Un module métier (`<editeur>_<nom>`) possède uniquement les modèles et services propres à son domaine sectoriel (ex. scolarité, caisse retail, hôtellerie, restauration) et orchestre les modules de base (`melodi_contacts`, `melodi_product`, `melodi_invoicing`, `melodi_payment`, etc.) via `HookManager` et `integration_with_module` sans dupliquer leurs responsabilités.
