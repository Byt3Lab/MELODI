# MELODI Agent Guide — Inter-Module Communication, Hooks & Virtual FKs

> Retour à l'index principal : [AGENTS.md](../../AGENTS.md)

## 3.1 Inter-module relationships, logical joins, and hooks

MELODI is a modular ERP. Modules must collaborate without creating hard SQL dependencies between each other. A module may use data owned by another module without necessarily owning that data and without requiring a PostgreSQL `FOREIGN KEY` to the other table.

The goal is to favor:

- low coupling between modules,
- logical relationships between data,
- hooks and events for communication,
- `FOREIGN KEY` constraints mainly for integrity inside a single module.

### A SQL join does not require a physical foreign key

A join is based on a shared identifier and comparison logic, not necessarily on a database constraint.

```python
class Invoice(Model):
    customer_id = Column(String)
```

```python
class Contact(Model):
    id = Column(String, primary_key=True)
```

This remains valid even if `Invoice.customer_id` is not declared as:

```python
ForeignKey("base.contact.id")
```

The system can still perform:

```sql
SELECT *
FROM commerce_invoice AS invoice
JOIN base_contact AS contact
    ON invoice.customer_id = contact.id;
```

The key condition is simply:

```sql
invoice.customer_id = contact.id
```

A database foreign key is therefore not a prerequisite for a valid join.

### Column, logical relation, and SQL foreign key are different concepts

#### Column

```python
customer_id = Column(String)
```

This stores only an identifier value.

#### Logical relation

MELODI can understand that:

```text
commerce.invoice.customer_id -> base.contact.id
```

This relationship can be modeled at the ORM or application layer without creating a PostgreSQL constraint.

#### SQL foreign key

A physical foreign key would look like:

```sql
FOREIGN KEY (customer_id)
REFERENCES base_contact(id)
```

This is optional for inter-module relationships.

### Architecture rule for MELODI

Use the following default pattern:

```text
Same module
    ↓
SQL foreign key possible
```

and:

```text
Module A
    ↓
logical identifier
    ↓
Module B
```

Example:

```text
base
└── contact
    └── id

commerce
└── invoice
    └── customer_id
```

`commerce.invoice.customer_id` may contain the identifier of a `base.contact` without creating a physical foreign key. This reduces coupling across modules.

### Modules communicate through hooks and events

When an important operation happens, a module should emit hooks or events so other modules can react without direct coupling.

### Mandatory Deletion Filter Pattern: Virtual Foreign Key Simulation and Transactional Integrity

Without physical PostgreSQL foreign keys between modules, data integrity and relational constraints must be orchestrated programmatically.

> **MANDATORY RULE**: Whenever a module deletes an entity that may be referenced by other modules, it **MUST ALWAYS execute a sequential Filter Hook** (`execute_filter` / `hook_manager.filter.execute`) before performing the SQL deletion. It must pass the active database `session` within an atomic transaction.

#### Why a Filter Hook instead of an Event for Deletions?
- **Events are asynchronous and fire-and-forget**: They run in the background after the fact, cannot participate in the calling database transaction, and cannot halt a deletion that has already occurred.
- **Filters are synchronous, sequential pipeline hooks**: They allow subscribed modules to inspect the database, perform cascade operations, or veto the deletion before any permanent change is committed.

#### The Three Foreign Key Simulation Modes
By intercepting a `before_delete` filter, dependent modules can replicate classic SQL foreign key behaviors:
1. **RESTRICT / NO ACTION (Veto Deletion)**: If dependent records exist that prohibit deletion (e.g. invoices attached to a contact), the subscribing module raises an exception (or sets `payload["allowed"] = False`), which immediately halts the process and triggers a database rollback.
2. **CASCADE (Transactional Cleanup)**: The subscribing module deletes its own related records using the **exact same database session** provided in the payload.
3. **SET NULL (Safe Detachment)**: The subscribing module sets its logical foreign key to `NULL` (or reassigns it to an archive ID) using the shared database session.

#### Shared Transaction and Atomic Rollback
All operations—the `before_delete` filter execution, third-party module cleanup/validation queries, and the parent record's `DELETE`—**must execute inside the same database transaction**:

```text
               BEGIN TRANSACTION (session)
                          │
                          ▼
            Execute Deletion Filter Hook
            (passing entity_id + active session)
                          │
          ┌───────────────┴───────────────┐
          ▼                               ▼
    Module A (Checks)               Module B (Cleanup)
    Validates rules using session   Cleans related records using session
          │                               │
          └───────────────┬───────────────┘
                          │
        ┌─────────────────┴─────────────────┐
        ▼                                   ▼
[Any Error or Veto Raised]       [All Filters Succeeded]
        │                                   │
        ▼                                   ▼
    ROLLBACK                             DELETE
(All DB changes reverted            parent record in DB
 across all modules)                        │
                                            ▼
                                         COMMIT
                                (All changes persisted atomically)
```

If any participating module raises an error or rejects the deletion, the entire database transaction is rolled back: neither the parent record nor any related records are deleted, leaving the database in a consistent state.

### Code Example: Deleting a Contact with Transactional Filter Hook

#### 1. The Owning Module (`base`) executes the Filter inside a Transaction

```python
async def delete_contact(self, contact_id: str):
    async with self.app.db.transaction() as session:
        # 1. Fetch the target entity
        contact = await self.contact_repo.get_by_id(contact_id, session=session)
        if not contact:
            raise NotFoundError(f"Contact {contact_id} not found.")

        # 2. Build the deletion filter payload with the active database session
        filter_payload = {
            "entity": contact,
            "entity_id": contact_id,
            "session": session,
            "allowed": True,
            "reason": None
        }

        # 3. Execute the filter hook across all listening modules
        filter_payload = await self.execute_filter("contact.before_delete", filter_payload)

        # 4. Check if a module programmatically rejected the deletion
        if not filter_payload.get("allowed", True):
            raise CannotDeleteEntityError(
                filter_payload.get("reason", "Deletion rejected by a dependent module.")
            )

        # 5. Perform the SQL deletion of the contact within the same session
        await self.contact_repo.delete(contact_id, session=session)
        
        # 6. Optional: Publish an asynchronous event for audit/logging after commit
        await self.app.event_bus.publish("base", "contact.deleted", {"contact_id": contact_id})
```

#### 2. Dependent Module A (`melodi_invoicing`) simulates RESTRICT (Blocks deletion)

```python
# In InvoicingModule._register_hooks() / load()
self.add_filter("base", "contact.before_delete", self.prevent_deletion_if_invoiced)

async def prevent_deletion_if_invoiced(self, payload: dict) -> dict:
    session = payload["session"]
    contact_id = payload["entity_id"]

    # Query invoices using the shared active session
    stmt = select(func.count(InvoiceModel.id)).where(InvoiceModel.customer_id == contact_id)
    result = await session.execute(stmt)
    invoice_count = result.scalar() or 0

    if invoice_count > 0:
        # Option A: Raise an exception to abort and trigger automatic transaction rollback
        raise CannotDeleteEntityError(
            f"Cannot delete contact {contact_id}: {invoice_count} existing invoice(s) depend on it."
        )
        
        # Option B: Or set allowed=False in payload
        # payload["allowed"] = False
        # payload["reason"] = f"Contact has {invoice_count} existing invoices."

    return payload
```

#### 3. Dependent Module B (`melodi_project`) simulates SET NULL or CASCADE (Cleans up data)

```python
# In ProjectModule._register_hooks() / load()
self.add_filter("base", "contact.before_delete", self.cleanup_contact_projects)

async def cleanup_contact_projects(self, payload: dict) -> dict:
    session = payload["session"]
    contact_id = payload["entity_id"]

    # Detach contact from projects in the same transaction
    stmt = (
        update(ProjectModel)
        .where(ProjectModel.client_contact_id == contact_id)
        .values(client_contact_id=None)
    )
    await session.execute(stmt)

    return payload
```

### Hook lifecycle: before and after

MELODI supports lifecycle hooks such as:

```text
before_create
after_create
before_update
after_update
before_delete (MANDATORY FILTER with DB session)
after_delete (EVENT for asynchronous side effects)
```

Examples:

```text
base.contact.before_delete (Filter: veto + cascade cleanup in shared DB session)
base.contact.after_delete (Event: notification, logging, cache invalidation)
```

#### before_delete (Filter)

This filter allows other modules to:

- verify dependencies and simulate foreign key constraints (`RESTRICT`),
- block deletions by raising exceptions or updating the payload,
- clean up related data (`CASCADE` or `SET NULL`) within the **same database transaction session**,
- validate business rules before any data is permanently lost.

A `before_delete` filter can abort the entire process, triggering a clean SQL `ROLLBACK`.

#### after_delete (Event)

This event runs after the transaction has been committed. It may be used to:

- clear external caches (e.g. Redis),
- send asynchronous notifications or webhooks,
- record audit logs,
- trigger background task processing.

### The owning module should not know all consumers

Avoid hard coupling such as:

```text
base
 ├── calls commerce
 ├── calls service
 ├── calls stock
 └── calls accounting
```

Prefer this model:

```text
             base
              │
              │ emits
              ▼
    base.contact.after_delete
              │
       ┌──────┼───────┐
       ▼      ▼       ▼
   commerce service accounting
```

The owning module emits the event; it does not decide which modules subscribe.

### Multiple modules may react independently

A contact may be used by:

- commerce,
- service,
- crm,
- accounting.

Each may maintain its own identifier or relationship without a direct SQL foreign key to `base.contact`.

When the contact is deleted, listeners may react by validating, cleaning, updating, or transacting independently.

### Modules remain owner of their own data

A module must not blindly modify another module's internal tables.

Examples:

- `commerce` should not directly delete rows from `base_contact`.
- `base` should not directly delete rows from `commerce_invoice`.

Each module owns its data. Communication should happen through:

- module APIs,
- services,
- hooks,
- events.

### Logical relation metadata is optional

MELODI may optionally support logical relationship metadata, for example:

```python
customer = Relation(
    target="base.contact",
    local_key="customer_id",
    remote_key="id"
)
```

This can help the ORM understand `Invoice.customer` without requiring a physical PostgreSQL foreign key.

This keeps the design flexible while still supporting navigation and business logic.

### Fundamental rule

> A PostgreSQL foreign key is not required to represent a relation between two data elements.

> A SQL join can be performed on compatible columns even when no foreign key exists.

> For inter-module relationships, prefer logical identifiers and hooks/events to reduce coupling.

> The owning module emits the event; other modules decide how to react.

> Foreign keys remain useful for integrity within a single module, but they are not a mandatory condition for all relationships.

This rule must be respected in module design and implementation.


## 12. Inter-module communication via hooks

Modules must communicate exclusively through the `HookManager` and related event architecture. There are three mechanisms.

### 12.1 Actions

Use actions when you need to request a value or execute a specific logic path and receive a direct result.

Declaration:

```python
self.add_action("currency.list", self.list_currencies)
```

Execution:

```python
currencies = await self.app.hook_manager.action.execute(
    "currency",
    "currency.list",
    {}
)
```

Rules:

- action = request/response pattern,
- return a value,
- keep them explicit and reusable,
- do not use actions for side effects that should be event-driven.

### 12.2 Filters

Use filters when you want to transform or enrich an object while it moves through a pipeline, or **when you need a synchronous pipeline to validate, block, or cascade data operations (such as simulating foreign key constraints during entity deletion)**.

Declaration:

```python
# In subscribing module:
self.add_filter(
    "base",
    "contact.before_delete",
    self.check_and_clean_contact_dependencies
)
# or via HookManager directly:
self.app.hook_manager.filter.register(
    "base",
    "contact.before_delete",
    self.check_and_clean_contact_dependencies
)
```

Execution:

```python
# In owning module:
payload = await self.execute_filter(
    "contact.before_delete",
    {
        "entity_id": contact_id,
        "session": session,
        "allowed": True,
        "reason": None
    }
)
```

Rules:

- filter = transformation and interceptor pattern,
- they receive the current payload and return a modified payload sequentially,
- **Mandatory for deletions**: Always execute a filter hook (`<entity>.before_delete`) before deleting any record that other modules might logically reference,
- **Pass the DB Session**: Always pass the active `session` in the filter payload so that all dependent checks and cascade updates participate in the same database transaction,
- Raising an exception inside a filter immediately halts execution and triggers a transaction rollback, preventing data corruption or orphaned references.

### 12.3 Events

Use events when you need to broadcast an occurrence without waiting for a return value.

Example:

```python
await self.app.event_bus.publish(
    "invoice",
    "invoice.created",
    payload
)
```

Modules interested in a topic subscribe by listener:

```python
self.add_event_listener(
    "invoice",
    "invoice.created",
    self.on_invoice_created
)
```

Decision guide:

| Need | Recommended mechanism |
| --- | --- |
| Fetch data or run a business query | Action |
| Modify/augment an object in a chain | Filter |
| Notify others of a state change | Event |

### 12.4 Safe inter-module integration standard (`integration_with_module`)

In MELODI's modular architecture, modules are independent, hot-pluggable, and optional. You must never assume that another module is installed, active, loaded, or running a compatible version at the moment your module's `load()` method runs.

> **MANDATORY RULE**: Whenever a module needs to integrate with another module (e.g. registering action handlers, filter hooks like `before_delete`, event listeners, or any inter-module logic), developers and AI agents **MUST ALWAYS use the `await self.integration_with_module(...)` method** inherited from `ApplicationModule`.

Directly registering inter-module hooks or listeners in `load()` without wrapping them in `integration_with_module` is **strictly forbidden**.

#### Method signature

```python
async def integration_with_module(
    self,
    module_name: str,
    func: Callable,
    contraints: str | None = None
) -> None
```

- `module_name`: The technical name of the target module (e.g. `"base"`, `"commerce_invoice"`, `"melodi_mcp"`).
- `func`: The asynchronous callback method inside your module that will perform the hook and listener registrations.
- `contraints`: Optional semver constraint string (e.g. `">=1.0.0"`, `"<2.0.0"`, `"^1.2"`). If provided, MELODI validates that the target module's version declared in `infos.json` satisfies the constraint before executing the integration.

#### Why `integration_with_module` is strictly required

1. **Hot-pluggable resilience**: If the target module is not installed or currently disabled (`is_active = False`), the integration callback is cleanly bypassed without throwing errors or halting the ERP startup.
2. **Asynchronous loading order decoupling**: If the target module is installed and active but has not finished loading yet, `integration_with_module` defers execution and automatically runs `func` via `run_func_when_module_loaded` as soon as the target module completes its initialization.
3. **Version compatibility enforcement**: Prevents runtime bugs caused by incompatible breaking changes in external modules by validating version constraints.
4. **Complete decoupling**: Your module does not need to manually inspect module registries, check internal states, or import anything from the target module.

#### Implementation Pattern

Encapsulate inter-module hooks into clean, dedicated methods, and register them in `load()`:

```python
class WalletModule(ApplicationModule):
    # ...

    async def _integrate_with_base(self):
        """Interactions with the 'base' module (contacts, users, etc.)."""
        # Listen for contact deletion filter to simulate FK constraint (RESTRICT / CASCADE)
        self.add_filter("base", "contact.before_delete", self.on_contact_before_delete)
        # Listen for contact deletion event for audit or cache clearing
        self.add_event_listener("base", "contact.after_delete", self.on_contact_after_delete)

    async def _integrate_with_invoice(self):
        """Interactions with the optional 'commerce_invoice' module."""
        # Register an action or hook provided for invoicing
        self.add_action("invoice.pay_from_wallet", self.pay_invoice_from_wallet)

    async def load(self):
        self.permissions = self._get_permissions()

        if self.app.server.app.debug:
            await self.run_dev_migrations()

        # 1. Register internal routes, navigation, and module-owned hooks
        self._register_actions()
        self._register_event_listeners()
        self._register_routes()
        self._register_navigation()

        # 2. Inter-module integrations: ALWAYS use integration_with_module
        await self.integration_with_module(
            module_name="base",
            func=self._integrate_with_base
        )
        await self.integration_with_module(
            module_name="commerce_invoice",
            func=self._integrate_with_invoice,
            contraints=">=1.0.0"
        )
```

## 13. Persistent event bus

Business events must be stored persistently.

Table shape:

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

Benefits:

- no event is silently lost,
- events may be replayed,
- there is an audit trail,
- events can still be processed even if a module is installed later.

Events must not depend on listeners being immediately present.

## 14. Payload contracts

Each action and event must define a consistent payload contract with explicit required and optional fields.

```python
from typing import TypedDict
from decimal import Decimal

class InvoiceCreatedPayload(TypedDict):
    invoice_id: int
    organization_id: int
    amount: Decimal
    currency: str
```

Each hook should document:

- required fields,
- optional fields,
- types,
- return values or side effects.

Payloads must be validated before processing.

## 15. Transactions

Critical operations must be transactional.

```python
async with self.app.db.transaction() as session:

    # 1. For creations / modifications:
    invoice = await InvoiceRepository.create(..., session=session)

    # 2. For deletions: execute before_delete filter within this session
    filter_payload = await self.execute_filter(
        "invoice.before_delete",
        {"entity_id": invoice.id, "session": session, "allowed": True}
    )
    if not filter_payload.get("allowed", True):
        raise CannotDeleteEntityError(filter_payload.get("reason", "Deletion forbidden."))

    await InvoiceRepository.delete(invoice.id, session=session)

# 3. Publish asynchronous events ONLY after transaction commits successfully
await self.app.event_bus.publish(
    "invoice",
    "invoice.deleted",
    {"invoice_id": invoice.id}
)
```

Rules:

- publish events only after validation and transaction commit succeeds,
- never emit an event for a canceled/rolled back operation,
- **Pass the transaction session into deletion filters**: All cascade updates, relationship cleanups, or dependency checks performed by other modules must use this exact session,
- if any module raises an exception or rejects a deletion, the transaction aborts and all database writes across all modules are automatically rolled back,
- keep transaction scope as narrow as possible,
- do not perform external side effects (HTTP calls, email dispatch, Redis broadcasts) inside the transaction unless explicitly required.

## 16. Naming conventions

Hook names must be standardized and stable.

Events:

```text
invoice.created
invoice.updated
invoice.cancelled
payment.completed
wallet.created
wallet.transfer.completed
```

Actions:

```text
currency.list
currency.get
wallet.balance
wallet.transfer
```

Filters:

```text
user.display_name
invoice.compute_totals
```

Rules:

- keep names stable and versionable over time,
- use lowercase dotted names,
- use nouns and verbs consistently,
- avoid naming collisions between modules.

