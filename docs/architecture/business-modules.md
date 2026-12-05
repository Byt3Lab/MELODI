# Les Modules Métier

> **Objectif :** Définir le concept et le rôle des modules métier (orchestrateurs sectoriels) dans MELODI ERP, et présenter les domaines métier cibles qui s'appuient sur les modules de base.

---

## 1. Définition et Rôle d'un Module Métier

Un **module métier** matérialise un domaine d'activité ou un processus applicatif complet destiné aux utilisateurs finaux. Contrairement aux modules de base :
- Il **orchestre** plusieurs modules de base pour exécuter des processus métier de bout en bout.
- Il **contient les règles décisionnelles** du domaine (ex. : *quand* facturer, *comment* enchaîner un encaissement et une sortie de stock lors d'une vente au comptoir).
- Il **expose ses propres écrans SPA, routes API et permissions RBAC** adaptés au vocabulaire du métier.
- Il **ne réimplémente pas** les responsabilités des modules de base (catalogue, facturation, paiement, contacts, comptabilité).

---

## 2. Principes d'Architecture d'un Module Métier **[Recommandation]**

1. **Orchestration sans duplication** : un module métier appelle les modules de base via leurs Action Hooks, Filter Hooks, Événements ou APIs REST ; il ne recrée pas de tables de contacts, de produits, de factures ou de paiements.
2. **Isolation des données propres** : un module métier ne stocke que les entités spécifiques à son domaine (ex. : tickets de caisse, réservations de chambres, ordres de fabrication, dossiers RH) et référence les entités des modules de base par identifiant logique (`contact_id`, `product_id`, `invoice_id`).
3. **Activation indépendante** : un module métier peut être activé ou désactivé sans perturber les modules de base ni les autres modules métier.
4. **Dépendance unidirectionnelle** : le module métier déclare ses dépendances sur les modules de base dans `infos.json` (`"depends": [...]`), jamais l'inverse.

---

## 3. Exemples de Modules Métier Sectoriels (Propositions Futures)

Les modules suivants illustrent des domaines métier pouvant être construits au-dessus des modules de base **[À développer]** :

| Module proposé | Domaine | Modules de base qu'il orchestrerait |
| :--- | :--- | :--- |
| **`melodi_retail`** | Commerce et ventes au détail (POS, retours, caisse) | `melodi_contacts`, `melodi_product`, `melodi_inventory` *(à créer)*, `melodi_invoicing`, `melodi_payment`, `melodi_treasury`, `melodi_taxation`, `melodi_branches` |
| **`melodi_distribution`** | Distribution B2B, tournées, commandes gros | `melodi_contacts`, `melodi_product`, `melodi_inventory` *(à créer)*, `melodi_invoicing`, `melodi_payment`, `melodi_geo`, `melodi_branches` |
| **`melodi_manufacturing`** | Fabrication, nomenclatures (BOM), ordres de production | `melodi_product`, `melodi_inventory` *(à créer)*, `melodi_accounting` |
| **`melodi_restaurant`** | Restauration (salle, tables, cuisine KDS) | `melodi_product`, `melodi_inventory` *(à créer)*, `melodi_invoicing`, `melodi_payment`, `melodi_branches` |
| **`melodi_hotel`** | Hôtellerie (chambres, réservations, séjours) | `melodi_contacts`, `melodi_product`, `melodi_invoicing`, `melodi_payment`, `melodi_branches` |
| **`melodi_human_resources`** | Ressources humaines, congés, paie | `melodi_contacts`, `melodi_branches`, `melodi_accounting`, `melodi_payment` |
| **`melodi_project_management`** | Gestion de projets, tâches, sprints, temps | `melodi_contacts`, `melodi_invoicing`, `melodi_notifications` |

> **Note :** Aucun de ces modules métier (`melodi_retail`, `melodi_distribution`, `melodi_manufacturing`, `melodi_restaurant`, `melodi_hotel`, `melodi_human_resources`, `melodi_project_management`) n'est présent dans `modules/` à ce jour. Les modules spécialisés propres à chaque éditeur (`<editeur>_<nom>`) appliquent exactement ce modèle d'orchestration au-dessus des modules de base `melodi_*`.
