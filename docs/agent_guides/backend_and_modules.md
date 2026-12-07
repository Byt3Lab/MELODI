# MELODI Agent Guide — Backend, Modules, DB & API-First

> Retour à l'index principal : [AGENTS.md](../../AGENTS.md)

## 4. Quick start for a new module

Use this sequence when creating a module:

1. Create `modules/<module_name>/`.
2. Add `infos.json` with metadata and dependencies.
3. Create `config.py` if the module needs runtime configuration.
4. Create the model layer.
5. Create repositories and services.
6. Create API controllers (`controllers/api.py`) exposing services via REST JSON, web controllers (`controllers/web.py`) serving the lightweight HTML shell, Jinja2 templates with skeleton loaders and `t()`/`_()` for every string, and reactive TypeScript components (`static/ts/` ou `static/js/*.ts`) compiled to minified `.js` via `npm run build` for client-side state and data fetching.
7. Implement `module.py` with lifecycle registration.
8. Register permissions, actions, listeners, routes, and navigation, and register inter-module integrations via `await self.integration_with_module(...)`.
9. Add internationalization files in `langs/` (at minimum French `fr` and English `en`).
10. Add payload contracts and validation.
11. Run validation checks and ensure the module respects the project rules.

> Rule: if a feature can be implemented through a hook, prefer the hook over direct coupling.
> Rule: **Safe inter-module integration**: When developing a module that interacts with, hooks into, or extends another module, you MUST ALWAYS use `await self.integration_with_module(module_name, func, contraints)` from the `ApplicationModule` class. Directly registering hooks, listeners, or actions for external modules without this wrapper is strictly prohibited.
> Rule: **Frontend obligatoirement en TypeScript (`.ts`) — Zéro JavaScript pur écrit à la main** : Il est formellement interdit de créer ou d'écrire directement des fichiers `.js` à la main. Tous les développements frontend (composants MelodiJS, stores, routeurs, vues SPA, services, utilitaires) doivent être rédigés en TypeScript (`.ts`), strictement typés, puis compilés via `npm run build` (ou surveillés en continu via `npm run watch`) pour produire les fichiers `.js` co-localisés et minifiés requis par l'ERP.
> Rule: **MelodiJS is the official reactive frontend component framework**. All dynamic user interfaces (interactive data tables, live filters, shopping carts, POS/KDS terminals, SPAs, modals, dynamic forms) MUST be implemented using **MelodiJS** (`base/static/melodiJS/index.js` ou `melodijs.js`). Writing brittle, imperative Vanilla JS DOM manipulation (manual `querySelector`/`innerHTML`/`appendChild` spaghetti) is strictly prohibited.
> Rule: **Mandatory Source Code Inspection of MelodiJS before Implementation**: Developers and AI agents MUST systematically read and inspect the source code in `base/static/melodiJS/` (`index.js`, `melodijs.js`, `router.js`, `store.js`) BEFORE creating or implementing reactive components or scripts. MelodiJS uses its own reactive engine and an Options API model (`data()`, `methods`, `computed`, `watch`, `mounted()`, delimiters `['[[', ']]']`). Global `window.Vue` or Vue 3 Composition API (`ref()`, `setup()`) DOES NOT EXIST in MELODI and writing `window.Vue` is strictly prohibited. All frontend scripts consuming MelodiJS must use ES module imports (`import { createApp } from '/static/base/melodiJS/index.js';`) and `<script type="module">`.
> Rule: **Module-as-SPA by default (§8.6)**: build every module's UI first as **one Single Page Application (SPA)** (single Jinja2 shell route + `createApp` + `MelodiRouter` in `hash` mode + `MelodiStore`). If the module is too large (distinct audiences, devices, separate contexts, more than ~10–15 views, independent domains), **split it into several SPAs**, each with its own shell, router and store, sharing the same REST API. (PWA features like `manifest.json` or Service Worker are strictly optional and must NOT be created unless explicitly requested).
> Rule: **Delimiter Isolation**: To eliminate collisions with Jinja2's `{{ ... }}`, MelodiJS apps and components MUST systematically use delimiters `['[[', ']]']`. Importing `createApp` from `/static/base/melodiJS/index.js` sets these delimiters automatically by default. Dynamic frontend interpolations are written as `[[ item.name ]]`.
> Rule: Jinja2 serves strictly to build and return the frontend HTML shell instantly (no database queries in web controllers). MelodiJS takes over immediately to fetch data asynchronously via `/api/...` and render it reactively.
> Rule: All client-side HTTP/REST requests MUST be executed using the global client `melodi.api` (or `window.melodi.api`). Writing raw `fetch()` or `XMLHttpRequest` in frontend scripts is strictly prohibited.
> Rule: **Squelettes de Chargement Systématiques & Éradication du FOUC (Code MelodiJS visible)** : Les développeurs et agents IA DOIVENT TOUJOURS utiliser des squelettes de chargement (`.ds-skeleton`, `.ds-skeleton-*` ou `melodi.skeleton.wrap()`) dans les conteneurs HTML initiaux rendus par Jinja2 pour **empêcher formellement l'affichage de code MelodiJS brut encore visible** (interpolations `[[ ... ]]`, directives `v-if`/`v-for` non compilées, ou modales apparaissant furtivement à l'écran avant l'hydratation côté client). Le gabarit HTML Jinja2 doit afficher un squelette de chargement serveur élégant et encapsuler les vues dynamiques (soit via `template: \`...\`` dans le script MelodiJS qui remplace automatiquement le squelette au montage, soit en masquant tout contenu non hydraté). Afficher du HTML avec du code MelodiJS visible ou des conteneurs vides est strictement interdit.
> Rule: **Hybrid UI Architecture**: Use Bootstrap grid and flexbox utility classes (`container`, `row`, `col-*`, `d-flex`, `justify-content-*`, `align-items-*`, `gap-*`, `g-*`, `mb-*`, `mt-*`, `p-*`) to easily structure and facilitate responsive page layouts. Concurrently, use the MELODI Design System (`.ds-card`, `.ds-btn`, `.ds-btn-*`, `.ds-badge`, `.ds-input`, `.ds-table`, `var(--ds-*)`) for 100% of visual styling, components, controls, and colors to harmonize appearance, branding, and dark mode support.
> Rule: never write literal text in HTML templates with the intent of "translating later". Wrap every label immediately with `{{ t('key', 'Fallback') }}`.
> Rule: **Obligation de test systématique du Frontend et des Appels API** : Lors du développement ou de la modification de code frontend (composants MelodiJS, vues SPA, stores, formulaires), il est **OBLIGATOIRE** de tester systématiquement les requêtes API vers le backend (vérification des routes, statuts HTTP 200/201, payloads JSON) ainsi que le fonctionnement du frontend dans le navigateur (ou via tests d'intégration / curl / sessions interactives) afin de détecter immédiatement les bugs, les clés manquantes ou les erreurs console JS, et s'assurer que tout fonctionne parfaitement sans régression.

## 5. Directory structure and module requirements

A business module must be created under:

```text
modules/<editeur>_<nom>/
```

### 5.1 Normalized Module Naming Standard (`<editeur>_<nom>`)

Every module in `modules/` (except the core `base/` module) **MUST** follow the two-part namespaced naming convention separated by the first underscore (`_`):

- **`<editeur>`** (publisher namespace): lowercase alphanumeric identifier (`[a-z][a-z0-9]*`, **no underscores**), e.g., `melodi`, `byt3lab`.
- **`<nom>`** (module name by that publisher): lowercase alphanumeric identifier with optional underscores (`[a-z][a-z0-9_]*`), e.g., `sale`, `suku`, `soko`, `assets_management`.
- **Regex**: `^[a-z][a-z0-9]*_[a-z][a-z0-9_]*$` (enforced by `ModuleManager.is_valid_module_name()`).

Examples:
- `melodi_sale` → publisher `melodi`, module `sale`
- `byt3lab_suku` → publisher `byt3lab`, module `suku`
- `byt3lab_soko` → publisher `byt3lab`, module `soko`
- `melodi_assets_management` → publisher `melodi`, module `assets_management`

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
├── langs/
│   ├── fr/
│   │   ├── infos.json
│   │   └── messages.json
│   └── en/
│       ├── infos.json
│       └── messages.json
├── static/
├── templates/
└── tests/
    ├── __init__.py
    └── test_<nom_du_module>.py
```

At minimum, each module should contain:

- `infos.json` for metadata and dependencies
- `module.py` for registration, hooks, routes, and permissions
- `controllers/` for HTTP/API handlers
- `models/` for persistence models
- `langs/` with language packs for at least `fr` (French) and `en` (English)
- `tests/` for all unit and integration tests specific to this module (never place module tests in the root `tests/` directory, which is reserved exclusively for `core/` and `base/`)
- optional `repositories/` and `services/` for logic separation

## 6. Module metadata, dependencies, and Central Vendor Management

Each module must declare metadata in `infos.json`:

```json
{
  "version": "1.0",
  "name": "wallet",
  "title": "MELODI Wallet",
  "description": "Gestion des portefeuilles numériques.",
  "depends": [
    "base",
    "melodi_currency"
  ],
  "depends_python": [
    "stripe>=10.0.0,<11.0.0",
    "cryptography>=41.0.0"
  ]
}
```

### 6.1 Inter-module dependencies (`depends`)

Module dependencies serve to guarantee:
- loading order,
- required functionality availability,
- installation consistency.

Dependencies do not allow direct imports across business modules. Communication must continue to pass through hooks only (`await self.integration_with_module(...)`).

Rules:
- declare dependencies as a list of module names (`"depends": ["base", "melodi_currency"]`),
- the module manager loads dependencies before the current module,
- installation fails if a required dependency is missing.

### 6.2 Python third-party dependencies and Central Vendor Management (`depends_python`)

MELODI uses a **centralized, hybrid vendor dependency management architecture** (`CentralVendorManager` in `core/module/vendor_manager.py`) to manage third-party Python packages declared in `"depends_python"`:

1. **Format in `infos.json`**:
   Declared as a clean list of PEP-508 requirement strings:
   ```json
   "depends_python": ["stripe>=10.0,<11.0", "redis>=5.0"]
   ```

2. **Central `/vendor/` Store (Ignored by Git)**:
   - Root: `/vendor/` (ignored by Git in `.gitignore`).
   - Shared packages: installed directly into `/vendor/` so compatible packages are shared and deduped across modules.
   - Conflict isolation: when two modules require incompatible versions of the same package, the conflicting module is automatically isolated in `/vendor/isolated/<module_name>/`.
   - Registry Manifest: `/vendor/manifest.json` tracks all installed packages, their versions, and consumer modules.

3. **Runtime Scoped Importer (`ScopedVendorImporter`)**:
   - Registered at the head of `sys.meta_path`.
   - When a module executes, the importer dynamically inspects the call stack to identify the calling module and resolves packages from its private `/vendor/isolated/<module>/` directory before falling back to shared `/vendor/`.

4. **Lifecycle & CLI Pilot**:
   - Automatically invoked during module installation (`ModuleService.install_module`) and loaded before module startup (`ModuleManager.load_module`).
   - CLI management script: `python scripts/install_module_dependencies.py`
     - `--status`: displays full vendor inventory, shared packages, and isolated modules.
     - `--module <name>`: resolves and installs dependencies for a specific module.
     - `--clean`: purges orphaned packages that are no longer referenced by any active module.

## 7. Database conventions, table prefixes, and mandatory element naming

Database objects in PostgreSQL (tables, constraints, indexes, sequences, types) share namespace boundaries. In MELODI, because modules are modular, hot-pluggable, and allow customizable table prefixes (`core_prefix_table`), **ALL database elements must be dynamically prefixed**. Hardcoding static, un-prefixed names will lead to collision errors such as `DuplicateTableError: relation "uq_..." already exists`.

### 7.1 Dynamic table prefixes and BaseModuleTables

Each module owns its SQL table prefix derived dynamically via `get_prefix_table(MODULE_NAME)`. Table names must NEVER be hardcoded as raw string literals in models. Always declare a tables constants class inheriting from `BaseModuleTables`:

```python
from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "wallet"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)

class WalletTables(BaseModuleTables):
    WALLETS = f"{PREFIX_TABLE}wallets"
    TRANSACTIONS = f"{PREFIX_TABLE}transactions"
    TRANSFERS = f"{PREFIX_TABLE}transfers"
```

Models must use these prefixed constants rather than raw ad hoc table names:

```python
class WalletModel(Model):
    __tablename__ = WalletTables.WALLETS
```

### 7.2 Mandatory dynamic prefixing for all database elements

> **MANDATORY RULE**: NEVER define a constraint, index, enum, trigger, or sequence with a hardcoded static string (e.g. `name="uq_code"` or `name="ix_status"`). **Every database element name MUST embed the prefixed table name constant.**

In PostgreSQL, constraint and index names share relation identifier namespaces within the schema. If a constraint is named statically without the prefixed table constant, table creation fails with:
`ProgrammingError: relation "uq_..." already exists` whenever prefixes change, multiple modules exist, or schemas are re-initialized.

#### Standard naming conventions

Use the following strict naming formulas for all database objects:

| Database Object | Prefix Formula | Example |
| :--- | :--- | :--- |
| **Table** | `f"{PREFIX_TABLE}{name}"` | `f"{PREFIX_TABLE}wallets"` (`ml_wallet_wallets`) |
| **Unique Constraint** | `f"uq_{TABLE_NAME}_{column(s)}"` | `f"uq_{WalletTables.WALLETS}_account_number"` |
| **Index** | `f"ix_{TABLE_NAME}_{column(s)}"` | `f"ix_{WalletTables.WALLETS}_user_id_status"` |
| **Check Constraint** | `f"ck_{TABLE_NAME}_{condition}"` | `f"ck_{WalletTables.WALLETS}_balance_positive"` |
| **Foreign Key Constraint** | `f"fk_{TABLE_NAME}_{column}"` | `f"fk_{WalletTables.TRANSACTIONS}_wallet_id"` |
| **Primary Key** | `f"pk_{TABLE_NAME}"` | `f"pk_{WalletTables.WALLETS}"` |
| **Custom Enum / Type** | `f"{PREFIX_TABLE}{name}"` | `f"{PREFIX_TABLE}wallet_status_enum"` |
| **Trigger / Sequence** | `f"tr_{TABLE_NAME}_{action}"` | `f"tr_{WalletTables.WALLETS}_audit"` |

#### Code Example: Correct Model declaration with prefixed constraints and indexes

```python
from sqlalchemy import Column, String, Integer, Numeric, Boolean, UniqueConstraint, Index, CheckConstraint
from core.orm import Model
from .tables import WalletTables

class WalletModel(Model):
    __tablename__ = WalletTables.WALLETS

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=False)
    account_number = Column(String(50), nullable=False)
    balance = Column(Numeric(15, 2), default=0.0)
    is_active = Column(Boolean, default=True)

    # MANDATORY: All constraints and indexes MUST dynamically use WalletTables.WALLETS
    __table_args__ = (
        UniqueConstraint(
            "account_number",
            name=f"uq_{WalletTables.WALLETS}_account_number"
        ),
        CheckConstraint(
            "balance >= 0",
            name=f"ck_{WalletTables.WALLETS}_balance_positive"
        ),
        Index(
            f"ix_{WalletTables.WALLETS}_user_id_active",
            "user_id",
            "is_active"
        ),
    )
```

```python
# Geo Model Example (Multi-column unique constraint with dynamic table prefix):
class GeoRegionModel(Model):
    __tablename__ = BaseTables.GEO_REGIONS

    id = Column(String(100), primary_key=True)
    country_id = Column(String(3), nullable=False)
    name = Column(String(100), nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "country_id",
            "name",
            name=f"uq_{BaseTables.GEO_REGIONS}_country_name"
        ),
    )
```

### 7.3 Database interaction rules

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

### 8.2 API-First architecture standard and multi-client readiness

MELODI requires an **API-First development philosophy**. Every business feature must be conçue and implemented with the mindset that the web user interface is only **one of multiple possible clients** (mobile iOS/Android applications, third-party integrations, background automated workers, CLI tools, external B2B partners).

#### 1. Core Rule: Decouple Logic from HTTP Presentation
- **Never embed business calculations, persistence logic, or database queries inside Web Controllers**: Web route handlers (`controllers/web.py`) must only return the fast HTML shell. They must NEVER query the database or invoke heavy repository methods to pass data dictionaries or lists directly to `render_template`.
- **Implement business capabilities in Services**: All business operations (creation, validation, filtering, calculations, status transitions) must reside in dedicated service classes (`services/`).
- **Expose every capability via `APIRouter`**: Each service capability must be exposed as clean, RESTful JSON endpoints (`controllers/api.py`).

#### 2. Architecture Symmetry Pattern
```text
           ┌──────────────────────┐
           │ Business Service     │
           │ (services/orders.py) │
           └──────────┬───────────┘
                      │
       ┌──────────────┴──────────────┐
       ▼                             ▼
┌──────────────┐              ┌──────────────┐
│  API Router  │              │  Web Router  │
│ (/api/orders)│              │  (/orders)   │
└──────┬───────┘              └──────┬───────┘
       │                             │
 ┌─────┴──────────┐                  ▼
 ▼                ▼             Fast HTML Shell
Mobile App    External API      (Jinja2 layout + i18n)
(iOS/Android) (B2B/Partners)         │
                                     ▼ (client-side fetch)
                                Hydrated UI via API
```

#### 3. Standard JSON API Contracts
- API endpoints must return structured JSON with consistent envelopes and proper HTTP status codes:
  ```json
  {
    "success": true,
    "data": { ... },
    "meta": { "total": 120, "page": 1, "per_page": 20 }
  }
  ```
  On errors:
  ```json
  {
    "success": false,
    "error": {
      "code": "VALIDATION_FAILED",
      "message": "The email provided is invalid.",
      "details": { "email": ["Invalid format"] }
    }
  }
  ```
- **JWT & Session Auth Compatible**: Endpoints mounted on `APIRouter` must support stateless token authentication (Bearer JWT) alongside cookie/session auth, allowing mobile clients and headless integrations to authenticate effortlessly.

#### 4. Frontend-Backend Decoupling: Ultra-Fast Shell (Jinja2) + Dynamic Client API Hydration

> **MANDATORY ARCHITECTURE RULE**: Web controllers and Jinja2 templates **MUST NEVER directly load data from the database or execute business queries** to populate tables, lists, cards, or widgets.
> 
> **Jinja2 serves ONLY to build and return the frontend HTML shell as quickly as possible.**
> The client-side frontend (JavaScript) then immediately takes over, calls the REST API asynchronously (`/api/...`), and renders the data dynamically into the page.

##### Why this separation is strictly mandatory:
1. **Instant First Paint & Ultra-Fast TTFB**: The server returns the HTML skeleton in sub-milliseconds without waiting for database queries, table joins, aggregations, or external network I/O.
2. **Single Source of Truth**: Business logic, data filtering, pagination, and data formatting exist in one place only: the Service and API layer. There is zero duplicated logic between Web Controllers and API Controllers.
3. **Multi-Client Consistency**: The exact same REST API endpoints that power the web interface can be directly consumed by mobile apps (iOS/Android), background workers, external microservices, and AI agents.
4. **Fluid Reactive UX**: The user immediately sees the interface layout and skeleton loaders (`.ds-skeleton`), followed by progressive client-side rendering, smooth client-side filtering, sorting, pagination, and real-time updates without jarring full-page reloads.

##### Division of Responsibilities:

| Layer | File / Tool | Role & Strict Boundaries |
| :--- | :--- | :--- |
| **Web Controller** | `controllers/web.py` | **Zero data queries.** Only validates user session/permissions and immediately calls `render_template(...)` with static view context (page title, module config, breadcrumbs). |
| **HTML Template** | `templates/<module>/index.html` | **Jinja2 HTML shell only.** Renders layout, containers, placeholders, skeleton loaders (`.ds-skeleton`), translated labels with `t()`, and container markup with data attributes (e.g. `data-api-url="/api/orders"`). |
| **Business Service** | `services/<module>_service.py` | Contains 100% of the domain logic, database operations, filtering, calculations, and validations. |
| **API Controller** | `controllers/api.py` | Exposes REST endpoints (`/api/<module>/...`) returning standardized JSON data (`{ "success": true, "data": [...] }`). |
| **Client-Side JS** | `static/js/<module>.js` | Listens to `DOMContentLoaded`, makes asynchronous `fetch()` requests to the REST API, parses JSON, and dynamically creates or updates DOM elements using the Design System (`.ds-*`). |

##### Code Example: The Shell + API Hydration Pattern

**1. Web Controller (`controllers/web.py`) — Fast shell, NO DB query:**
```python
from core.router import WebRouter
from core.auth import login_required
from quart import render_template

router = WebRouter()

@router.get("/orders")
@login_required
async def orders_page():
    # FORBIDDEN: Do NOT call order_service.get_orders() or database queries here!
    # Jinja2 serves strictly as a fast layout shell.
    return await render_template(
        "orders/index.html",
        page_title="orders.title"
    )
```

**2. Jinja2 Template (`templates/orders/index.html`) — Fast skeleton + i18n:**
```html
{% extends "base/admin_layout.html" %}

{% block content %}
<div class="ds-page-header">
    <h1 class="ds-title">{{ t('orders.management_title', 'Gestion des Commandes') }}</h1>
    <button class="ds-button ds-button--primary" id="btn-create-order">
        {{ t('orders.btn_create', 'Nouvelle commande') }}
    </button>
</div>

<!-- Dynamic data container with loading skeleton -->
<div class="ds-card" id="orders-container" data-api-url="/api/orders">
    <div class="ds-loading-skeleton" id="orders-skeleton">
        <div class="ds-skeleton ds-skeleton--text"></div>
        <div class="ds-skeleton ds-skeleton--table"></div>
    </div>
    <div id="orders-content" class="ds-hidden">
        <table class="ds-table" id="orders-table">
            <thead>
                <tr>
                    <th>{{ t('orders.table.reference', 'Référence') }}</th>
                    <th>{{ t('orders.table.customer', 'Client') }}</th>
                    <th>{{ t('orders.table.total', 'Total') }}</th>
                    <th>{{ t('orders.table.status', 'Statut') }}</th>
                    <th>{{ t('orders.table.actions', 'Actions') }}</th>
                </tr>
            </thead>
            <tbody id="orders-tbody">
                <!-- Dynamically injected via client-side JavaScript -->
            </tbody>
        </table>
    </div>
</div>
{% endblock %}

{% block scripts %}
<script src="{{ url_for('orders.static', filename='js/orders.js') }}"></script>
{% endblock %}
```

**3. API Controller (`controllers/api.py`) — Delivers JSON data via Service:**
```python
from core.router import APIRouter
from core.auth import login_required
from ..services.order_service import OrderService

api_router = APIRouter(prefix="/api/orders")

@api_router.get("/")
@login_required
async def list_orders():
    service = OrderService()
    orders = await service.get_orders_list()
    return {
        "success": True,
        "data": [order.to_dict() for order in orders]
    }
```

**4. Client-side JS (`static/js/orders.js`) — Hydrates the UI with `melodi.api` & `melodi.skeleton`:**
```javascript
document.addEventListener("DOMContentLoaded", async () => {
    const container = document.getElementById("orders-container");
    const tbody = document.getElementById("orders-tbody");
    const apiUrl = container.dataset.apiUrl;

    // Use melodi.skeleton.wrap for seamless loading state & smooth fade-in
    await melodi.skeleton.wrap(container, async () => {
        try {
            // Fetch via melodi.api with customizable SWR cache & deduplication
            const res = await melodi.api.get(apiUrl, {
                cache: {
                    strategy: 'stale-while-revalidate',
                    ttl: 60000, // 1 min cache
                    tags: ['orders'],
                    onUpdate: (freshData) => renderOrders(freshData.data)
                }
            });

            renderOrders(res.data);
        } catch (err) {
            // melodi.api automatically displays an error toast if desired
            console.error("Failed to load orders:", err);
            container.innerHTML = `<div class="ds-alert ds-alert--danger">Erreur lors du chargement des commandes.</div>`;
        }
    });

    function renderOrders(orders) {
        if (!orders || orders.length === 0) {
            tbody.innerHTML = `<tr><td colspan="5" class="ds-text-center">Aucune commande trouvée.</td></tr>`;
            return;
        }

        tbody.innerHTML = orders.map(order => `
            <tr>
                <td><strong>${escapeHtml(order.reference)}</strong></td>
                <td>${escapeHtml(order.customer_name)}</td>
                <td>${order.total_amount} €</td>
                <td><span class="ds-status-badge ds-status-badge--${order.status_class}">${escapeHtml(order.status_label)}</span></td>
                <td>
                    <button class="ds-button ds-button--sm ds-button--ghost" onclick="viewOrder('${order.id}')">
                        Détails
                    </button>
                </td>
            </tr>
        `).join("");
    }
});
```

#### 5. Universal Frontend API Client & Customizable Cache Reference (`melodi.api`)

MELODI includes a globally available client-side toolkit on `window.melodi.api`, `window.melodi.cache`, and `window.melodi.skeleton` (also aliased under `window.mljs.*`).

> [!IMPORTANT]
> **MANDATORY FRONTEND STANDARD FOR AI AGENTS & DEVELOPERS**:
> 1. **Client-side HTTP Calls**: You **MUST ALWAYS** use `melodi.api` (`melodi.api.get`, `post`, `put`, `patch`, `delete`, `upload`) for all API requests. Writing raw `fetch(...)` or `XMLHttpRequest` calls in module frontend scripts is **strictly forbidden**. `melodi.api` automatically handles CSRF tokens, Bearer auth, query string formatting, in-flight request deduplication, standard error payloads, and Toast notifications.
> 2. **Loading States**: You **MUST ALWAYS** use the Skeleton Loaders system (`.ds-skeleton-*` or `melodi.skeleton.wrap()`) while awaiting API responses. Leaving blank pages, empty containers, or raw spinner blocks is **strictly forbidden**.

##### Core HTTP Methods:
- `melodi.api.get(url, { params, cache, ...options })`
- `melodi.api.post(url, body, options)`
- `melodi.api.put(url, body, options)`
- `melodi.api.patch(url, body, options)`
- `melodi.api.delete(url, options)`
- `melodi.api.upload(url, formData, options)`

##### Automated Features:
- **Automatic Headers**: Automatically sets `Accept: application/json`, `X-Requested-With: XMLHttpRequest`, and auto-detects CSRF tokens (`meta[name="csrf-token"]`) & Bearer tokens (`localStorage.getItem('melodi_token')`).
- **In-Flight Request Deduplication**: Simultaneous requests to the exact same GET endpoint share the single network promise, preventing double-fetching.
- **Error Handling & Toasts**: Automatically throws structured `MelodiAPIError` on HTTP errors or when `{ success: false }`. Displays a Design System error toast automatically unless `notifyOnError: false` is passed.
- **Success Toasts**: Pass `notifyOnSuccess: "Enregistré !"` on mutations to display an automatic confirmation toast.
- **Timeout & Cancellation**: Built-in 30s timeout via `AbortController`, configurable per request via `timeout: 10000`.

##### Customizable Cache Engine (`melodi.api.cache`):
- **Strategies**:
  - `'stale-while-revalidate'` (default): Returns cached data instantly (0ms), refetches in background, and calls `onUpdate(freshData)` if changed.
  - `'cache-first'`: Returns valid cache if present, otherwise network.
  - `'network-first'`: Network first, falls back to cache on failure.
  - `'network-only'`: Bypasses cache.
- **Storage Drivers**:
  - `'memory'` (default): RAM map, cleared on full page reload.
  - `'session'`: `sessionStorage`, survives page navigation in the tab.
  - `'local'`: `localStorage`, persists across browser sessions.
- **TTL & Tag Invalidation**:
  - Configure duration: `ttl: 5 * 60 * 1000` (5 minutes).
  - Invalidate by tag: `melodi.api.cache.invalidateTag('orders')`.
  - Invalidate by pattern: `melodi.api.cache.invalidatePattern('/api/orders*')`.
  - Auto-invalidation: Executing `POST`, `PUT`, `PATCH`, or `DELETE` on a resource automatically invalidates cached GET requests for that resource.

##### Skeleton Loaders Toolkit (`.ds-skeleton-*` & `melodi.skeleton`):
- **Atomic CSS Shapes**: `.ds-skeleton-text`, `.ds-skeleton-title`, `.ds-skeleton-avatar`, `.ds-skeleton-button`, `.ds-skeleton-badge`, `.ds-skeleton-thumbnail`.
- **Pre-composed Presets**: `.ds-skeleton-table`, `.ds-skeleton-card`, `.ds-skeleton-list`, `.ds-skeleton-stat`, `.ds-skeleton-form`.
- **Helper Generator**:
  - `melodi.skeleton.table({ rows: 5, cols: 4 })`
  - `melodi.skeleton.card()`
  - `melodi.skeleton.list({ items: 4 })`
  - `melodi.skeleton.stat()`
  - `melodi.skeleton.form({ fields: 3 })`
- **Loading Transition Wrapper**:
  - Wrap any container with `.ds-loading-wrapper` and `.is-loading` (or `data-loading="true"`).
  - Use `melodi.skeleton.wrap('#my-container', async () => { ... })` for automated loading toggle and smooth fade-in.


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

    async def _setup_base_integration(self):
        # Hooks, filters, or event listeners targeting the 'base' module
        pass

    async def load(self):
        self.permissions = self._get_permissions()

        if self.app.server.app.debug:
            await self.run_dev_migrations()

        self._register_actions()
        self._register_event_listeners()
        self._register_routes()
        self._register_navigation()

        # Inter-module integration: ALWAYS use integration_with_module
        await self.integration_with_module("base", self._setup_base_integration)
```

The lifecycle order is always:

1. permissions,
2. migrations,
3. internal hooks (actions, filters, internal listeners),
4. routes,
5. navigation,
6. inter-module integrations (`await self.integration_with_module(...)`).


## 17. Navigation registration

Navigation is registered in `load()`. Favor icons from `base/static/icons` via `/static_base_icons`:

```python
# Recommandé : syntaxe query string avec 'icon' (le layout sidebar injecte /static_base_icons?<icon>)
self.register_navigation(
    id="wallet_root",
    label="Wallet",
    icon="name=account_balance_wallet&fill=white",
    url="/admin/wallet",
    priority=60
)

# Alternative explicite avec 'icon_url' direct
self.register_navigation(
    id="stock_root",
    label="Stock",
    icon_url="/static_base_icons?name=inventory_2&fill=%234f46e5",
    url="/admin/stock",
    priority=50
)
```

Navigation IDs must be unique. Always prioritize icons from `base/static/icons` over third-party font classes.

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

    async def _integrate_with_base(self):
        # Register hooks, filters, or event listeners on the 'base' module
        pass

    async def load(self):
        self.permissions = self._get_permissions()

        if self.app.server.app.debug:
            await self.run_dev_migrations()

        self._register_actions()
        self._register_event_listeners()
        self._register_routes()
        self._register_navigation()

        # Inter-module integration: ALWAYS use integration_with_module
        await self.integration_with_module("base", self._integrate_with_base)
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

