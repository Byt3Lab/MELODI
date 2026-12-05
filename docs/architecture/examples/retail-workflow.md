# Exemple Complet : Scénario d'une Vente au Détail (`melodi_retail`)

> **Objectif :** Illustrer pas à pas comment un module métier orchestre les modules de base sans jamais dupliquer leurs responsabilités, en distinguant **ce qui existe déjà dans le code** (**[Existant]**) de **l'architecture cible à compléter** (**[À développer]** / **[Recommandation]**).

---

## 1. État Actuel vs Scénario Cible

- **État réel du code** : Le module `melodi_retail` **n'existe pas encore** dans `modules/`, pas plus que `melodi_inventory`. Les modules de base sollicités ci-dessous (`melodi_contacts`, `melodi_product`, `melodi_invoicing`, `melodi_payment`, `melodi_accounting`) existent déjà et exposent les Action Hooks correspondants. **[Existant]**
- **Cible documentée ci-dessous** : Comment `melodi_retail` (module métier) doit orchestrer les modules de base existants (`melodi_contacts`, `melodi_product`, `melodi_invoicing`, `melodi_payment`, `melodi_treasury`, `melodi_accounting`) et le futur module de base `melodi_inventory`. **[Recommandation]** / **[À développer]**

---

## 2. Diagramme d'Orchestration d'une Vente Retail

```mermaid
sequenceDiagram
    participant Caisse as melodi_retail (Métier)
    participant Contacts as melodi_contacts (Base)
    participant Product as melodi_product (Base)
    participant Inv as melodi_inventory (À développer)
    participant Invoicing as melodi_invoicing (Base)
    participant Payment as melodi_payment (Base)
    participant Accounting as melodi_accounting (Base)

    Caisse->>Contacts: 1. Action: get_contact / create_contact
    Caisse->>Product: 2. Action: get_product_by_id / get_product_by_sku
    Caisse->>Inv: 3. Action: check_availability (cible)
    Caisse->>Product: 4. Action: get_product_price (PricingService)
    Note over Caisse: 5. Enregistre sa propre commande/ticket retail (retail_orders)
    Caisse->>Invoicing: 6. Action: create_invoice (si demandée)
    Caisse->>Payment: 7. Action: payment.create & payment.process
    Caisse->>Inv: 8. Action: create_stock_movement (sortie)
    Caisse-->>Accounting: 9. Event: retail.sale.completed / payment.succeeded
```

---

## 3. Détail Étape par Étape (Responsabilités & Mécanismes)

| Étape | Action métier | Module responsable | Mécanisme réel / cible |
| :--- | :--- | :--- | :--- |
| **1. Identifier le client** | Rechercher ou créer le client de passage / fidélité sans dupliquer sa fiche. | **`melodi_contacts`** **[Existant]** | `execute_action("melodi_contacts", "get_contact" | "list_contacts" | "create_contact", payload)` **[Existant]**. `melodi_retail` stocke uniquement `contact_id`. |
| **2. Récupérer les produits** | Lire les informations catalogue (nom, SKU, variante, unité de mesure). | **`melodi_product`** **[Existant]** | `execute_action("melodi_product", "get_product_by_id" | "get_product_by_sku" | "get_products_catalog", payload)` **[Existant]**. |
| **3. Vérifier les disponibilités en stock** | Contrôler que la quantité demandée est disponible dans l'agence/entrepôt de vente. | **`melodi_inventory`** **[À développer]** | Aujourd'hui absent de `modules/`. Cible : `execute_action("melodi_inventory", "check_stock", {"product_id": ..., "branch_id": ..., "qty": ...})` **[Recommandation]**. |
| **4. Calculer les prix** | Appliquer le tarif de l'agence, les remises volume et promotions actives. | **`melodi_product`** (`PricingService`) **[Existant]** | `execute_action("melodi_product", "get_product_price", payload)` **[Existant]**. *(Note : si la tarification est extraite plus tard dans `melodi_pricing`, l'appel basculera vers ce module)*. |
| **5. Enregistrer la vente** | Persister le ticket de caisse / la commande retail (numéro de session caisse, vendeur, lignes vendues, `contact_id`, `branch_id`). | **`melodi_retail`** **[À développer]** | `melodi_retail` possède ses propres tables (`retail_sales`, `retail_sale_lines`) et son propre `RetailService`. Aucun module de base ne connaît l'existence d'un ticket de caisse. |
| **6. Créer une facture (si nécessaire)** | Générer une facture officielle si le client le demande ou si le canal l'exige. | **`melodi_invoicing`** **[Existant]** | `execute_action("melodi_invoicing", "create_invoice", payload)` puis `add_line` **[Existant]**. C'est `melodi_retail` qui décide *si* et *quand* facturer ; `melodi_invoicing` ne contient aucune règle retail. |
| **7. Enregistrer le paiement (si nécessaire)** | Encaisser le montant (espèces, carte, mobile money ou portefeuille). | **`melodi_payment`** **[Existant]** *(et `melodi_treasury` / `melodi_wallet`)* | `execute_action("melodi_payment", "payment.create", payload)` puis `"payment.process"` **[Existant]**. En cas de paiement par portefeuille, `melodi_wallet` expose `pay_invoice` / `withdraw_funds` **[Existant]**. |
| **8. Déclencher les mouvements de stock** | Déduire les quantités vendues de l'entrepôt concerné. | **`melodi_inventory`** **[À développer]** | Cible : `execute_action("melodi_inventory", "record_outbound_movement", ...)` ou écoute d'un événement `retail.sale.completed` **[Recommandation]**. |
| **9. Notifier les autres modules** | Permettre à la comptabilité, aux notifications ou à l'automatisation de réagir sans couplage. | **`melodi_accounting`**, **`melodi_notifications`**, **`melodi_automation`** **[Existant]** | Émission via `notify_event_listener("retail.sale.completed", data)` **[Existant]** (et `event_bus.publish(...)` dès que `EventBus` sera implémenté **[À développer]**). `melodi_accounting` s'y abonne via `event_listener.add(...)` / `OpCodes` pour générer les écritures comptables. |

---

## 4. Ce qu'il faut retenir de cet exemple

1. **Aucune logique retail dans les modules de base** : `melodi_product`, `melodi_invoicing` et `melodi_payment` restent 100 % réutilisables pour n'importe quel autre secteur (distribution, restauration, hôtellerie, éducation, etc.).
2. **Zéro import Python direct** : `melodi_retail` n'importe aucune classe de `melodi_product`, `melodi_contacts`, `melodi_invoicing` ou `melodi_payment`.
3. **Tolérance aux modules optionnels** : si `melodi_accounting` ou `melodi_notifications` ne sont pas installés, la vente retail continue de fonctionner sans erreur.
