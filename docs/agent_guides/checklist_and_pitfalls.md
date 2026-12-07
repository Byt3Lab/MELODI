# MELODI Agent Guide — Anti-Patterns, Pitfalls, Checklist & Workflow

> Retour à l'index principal : [AGENTS.md](../../AGENTS.md)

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
- using Bootstrap visual component styles (`.btn`, `.btn-primary`, `.card`, `.badge`, `.form-control`, `.alert-*`) instead of the central MELODI Design System (`.ds-btn`, `.ds-card`, `.ds-badge`, `.ds-input`, `.ds-alert`), which breaks visual harmony, brand identity, and dark mode support
- importing or linking the full monolithic Bootstrap bundle (`bootstrap.min.css` or `bootstrap.bundle.min.js`); only use the integrated Bootstrap grid and flex utilities (`container`, `row`, `col-*`, `d-flex`, `gap-*`) for responsive layout while styling exclusively with the MELODI Design System
- importing external icon fonts or libraries (e.g. full FontAwesome, Bootstrap Icons, Lucide) or duplicating SVG files inside business modules instead of utilizing the 2,100+ native SVGs in `base/static/icons` via `/static_base_icons`
- hardcoding raw user-facing text strings in templates or controllers without using `t()` / `_()` (deferred translation / "translating later" is strictly prohibited)
- omitting language packs (`langs/fr` and `langs/en`) when creating a module
- embedding core business calculations and database mutations directly into HTML/web route handlers instead of reusable services exposed via API endpoints
- querying the database or loading business data inside web route controllers (`controllers/web.py`) to pass into Jinja2 templates for server-side table/list rendering (Jinja2 must strictly render the ultra-fast HTML skeleton/shell; data must be fetched asynchronously via the REST API by the client-side frontend)
- writing complex, fragile, imperative Vanilla JS DOM manipulation (spaghetti of `document.querySelector`, manual `createElement`, manual innerHTML string concatenation, and manual event bindings) instead of using **MelodiJS** reactive components (`createApp`, `data`, `computed`, `methods`, `v-model`, `v-for`, `v-if`, `@click`)
- importing or bundling heavy third-party frontend frameworks like React, Vue.js runtime, or Angular inside modules; **MelodiJS** is the built-in, zero-build, hot-pluggable standard for all reactive UI and micro-routing
- writing `window.Vue` or relying on an assumed global Vue runtime: `window.Vue` does NOT exist in MELODI runtime. Writing `const { createApp, ref } = window.Vue || {}` is strictly forbidden.
- using Vue 3 Composition API syntax (`setup()`, `ref()`, `reactive()`, `onMounted()`) in client scripts: MelodiJS strictly uses the Options API structure (`data()`, `methods`, `computed`, `watch`, `mounted()`, etc.)
- implementing MelodiJS reactive components without first inspecting the source code in `base/static/melodiJS/` (`index.js`, `melodijs.js`, `router.js`, `store.js`) to adhere strictly to its native API contracts
- loading MelodiJS ES module scripts in HTML without `<script type="module">`, causing browser syntax errors when evaluating `import` statements
- modifying, editing, or patching files in `base/static/melodiJS/`: this directory contains an independent external project; modifying it locally creates version divergence, upstream merge conflicts, and inconsistencies across the ERP. Treat `base/static/melodiJS/` as strictly read-only.
- clashing delimiters between Jinja2 and MelodiJS: forgetting to specify `delimiters: ['[[', ']]']` when instantiating MelodiJS apps or components
- writing raw `fetch()` or `XMLHttpRequest` in module frontend scripts instead of using the standardized `melodi.api` client
- leaving dynamic views blank, empty, or using generic full-page spinners during API data fetching instead of using the Skeleton Loaders system (`.ds-skeleton-*` / `melodi.skeleton.wrap()`)
- afficher du HTML avec du code MelodiJS brut encore visible (interpolations `[[ ... ]]`, directives `v-if`/`v-for`, ou modales flottantes sur l'écran avant le montage client); les gabarits Jinja2 doivent toujours servir des squelettes de chargement serveur élégants dans le conteneur monté (`#app`) et encapsuler les gabarits réactifs (via `template: \`...\`` dans MelodiJS ou masquage de l'état non hydraté) pour éliminer tout effet de flash de contenu non compilé (FOUC)
- deleting records without executing a transactional `before_delete` Filter hook passing the active DB session, preventing third-party modules from validating foreign references, cleaning related records, or vetoing the deletion
- using an asynchronous Event (`app.event_bus.publish`) instead of a synchronous Filter (`execute_filter`) to authorize or block a deletion
- registering inter-module hooks, actions, filters, or event listeners on another module directly in `load()` without wrapping the registration inside `await self.integration_with_module(module_name, func, contraints)`
- assuming an external or optional module is installed, active, or loaded without using `self.integration_with_module(...)`
- building a multi-screen module as a series of separate server-rendered Jinja2 pages (one route + one template per screen) instead of a SPA driven by `MelodiRouter` (hash mode) and `MelodiStore` (§8.6)
- cramming an oversized module (several audiences, devices, or independent domains) into a single monolithic SPA, or going the other way and creating one SPA per screen
- duplicating business logic or API endpoints across the SPAs of the same module instead of sharing one REST API and shared components
- écrire du code frontend en JavaScript pur (`.js`) au lieu de TypeScript (`.ts`) : l'écriture manuelle directe de fichiers `.js` est formellement interdite. Tous les scripts, composants, stores, routeurs et utilitaires frontend doivent obligatoirement être rédigés en `.ts` avec typage strict, puis compilés via `npm run build`
- modifier directement un fichier `.js` généré par la compilation au lieu de son fichier source `.ts` d'origine, entraînant l'écrasement et la perte des modifications lors du prochain build
- écrire des tests spécifiques à un module dans le dossier global racine `tests/` au lieu de `modules/<editeur>_<nom>/tests/` (le dossier racine `tests/` est strictement réservé à `core/` et `base/`)

## 20. Common pitfalls

Common mistakes to avoid:

- forgetting to add module dependency declarations
- creating hooks without contract documentation
- using event semantics for request/response flows
- using action semantics for notifications
- creating modules that rely on hidden coupling to other modules
- registering inter-module hooks or listeners directly in `load()` without `self.integration_with_module()`, causing crashes, race conditions, or missed hooks when modules load in different orders or when optional modules are not installed
- skipping migration or permission registration
- using sync file or network calls in async handlers
- assuming listeners are always available when an event is emitted
- forgetting to create English translations alongside French in `langs/`
- developing features only for the web interface without providing corresponding REST API endpoints for mobile or external clients
- executing database queries in web route controllers and rendering data directly with Jinja2 instead of serving a fast HTML shell and letting client-side JS fetch from the REST API
- writing ad-hoc raw `fetch()` calls with duplicated headers, token lookups, and manual error handling instead of calling the standardized `melodi.api` client
- omitting skeleton loaders on dynamic frontend containers, leading to jarring layout shifts (CLS) and poor user experience
- writing HTML templates with raw literal text hoping to retrofit translations later
- déclarer le travail frontend terminé sans avoir écrit le code en TypeScript (`.ts`) ou en ayant rédigé du JS pur à la main au lieu de compiler via `npm run build`
- modifier un fichier `.js` compilé au lieu du fichier source `.ts` correspondant
- oublier de compiler via `npm run build` ou `npm run watch` après avoir créé ou modifié un fichier `.ts`
- declaring frontend work complete without testing the underlying backend API calls or verifying the UI behavior in the browser, allowing 404/500 errors, payload schema mismatches, or unhandled JavaScript exceptions to slip through

## 21. Validation checklist

Before considering a module complete, verify that:

- [ ] standard structure is respected,
- [ ] `infos.json` exists,
- [ ] tables are prefixed,
- [ ] permissions are declared,
- [ ] routes are registered,
- [ ] navigation is registered,
- [ ] icons systematically leverage the centralized catalog in `base/static/icons/` via `/static_base_icons?name=...` instead of external icon fonts or duplicated SVGs,
- [ ] business logic is centralized in services and exposed via `APIRouter` for multi-client consumption (Web, Mobile, Third-Party),
- [ ] web controllers serve only the lightweight HTML shell instantly without database queries; client-side JS asynchronously fetches data via the API (`/api/...`) and dynamically populates the UI,
- [ ] all client-side HTTP/API calls strictly use the global `melodi.api` client (leveraging cache strategies like SWR when appropriate),
- [ ] all frontend client scripts (composants MelodiJS, stores, routeurs, vues SPA, utilitaires) ont été rédigés exclusivement en **TypeScript (`.ts`)**, et les fichiers `.js` co-localisés ont été compilés et minifiés via `npm run build`, sans aucun fichier `.js` écrit à la main,
- [ ] all frontend API calls (GET, POST, PUT, DELETE) have been tested against backend endpoints, verifying HTTP status codes and payload schema matching,
- [ ] frontend components, views, and forms have been verified in the browser (or via test suite) to ensure zero console errors, smooth reactivity, and proper error handling,
- [ ] the module UI is delivered as a SPA (shell route + `createApp` + `MelodiRouter` hash mode + `MelodiStore`), or split into several coherent SPAs if the module is too large (§8.6),
- [ ] all dynamic loading states systematically use the Skeleton Loaders system (`.ds-skeleton-*` or `melodi.skeleton.wrap()`) without empty container flashes or exposed uncompiled MelodiJS `[[ ... ]]` syntax,
- [ ] Bootstrap grid and flexbox utility classes (`container`, `row`, `col-*`, `d-flex`, `gap-*`, `g-*`, `mb-*`, `p-*`) are used to easily structure and facilitate responsive layouts, while MELODI Design System components (`.ds-*`) and base tokens (`var(--ds-*)`) are strictly used for all visual components, styles, controls, and themes,
- [ ] internationalization packs exist in `langs/` for at least `fr` and `en`,
- [ ] all UI and template text uses `t()` / `_()` with descriptive fallback values without ANY hardcoded literal strings,
- [ ] all translation keys are declared in both `langs/fr/messages.json` and `langs/en/messages.json`,
- [ ] no direct business-module imports are used,
- [ ] inter-module communication occurs only through hooks,
- [ ] all inter-module hook registrations, actions, filters, and listeners are systematically wrapped in `await self.integration_with_module(module_name, func, contraints)`,
- [ ] persistent events are used when needed,
- [ ] payloads are documented,
- [ ] transactions are used for critical operations,
- [ ] entity deletion systematically executes a `before_delete` Filter hook passing the active DB `session` inside an atomic transaction (allowing third-party modules to simulate foreign key constraints, clean up data, or abort with full rollback),
- [ ] code is fully asynchronous,
- [ ] no blocking calls are present,
- [ ] all module-specific tests are placed inside `modules/<editeur>_<nom>/tests/` (and NOT in the root `tests/` directory, which is reserved for `core/` and `base/`),
- [ ] the module can be loaded without hidden dependencies.

## 22. Standard workflow

1. Create `modules/<module_name>/`.
2. Add `infos.json`.
3. Define `config.py`.
4. Create models.
5. Create repositories.
6. Create services.
7. Create API controllers (`controllers/api.py`) exposing service endpoints via standardized REST JSON.
8. Decide the SPA split (one SPA by default, several if the module is too large, §8.6), then create for each SPA: the shell route (`controllers/web.py`), the Jinja2 shell (skeletons & i18n), and author the MelodiJS application **exclusively in TypeScript (`.ts`)** (`static/js/app.ts`, `store.ts` with `MelodiStore`, `router.ts` with `MelodiRouter` in hash mode, `views/*.ts`), compile to minified `.js` via `npm run build`, using `melodi.api` for data fetching.
9. Assemble the module in `module.py`.
10. Register permissions, internal hooks, routes, navigation, and inter-module integrations via `await self.integration_with_module(...)`.
11. Document payload contracts.
12. Test event flow, transaction safety, backend API endpoints, and verify frontend execution in the browser to eliminate console errors and UI bugs.
13. Validate the checklist.

All modules generated by an AI agent must comply with this specification to remain compatible with MELODI's modular architecture.

## 23. Operational summary for AI agents

When working on the repo:

- favor the existing modular architecture,
- do not patch `core/` unless explicitly requested,
- implement features in `modules/` whenever possible,
- build features API-first: web controllers serve only the fast HTML skeleton with Jinja2; client-side JS fetches and renders data dynamically via `melodi.api` and displays loading states via `melodi.skeleton` / `.ds-skeleton-*`,
- **systematically author all frontend scripts in TypeScript (`.ts`) instead of pure JS**; never create or edit `.js` files manually; always compile via `npm run build` or monitor with `npm run watch` to produce co-located minified JavaScript files,
- build module UIs first as a SPA with MelodiJS + MelodiRouter (hash mode) + MelodiStore; split into several SPAs (one per audience, device, or domain) only when the module is too large (§8.6),
- facilitate and improve page layouts using Bootstrap grid and flex utilities (`container`, `row`, `col-*`, `d-flex`, `gap-*`, `g-*`), while harmonizing all visual styles, components, controls, and themes strictly with the central MELODI Design System (`.ds-*`, `var(--ds-*)`),
- systematically use icons from `base/static/icons/` via `/static_base_icons?name=<icon>&fill=<color>` as much as possible for navigation, buttons, and UI components instead of importing external icon sets,
- systematically test backend API endpoints and verify frontend execution in the browser (or via test suite / HTTP checks) whenever developing or modifying frontend features to detect and eliminate bugs early,
- prefer async patterns,
- communicate across modules through event, action, and filter hooks,
- ALWAYS use `await self.integration_with_module(module_name, func, contraints)` when developing a module that integrates with, hooks into, or communicates with any other module,
- validate behavior with the repository's existing tests and application flows before claiming completion,
- prefer explicit contracts and clear responsibilities over clever shortcuts.

