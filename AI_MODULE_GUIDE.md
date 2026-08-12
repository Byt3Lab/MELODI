# Guide de Création de Modules MELODI pour les Agents IA

Ce document constitue la spécification officielle destinée aux agents IA et aux développeurs pour la création de nouveaux modules métier dans l’ERP MELODI. Il définit les règles d’architecture, les conventions de développement et les mécanismes de communication entre modules.

---

# 1. Philosophie et Architecture

Dans MELODI, un module est une brique métier indépendante, enfichable (hot-pluggable) et autonome.

L’architecture repose sur quatre principes fondamentaux :

- **Découplage fort** : un module ne doit jamais accéder directement aux modèles, services ou contrôleurs d’un autre module métier.
- **Communication par hooks** : toute interaction entre modules passe exclusivement par les Actions, Filtres ou Événements.
- **Architecture événementielle** : les opérations importantes sont publiées sous forme d’événements persistants.
- **Asynchrone par défaut** : toutes les opérations I/O utilisent `async` / `await`.

L’objectif est qu’un module puisse être installé, mis à jour ou supprimé sans casser les autres modules.

---

# 2. Structure Standard d’un Module

Chaque module doit être créé dans :

```
modules/<nom_du_module>/
```

Structure obligatoire :

```text
modules/nom_du_module/
├── infos.json
├── config.py
├── module.py
├── controllers/
│   ├── web.py
│   └── api.py
├── models/
│   └── models.py
├── repositories/
├── services/
├── static/
└── templates/
```

Les dossiers `repositories` et `services` sont optionnels.

---

# 2.1 Le fichier infos.json

Exemple :

```json
{
    "version": "1.0",
    "name": "wallet",
    "title": "MELODI Wallet",
    "description": "Gestion des portefeuilles numériques.",
    "dependencies": [
        "base",
        "currency"
    ]
}
```

---

# 2.2 Les dépendances de modules

Un module peut déclarer des dépendances explicites dans `infos.json`.

Les dépendances servent à garantir :

- l’ordre de chargement,
- la disponibilité des fonctionnalités requises,
- la cohérence de l’installation.

Les dépendances **n’autorisent pas** les imports directs entre modules métier.

La communication entre modules continue de passer exclusivement par les hooks.

Règles :

- les dépendances sont déclarées sous forme d’une liste de noms de modules ;
- le gestionnaire de modules charge les dépendances avant le module courant ;
- l’installation échoue si une dépendance requise est absente.

---

# 2.3 Configuration et nommage des tables SQL

Chaque module possède son préfixe de tables.

Exemple :

```python
from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "wallet"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)

class WalletTables(BaseModuleTables):
    WALLETS = f"{PREFIX_TABLE}wallets"
    TRANSACTIONS = f"{PREFIX_TABLE}transactions"
```

Les modèles SQLAlchemy doivent utiliser ces constantes.

---

# 3. Le Point d’Entrée : module.py

Chaque module doit hériter de `ApplicationModule`.

Structure type :

```python
from core.module import ApplicationModule, Permission

class WalletModule(ApplicationModule):

    def _get_permissions(self):
        return [
            Permission(self, "wallet:read", "Consulter les portefeuilles"),
            Permission(self, "wallet:write", "Modifier les portefeuilles"),
        ]

    async def run_dev_migrations(self):
        from modules.wallet.models.models import WalletModel
        await self.app.db.create_all([WalletModel])

    async def load(self):
        self.permissions = self._get_permissions()

        if self.app.server.app.debug:
            await self.run_dev_migrations()

        self._register_actions()
        self._register_event_listeners()
        self._register_routes()
        self._register_navigation()
```

Le cycle d’initialisation est toujours :

1. permissions,
2. migrations,
3. hooks,
4. routes,
5. navigation.

---

# 4. Communication Inter-Modules

Les modules communiquent exclusivement via le `HookManager`.

Trois mécanismes existent.

---

# 4.1 Les Actions

Les actions permettent d’obtenir une information ou d’exécuter une fonction spécifique.

Déclaration :

```python
self.add_action("currency.list", self.list_currencies)
```

Exécution :

```python
currencies = await self.app.hook_manager.action.execute(
    "currency",
    "currency.list",
    {}
)
```

Les actions sont synchrones.

Elles retournent une valeur.

---

# 4.2 Les Filtres

Les filtres modifient un objet à la volée.

Déclaration :

```python
self.app.hook_manager.filter.register(
    "base",
    "user.display_name",
    self.format_name
)
```

Exécution :

```python
name = await self.app.hook_manager.filter.execute(
    "base",
    "user.display_name",
    name
)
```

Chaque filtre reçoit le résultat du précédent.

---

# 4.3 Les Événements

Les événements sont utilisés pour le Pub/Sub.

Ils ne retournent pas de résultat.

Ils déclenchent des traitements asynchrones.

Exemple :

```python
await self.app.event_bus.publish(
    "invoice",
    "invoice.created",
    payload
)
```

Les modules intéressés s’abonnent :

```python
self.add_event_listener(
    "invoice",
    "invoice.created",
    self.on_invoice_created
)
```

---

# 5. Event Bus Persistant

Les événements métier sont enregistrés de manière persistante.

Table :

```text
core_events
-----------
id
module
event
payload
status
retries
created_at
processed_at
```

Avantages :

- aucun événement perdu ;
- possibilité de rejouer les événements ;
- audit complet ;
- traitement des événements même si un module est installé ultérieurement.

Les événements ne doivent pas dépendre de la présence immédiate des listeners.

---

# 6. Contrats de Payload

Chaque Action et chaque Événement doit définir un contrat de données.

Exemple :

```python
class InvoiceCreatedPayload(TypedDict):
    invoice_id: int
    organization_id: int
    amount: Decimal
    currency: str
```

Chaque hook doit documenter :

- les champs obligatoires ;
- les champs optionnels ;
- les types ;
- la valeur retournée.

Les payloads doivent être validés avant traitement.

---

# 7. Transactions

Les opérations critiques doivent être transactionnelles.

Exemple :

```python
async with self.app.db.transaction():

    invoice = await InvoiceRepository.create(...)

    await self.app.event_bus.publish(
        "invoice",
        "invoice.created",
        payload
    )
```

Les événements sont publiés uniquement après validation de la transaction.

Aucun événement ne doit être émis pour une opération annulée.

---

# 8. Convention de Nommage des Hooks

Les noms doivent être standardisés.

Événements :

```text
invoice.created
invoice.updated
invoice.cancelled
payment.completed
wallet.created
wallet.transfer.completed
```

Actions :

```text
currency.list
currency.get
wallet.balance
wallet.transfer
```

Filtres :

```text
user.display_name
invoice.compute_totals
```

Les noms doivent être stables et versionnables.

---

# 9. Navigation

L’enregistrement de la navigation s’effectue dans `load()`.

Exemple :

```python
self.register_navigation(
    id="wallet_root",
    label="Wallet",
    icon="name=account_balance_wallet&fill=white",
    url="/admin/wallet",
    priority=60
)
```

Les identifiants doivent être uniques.

---

# 10. Bonnes Pratiques

## Aucun import inter-modules

Interdit :

```python
from modules.invoice.models import InvoiceModel
```

Toujours utiliser les hooks.

## Toujours utiliser async

Toutes les opérations I/O doivent être asynchrones.

## Séparer les responsabilités

- contrôleurs : HTTP/API,
- services : logique métier,
- repositories : accès aux données,
- modèles : persistance.

## Interfaces modernes

Les templates doivent respecter les standards UI de MELODI.

---

# 11. Checklist de Validation

Avant de considérer un module terminé :

- [ ] structure standard respectée ;
- [ ] `infos.json` présent ;
- [ ] tables préfixées ;
- [ ] permissions déclarées ;
- [ ] routes enregistrées ;
- [ ] navigation enregistrée ;
- [ ] aucune importation d’un module métier ;
- [ ] communication uniquement via hooks ;
- [ ] événements persistants utilisés ;
- [ ] payloads documentés ;
- [ ] transactions utilisées pour les opérations critiques ;
- [ ] code entièrement asynchrone.

---

# 12. Workflow Standard de Création

1. Créer `modules/<nom_module>/`.
2. Créer `infos.json`.
3. Définir `config.py`.
4. Créer les modèles.
5. Créer les repositories.
6. Créer les services.
7. Créer les contrôleurs web et API.
8. Assembler dans `module.py`.
9. Enregistrer permissions, hooks, routes et navigation.
10. Documenter les payloads.
11. Tester les événements.
12. Valider la checklist.

Tout module généré par un agent IA doit respecter intégralement cette spécification afin de garantir la compatibilité avec l’architecture modulaire de MELODI.
