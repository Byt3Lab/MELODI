# MELODI AI Agent Guidelines and Module Creation Standard

This document is the single authoritative reference for AI coding agents and developers working on MELODI. It combines the project-level operational guidance with the module-creation specification so one source defines the architecture, conventions, and implementation rules.

## Table of contents

1. Project overview
2. Tech stack
3. Core principles
4. Quick start for a new module
5. Directory structure and requirements
6. Metadata and dependencies
7. Database conventions
8. Code style and conventions
   - 8.1 Admin and API routing
   - 8.2 Design System standard and UI guidelines
9. Security and context awareness
10. Module entry point pattern
11. Inter-module communication
12. Persistent event bus
13. Payload contracts
14. Transactions
15. Naming conventions
16. Navigation registration
17. Minimal module template
18. Anti-patterns and forbidden practices
19. Common pitfalls
20. Validation checklist
21. Standard workflow
22. Operational summary

## 1. Project overview

MELODI is a modular, extensible, and web-oriented ERP built in Python. The platform relies on a core engine that manages routing, database access, event dispatching, and application lifecycle, while the base module provides the standard ERP foundations such as admin layout, authentication, and module management. All business logic should live in independent, hot-pluggable modules.

The project is designed around strong modularity and explicit boundaries:

- `core/`: framework engine and platform internals. Avoid editing unless absolutely necessary and explicitly requested.
- `base/`: default system module for authentication, admin layout, and configuration.
- `modules/`: target directory for business modules.
- `config/`: runtime configuration and environment files.
- `storage/`: generated uploads, logs, cache, backups, and temporary data.

## 2. Tech stack

- Backend language: Python 3.10+
- Async framework: Quart (compatible with the Flask API)
- Database: PostgreSQL via `asyncpg` and a custom DB wrapper
- Frontend: server-side rendering with Jinja2 and standard HTML/CSS/JS

## 3. Core principles

MELODI follows four core rules:

- Strong decoupling: a module should never directly access another business module's models, services, or controllers.
- Hook-based communication: all inter-module interactions must use actions, filters, or events.
- Event-driven architecture: important business operations are published as persistent events.
- Async by default: all I/O operations must use `async` and `await`.

These rules ensure that modules can be installed, updated, or removed without breaking other parts of the ERP.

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

This is especially important during deletion flows. The module owning the data is responsible for emitting the event; other modules subscribe to it.

### Example: deleting a contact

Suppose:

```text
base.contact.id = 125
```

and:

```text
commerce.invoice.customer_id = 125
```

`commerce` does not need a SQL foreign key.

When `base` tries to delete the contact, it emits:

```text
base.contact.before_delete
```

The `commerce` module may intercept it:

```python
@hook("base.contact.before_delete")
async def check_contact_usage(contact):
    invoices = await Invoice.where(
        Invoice.customer_id == contact.id
    ).all()

    if invoices:
        raise CannotDeleteContact(
            "This contact is used by invoices."
        )
```

This allows the delete to be prevented cleanly.

### Hook lifecycle: before and after

MELODI should support lifecycle hooks such as:

```text
before_create
after_create
before_update
after_update
before_delete
after_delete
```

Examples:

```text
base.contact.before_delete
base.contact.after_delete
```

#### before_delete

This hook allows other modules to:

- verify dependencies,
- block deletions,
- validate business rules,
- prepare related operations.

A `before_delete` hook may abort the process.

#### after_delete

This hook runs after the delete has happened. It may be used to:

- clean related data,
- clear derived records,
- update indexes,
- store activity logs,
- trigger secondary processing.

### Example after-delete reaction

If the business rules allow deleting a contact, then after:

```text
base.contact.after_delete
```

`commerce` may do:

```python
@hook("base.contact.after_delete")
async def handle_contact_deleted(contact):
    await Invoice.where(
        Invoice.customer_id == contact.id
    ).update(
        customer_id=None
    )
```

The module `commerce` decides how to react; `base` does not need to know every consumer.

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

## 4. Quick start for a new module

Use this sequence when creating a module:

1. Create `modules/<module_name>/`.
2. Add `infos.json` with metadata and dependencies.
3. Create `config.py` if the module needs runtime configuration.
4. Create the model layer.
5. Create repositories and services.
6. Create controllers for web and API routes.
7. Implement `module.py` with lifecycle registration.
8. Register permissions, actions, listeners, routes, and navigation.
9. Add payload contracts and validation.
10. Run validation checks and ensure the module respects the project rules.

> Rule: if a feature can be implemented through a hook, prefer the hook over direct coupling.

## 5. Directory structure and module requirements

A business module must be created under:

```text
modules/<module_name>/
```

The standard structure is:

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

At minimum, each module should contain:

- `infos.json` for metadata and dependencies
- `module.py` for registration, hooks, routes, and permissions
- `controllers/` for HTTP/API handlers
- `models/` for persistence models
- optional `repositories/` and `services/` for logic separation

## 6. Module metadata and dependencies

Each module must declare metadata in `infos.json`:

```json
{
  "version": "1.0",
  "name": "wallet",
  "title": "MELODI Wallet",
  "description": "Gestion des portefeuilles numériques.",
  "depends": [
    "base",
    "currency"
  ]
}
```

Module dependencies serve to guarantee:

- loading order,
- required functionality availability,
- installation consistency.

Dependencies do not allow direct imports across business modules. Communication must continue to pass through hooks only.

Rules:

- declare dependencies as a list of module names,
- the module manager loads dependencies before the current module,
- installation fails if a required dependency is missing.

## 7. Database conventions and table prefixes

Each module owns its SQL table prefix. Use a consistent pattern like:

```python
from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "wallet"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)

class WalletTables(BaseModuleTables):
    WALLETS = f"{PREFIX_TABLE}wallets"
    TRANSACTIONS = f"{PREFIX_TABLE}transactions"
```

Models must use these prefixed constants rather than raw ad hoc table names.

Database interaction rules:

- no heavy ORM layer is used for queries; use the custom async DB wrapper,
- use `await app.db.execute(...)` and similar async calls,
- schema creation may use `await app.db.create_all(Model)`,
- schema changes such as adding columns require raw `ALTER TABLE` statements.

## 8. Code style and conventions

- Always async: route handlers and I/O-driven calls must be async.
- Prefix route handlers with `async def`.
- Use `await` for DB queries, file reads/writes, and network calls.
- Never use blocking calls such as `time.sleep()` in request or task flows.
- Keep frontend styling polished and modern: responsive layouts, subtle hover states, consistent color systems, and crisp UI treatment.
- Prefer explicit, readable names over clever abstractions.
- Keep business logic in services or repositories, not in route handlers.

### 8.1 Admin and API routing

Admin and API routers do not support action routes with a dynamic path segment followed by a nested action, such as `/workflows/<id>/download`. Register a fixed action path instead and pass the identifier as a query parameter:

```python
router.add_route("/workflows/download", download_workflow_file, methods=["GET"])
```

Call the route with the identifier in the query string, for example `/api/melodi_automation/workflows/download?id=1`, and read it from `request.args` in the handler. Do not include the query string in the path passed to `add_route`.

### 8.2 Design System standard and UI guidelines

MELODI provides a centralized, reusable, customizable, and extensible Design System rooted in the `base` module (`base/static/design_system/tokens.css`, `base/static/design_system/components.css`, and `base/templates/design_system/components/`).

#### 1. Mandatory UI Priority
- **Prioritize the central Design System**: Modules must systematically prioritize using the central Design System components (`base.components.ds_*` factory functions or `.ds-*` CSS classes) to construct their user interfaces. This guarantees visual consistency, clean aesthetics, accessibility, and uniform ergonomics across all ERP modules.
- Available component categories include:
  - Layout & Structure: `Container`, `Row`, `Column`, `Grid`, `Stack`, `Divider`, `Spacer`, `Card`, `Section`, `PageHeader`, `Tabs`, `Accordion`, `Collapse`
  - Navigation: `AppLayout`, `Header`, `Sidebar`, `NavigationMenu`, `Breadcrumb`, `Pagination`, `DropdownMenu`, `UserMenu`, `SearchBar`, `CommandPalette`
  - Actions: `Button`, `IconButton`, `ButtonGroup`, `Link`, `ActionMenu`, `Toggle`
  - Forms: `Form`, `FormField`, `Input`, `Select`, `Checkbox`, `Switch`, `DatePicker`, `SearchInput`, etc.
  - Data & Tables: `Table`, `DataTable`, `List`, `StatCard`, `ProgressBar`, `Avatar`, `Badge`, `StatusBadge`, `Timeline`, `EmptyState`
  - Dialogs & Feedback: `Modal`, `Dialog`, `Drawer`, `Alert`, `Toast`, `Notification`, `Spinner`, `Skeleton`, `ErrorState`, `SuccessState`
  - ERP Business: `RecordHeader`, `RecordDetails`, `RecordActions`, `RecordStatus`, `ActivityFeed`, `AuditLog`
  - Dashboard: `Chart`, `DashboardGrid`, `DashboardWidget`, `KPIWidget`
  - System & Theme: `ThemeSwitcher`, `LanguageSwitcher`, `PermissionGate`

#### 2. Specific Business Components & Strict Token Compliance
- **Bespoke business components**: If a module requires specialized, bespoke business components that do not exist in the Design System library (such as an interactive industrial pipeline diagram, specialized warehouse map, or proprietary flowchart), it may declare custom markup and templates.
- **Strict token compliance**: Any custom business component or styling **must strictly respect and use base Design Tokens** (`var(--ds-*)` for colors, surfaces, text, spacing, borders, shadows, radii, and typography). Hardcoding raw ad-hoc values (e.g. `#002a4e`, `#ef4444`, `16px`, `8px radius`) without referencing the base CSS variables is forbidden. This ensures that global theme customization, branding, and dark mode propagate seamlessly to all modules.

#### 3. Asset Management and Deduplication
- Do not manually duplicate `<link rel="stylesheet">` tags for global styles inside page templates.
- When creating custom components, declare required CSS/JS via `component.require_css(...)` and `component.require_js(...)`. The `AssetManager` automatically deduplicates assets and renders them in order of priority at the layout level.

#### 4. Zero-Bootstrap Architecture
- **Bootstrap is strictly forbidden**: Bootstrap CSS and Bootstrap JS have been completely eliminated from MELODI. Do not include, link, or reintroduce `bootstrap.min.css` or `bootstrap.bundle.min.js`.
- **Native UI Engine**: Interactive behaviors (Modals, Tabs, Collapse, Alerts, Dropdowns) are driven 100% natively by the MELODI Design System and `base.js`. A drop-in vanilla compatibility layer (`window.bootstrap`) is provided for seamless interoperability with legacy script calls.

## 9. Security and context awareness

Important safeguards for agents:

- Handle `RuntimeError: Not within a request context` carefully, especially in WebSocket handlers and polling tasks.
- Only access `request.args` when a valid HTTP request context is active.
- Use the event architecture rather than direct coupling between modules.
- Respect executable scripts and shebangs; bash scripts require a valid shebang such as `#!/bin/bash` and correct execution permissions.
- Validate user input before writing to the database or publishing events.

## 10. Application entry and execution

- Run the app with `python3 main.py` or `./dev.sh`.
- The application entry point is `main.py`, which starts `core.Application()`.

## 11. Module entry point pattern

Each module must inherit from `ApplicationModule` and register its lifecycle in the `load()` method.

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

The lifecycle order is always:

1. permissions,
2. migrations,
3. hooks,
4. routes,
5. navigation.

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

Use filters when you want to transform or enrich an object while it moves through a pipeline.

Declaration:

```python
self.app.hook_manager.filter.register(
    "base",
    "user.display_name",
    self.format_name
)
```

Execution:

```python
name = await self.app.hook_manager.filter.execute(
    "base",
    "user.display_name",
    name
)
```

Rules:

- filter = transformation pattern,
- they receive the current value and return a modified value,
- do not mutate state in a way that hides side effects.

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
async with self.app.db.transaction():

    invoice = await InvoiceRepository.create(...)

    await self.app.event_bus.publish(
        "invoice",
        "invoice.created",
        payload
    )
```

Rules:

- publish events only after validation succeeds,
- never emit an event for a canceled/rolled back operation,
- keep transaction scope as narrow as possible,
- do not perform external side effects inside the transaction unless explicitly required.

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

## 17. Navigation registration

Navigation is registered in `load()`.

```python
self.register_navigation(
    id="wallet_root",
    label="Wallet",
    icon="name=account_balance_wallet&fill=white",
    url="/admin/wallet",
    priority=60
)
```

Navigation IDs must be unique.

## 18. Minimal module template

A minimal module should look like this:

```python
from core.module import ApplicationModule, Permission

class ExampleModule(ApplicationModule):

    def _get_permissions(self):
        return [
            Permission(self, "example:read", "Read examples"),
            Permission(self, "example:write", "Write examples"),
        ]

    async def run_dev_migrations(self):
        from modules.example.models.models import ExampleModel
        await self.app.db.create_all([ExampleModel])

    def _register_routes(self):
        pass

    def _register_actions(self):
        pass

    def _register_event_listeners(self):
        pass

    def _register_navigation(self):
        pass

    async def load(self):
        self.permissions = self._get_permissions()

        if self.app.server.app.debug:
            await self.run_dev_migrations()

        self._register_actions()
        self._register_event_listeners()
        self._register_routes()
        self._register_navigation()
```

And for `infos.json`:

```json
{
  "version": "1.0",
  "name": "example",
  "title": "MELODI Example",
  "description": "Example module",
  "depends": ["base"]
}
```

## 19. Anti-patterns and forbidden practices

The following are prohibited:

- direct imports from another business module (`from modules.invoice.models import InvoiceModel`)
- direct DB writes without respecting table prefixes and DB wrapper patterns
- `time.sleep()` in request or task flows
- publishing events before a transaction is validated
- route handlers containing business logic instead of delegating to services
- unvalidated payloads on event or action handlers
- calling `request.args` outside a valid HTTP request context
- registering navigation IDs that are not unique
- hardcoding raw colors/styles or ignoring central Design System components (`.ds-*`)
- creating bespoke UI components without strictly adhering to base Design Tokens (`var(--ds-*)`)
- manual stylesheet duplication in page templates instead of using `AssetManager`
- importing, linking, or reintroducing Bootstrap (CSS or JS) in templates or modules

## 20. Common pitfalls

Common mistakes to avoid:

- forgetting to add module dependency declarations
- creating hooks without contract documentation
- using event semantics for request/response flows
- using action semantics for notifications
- creating modules that rely on hidden coupling to other modules
- skipping migration or permission registration
- using sync file or network calls in async handlers
- assuming listeners are always available when an event is emitted

## 21. Validation checklist

Before considering a module complete, verify that:

- [ ] standard structure is respected,
- [ ] `infos.json` exists,
- [ ] tables are prefixed,
- [ ] permissions are declared,
- [ ] routes are registered,
- [ ] navigation is registered,
- [ ] Design System components (`.ds-*`) or base tokens (`var(--ds-*)`) are prioritized for UI consistency,
- [ ] no direct business-module imports are used,
- [ ] inter-module communication occurs only through hooks,
- [ ] persistent events are used when needed,
- [ ] payloads are documented,
- [ ] transactions are used for critical operations,
- [ ] code is fully asynchronous,
- [ ] no blocking calls are present,
- [ ] the module can be loaded without hidden dependencies.

## 22. Standard workflow

1. Create `modules/<module_name>/`.
2. Add `infos.json`.
3. Define `config.py`.
4. Create models.
5. Create repositories.
6. Create services.
7. Create web and API controllers.
8. Assemble the module in `module.py`.
9. Register permissions, hooks, routes, and navigation.
10. Document payload contracts.
11. Test event flow and transaction safety.
12. Validate the checklist.

All modules generated by an AI agent must comply with this specification to remain compatible with MELODI's modular architecture.

## 23. Operational summary for AI agents

When working on the repo:

- favor the existing modular architecture,
- do not patch `core/` unless explicitly requested,
- implement features in `modules/` whenever possible,
- build and style all module UI using the central Design System components and base Design Tokens,
- prefer async patterns,
- communicate across modules through event, action, and filter hooks,
- validate behavior with the repository's existing tests and application flows before claiming completion,
- prefer explicit contracts and clear responsibilities over clever shortcuts.
