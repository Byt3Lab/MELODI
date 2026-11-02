# Guide Technique — Architecture API-First & Multi-Clients dans MELODI ERP

Ce guide décrit le standard d'**Architecture API-First** de **MELODI ERP**.
Il explique pourquoi et comment concevoir chaque fonctionnalité métier pour qu'elle puisse être consommée de manière transparente par tout type de client : application web d'administration, applications mobiles (iOS / Android), API B2B tierces, services d'automatisation ou terminaux distants.

---

## 1. Pourquoi l'Architecture API-First dans un ERP ?

Un ERP moderne ne peut plus être un simple monolithe web qui produit exclusivement des pages HTML. Dans une entreprise :
- Les commerciaux sur le terrain utilisent une **application mobile** (hors-ligne ou connectée).
- Les gestionnaires en bureau utilisent le **tableau de bord web d'administration**.
- Les systèmes de caisse (Point de Vente) et terminaux de paiement communiquent via **REST / WebSockets**.
- Des plateformes partenaires (e-commerce, logistique, banques) consomment des **webhooks et des APIs B2B**.

### Le Principe Clé
> **L'interface Web d'administration n'est qu'un client parmi d'autres.**
> La logique métier ne doit jamais dépendre du moteur de rendu HTML (Jinja2 / `response.render_page()`).

---

## 2. Le Modèle de Symétrie Architecturale

Dans MELODI, chaque module applique le schéma de séparation suivant :

```text
                        ┌──────────────────────────────┐
                        │      Domaine Métier          │
                        │    (services/ & models/)     │
                        └──────────────┬───────────────┘
                                       │
                 ┌─────────────────────┴─────────────────────┐
                 │                                           │
                 ▼                                           ▼
      ┌─────────────────────┐                     ┌─────────────────────┐
      │   API Controller    │                     │   Web Controller    │
      │ (controllers/api.py)│                     │ (controllers/web.py)│
      └──────────┬──────────┘                     └──────────┬──────────┘
                 │                                           │
                 ▼                                           ▼
      ┌─────────────────────┐                     ┌─────────────────────┐
      │    `APIRouter`      │                     │    `WebRouter`      │
      │  (/api/<module>/...)│                     │    (/<module>/...)  │
      └──────────┬──────────┘                     └──────────┬──────────┘
                 │                                           │
      ┌──────────┴──────────┐                                ▼
      ▼                     ▼                         Navigateur Web
Application Mobile     Intégration B2B             (HTML + Design System)
  (iOS / Android)     (Partenaires / API)
```

---

## 3. Structure d'un Module Conforme API-First

```text
modules/mon_module/
├── controllers/
│   ├── api.py         # Expose les endpoints REST / JSON
│   └── web.py         # Assemble les composants UI et rend les pages
├── services/
│   └── order_service.py # Contient 100% de la logique métier
├── models/
│   └── models.py      # Persistence et schémas
├── module.py          # Enregistre router, api_router, admin_router, api_admin_router
└── ...
```

---

## 4. Exemple Concret d'Implémentation

### Étape 1 : Le Service Métier (Isolé de tout framework HTTP)
Le service reçoit des données brutes, applique les règles métier, valide les contraintes et interagit avec la base de données :

```python
# modules/orders/services/order_service.py
class OrderService:

    def __init__(self, db, event_bus):
        self.db = db
        self.event_bus = event_bus

    async def create_order(self, customer_id: str, items: list[dict], total_amount: float) -> dict:
        if not items:
            raise ValueError("Une commande doit contenir au moins un article.")

        # 1. Insertion en base de données
        order_id = await self.db.orders.insert({
            "customer_id": customer_id,
            "items": items,
            "total_amount": total_amount,
            "status": "pending"
        })

        # 2. Publication d'un événement persistant
        await self.event_bus.publish("orders", "order.created", {
            "order_id": order_id,
            "customer_id": customer_id,
            "total_amount": total_amount
        })

        return {"id": order_id, "status": "pending", "total_amount": total_amount}
```

---

### Étape 2 : Le Contrôleur API (Consommable par Mobile et Partenaires)
Le contrôleur API valide l'authentification (session ou Bearer token JWT) et sérialise la réponse en JSON standardisé :

```python
# modules/orders/controllers/api.py
from quart import request, jsonify

class OrderApiController:

    def __init__(self, service: OrderService):
        self.service = service

    async def create_order_endpoint(self):
        payload = await request.get_json() or {}
        try:
            order = await self.service.create_order(
                customer_id=payload.get("customer_id"),
                items=payload.get("items", []),
                total_amount=float(payload.get("total_amount", 0.0))
            )
            return jsonify({
                "success": True,
                "data": order,
                "message": "Order created successfully."
            }), 201
        except ValueError as err:
            return jsonify({
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": str(err)
                }
            }), 400
```

---

### Étape 3 : Le Contrôleur Web & l'Hydratation Réactive MelodiJS

Dans l'architecture moderne de MELODI ERP :
1. Le **Contrôleur Web** sert instantanément la coquille HTML/Jinja2 (sans requête SQL lourde bloquante).
2. Le composant client **MelodiJS** prend le relais immédiatement pour interroger l'API REST via `melodi.api` et rendre l'interface de façon réactive.

```python
# modules/orders/controllers/web.py
from core.page_builder import Page, Component
from base.components import admin_layout, ds_button

class OrderWebController:

    @staticmethod
    async def list_orders_view(request, response):
        # 1. Coquille instantanée zéro requête DB
        content = Component(
            module_name="orders",
            name="orders_list",
            context={}
        )
        content.add(ds_button("Nouvelle Commande", href="/admin/orders/new"), "header_actions")

        # Déclaration automatique des dépendances MelodiJS
        content.require_js("/static/base/utils/api.js", priority=10)
        content.require_js("/static/base/melodiJS/melodijs.js", priority=15, type="module")
        content.require_js("/static/orders/js/orders_app.js", priority=25, type="module")

        page = Page("Commandes | MELODI ERP", admin_layout(content))
        return await response.render_page(page)
```

Et le script frontend réactif (`static/orders/js/orders_app.js`) :
```javascript
import { createApp } from '/static/base/melodiJS/melodijs.js';

createApp({
  delimiters: ['[[', ']]'],
  data() {
    return {
      orders: [],
      loading: true
    };
  },
  hooks: {
    async mounted() {
      try {
        const res = await melodi.api.get('/api/orders', {
          cache: { strategy: 'stale-while-revalidate', ttl: 30000 }
        });
        this.orders = res.data || [];
      } finally {
        this.loading = false;
      }
    }
  }
}).mount('#orders-app');
```

---

## 5. Normes et Contrats des Réponses JSON

Pour que les développeurs d'applications mobiles (iOS / Android / Flutter) et d'intégrations externes bénéficient d'une interface prévisible et robuste, toutes les routes API doivent respecter l'enveloppe JSON standard de MELODI :

### Succès
```json
{
  "success": true,
  "data": {
    "id": "ord_84920",
    "status": "confirmed",
    "total": 1250.50
  },
  "meta": {
    "timestamp": "2026-10-10T07:00:00Z"
  }
}
```

### Succès paginé (listes)
```json
{
  "success": true,
  "data": [ ... ],
  "meta": {
    "total": 540,
    "page": 1,
    "per_page": 20,
    "total_pages": 27
  }
}
```

### Erreur
```json
{
  "success": false,
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "La facture spécifiée n'existe pas.",
    "details": null
  }
}
```

---

## 6. Authentification Multi-Clients (Session + JWT)

MELODI gère deux modes d'authentification compatibles sur les routeurs API :
1. **Cookie / Session Web** : Utilisé nativement par les requêtes `fetch()` ou AJAX depuis le navigateur de l'administration.
2. **Bearer Token (JWT)** : Utilisé par les applications mobiles ou systèmes externes :
   ```http
   GET /api/orders HTTP/1.1
   Host: erp.melodi.io
   Authorization: Bearer <jwt_access_token>
   ```

Tout endpoint déclaré sur `self.api_router` ou `self.api_admin_router` est automatiquement éligible à ces deux mécanismes d'authentification sans code redondant.

---

## 7. Règle d'Or pour les Développeurs et Agents

> **Toute nouvelle fonctionnalité métier doit d'abord être conçue comme une API.**
> Si vous créez une interface d'administration avec un formulaire HTML, demandez-vous systématiquement :
> *"Comment une application mobile Flutter ou un script d'automatisation exécutera-t-il cette même action ?"*
> Si la réponse nécessite de parser du HTML, l'architecture est incorrecte : séparez la logique dans un service et exposez un endpoint `APIRouter`.
