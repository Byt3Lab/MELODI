# MELODI Agent Guide — Frontend SPA, MelodiJS, Design System, TypeScript & SCSS

> Retour à l'index principal : [AGENTS.md](../../AGENTS.md)

### 8.3 Design System standard and UI guidelines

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

#### 4. Architecture Hybride : Mise en page facilitée avec Bootstrap & Harmonisation stylistique avec le Design System MELODI

Pour concilier **simplicité et rapidité de mise en page responsive** d'un côté, et **élégance visuelle harmonisée, thématisable et accessible** de l'autre, MELODI impose une séparation nette et rigoureuse des responsabilités (« Squelette vs Peau ») :

##### 1. Règle d'or : « Mobile-First, Bootstrap pour la Mise en page, Design System pour les Styles »

- **Approche Mobile-First obligatoire** : toujours concevoir et coder l'interface pour mobile en premier (styles de base pensés pour petits écrans, empilement vertical `col-12`, ergonomie tactile), puis enrichir progressivement vers les écrans tablette et PC/desktop (`col-md-*`, `col-lg-*`, `@media (min-width: ...)`) afin de faciliter le design et d'éviter les régressions responsives.

| Rôle | Domaine d'Application | Outils & Classes à utiliser | Ce qui est STRICTEMENT INTERDIT |
| :--- | :--- | :--- | :--- |
| **Mise en page & Structure (Squelette)** | Organisation spatiale, grille responsive 12 colonnes, alignements flexbox, espacements verticaux/horizontaux | **Classes utilitaires Bootstrap** :<br>• Conteneurs : `container`, `container-fluid`<br>• Grille : `row`, `col-*`, `col-sm-*`, `col-md-*`, `col-lg-*`, `col-xl-*`<br>• Gouttières : `g-*`, `gx-*`, `gy-*`<br>• Flexbox & Alignements : `d-flex`, `d-grid`, `justify-content-*`, `align-items-*`, `flex-wrap`, `gap-*`<br>• Espacements structurels : `mb-*`, `mt-*`, `my-*`, `p-*`, `w-*` | Créer des grilles CSS artisanales ad-hoc ou bricoler du positionnement absolu/fixe fragile. |
| **Identité Visuelle, Thèmes & Composants (Peau)** | Composants UI, boutons, inputs, cartes, badges, tables, couleurs de marque, contrastes, dark mode, ombres et arrondis | **MELODI Design System** :<br>• Cartes : `.ds-card`, `.ds-card-header`, `.ds-card-title`, `.ds-card-body`<br>• Boutons : `.ds-btn`, `.ds-btn-primary`, `.ds-btn-secondary`, `.ds-btn-danger`<br>• Formulaires : `.ds-input`, `.ds-select`, `.ds-textarea`, `.ds-checkbox`, `.ds-label`<br>• Badges & Statuts : `.ds-badge`, `.ds-badge-success`, `.ds-badge-warning`<br>• Tables & Données : `.ds-table`, `.ds-table-responsive`<br>• Alertes & Feedback : `.ds-alert`, `.ds-skeleton-*`<br>• Design Tokens : `var(--ds-*)` | Utiliser les classes de composants visuels Bootstrap (`.btn`, `.btn-primary`, `.card`, `.badge`, `.form-control`, `.alert-*`), ou injecter des couleurs hexadécimales brutes en dur. |

##### 2. Exemple Concret d'Intégration Hybride

Dans vos templates Jinja2 et composants MelodiJS, combinez harmonieusement la mise en page Bootstrap et les styles MELODI :

```html
<!-- ✅ MISE EN PAGE : Bootstrap Grid & Flexbox (container-fluid, row, col-*, d-flex, gap-*) -->
<!-- ✅ HARMONISATION VISUELLE : MELODI Design System (.ds-card, .ds-btn, .ds-badge, .ds-input, var(--ds-*)) -->
<div class="container-fluid p-4">
    <!-- Barre supérieure : Flexbox Bootstrap + Typographie & Boutons MELODI -->
    <div class="d-flex justify-content-between align-items-center mb-4">
        <div>
            <h2 class="ds-heading-2 mb-1">{{ t('catalog.title', 'Catalogue des Produits') }}</h2>
            <p class="ds-text-muted mb-0">{{ t('catalog.subtitle', 'Gestion centralisée du stock et des tarifs') }}</p>
        </div>
        <div class="d-flex gap-2">
            <button class="ds-btn ds-btn-secondary" @click="refresh">
                <i class="ds-icon ds-icon-refresh"></i> {{ t('common.refresh', 'Actualiser') }}
            </button>
            <a href="#/create" class="ds-btn ds-btn-primary">
                <i class="ds-icon ds-icon-plus"></i> {{ t('catalog.new', 'Nouveau Produit') }}
            </a>
        </div>
    </div>

    <!-- Grille responsive Bootstrap 12 colonnes -->
    <div class="row g-4">
        <!-- Volet latéral de filtres (12 col sur mobile, 4 col sur grand écran) -->
        <div class="col-12 col-lg-4">
            <div class="ds-card p-3">
                <div class="ds-card-header mb-3">
                    <h5 class="ds-card-title">{{ t('common.filters', 'Filtres de recherche') }}</h5>
                </div>
                <div class="mb-3">
                    <label class="ds-label mb-1">{{ t('common.search', 'Mot-clé') }}</label>
                    <input type="text" class="ds-input" v-model="search" placeholder="{{ t('common.search_placeholder', 'Rechercher...') }}">
                </div>
                <div>
                    <label class="ds-label mb-1">{{ t('catalog.category', 'Catégorie') }}</label>
                    <select class="ds-select" v-model="category">
                        <option value="">{{ t('common.all', 'Toutes les catégories') }}</option>
                    </select>
                </div>
            </div>
        </div>

        <!-- Zone principale de données (12 col sur mobile, 8 col sur grand écran) -->
        <div class="col-12 col-lg-8">
            <div class="ds-card p-4">
                <div class="d-flex justify-content-between align-items-center mb-3">
                    <span class="ds-text-sm ds-text-muted">[[ filteredItems.length ]] {{ t('common.results', 'articles trouvés') }}</span>
                    <span class="ds-badge ds-badge-success">{{ t('common.active', 'Opérationnel') }}</span>
                </div>
                
                <!-- Table de données stylisée avec le Design System MELODI -->
                <div class="table-responsive">
                    <table class="ds-table w-100">
                        <thead>
                            <tr>
                                <th>{{ t('catalog.name', 'Désignation') }}</th>
                                <th>{{ t('catalog.price', 'Prix unitaire') }}</th>
                                <th class="text-end">{{ t('common.actions', 'Actions') }}</th>
                            </tr>
                        </thead>
                        <tbody>
                            <!-- Lignes réactives MelodiJS -->
                            <tr v-for="item in filteredItems" :key="item.id">
                                <td>[[ item.name ]]</td>
                                <td>[[ formatCurrency(item.price) ]]</td>
                                <td class="text-end">
                                    <button class="ds-btn ds-btn-sm ds-btn-outline" @click="edit(item.id)">
                                        {{ t('common.edit', 'Modifier') }}
                                    </button>
                                </td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
</div>
```

##### 3. Interdiction formelle du CSS monolithique (`bootstrap.min.css`)
- **Pourquoi le bundle Bootstrap monolithique est-il interdit ?**
  Le fichier complet `bootstrap.min.css` (230 Ko) injecte un sous-système agressif (`reboot.css`) et écrase les boutons, formulaires et typographies avec des variables fixes dures (`--bs-*`). Cela détruit la cohérence de marque, le switch multi-thèmes et le support du Dark Mode de MELODI.
- **Ce qui est fourni par le socle central MELODI** :
  Le fichier central `base/static/design_system/common.css` (et `bootstrap-grid.min.css`) embarque nativement toute la grille responsive 12 colonnes et la suite d'utilitaires flexbox, sans aucune interférence sur les styles graphiques.
- **Moteur UI interactif natif** :
  Les comportements dynamiques de fenêtres modales, onglets, accordéons et toasts sont orchestrés exclusivement par le moteur MELODI natif (`common.js` et `base.js` via `window.melodi` et `MelodiUI`). Aucun script ou objet JavaScript tiers (`window.bootstrap` ou `bootstrap.bundle.min.js`) n'est utilisé ni exposé : Bootstrap est réservé uniquement et strictement à la grille responsive et aux utilitaires de flexibilité.

### 8.3.1 Standard des Icônes Système : Priorité absolue aux icônes centrales (`base/static/icons` & `/static_base_icons`)

MELODI intègre un catalogue centralisé de plus de **2 100 icônes vectorielles SVG optimisées** issues de la suite Google Material Symbols/Icons, stockées dans `base/static/icons/` (`dashboard.svg`, `search.svg`, `add.svg`, `delete.svg`, `edit.svg`, `settings.svg`, `check_circle.svg`, `warning.svg`, `filter_alt.svg`, `folder_open.svg`, `inventory_2.svg`, `receipt_long.svg`, `person.svg`, `mail.svg`, `download.svg`, `upload.svg`, `refresh.svg`, `menu.svg`, `close.svg`, etc.).

#### 1. Règle d'or : Utilisation systématique du catalogue central
- **Priorité absolue au catalogue `base/static/icons/`** : Lors de la conception d'écrans, barres de navigation, boutons d'action, en-têtes de cartes, badges ou tableaux, les développeurs et agents IA **doivent utiliser autant que possible les icônes existantes dans `base/static/icons/`**.
- **Interdiction formelle des polices d'icônes ou paquets tiers** : Il est formellement interdit d'importer des dépendances externes lourdes (ex. FontAwesome complet, Lucide, Bootstrap Icons CSS) ou de dupliquer des icônes SVG dans les dossiers des modules métier alors qu'une icône équivalente existe déjà dans le socle `base`.

#### 2. Fonctionnement du contrôleur dynamique `/static_base_icons`
Le module `base` expose une route HTTP optimisée (`StaticWebController.static_base_icons`) accessible via `/static_base_icons` qui prend en charge la recoloration à la volée et le redimensionnement :

- **Paramètres supportés** :
  - `name` (obligatoire) : Le nom de l'icône dans `base/static/icons/` **sans l'extension `.svg`** (ex. `name=dashboard`, `name=search`, `name=add`).
  - `fill` (optionnel) : La couleur de remplissage SVG injectée dynamiquement. Accepte :
    - Des noms de couleurs CSS : `fill=white`, `fill=red`, `fill=green`, `fill=currentColor`.
    - Des codes hexadécimaux : **attention**, le symbole `#` doit impérativement être encodé en URL sous la forme `%23` (ex. `fill=%234f46e5` ou `encodeURIComponent('#4f46e5')`).
  - `size` (optionnel) : Dimension SVG injectée dans les attributs `width` et `height` (ex. `size=18`). Il est également très simple de contrôler la taille via les styles CSS (`style="width: 18px; height: 18px;"`).
- **Cache et performance** :
  Le contrôleur injecte automatiquement l'en-tête `Cache-Control: public, max-age=31536000, immutable`, garantissant une mise en cache navigateur pérenne et ultra-rapide.
- **Accès direct statique** :
  Le fichier brut peut aussi être servi directement sans recoloration via `/static/base/icons/<name>.svg`.

#### 3. Exemples concrets d'utilisation

##### Exemple 1 : Dans les gabarits Jinja2 (HTML shell & composants)
Utilisez obligatoirement le helper universel `{{ _url('icons', {...}) }}` qui prend en charge l'encodage automatique des codes hexadécimaux et la sécurité :
```html
<!-- 1. Icône simple de recherche avec redimensionnement CSS -->
<div class="d-flex align-items-center">
    <img src="{{ _url('icons', {'name': 'search'}) }}" style="width: 16px; height: 16px;" alt="Recherche" class="me-2">
    <input type="text" class="ds-input" placeholder="{{ t('common.search', 'Rechercher...') }}">
</div>

<!-- 2. Boutons d'action avec coloration dynamique fill (blanc pour contraster avec le fond) -->
<button class="ds-btn ds-btn-primary">
    <img src="{{ _url('icons', {'name': 'add', 'fill': 'white'}) }}" style="width: 16px; height: 16px;" class="me-1" alt="Ajouter">
    {{ t('common.create', 'Créer') }}
</button>

<button class="ds-btn ds-btn-danger">
    <img src="{{ _url('icons', {'name': 'delete', 'fill': 'white'}) }}" style="width: 16px; height: 16px;" class="me-1" alt="Supprimer">
    {{ t('common.delete', 'Supprimer') }}
</button>

<!-- 3. Badges de statut avec couleur thématique hexadécimale (le # est automatiquement converti en %23) -->
<span class="ds-badge ds-badge-success d-inline-flex align-items-center gap-1">
    <img src="{{ _url('icons', {'name': 'check_circle', 'fill': '#10b981'}) }}" style="width: 14px; height: 14px;" alt="Actif">
    {{ t('common.active', 'Opérationnel') }}
</span>
```

##### Exemple 2 : Dans les composants réactifs MelodiJS (SPAs & vues réactives)
Dans les gabarits réactifs MelodiJS ou contrôleurs TypeScript, utilisez `window._url` :
```html
<!-- Liste réactive d'actions ou de statuts -->
<div class="ds-card p-3">
    <h5 class="ds-card-title mb-3">{{ t('orders.status_flow', 'Flux de commande') }}</h5>
    <ul class="list-unstyled mb-0">
        <li v-for="step in orderSteps" :key="step.id" class="d-flex align-items-center gap-2 py-2 border-bottom">
            <!-- Icône dynamique via le helper window._url -->
            <img :src="_url('icons', { name: step.icon, fill: step.color || 'currentColor' })"
                 style="width: 18px; height: 18px; object-fit: contain;"
                 :alt="step.label">
            <span :class="{'fw-bold': step.is_current}">[[ step.label ]]</span>
            <span class="ms-auto ds-badge" :class="'ds-badge-' + step.badge_type">[[ step.status_text ]]</span>
        </li>
    </ul>
</div>
```

##### Exemple 3 : Dans l'enregistrement de la Navigation Python (`register_navigation`)
MELODI prend en charge deux conventions pour déclarer les icônes de la barre latérale (Sidebar) :

```python
# Option A (Recommandée - syntaxe query string avec 'icon') :
# Le template sidebar détecte 'name=' et génère automatiquement /static_base_icons?name=...
self.register_navigation(
    id="dashboard_root",
    label="Tableau de bord",
    icon="name=dashboard&fill=white",
    url="/admin",
    priority=100
)

# Option B (Explicite avec 'icon_url' absolu) :
self.register_navigation(
    id="inventory_root",
    label="Gestion des Stocks",
    icon_url="/static_base_icons?name=inventory_2&fill=%234f46e5",
    url="/admin/stock",
    priority=50,
    required_permission="stock:read"
)

# Exemple pour un sous-menu enfant :
self.register_navigation(
    id="inventory_transfers",
    parent_id="inventory_root",
    label="Transferts d'articles",
    icon="name=sync_alt&fill=white",
    url="/admin/stock/transfers",
    priority=40
)
```

##### Exemple 4 : Dans les widgets de tableau de bord ou barres d'état
```python
# Contribution à la barre d'état (Statusbar) ou aux en-têtes d'information
self.register_statusbar_item(
    id="sync_status",
    label="Synchronisé",
    icon_url="/static_base_icons?name=cloud_done&fill=%2310b981",
    priority=10
)
```

### 8.3.2 Composants Design System Style Flutter (`ds_*`), Imbrication Déclarative, Appel Jinja2 Direct & Cache RAM (`@lru_cache`)

Le module `base` expose dans [`base/components/design_system.py`](../../base/components/design_system.py) (et ré-exporte dans [`base/components/__init__.py`](../../base/components/__init__.py)) un catalogue de **plus de 95 fonctions usines `ds_*`** adossées aux templates officiels `base/templates/design_system/components/*.html`.

Ces composants s'utilisent exactement comme des widgets déclaratifs **façon Flutter**, aussi bien **en Python** que **directement dans n'importe quel template Jinja2** (y compris dans les coquilles `<template id="tpl-...">` de vos SPAs MelodiJS).

#### 1. Les 3 modes d'utilisation des composants `ds_*`

##### Mode A — Appel direct et imbriqué dans un template Jinja2 (`{{ ds_*() }}`)
Toutes les fonctions `ds_*` sont injectées automatiquement dans le contexte global Jinja2 de `Component` et `Page`. Grâce à l'implémentation de `Component.__html__()`, vous pouvez les appeler et les imbriquer directement dans vos fichiers `.html` sans échappement HTML parasite :

```jinja2
<!-- En-tête de page avec boutons d'action imbriqués façon Flutter -->
{{ ds_page_header(
    title=t('contacts.title', 'Annuaire des Contacts'),
    subtitle=t('contacts.subtitle', 'Gérez vos clients, fournisseurs et partenaires.'),
    icon='contacts',
    actions=[
      ds_button(
        label=t('contacts.new_contact', 'Nouveau Contact'),
        variant='primary',
        icon='add',
        extra_attrs='@click="goToNew"'
      )
    ]
) }}

<!-- Bandeau de KPIs réactifs (hydratés par MelodiJS via [[ ... ]]) -->
<div class="row g-3 mb-4">
  <div class="col-md-4">
    {{ ds_stat_card(
        title=t('contacts.kpi_total', 'Total Contacts'),
        value='[[ total ]]',
        icon='contacts',
        color='primary',
        subtitle=t('contacts.kpi_total_sub', 'Contacts actifs')
    ) }}
  </div>
  <div class="col-md-4">
    {{ ds_stat_card(
        title=t('contacts.filter_persons', 'Particuliers'),
        value='[[ personsCount ]]',
        icon='person',
        color='info'
    ) }}
  </div>
  <div class="col-md-4">
    {{ ds_stat_card(
        title=t('contacts.filter_companies', 'Entreprises'),
        value='[[ companiesCount ]]',
        icon='domain',
        color='success'
    ) }}
  </div>
</div>

<!-- Sélecteur segmenté (CupertinoSegmentedControl) connecté à MelodiJS -->
{{ ds_segmented_control(
    items=[
      {'value': 'table', 'label': t('common.table', 'Table'), 'icon': 'table_rows', 'attrs': ':class="viewMode === \'table\' ? \'active\' : \'\'" @click="setViewMode(\'table\')"'},
      {'value': 'cards', 'label': t('common.cards', 'Cartes'), 'icon': 'grid_view', 'attrs': ':class="viewMode === \'cards\' ? \'active\' : \'\'" @click="setViewMode(\'cards\')"'}
    ],
    active_value='__melodijs__',
    size='sm'
) }}
```

##### Mode B — Composition déclarative en arbre Python (`children=[...]`, `actions=[...]`, `footer=[...]`)
Dans un contrôleur Web ou un constructeur de composant Python, vous pouvez assembler toute une hiérarchie UI façon Flutter sans écrire de HTML manuel :

```python
from base.components import (
    ds_page_header, ds_row, ds_column, ds_card,
    ds_button, ds_info_tile, ds_form_field, ds_empty_state
)

view_tree = ds_row(
    gutter=3,
    children=[
        ds_column(
            span=6,
            children=[
                ds_card(
                    title=self.module.t("client.card_title", "Fiche Client"),
                    subtitle=self.module.t("client.card_sub", "Informations principales"),
                    actions=[
                        ds_button(label=self.module.t("common.edit", "Éditer"), variant="outline-primary", size="sm", icon="edit")
                    ],
                    children=[
                        ds_info_tile(label="Email", value="client@melodi.io", icon="email", copyable=True),
                        ds_form_field(name="company_name", label="Raison sociale", value="SARL Alpha", required=True),
                    ],
                    footer=[
                        ds_button(label=self.module.t("common.save", "Enregistrer"), variant="primary", icon="save")
                    ],
                )
            ],
        ),
        ds_column(
            span=6,
            children=[
                ds_empty_state(
                    title=self.module.t("invoices.empty", "Aucune facture"),
                    description=self.module.t("invoices.empty_desc", "Créez une première facture pour ce client."),
                    icon="receipt_long",
                    children=[
                        ds_button(label=self.module.t("invoices.new", "Nouvelle facture"), variant="primary", icon="add")
                    ],
                )
            ],
        ),
    ],
)
```

##### Mode C — Classes CSS `.ds-*` à l'intérieur des boucles réactives `v-for` MelodiJS
Lorsqu'un élément est répété dynamiquement côté client par `v-for="item in items"` (où Jinja2 a déjà fini son rendu serveur), utilisez directement les classes `.ds-*` ou les composants contenant des expressions `[[ ... ]]` :
- `.ds-kanban-card`, `.ds-kanban-card-primary`, `.ds-kanban-card-info`, `.ds-kanban-card-footer`
- `.ds-btn`, `.ds-btn-primary`, `.ds-btn-outline-primary`, `.ds-btn-outline-secondary`, `.ds-btn-outline-danger`, `.ds-btn-soft-primary`, `.ds-btn-xs`, `.ds-btn-sm`
- `.ds-badge`, `.ds-badge-primary`, `.ds-badge-info`, `.ds-badge-success`, `.ds-badge-warning`, `.ds-badge-danger`, `.ds-badge-secondary`, `.ds-badge-neutral`

#### 2. Catalogue des Composants `ds_*` (14 Catégories)

| Catégorie | Fonctions Usines `ds_*` disponibles |
| :--- | :--- |
| **1. Layout & Structure** | `ds_container`, `ds_row`, `ds_column`, `ds_grid`, `ds_stack`, `ds_spacer`, `ds_divider`, `ds_section`, `ds_card`, `ds_page_header`, `ds_page_content`, `ds_page_footer`, `ds_tabs`, `ds_accordion`, `ds_collapse` |
| **2. Style Flutter & ERP Avancés** | `ds_list_tile` (ListTile avec leading/title/subtitle/trailing), `ds_segmented_control` (sélecteur segmenté), `ds_info_tile` (tuile clé/valeur 360° copiable), `ds_sticky_action_bar` (barre d'action flottante bas de page), `ds_stepper` (pipeline d'étapes ERP), `ds_kanban_card` (carte grille/Kanban), `ds_status_ribbon` (ruban diagonal de statut), `ds_quick_action_card` (carte raccourci d'action), `ds_avatar_group` (avatars empilés `+N`), `ds_callout` (encart astuce/note métier), `ds_secret_field` (champ clé API/token avec œil + copie) |
| **3. Actions & Boutons** | `ds_button`, `ds_icon_button`, `ds_button_group`, `ds_split_button`, `ds_toggle_button`, `ds_copy_button`, `ds_refresh_button`, `ds_submit_button`, `ds_back_button`, `ds_link`, `ds_action_menu`, `ds_close_button` |
| **4. Formulaires & Saisie** | `ds_form`, `ds_form_field` (supporte `field_type`, `options`, `children`, `extra_attrs`), `ds_form_actions`, `ds_switch`, `ds_checkbox`, `ds_radio_group`, `ds_select`, `ds_date_picker`, `ds_file_input`, `ds_tag_input` |
| **5. Données, KPIs & Tableaux** | `ds_stat_card` (carte KPI avec icône, variation et sous-titre), `ds_data_table`, `ds_table`, `ds_description_list`, `ds_progress_bar`, `ds_badge`, `ds_status_badge`, `ds_avatar`, `ds_timeline`, `ds_tree_view`, `ds_list_group`, `ds_empty_state` |
| **6. Navigation & En-têtes** | `ds_sidebar`, `ds_navbar`, `ds_breadcrumb`, `ds_pagination`, `ds_dropdown_menu`, `ds_user_menu`, `ds_notification_center`, `ds_search_bar`, `ds_command_palette` |
| **7. Dialogues, Modales & Feedback** | `ds_modal`, `ds_drawer`, `ds_confirm_dialog`, `ds_alert`, `ds_toast`, `ds_tooltip`, `ds_popover`, `ds_spinner`, `ds_skeleton`, `ds_error_state`, `ds_success_state`, `ds_offline_indicator` |
| **8. Fiches Métier ERP & Dashboards** | `ds_record_header`, `ds_record_details`, `ds_record_actions`, `ds_activity_feed`, `ds_approval_status`, `ds_audit_log`, `ds_chart`, `ds_dashboard_grid`, `ds_dashboard_widget`, `ds_kpi_widget`, `ds_date_filter`, `ds_filter_bar`, `ds_filter_chip`, `ds_sort_selector`, `ds_view_switcher` |

#### 3. Haute Performance par Cache RAM (`@lru_cache`) et Indépendance Vis-à-Vis de la Langue
L'utilisation intensive de dizaines de composants `ds_*` par page n'entraîne **aucun ralentissement serveur** grâce à 4 niveaux de cache en mémoire vive (`functools.lru_cache`) dans [`core/page_builder/component.py`](../../core/page_builder/component.py) et [`base/components/design_system.py`](../../base/components/design_system.py) :
1. **`_cached_read_template(abs_path)`** : chaque fichier `.html` de composant est lu sur le disque **une seule fois** au démarrage, puis servi depuis la RAM (`0 I/O disque`).
2. **`_cached_jinja_template(source)`** : l'arbre syntaxique (AST) et le bytecode Python du template Jinja2 sont compilés **une seule fois** et gardés en cache RAM.
3. **`_has_static_component_asset(comp_name, ext)`** : la détection d'assets CSS/JS spécifiques à un composant est mémorisée en RAM sans appels `os.path.exists()` répétés.
4. **Compatibilité totale avec le changement de langue dynamique (`t()`)** : ce qui est mis en cache dans `_cached_jinja_template` est le **code compilé** contenant l'instruction d'appel `t('key')`, et **jamais le texte traduit final**. À chaque requête HTTP, `.render(**context)` injecte la fonction `t()` liée à la langue active de la session (`fr`, `en`, etc.). Si l'utilisateur change de langue, la page s'affiche instantanément dans la nouvelle langue tout en conservant 100 % du gain de vitesse du cache RAM.
5. **Unification et déduplication automatique des fichiers CSS et JS (`_active_page_assets` & `AssetManager`)** : même lorsque les fonctions `ds_*` sont appelées directement à l'intérieur d'un template Jinja2 (`{{ ds_modal(...) }}`, `{{ ds_button(...) }}`, `{{ ds_tabs(...) }}`), `Component.render_sync()` fusionne automatiquement leurs dépendances CSS/JS (`self.collect_all_assets()`) dans le gestionnaire d'assets actif de la page (`_active_page_assets` via `contextvars.ContextVar`). Avant l'envoi de la réponse HTTP, `Page.render()` unifie, trie par priorité et déduplique l'ensemble des feuilles de style et scripts dans `<!-- MELODI_HEAD_STYLES -->` et `<!-- MELODI_BODY_SCRIPTS -->` : chaque fichier `.css` ou `.js` n'est émis **qu'une seule et unique fois**, même si un composant est appelé 50 fois dans la page.

### 8.4 Internationalization (i18n) and language system standard

MELODI features a centralized, modular internationalization (i18n) architecture. **All modules developed for MELODI MUST be multilingual and provide translations at minimum in French (`fr`) and English (`en`).**

#### 1. Mandatory Language Pack Structure
Every module must declare a `langs/` directory containing dedicated subdirectories for supported languages:

```text
modules/<module_name>/langs/
├── fr/
│   ├── infos.json
│   ├── messages.json
│   └── <feature>.json (optional)
└── en/
    ├── infos.json
    ├── messages.json
    └── <feature>.json (optional)
```

- **`infos.json` (Language pack metadata)**: Declares pack identity, name, flag, version, and module bounds:
  ```json
  {
    "code": "fr",
    "name": "Français",
    "native_name": "Français",
    "flag": "🇫🇷",
    "version": "1.0.0",
    "module": "wallet",
    "min_module_version": "0.1.0",
    "max_module_version": "99.0.0",
    "description": "Pack de langue française pour le module Wallet"
  }
  ```
- **`messages.json` (or domain files)**: Contains key-value dictionary translations:
  ```json
  {
    "title": "Portefeuille numérique",
    "balance": "Solde disponible",
    "transfer": "Effectuer un transfert"
  }
  ```

#### 2. Template and Backend Translation Usage
- **In Jinja2 templates**: Always use the global translation helper `t('key')` or `_('key')`:
  ```html
  <h1>{{ t('title') }}</h1>
  <p>{{ _('balance') }}: {{ wallet.balance }}</p>
  <button class="ds-btn ds-btn-primary">{{ t('transfer', 'Transfer') }}</button>

  <!-- With context dictionary and [variable] syntax -->
  <p>{{ t('welcome_user', context={'username': user.name, 'count': unread_count}) }}</p>
  ```
  The helper automatically inspects the user's active session language (defaulting to French `fr`), falls back to `messages.json` or other JSON files in the module, and finally falls back to the base module dictionary.
- **In Python controllers and services**: Use the module's translation method:
  ```python
  label = self.module.t("transfer_success", default="Transfer completed successfully")

  # Dynamic contextual variables (respecting distinct grammatical orders per language)
  msg = self.module.t(
      "order_dispatched",
      default="Order [order_id] was sent to [customer]",
      context={"order_id": order.id, "customer": order.customer_name}
  )
  ```
- **Context Variables and Brackets Syntax `[variable]`**:
  - Dictionaries use brackets `[variable]` for dynamic tokens:
    - FR: `"La commande [order_id] a été expédiée à [customer]."`
    - EN: `"To [customer], order [order_id] was successfully dispatched."`
  - Pass all variables through a single `context={...}` dictionary argument.
  - Missing variables are preserved as `[variable]` without crashing (`KeyError` tolerant).
- **Language switching**: Language is tracked in session (`session['lang']`). Language switching is handled globally via `/set-language?lang=<code>&redirect=<url>`.

#### 3. Strict Rule for Agents
> **Hardcoding user-facing strings directly in templates or controllers without using `t()` / `_()` is strictly forbidden.** Always define keys in both `langs/fr/` and `langs/en/`. Never concatenate translation fragments in Python with `+`; always use `context={...}` with `[variable]` tags to preserve correct word order across languages.

#### 4. Absolute Rule for Template Authoring (Zero Hardcoded String Mandate)
When developing or modifying **any template** (`.html` in `base/templates` or `modules/<module_name>/templates/`), agents **MUST systematically wrap every user-visible string** with `{{ t('key', 'Default text') }}` or `{{ _('key', 'Default text') }}`:
- **No Deferred Translation**: Writing literal user-facing strings (in French, English, or any language) with the intention of "translating it later" is strictly forbidden. Retrofitting translations is bug-prone and creates technical debt.
- **Scope of Translated Elements**:
  - Headings (`<h1>` to `<h6>`), subheadings, body text, help text, footnotes.
  - Buttons (`<button>`, `.ds-btn`), links (`<a>`), action menus, navigation items.
  - Table headers (`<th>`), column labels, empty table placeholders.
  - Form field labels (`<label>`), input placeholders (`placeholder="{{ t(...) }}"`), form validation feedback.
  - Modal titles, confirmation dialogs, toast messages, alert notices (`.ds-alert`).
  - Badges, status pills, tooltips (`title="{{ t(...) }}"`, `data-tooltip="{{ t(...) }}"`).
  - Fallback arguments inside Design System components (e.g. `label|default(t('common.save', 'Enregistrer'))`, `placeholder|default(t('common.search', 'Rechercher...'))`).
- **Always Provide a Descriptive Fallback**: Always pass a human-readable default value in `t('key', 'Default text')` to ensure clear UI rendering even before a language pack dictionary is loaded.
- **Catalog Keys Synchronously**: For every key introduced in a template, add it immediately to both `langs/fr/messages.json` (or domain JSON) and `langs/en/messages.json`.
- **Scoped Translation Keys for Reusable/Global Components (`t('module_name.item')`)**: When creating a component designed to be shared or used globally across different modules (via PageBuilder or MelodiJS), developers and AI agents **MUST systematically prefix translation keys with the owning module name**:
  `{{ t('module_name.name_item', 'Texte par défaut') }}` (or `{{ _('module_name.name_item') }}`).
  This guarantees that the translation resolver targets the owning module's catalog directly without collisions or ambiguities when the component is embedded inside another module's page.

### 8.5 Reusable MelodiJS components with PageBuilder and dual-routing standard

> [!CAUTION]
> **Règle absolue d'immutabilité de `base/static/melodiJS/` (Projet séparé) & Inspection obligatoire** :
> 1. Le dossier `base/static/melodiJS/` héberge un projet indépendant géré séparément. **Il est strictement interdit de modifier, renommer ou supprimer les fichiers de ce dossier (`melodijs.js`, `router.js`, `store.js`, etc.)**. Toute altération locale crée des régressions, des incohérences et des conflits de synchronisation avec le projet amont.
> 2. **Inspection préalable obligatoire du code source** : Tout développeur ou agent IA DOIT obligatoirement lire et inspecter le code source dans `base/static/melodiJS/` (`index.js`, `melodijs.js`, `router.js`, `store.js`) avant d'implémenter des composants réactifs. MelodiJS est un framework avec son propre moteur réactif basé sur l'Options API (`data()`, `methods`, `computed`, `watch`, `mounted()`, délimiteurs `['[[', ']]']`). **`window.Vue` ou l'API de composition Vue 3 (`ref()`, `setup()`) N'EXISTE PAS dans MELODI et son utilisation est formellement interdite**. Les modules doivent importer `createApp` depuis `/static/base/melodiJS/index.js` et exécuter leurs scripts en `<script type="module">`.

MELODI combines the power of server-side component composition ([`core/page_builder`](../../core/page_builder)) with fine-grained client-side reactivity via **MelodiJS** (`base/static/melodiJS/`).

#### 1. The Core Architectural Philosophy
- **Jinja2 owns the structural HTML skeleton and 100% of internationalization (`{{ t(...) }}`)**: User-facing labels, buttons, headers, and Design System classes are resolved instantly on the server. There is zero need to duplicate translation dictionaries into client JavaScript.
- **MelodiJS owns local client-side reactivity**: Form state, quantity counters, dynamic table rows, live search filtering, and shopping carts are driven locally in the browser with reactive directives (`v-if`, `v-for`, `@click`, `v-model`, `:class`, `:disabled`).
- **Delimiter separation (`delimiters: ['[[', ']]']`)**: To prevent syntax collisions with Jinja2's `{{ ... }}`, all MelodiJS apps and components must configure `delimiters: ['[[', ']]']`. Dynamic client-side expressions are written as `[[ item.name ]]` and `[[ formatPrice(total) ]]`.

#### 2. Pattern for Creating Reusable MelodiJS Components via `core/page_builder`

Reusable components are defined as `Component` instances or factory functions, with their templates, scripts, stylesheets, and dependencies explicitly configured.

##### A. Python Component Creation (`core/page_builder`)
```python
from core.page_builder import Component

def MelodiDataTable(
    api_url: str,
    columns: list[dict],
    title: str = "Données",
    module_name: str = "base"
) -> Component:
    """
    Reusable DataTable component combining PageBuilder with reactive MelodiJS.
    """
    comp = Component(
        module_name=module_name,
        name="data_table",
        context={
            "api_url": api_url,
            "columns": columns,
            "table_title": title
        }
    )
    # Add SSR or client template
    comp.add_template("components/melodi_data_table.html", as_template=False)
    # Declarative script and style dependencies (accepts str or list[str])
    comp.require_js([
        "/static/base/melodiJS/melodijs.js",
        "/static/base/js/components/melodi_data_table.js"
    ], priority=25)
    return comp
```
Register the component in the application registry during module setup with strict `(name, component)` signature:
```python
self.register_component("data_table", MelodiDataTable)
```

##### B. Template Jinja2 with i18n & Skeleton Loaders (`templates/components/melodi_data_table.html`)
```html
<div class="melodi-datatable-app ds-card p-3" 
     data-api-url="{{ api_url }}"
     data-columns='{{ columns|tojson }}'>

  <!-- Server-rendered & translated header -->
  <div class="d-flex justify-content-between align-items-center mb-3">
    <h5 class="ds-card-title mb-0">{{ _(table_title) }}</h5>
    <input type="search" 
           class="ds-input ds-input-sm" 
           style="max-width: 250px;" 
           placeholder="{{ t('common.search', 'Rechercher...') }}" 
           v-model="searchQuery">
  </div>

  <!-- Skeleton loading state -->
  <div v-if="loading" class="ds-skeleton-card mb-2" style="height: 180px;"></div>

  <!-- Reactive MelodiJS Table -->
  <div v-else class="table-responsive">
    <table class="ds-table">
      <thead>
        <tr>
          {% for col in columns %}
          <th>{{ _(col.label) }}</th>
          {% endfor %}
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in filteredRows">
          {% for col in columns %}
          <td>[[ row[col.field] ]]</td>
          {% endfor %}
        </tr>
      </tbody>
    </table>
  </div>
</div>
```

##### C. Client-Side Reactive Logic (`static/base/js/components/melodi_data_table.js`)
```javascript
import { createApp } from '/static/base/melodiJS/melodijs.js';

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.melodi-datatable-app').forEach(el => {
    const apiUrl = el.dataset.apiUrl;
    const columns = JSON.parse(el.dataset.columns || '[]');

    createApp({
      delimiters: ['[[', ']]'],
      data() {
        return {
          rows: [],
          searchQuery: '',
          columns: columns,
          loading: true
        };
      },
      computed: {
        filteredRows() {
          if (!this.searchQuery) return this.rows;
          const q = this.searchQuery.toLowerCase();
          return this.rows.filter(r => JSON.stringify(r).toLowerCase().includes(q));
        }
      },
      hooks: {
        async mounted() {
          try {
            const res = await window.melodi.api.get(apiUrl);
            this.rows = res.data || res;
          } finally {
            this.loading = false;
          }
        }
      }
    }).mount(el);
  });
});
```

##### D. Consuming in any Web Controller
```python
from core.page_builder import Page
from base.components import admin_layout

class ContactsWebController:
    @staticmethod
    async def admin_contacts(request: Request, response: Response):
        table_comp = request.app.component_registry.get(
            "base", "data_table",
            api_url="/api/base/contacts",
            columns=[
                {"field": "name", "label": "Nom"},
                {"field": "email", "label": "Email"}
            ],
            title="Liste des Contacts"
        )
        page = Page("Gestion des Contacts", admin_layout(table_comp))
        return await response.render_page(page)
```

#### 3. Standard de Composants UI Partagés et Scopés par Page (`register_component` & `require_component`)

Pour permettre à un module A d'exposer des composants réutilisables qu'un module B peut consommer directement dans MelodiJS ou PageBuilder sans aucun couplage physique ni risque de collision :

##### A. Règle du Préfixage Obligatoire (Namespacing Anti-Conflit)
- **Tag HTML (MelodiJS)** : `<{module_kebab}-{name_kebab}>` (ex: `<melodi-product-card>`, `<example-supplier-status-badge>`).
- **Clé JS (`window.melodi.components`)** : identique au tag HTML : `window.melodi.components['melodi-product-card']`.
- **Identifiant Python** : `"{module_name}.{name}"`.
Cette convention garantit que deux modules déclarant un composant de nom générique (ex: `card`, `badge`, `filter`) ne s'écrasent jamais.

##### B. Déclaration par le Module Fournisseur
Le composant est instancié avec son identité sémantique (`name`), ses templates et assets, puis enregistré directement :
```python
# Dans modules/melodi_product/module.py
card = Component(
    module_name=self.dirname,
    name="card",                                           # Slug sémantique unique
    tag="melodi-product-card"                              # Balise HTML MelodiJS
)
# Template éjecté pour MelodiJS (ou as_template=False pour rendu direct SSR)
card.add_template("components/card.html", as_template=True, template_id="tpl-melodi-product-card")
card.require_js("/static/melodi_product/js/card.js")
card.require_css("/static/melodi_product/css/card.css")

# Enregistrement direct (name, component)
self.register_component("card", card)
```

##### C. Gestion des Templates : SSR vs Éjection MelodiJS (`as_template`)
- **`as_template=False` (Défaut)** : Le template est compilé et rendu directement côté serveur dans le slot du composant. Même si du CSS/JS est attaché (ex: charts, vanilla JS), aucune balise `<template>` n'est générée.
- **`as_template=True`** : Le template Jinja2 dans `templates/` est automatiquement pré-compilé (avec scoped translations `t()`) et éjecté dans la page sous forme de `<template id="{template_id}">...</template>`. Le composant JS MelodiJS y accède nativement via `template: { el: '#tpl-{tag}' }`.
- **`template_id`** : Personnalisable à volonté (défaut : `tpl-{tag}`).

##### D. Règle Obligatoire de Traduction Scintillée pour les Composants Globaux (`t('module_name.item')`)
> [!IMPORTANT]
> **Scoper systématiquement les clés de traduction avec le nom du module** :
> Lorsqu'un composant est développé pour être utilisé de façon globale ou inter-modules (via `PageBuilder` ou partagé entre plusieurs modules), vous **DEVEZ TOUJOURS préfixer la clé de traduction avec le nom du module** :
> ```jinja2
> <button type="button" class="btn btn-primary">
>   {{ t('melodi_product.order_btn', 'Commander') }}
> </button>
> ```
> **Pourquoi cette convention est obligatoire :**
> 1. **Recherche directe et sans ambiguïté** : Lorsque le composant du `module_A` est affiché dans une page du `module_B`, le helper `t()` analyse le préfixe pointé (`"module_name."`) et interroge immédiatement et prioritairement le dictionnaire de traduction du bon module propriétaire (`modules/module_name/langs/<lang>/messages.json`).
> 2. **Élimination totale des collisions** : Cela évite qu'une clé générique (ex: `title`, `order_btn`, `submit`, `cancel`) n'aille piocher accidentellement la traduction du module hôte (`module_B`) ou du module `base`.
> 3. **Portabilité et autonomie** : Le composant emporte ses propres traductions et s'exécute de façon parfaitement autonome, quel que soit le module hôte dans lequel il est instancié.

##### E. Ciblage par Page et Raccourci Tout-en-Un `require_component`
Pour des raisons de performance et de légèreté, les scripts et styles d'un composant ne sont **JAMAIS** chargés globalement sur toutes les pages de l'ERP. Seuls les composants requis par la page courante sont injectés :
- **Dans un contrôleur Web (SPA / Coquille MelodiJS)** :
  ```python
  page = Page("Point de Vente", layout_comp().add(shell))
  # Charge scripts, styles et templates éjectés sans polluer le DOM SSR
  page.require_component("melodi_product", "card")
  page.require_component("example_supplier", "status_badge")
  return await response.render_page(page)
  ```
- **Dans un contrôleur Web (PageBuilder Python pur)** :
  ```python
  container = Component("mon_module", "view")
  # Raccourci conteneur fluide : instancie avec contexte et ajoute au slot
  container.require_component("melodi_product", "card", slot="product_slot", product_id=10)
  ```
- **Consommation côté client (MelodiJS)** :
  ```javascript
  import { createApp } from '/static/base/melodiJS/index.js';

  createApp({
    components: window.melodi?.components || {}
  }).mount('#app');
  ```

##### F. Gestion et Chargement Automatique des Composants Enfants
Lorsqu'un composant UI réutilisable comporte des composants enfants (composant composite), MELODI garantit leur chargement selon trois mécanismes complémentaires :

1. **Parcours récursif de l'arbre PageBuilder en Python (`container.require_component` ou `parent.add(child)`)** :
   Si vous assemblez une hiérarchie côté serveur en Python :
   ```python
   container.require_component("melodi_product", "card", slot="main")
   ```
   `page.render()` appelle récursivement la collecte sur toute l'arborescence. Les assets (CSS, JS) et templates Jinja2 de **tous les enfants et sous-enfants** sont collectés et injectés automatiquement sans doublon.

2. **Résolution transitive des dépendances déclarées (`comp.add_dependency(...)`)** :
   Si le template d'un composant parent utilise directement les balises d'un composant enfant (par exemple `product_card` qui intègre `<example-supplier-status-badge>` dans son template), le composant parent déclare ses dépendances lors de sa création :
   ```python
   card = Component(self.dirname, "product_card", tag="example-supplier-product-card")
   card.add_template("components/product_card.html", as_template=True)
   card.require_js("/static/example_supplier/js/product_card.js")
   card.add_dependency("example_supplier", "status_badge")
   self.register_component("product_card", card)
   ```
   Dès lors qu'une page requiert le parent (`page.require_component("example_supplier", "product_card")`), PageBuilder résout automatiquement et transitivement la chaîne de dépendances. Le badge enfant est ainsi chargé dans `window.melodi.components` sans que le consommateur n'ait à le demander manuellement.

3. **Imbrication réactive côté client MelodiJS (`<slot></slot>` & Balises Enfants)** :
   - Si le parent propose un `<slot></slot>`, le template client peut injecter n'importe quel enfant :
     ```html
     <example-supplier-card>
       <example-supplier-status-badge status="online"></example-supplier-status-badge>
     </example-supplier-card>
     ```
   - MelodiJS compile récursivement l'ensemble des balises déclarées dans `components: window.melodi.components`, assurant une réactivité imbriquée sans aucun effort supplémentaire.

#### 4. Dual-Routing Standard (Server-Side PageBuilder + Client-Side MelodiRouter)

MELODI establishes a clear separation of concerns between server-side page routing and client-side multi-view state transitions:

1. **Macro-Routing (Server-Side with `AdminRouter` & `PageBuilder`)**:
   - `AdminRouter` and route decorators (`@require_permission`) enforce security, user session authentication, and URL matching at the ERP level.
   - `core/page_builder` renders the administrative shell (`admin_layout`), the permission-filtered navigation sidebar, breadcrumbs, and automated asset deduplication.
2. **Micro-Routing (Client-Side with `MelodiRouter`)**:
   - When a specific module interface requires multiple sub-views without leaving the page (e.g. POS Express, Waiter SPA, multi-step configuration wizards, or order detail transitions), use **`MelodiRouter`** (`base/static/melodiJS/router.js`) in **`hash` mode** (`mode: 'hash'`).
   - Hash routes (e.g. `#/tables`, `#/order/:id`, `#/cart`) execute instantaneous 60 FPS transitions inside the module container (`<router-view>` or dynamic component switching) without interfering with Quart's server-side HTTP routes.
   - The user enjoys a 100% native SPA feel while remaining firmly protected within the ERP's administrative framework.

### 8.6 Module-as-SPA standard (MelodiJS + MelodiRouter + MelodiStore)

> [!IMPORTANT]
> **Règle par défaut** : toute interface utilisateur d'un module MELODI est développée **en priorité comme une SPA (Single Page Application) unique** construite avec **MelodiJS** (`createApp`), **MelodiRouter** (navigation interne en mode `hash`) et **MelodiStore** (état partagé). Un ensemble de pages Jinja2 indépendantes rechargées à chaque clic n'est plus le modèle par défaut.
>
> **Exception** : si le module est trop vaste, on le **découpe en plusieurs SPA**, chacune centrée sur un public ou un usage précis (voir §4 ci-dessous).

#### 1. Default architecture: one module = one SPA

```text
Server (Quart)                              Client (browser / SPA)
──────────────                              ───────────────────────
GET /admin/<module>/app  ──► Jinja2 shell ──► createApp(root)
   (auth + permission,        (i18n,              ├── app.use(MelodiRouter, mode: 'hash')
    no DB queries)             skeletons, root)   │     #/            → DashboardView
                                                  │     #/items       → ItemListView
GET /api/<module>/...    ◄── melodi.api ──────────┤     #/items/:id   → ItemDetailView
   (JSON, services)                               └── app.use(MelodiStore) → $store
```

- **A single server route serves the SPA shell** (for example `/admin/<module>/app`, or the module root `/admin/<module>`). It checks authentication and permissions and returns the Jinja2 shell instantly. Per §8.2, it never queries the database.
- **All internal navigation happens on the client** with `MelodiRouter` in `hash` mode (`#/`, `#/items`, `#/items/:id`). Do not create one server route and one Jinja2 template per screen.
- **Shared state** (current user, filters, cart, selection, cached lists) lives in **one `MelodiStore`** installed with `app.use(store)` and read through `this.$store` in components. Avoid duplicated local state and globals on `window`.
- **Data** is loaded only through `melodi.api` (`/api/<module>/...`). Show skeleton loaders (`.ds-skeleton-*`) while it loads.
- **Translations**: user-facing labels are resolved server-side in the shell (`{{ t(...) }}`). If views defined in JS need text, pass it as a JSON dictionary injected by the shell (`window.<MODULE>_I18N = {{ i18n|tojson }}`) built with `t()`. Never hardcode strings in JS.
- **UI**: Bootstrap for layout, MELODI Design System (`.ds-*`, `var(--ds-*)`) for every visual component (§8.3).

#### 2. Standard SPA file structure

> [!NOTE]
> **Distinction SPA vs PWA** : Chaque module MELODI est par défaut une **SPA (Single Page Application)** fluide et réactive. Les fonctionnalités spécifiques aux PWA (`manifest.json` pour installation sur écran d'accueil, Service Worker `sw.js` pour mise en cache hors-ligne) ne sont PAS requises pour une SPA standard et ne doivent être créées que si une application mobile installable autonome ou un mode hors-ligne spécifique est expressément exigé.

```text
modules/<module_name>/
├── controllers/
│   ├── web.py              # 1 route de shell par SPA
│   └── api.py              # REST JSON consommé par la SPA
├── templates/
│   └── spa_shell.html      # Jinja2 shell: i18n, root #<module>-app, skeletons
└── static/
    └── js/
        ├── app.js          # entry point: createApp + MelodiRouter + MelodiStore + mount
        ├── store.js        # MelodiStore definition (state, getters, mutations, actions)
        ├── router.js       # routes table (hash mode) + beforeEach guards
        ├── views/          # one component per screen (DashboardView.js, ItemListView.js…)
        └── components/     # reusable UI components inside the SPA
```

#### 3. Reference implementation

```javascript
// static/js/store.js
import { MelodiStore } from '/static/base/melodiJS/index.js';

export const store = new MelodiStore({
  state: () => ({ items: [], loading: false }),
  getters: {
    itemCount: (state) => state.items.length,
  },
  mutations: {
    setItems(state, items) { state.items = items; },
    setLoading(state, value) { state.loading = value; },
  },
  actions: {
    async fetchItems({ commit }) {
      commit('setLoading', true);
      try {
        const res = await window.melodi.api.get('/api/<module>/items');
        commit('setItems', res.data || []);
      } finally {
        commit('setLoading', false);
      }
    },
  },
});
```

```javascript
// static/js/router.js
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { DashboardView } from './views/DashboardView.js';
import { ItemListView } from './views/ItemListView.js';
import { ItemDetailView } from './views/ItemDetailView.js';

export const router = new MelodiRouter({
  mode: 'hash', // REQUIRED: never conflicts with Quart's server routes
  routes: [
    { path: '/', component: DashboardView },
    { path: '/items', component: ItemListView },
    { path: '/items/:id', component: ItemDetailView },
  ],
});
```

```javascript
// static/js/app.js
import { createApp } from '/static/base/melodiJS/index.js'; // delimiters ['[[', ']]'] by default
import { router } from './router.js';
import { store } from './store.js';

document.addEventListener('DOMContentLoaded', async () => {
  const rootEl = document.getElementById('<module>-app');
  if (!rootEl) return;

  const app = createApp({
    hooks: {
      mounted() {
        if (!window.location.hash) window.location.hash = '#/';
      },
    },
  });

  app.use(router);
  app.use(store);
  await app.mount(rootEl);
});
```

```python
# controllers/web.py: a single shell route per SPA (no DB queries)
class MyModuleWebController:
    @staticmethod
    async def spa_shell(request: Request, response: Response):
        content = Component(module_name="<module>", name="spa_shell", context={})
        content.require_js("/static/<module>/js/app.js", priority=30, type="module")
        page = Page(t("<module>.app_title", "Mon module"), admin_layout(content))
        return await response.render_page(page)
```

> [!CAUTION]
> `base/static/melodiJS/` is read-only (§8.5). MelodiJS, MelodiRouter and MelodiStore are **consumed through imports** from `/static/base/melodiJS/index.js`. Never copy or modify them.

#### 4. When and how to split into multiple SPAs

Keep **a single SPA** as long as the module stays coherent. **Split into several SPAs** as soon as one of these criteria applies:

| Split criterion | Example |
|---|---|
| **Distinct audiences / roles** with different permissions and usage | Back-office manager vs field operator vs end customer |
| **Different devices or contexts** (mobile, terminal, kiosk, office) | Waiter SPA (smartphone), KDS (kitchen screen), POS (checkout terminal) |
| **Excessive size**: roughly more than 10–15 views, or an overly heavy JS bundle / store | ERP back-office covering catalog, stock, sales, reporting… |
| **Independent business domains** with little shared state | Configuration/settings vs daily operations |

Rules for splitting:

- Each SPA has **its own shell route**, **its own `MelodiRouter`** and **its own `MelodiStore`**.
- Organize the code into sub-folders: `static/<spa_name>/js/...`, `templates/<spa_name>_shell.html`, and routes such as `/admin/<module>/<spa_name>`.
- The SPAs of a module **share the same REST API** (`/api/<module>/...`) and the same services. Splitting is done on the frontend only, never by duplicating business logic.
- Reusable components shared by several SPAs go into `static/shared/js/components/`. Never duplicate them.
- Each SPA is registered in navigation (`register_navigation`, as a child of the module root menu) with its own `required_permission`.
- Avoid going too far the other way: **do not create one SPA per screen**. A SPA groups all the screens for a single usage or persona.

```text
modules/melodi_restaurant/
├── templates/
│   ├── manager_shell.html      # Back-office SPA (menu, tables, reports)
│   ├── waiter_shell.html       # Waiter SPA (mobile order taking)
│   └── kds_shell.html          # Kitchen SPA (KDS screen)
└── static/
    ├── shared/js/components/   # components shared by the 3 SPAs
    ├── manager/  (js/app.js, js/store.js, js/router.js, js/views/)
    ├── waiter/   (js/app.js, js/store.js, js/router.js, js/views/)
    └── kds/      (js/app.js, js/store.js, js/router.js, js/views/)
```

#### 5. Accepted exceptions to the SPA model

A classic Jinja2 page (shell + a single MelodiJS component, without a router) is still acceptable only for:

- simple one-off screens with no internal navigation (a single settings form, a static information page),
- pages from the `base` module or the core (login, installation, error pages),
- reusable components inserted into another module's pages (§8.5).

In every other case, an agent that builds a multi-screen module without MelodiRouter/MelodiStore must explain why in its report.

#### 6. Obligation de vérification et de test systématique du Frontend et des Appels API (Browser & Integration Verification)

> [!IMPORTANT]
> **Règle absolue de test et de validation** : Lorsqu'un développeur ou agent IA crée ou modifie du code frontend (composants réactifs MelodiJS, vues de SPA, gestionnaires de routes, mutations `MelodiStore`, ou formulaires), **il est formellement obligatoire de tester systématiquement les appels API vers le backend et de vérifier le comportement réel dans le navigateur** pour détecter et corriger immédiatement tout bug avant de considérer la tâche comme achevée.

##### 1. Pourquoi cette vérification est indispensable
Le frontend réactif (MelodiJS côté client) et le backend asynchrone (Quart/REST API côté serveur) forment une architecture découplée communiquant via HTTP JSON (`melodi.api`). Les erreurs silencieuses les plus fréquentes incluent :
- **Désynchronisation des clés ou structures JSON** : le frontend attend `item.name` ou `item.company_ids` alors que le backend renvoie une structure différente ou `None`.
- **Routes API introuvables ou mal configurées** : URL avec faute de frappe, méthode HTTP incorrecte (`GET` au lieu de `POST`/`PUT`), paramètre de requête manquant (`?id=...`).
- **Erreurs d'hydratation ou exceptions JavaScript** : tentative d'accéder à une propriété sur `undefined` dans un template MelodiJS (`item.user.username` alors que `item.user` est `null`), entraînant un blocage silencieux du composant.
- **Formulaires non réactifs ou requêtes fantômes** : soumission de formulaire sans `event.preventDefault()`, payload partiel ou manquant, mauvais encodage de paramètres ou gestion déficiente des états d'erreur.

##### 2. Protocole obligatoire de test pour tout développement Frontend

Chaque développement frontend doit être vérifié selon le protocole suivant :

1. **Validation des Endpoints API sous-jacents (Backend / Integration)** :
   - Tester chaque route API (`GET`, `POST`, `PUT`, `DELETE`) utilisée par le composant (via des requêtes curl, tests unitaires ou scripts de test).
   - Vérifier le statut HTTP (200 OK, 201 Created, 400 Bad Request, 404 Not Found) et s'assurer que le format de réponse `{ "success": true, "data": ... }` correspond fidèlement aux attentes du store MelodiJS.
   - Vérifier la gestion gracieuse des erreurs : envoyer des données invalides ou un identifiant inexistant et vérifier que l'API renvoie un message d'erreur clair et que le store capture l'erreur sans planter.

2. **Vérification de l'affichage et de l'hydratation dans le navigateur** :
   - Vérifier que la route SPA (ex: `/admin/<module>#/`, `#/new`, `#/view/:id`, `#/edit/:id`) charge le squelette HTML sans saut de page (CLS), puis monte le composant MelodiJS avec succès.
   - Vérifier qu'aucun code MelodiJS brut n'apparaît à l'écran (`[[ ... ]]`, directives non compilées) avant ou pendant le chargement.
   - S'assurer que les états de chargement (Skeleton loaders `.ds-skeleton-*` ou spinners) s'affichent correctement pendant la récupération des données via `melodi.api`.

3. **Vérification interactive des actions et formulaires** :
   - Tester la saisie dans tous les champs, la commutation d'onglets, et la soumission des formulaires.
   - Vérifier que la soumission envoie la bonne requête HTTP au backend, que les indicateurs d'enregistrement (`saving`, bouton désactivé) s'activent, et qu'une redirection ou un message de confirmation apparaît.
   - Tester l'annulation ou le retour arrière (`$router.push('/list')`) pour s'assurer que l'historique et la navigation hash restent cohérents.

4. **Contrôle strict des journaux et de la console navigateur** :
   - **Console JavaScript** : zéro avertissement non géré, zéro `Uncaught TypeError` ou `ReferenceError`.
   - **Onglet Réseau (Network)** : toutes les requêtes d'icônes (`/static_base_icons?...`), de scripts (`/static/.../app.js`) et d'API doivent renvoyer des codes 200/304 sans aucune erreur 404 ou 500 inattendue.

### 8.6.1 Aperçu détaillé des 4 Architectures de Création de Pages (MPA, MPA + Réactivité, SPA, et Hybride MPA + Multi-SPA)

MELODI ERP offre une flexibilité architecturale complète pour construire des interfaces utilisateur en combinant `PageBuilder` (`core/page_builder`), les **composants du Design System (`ds_*`)** et le framework réactif **MelodiJS** (`createApp`, `MelodiRouter`, `MelodiStore`).

Voici le guide de référence détaillant les **4 façons de créer des pages** dans MELODI et comment y intégrer les composants `ds_*`.

#### Tableau comparatif et matrice de décision

| Architecture | Routage & Navigation | État & Données | Composants `ds_*` utilisés | Cas d'usage recommandés |
| :--- | :--- | :--- | :--- | :--- |
| **1. Style MPA pur**<br>*(Server-Side Rendering)* | Serveur (`WebRouter` / `AdminRouter`). Chaque clic charge une nouvelle URL HTTP. | Contexte Python passé au `Component` ou arbre `ds_*` pur. | En arbre Python (`children=[...]`) **ou** dans Jinja2 (`{{ ds_*() }}`). | Pages d'authentification (`/login`, `/register`), wizard d'installation, pages d'erreurs, états imprimables/PDF, pages vitrines ou écrans consultatifs simples sans navigation interne. |
| **2. Style MPA + Réactivité locale**<br>*(Îlots MelodiJS)* | Serveur (`AdminRouter`) entre les pages ; réactivité locale dans la page (sans `MelodiRouter`). | `createApp({ data(), methods, computed })` monté sur un conteneur de la page + appels `melodi.api`. | `{{ ds_*() }}` dans le template Jinja2 avec attributs réactifs (`extra_attrs='@click="..."'`, `value='[[ ... ]]'`). | Écran unique nécessitant des calculs en direct (simulateur, configurateur, tableau filtrable autonome, formulaire dynamique) ou composant partagé (`require_component`). |
| **3. Style SPA complet**<br>*(Module-as-SPA — **Standard par défaut**)* | 1 seule route serveur pour la coquille + `MelodiRouter` (`mode: 'hash'`) côté client (`#/`, `#/new`, `#/view/:id`). | **0 requête SQL** dans le contrôleur Web. Tout passe par `MelodiStore` + `melodi.api` (`/api/<module>/...`). | `{{ ds_page_header(...) }}`, `{{ ds_stat_card(...) }}`, `{{ ds_segmented_control(...) }}`, `{{ ds_empty_state(...) }}` dans les `<template id="tpl-...">`. | **Par défaut pour tout module métier cohérent** (CRM, Facturation, Stock, Point de Vente, Gestion de Projet, etc. jusqu'à ~10–15 vues). |
| **4. Style Hybride MPA + Multi-SPA**<br>*(Grands modules & Socle `base`)* | Macro-navigation serveur (`AdminRouter`) entre les domaines + Micro-navigation `MelodiRouter` (`hash`) au sein de chaque SPA. | Plusieurs `MelodiStore` indépendants (1 par SPA) consommant la **même API REST** (`/api/<module>/...`). | `ds_*` dans chaque coquille `<spa>_shell.html` + dans les pages MPA annexes. | **Modules très vastes (> 15 vues)** ou multi-audiences/multi-terminaux (ex. module `base` découpé en 6 SPAs + Login MPA ; module `restaurant` avec SPA Manager, SPA Serveur Mobile et SPA Cuisine KDS). |

---

#### Mode 1 : Style MPA pur (Multi-Page Application — Rendu Serveur avec `PageBuilder` & `ds_*`)

Dans le modèle **MPA pur**, chaque page correspond à une route HTTP serveur. Vous disposez de **deux variantes** pour construire la vue avec les composants du Design System :

##### Variante 1A — Composition 100 % Python façon Flutter (Zéro fichier `.html` requis)
Idéal pour construire rapidement des tableaux de bord ou des pages structurées directement en Python en imbriquant les composants `ds_*` via `children=[...]`, `actions=[...]` et `footer=[...]` :

```python
# modules/fleet/controllers/web.py
from core.routing import Request, Response
from core.page_builder import Page
from base.components import (
    admin_layout, ds_container, ds_page_header, ds_row, ds_column,
    ds_stat_card, ds_card, ds_button, ds_data_table, ds_callout
)

class FleetMPAWebController:
    @staticmethod
    async def overview(request: Request, response: Response):
        t = request.module.t
        # Construire l'arbre UI déclaratif façon Flutter
        content = ds_container(
            fluid=True,
            children=[
                ds_page_header(
                    title=t("fleet.title", "Parc Automobile"),
                    subtitle=t("fleet.subtitle", "Vue synthétique de la flotte"),
                    icon="directions_car",
                    actions=[
                        ds_button(
                            label=t("fleet.add_vehicle", "Ajouter un véhicule"),
                            variant="primary",
                            icon="add",
                            href="/admin/fleet/create"
                        )
                    ]
                ),
                ds_row(
                    gutter=3,
                    css_class="mb-4",
                    children=[
                        ds_column(span=4, children=[
                            ds_stat_card(title=t("fleet.total", "Véhicules"), value="24", icon="local_shipping", color="primary")
                        ]),
                        ds_column(span=4, children=[
                            ds_stat_card(title=t("fleet.active", "En service"), value="21", icon="check_circle", color="success")
                        ]),
                        ds_column(span=4, children=[
                            ds_stat_card(title=t("fleet.maint", "En maintenance"), value="3", icon="build", color="warning")
                        ]),
                    ]
                ),
                ds_callout(
                    title=t("fleet.tip_title", "Contrôle technique"),
                    message=t("fleet.tip_msg", "Pensez à vérifier les échéances trimestrielles d'assurance."),
                    variant="info",
                    css_class="mb-4"
                ),
                ds_card(
                    title=t("fleet.list_title", "Derniers véhicules enregistrés"),
                    children=[
                        ds_data_table(
                            columns=[
                                {"key": "plate", "label": t("fleet.plate", "Immatriculation")},
                                {"key": "model", "label": t("fleet.model", "Modèle")},
                                {"key": "status", "label": t("fleet.status", "Statut")},
                            ],
                            rows=[
                                {"plate": "LT-104-AA", "model": "Toyota Hilux", "status": "Actif"},
                                {"plate": "CE-892-BB", "model": "Renault Kangoo", "status": "Maintenance"},
                            ]
                        )
                    ]
                )
            ]
        )

        page = Page(t("fleet.title", "Parc Automobile"), admin_layout(content))
        return await response.render_page(page)
```

##### Variante 1B — Template Jinja2 MPA utilisant `{{ ds_*() }}`
Si vous préférez un fichier `.html` pour la mise en page fine Bootstrap tout en utilisant les composants `ds_*` :

```html
{# modules/fleet/templates/vehicle_print_summary.html #}
<div class="container-fluid py-3">
  {{ ds_page_header(
      title=t('fleet.summary_title', 'Fiche Véhicule'),
      subtitle=vehicle.plate,
      icon='directions_car',
      actions=[
        ds_button(label=t('common.back', 'Retour'), variant='outline-secondary', icon='arrow_back', href='/admin/fleet')
      ]
  ) }}

  <div class="row g-3">
    <div class="col-md-6">
      {{ ds_info_tile(label=t('fleet.plate', 'Immatriculation'), value=vehicle.plate, icon='badge', copyable=True) }}
    </div>
    <div class="col-md-6">
      {{ ds_info_tile(label=t('fleet.mileage', 'Kilométrage'), value=vehicle.mileage ~ ' km', icon='speed') }}
    </div>
  </div>
</div>
```

---

#### Mode 2 : Style MPA + Réactivité locale (Îlots réactifs MelodiJS sur pages serveur)

Dans ce modèle, la page est chargée via une route serveur classique, mais elle contient un **îlot réactif MelodiJS** (`createApp` sans `MelodiRouter`) ou des composants partagés (`page.require_component(...)`) pour offrir une interactivité immédiate (filtrage en direct, calculateur, saisie assistée) tout en structurant le visuel avec `{{ ds_*() }}`.

##### 1. Contrôleur Web (`controllers/web.py`)
```python
class TaxCalculatorWebController:
    @staticmethod
    async def calculator_page(request: Request, response: Response):
        comp = Component(module_name="accounting", name="tax_calculator", context={})
        comp.add_template("tax_calculator.html")
        # Chargement du script TypeScript compilé en module ES
        comp.require_js("/static/accounting/js/tax_calculator.js", priority=30, type="module")
        page = Page(request.module.t("accounting.calc_title", "Simulateur de Taxes"), admin_layout(comp))
        return await response.render_page(page)
```

##### 2. Template Hybride Jinja2 + `ds_*` + MelodiJS (`templates/tax_calculator.html`)
```html
<div id="tax-calculator-island" class="container-fluid py-3">
  {{ ds_page_header(
      title=t('accounting.calc_title', 'Simulateur de Taxes'),
      subtitle=t('accounting.calc_sub', 'Calcul instantané HT / TVA / TTC'),
      icon='calculate',
      actions=[
        ds_button(label=t('common.reset', 'Réinitialiser'), variant='outline-secondary', icon='refresh', extra_attrs='@click="reset"')
      ]
  ) }}

  <div class="row g-3 mb-4">
    <div class="col-md-4">
      {{ ds_stat_card(title=t('accounting.amount_ht', 'Montant HT'), value='[[ amountHT ]] FCFA', icon='payments', color='primary') }}
    </div>
    <div class="col-md-4">
      {{ ds_stat_card(title=t('accounting.tax_amount', 'TVA (19.25%)'), value='[[ taxAmount ]] FCFA', icon='percent', color='warning') }}
    </div>
    <div class="col-md-4">
      {{ ds_stat_card(title=t('accounting.amount_ttc', 'Total TTC'), value='[[ amountTTC ]] FCFA', icon='account_balance_wallet', color='success') }}
    </div>
  </div>

  <div class="ds-card p-4">
    <label class="ds-label mb-1">{{ t('accounting.enter_ht', 'Saisir le montant HT') }}</label>
    <input type="number" class="ds-input" v-model="amountHT">
  </div>
</div>
```

##### 3. Script TypeScript de l'îlot (`static/js/tax_calculator.ts` $\rightarrow$ compilé en `.js`)
```typescript
import { createApp } from '/static/base/melodiJS/index.js';

document.addEventListener('DOMContentLoaded', () => {
  const el = document.getElementById('tax-calculator-island');
  if (!el) return;

  createApp({
    delimiters: ['[[', ']]'],
    data() {
      return { amountHT: 100000 };
    },
    computed: {
      taxAmount(): number {
        return Math.round((Number(this.amountHT) || 0) * 0.1925);
      },
      amountTTC(): number {
        return (Number(this.amountHT) || 0) + this.taxAmount;
      }
    },
    methods: {
      reset() {
        this.amountHT = 0;
      }
    }
  }).mount(el);
});
```

---

#### Mode 3 : Style SPA complet (Module-as-SPA — Standard par défaut pour les modules métier)

C'est **l'architecture standard obligatoire par défaut** pour tout module métier (`contacts`, `invoicing`, `stock`, `project`, etc.).
- **Contrôleur Web ultra-léger (0 requête SQL)** : sert une seule fois la coquille `<module>_shell.html`.
- **Templates pré-traduits `<template id="tpl-...">` enrichis avec `{{ ds_*() }}`** : chaque vue de la SPA (`#tpl-contacts-list`, `#tpl-contact-form`, `#tpl-contact-detail`) est déclarée dans la coquille HTML et utilise directement `{{ ds_page_header(...) }}`, `{{ ds_stat_card(...) }}`, `{{ ds_segmented_control(...) }}`, `{{ ds_empty_state(...) }}` combinés aux expressions réactives `[[ ... ]]` de MelodiJS.
- **Navigation instantanée** : `MelodiRouter` en mode `hash` (`#/`, `#/new`, `#/edit/:id`, `#/view/:id`) + état centralisé `MelodiStore`.

##### Exemple réel de Coquille SPA utilisant les composants `ds_*` (`base/templates/spa/contacts_shell.html`)
```html
<div class="container-fluid py-3">
  <!-- Point de montage de la SPA avec Skeleton Loader initial -->
  <div id="contacts-app">
    <div class="ds-card p-4 shadow-sm mb-4">
      <div class="ds-skeleton-line mb-3" style="width: 250px; height: 32px;"></div>
      <div class="ds-skeleton-line mb-2" style="height: 40px;"></div>
    </div>
  </div>
</div>

<!-- Vue Liste de la SPA pré-traduite côté serveur avec composants ds_* -->
<template id="tpl-contacts-list">
  <div class="contacts-list-view">
    {{ ds_page_header(
      title=t('contacts.title', 'Annuaire des Contacts'),
      subtitle=t('contacts.subtitle', 'Gérez vos clients, fournisseurs et partenaires.'),
      icon='contacts',
      actions=[
        ds_button(label=t('contacts.new_contact', 'Nouveau Contact'), variant='primary', icon='add', extra_attrs='@click="goToNew"')
      ]
    ) }}

    <!-- KPIs réactifs ds_stat_card -->
    <div class="row g-3 mb-4">
      <div class="col-md-4">
        {{ ds_stat_card(title=t('contacts.kpi_total', 'Total Contacts'), value='[[ total ]]', icon='contacts', color='primary') }}
      </div>
      <div class="col-md-4">
        {{ ds_stat_card(title=t('contacts.filter_persons', 'Particuliers'), value='[[ personsCount ]]', icon='person', color='info') }}
      </div>
      <div class="col-md-4">
        {{ ds_stat_card(title=t('contacts.filter_companies', 'Entreprises'), value='[[ companiesCount ]]', icon='domain', color='success') }}
      </div>
    </div>

    <div class="ds-card p-4 shadow-sm mb-4">
      <!-- Barre de recherche + Segmented Controls -->
      <div class="row g-3 mb-3 align-items-center">
        <div class="col-md-5">
          <input type="search" class="ds-input w-100" v-model="searchQuery" @input="onSearch"
                 placeholder="{{ t('contacts.search_placeholder', 'Rechercher...') }}">
        </div>
        <div class="col-md-7 d-flex justify-content-md-end gap-2 flex-wrap">
          {{ ds_segmented_control(
            items=[
              {'value': 'table', 'label': t('contacts.view_table', 'Table'), 'icon': 'table_rows', 'attrs': ':class="viewMode === \'table\' ? \'active\' : \'\'" @click="setViewMode(\'table\')"'},
              {'value': 'cards', 'label': t('contacts.view_cards', 'Cartes'), 'icon': 'grid_view', 'attrs': ':class="viewMode === \'cards\' ? \'active\' : \'\'" @click="setViewMode(\'cards\')"'}
            ],
            active_value='__melodijs__',
            size='sm'
          ) }}
        </div>
      </div>

      <!-- Bascule réactive Vue Cartes (ds-kanban-card) vs Vue Table (ds-table) vs État Vide (ds_empty_state) -->
      <div v-if="contacts.length > 0 && viewMode === 'cards'" class="row g-3">
        <div class="col-md-6 col-xl-4" v-for="c in contacts" :key="c.contact_id">
          <div class="ds-kanban-card ds-kanban-card-primary">
            <div class="ds-kanban-card-title">[[ c.name ]]</div>
            <div class="ds-kanban-card-subtitle">[[ c.email ]]</div>
          </div>
        </div>
      </div>

      <div v-else-if="contacts.length > 0" class="table-responsive">
        <table class="ds-table w-100">
          <!-- Lignes v-for="c in contacts" -->
        </table>
      </div>

      <div v-else>
        {{ ds_empty_state(
          title=t('contacts.empty_title', 'Aucun contact trouvé'),
          description=t('contacts.empty_desc', 'Ajoutez un nouveau contact.'),
          icon='person_search',
          children=[
            ds_button(label=t('contacts.empty_create', 'Créer un Contact'), variant='primary', size='sm', icon='add', extra_attrs='@click="goToNew"')
          ]
        ) }}
      </div>
    </div>
  </div>
</template>

<script type="module" src="/static/base/spa/contacts/app.js"></script>
```

---

#### Mode 4 : Style Hybride MPA + Multi-SPA (Découpage d'un grand module en plusieurs SPAs spécialisées + Pages MPA annexes)

Lorsqu'un module dépasse **10 à 15 écrans**, s'adresse à des **rôles distincts** (ex. Manager Back-Office vs Opérateur Terrain vs Écran Kiosque) ou combine des domaines métiers indépendants avec des pages publiques/système sans navigation interne, on applique l'architecture **Hybride MPA + Multi-SPA** :

```text
                       Routage Serveur (MPA / AdminRouter & WebRouter)
                                              │
        ┌─────────────────────────────────────┼─────────────────────────────────────┐
        ▼                                     ▼                                     ▼
  Pages MPA Pures                    SPA Domaine 1 (CRM)                   SPA Domaine 2 (Sécurité)
  (/admin/login, /install)           (/admin/base/contacts)                (/admin/base/users)
  • Rendu SSR PageBuilder            • Coquille contacts_shell.html        • Coquille users_shell.html
  • Composants ds_*                  • MelodiRouter (hash) :               • MelodiRouter (hash) :
  • Aucune SPA lourde                  #/list, #/new, #/view/:id             #/users, #/roles, #/permissions
                                     • MelodiStore (contactsStore)         • MelodiStore (usersStore)
                                              │                                     │
                                              └──────────────────┬──────────────────┘
                                                                 ▼
                                              API REST Unique & Services Partagés
                                                    (/api/base/...)
```

##### Règles d'or du mode Hybride MPA + Multi-SPA (exemple du module `base`) :
1. **Unicité de la couche API & Services** : Toutes les SPAs et pages MPA d'un même module consomment les mêmes services Python et la même API REST (`/api/<module>/...`).
2. **Isolation des SPAs frontend** : Chaque SPA possède sa propre route de coquille (`templates/spa/<domaine>_shell.html`) et son propre dossier TypeScript (`static/spa/<domaine>/app.ts`, `router.ts`, `store.ts`, `views/*.ts`).
3. **Pages MPA réservées aux flux linéaires ou hors-cadre** : Les écrans d'authentification (`login.html`, `register.html`), d'installation (`install/step1..4.html`), d'erreur ou d'export imprimable restent en MPA pur pour un chargement initial minimal.
4. **Harmonisation visuelle 100 % Design System (`ds_*`)** : Qu'une vue soit rendue en MPA pur, en îlot réactif ou dans une SPA, elle utilise **exactement les mêmes composants `ds_*`** (`ds_page_header`, `ds_stat_card`, `ds_card`, `ds_segmented_control`, `ds_list_tile`, `ds_info_tile`, `ds_empty_state`), garantissant une unité ergonomique et visuelle totale sur tout l'ERP.

### 8.7 Standard TypeScript obligatoire et compilation co-localisée compressée (Zéro JavaScript pur)

> [!IMPORTANT]
> **RÈGLE ABSOLUE ET OBLIGATOIRE : DÉVELOPPEMENT FRONTEND 100% EN TYPESCRIPT (`.ts`)**
> Dans MELODI, **TOUT le code frontend (composants MelodiJS, vues SPA, stores MelodiStore, routeurs MelodiRouter, clients d'API, utilitaires, contrôleurs client)** DOIT ÊTRE RÉDIGÉ EXCLUSIVEMENT EN **TypeScript (`.ts`)** au lieu du JavaScript pur.
> 
> - **Interdiction formelle d'écrire des fichiers `.js` à la main** : Aucun fichier `.js` ne doit être créé, écrit ou maintenu manuellement.
> - **Les fichiers `.js` sont de simples artefacts générés** : Les fichiers `.js` exécutés par le navigateur sont le résultat exclusif de la compilation automatique via `npm run build` ou `npm run watch`.
> - **Ne jamais modifier un `.js` compilé** : Toute modification directe dans un fichier `.js` généré constitue une erreur grave, car elle sera écrasée et perdue lors de la prochaine passe de compilation. Toute correction de bug ou évolution doit être faite dans le fichier source `.ts`.

#### 1. Principes du standard TypeScript

1. **Typage rigoureux et contrats d'interfaces** :
   - Définir des `interface` ou `type` TypeScript pour tous les modèles de données, payloads d'API, paramètres de requêtes, états de stores (`State`), mutations et événements.
   - Éliminer les types `any` au profit de types précis ou génériques (`ApiResponse<T>`, `Product`, `Order`, etc.).

2. **Règle fondamentale de co-localisation et de compression** :
   - **Même emplacement que la source (`co-location`)** : Tout fichier TypeScript source (`<path>/foo.ts`) génère son fichier JavaScript compilé (`<path>/foo.js`) **exactement dans le même répertoire**, préservant ainsi la structure d'arborescence et les imports relatifs ou absolus de l'ERP.
   - **Compression & Minification systématique** : Le code JavaScript généré est automatiquement compressé et minifié (`minify: true`), éliminant les espaces, commentaires et optimisant les identifiants pour des performances de chargement optimales.
   - **Compatibilité navigateur maximale** : La compilation cible les navigateurs standards (`target: ['es2017', 'chrome61', 'firefox60', 'safari11', 'edge16']`), garantissant le support de tous les navigateurs prenant en charge les modules ES standards sans dépendance lourde.

3. **Convention des imports de modules ES** :
   - Dans les fichiers `.ts`, les imports relatifs d'autres fichiers TypeScript co-localisés doivent respecter la convention ESM standard (importer avec l'extension `.js` ou importer des répertoires index) afin que le code compilé s'exécute directement dans le navigateur sans transpileur runtime tiers :
     ```typescript
     // Dans modules/mon_module/static/js/app.ts
     import { createApp } from '/static/base/melodiJS/index.js';
     import { router } from './router.js';
     import { store } from './store.js';
     import type { Product } from './types.js';
     ```

#### 2. Commandes de compilation TypeScript
Le projet intègre un compilateur rapide et un script de build dédié (`scripts/build_ts.js`) :

```bash
# Compiler et compresser tous les fichiers .ts du projet vers leurs .js co-localisés
npm run build

# Mode surveillance automatique (recompile et compresse instantanément à chaque sauvegarde de .ts)
npm run watch

# Vérification stricte des types sans émission de fichiers
npm run type-check

# Vérification des types puis compilation complète
npm run build:check
```

#### 3. Configuration et exclusions
- `tsconfig.json` est configuré avec `noEmit: true` pour le type-checking global, et résout les chemins d'importation vers `/static/base/...`.
- `scripts/build_ts.js` orchestre la découverte de tous les fichiers `.ts` du projet (en excluant `node_modules`, `venv`, `storage`) et produit les `.js` minifiés avec leurs source-maps `.js.map`.
- `.gitignore` ignore automatiquement `node_modules/`, `.tsbuildinfo` et `*.js.map`, tout en permettant la distribution des fichiers `.js` compilés.

### 8.8 Standard SCSS obligatoire et compilation co-localisée compressée (Zéro CSS pur écrit à la main)

> [!IMPORTANT]
> **RÈGLE ABSOLUE ET OBLIGATOIRE : STYLES ET CSS 100% EN SCSS (`.scss`)**
> Dans MELODI, **TOUTES les feuilles de style (thèmes, composants Design System, styles spécifiques de modules, utilitaires)** DOIVENT ÊTRE RÉDIGÉES EXCLUSIVEMENT EN **SCSS (`.scss`)** au lieu du CSS pur.
> 
> - **Interdiction formelle d'écrire des fichiers `.css` à la main** : Aucun fichier `.css` ne doit être créé, écrit ou maintenu manuellement.
> - **Les fichiers `.css` sont de simples artefacts générés** : Les fichiers `.css` consommés par le navigateur et les templates sont le résultat exclusif de la compilation automatique via `npm run build:scss` ou `npm run watch:scss`.
> - **Ne jamais modifier un `.css` compilé** : Toute modification directe dans un fichier `.css` généré constitue une erreur grave, car elle sera écrasée et perdue lors de la prochaine passe de compilation. Toute modification de style doit être faite dans le fichier source `.scss`.
> - **Découplage strict des chaînes de compilation** : La compilation SCSS (`scripts/build_scss.js` via Dart Sass) et la compilation TypeScript (`scripts/build_ts.js` via esbuild) sont strictement découplées et exécutées indépendamment.

#### 1. Principes du standard SCSS

1. **Règle fondamentale de co-localisation et de compression** :
   - **Même emplacement que la source (`co-location`)** : Tout fichier SCSS source (`<path>/foo.scss`) génère son fichier CSS compilé (`<path>/foo.css`) **exactement dans le même répertoire**, préservant ainsi la résolution des chemins d'assets (`AssetManager`), des templates Jinja2 et des imports relatifs de l'ERP.
   - **Compression & Minification systématique** : Le code CSS généré est automatiquement compressé et minifié (`style: 'compressed'`), avec génération de source-maps (`.css.map`) pour le débogage dans les DevTools.
   - **Partials Sass (`_*.scss`)** : Les fichiers partiels dont le nom commence par un underscore (`_mon-composant.scss`) sont réservés aux fragments et mixins destinés à être importés via `@use` ou `@import`. Ils ne sont pas compilés individuellement en fichiers CSS autonomes.

2. **Compatibilité stricte avec les Tokens du Design System** :
   - L'utilisation de SCSS permet l'imbrication (`nesting`), les pseudo-classes via le sélecteur parent `&` (ex: `&:hover`, `&:focus`), et les mixins réutilisables.
   - Les propriétés de couleur, espacement, rayon et typographie doivent toujours référencer les variables et design tokens de base `var(--ds-*)`.

#### 2. Commandes de compilation SCSS et globale

Le projet intègre des scripts dédiés et découplés dans `package.json` :

```bash
# Compiler et compresser spécifiquement tous les fichiers .scss vers leurs .css co-localisés
npm run build:scss

# Mode surveillance automatique SCSS (recompile instantanément à chaque sauvegarde de .scss)
npm run watch:scss

# Compiler et compresser spécifiquement tous les fichiers .ts vers leurs .js co-localisés
npm run build:ts

# Mode surveillance automatique TypeScript
npm run watch:ts

# Compilation complète et ordonnée (TypeScript puis SCSS)
npm run build
```

### 8.9 Standard des bibliothèques externes tierces (dossier `libs/`) et gestion Git / Build

Pour maintenir un dépôt Git épuré et un packaging de production déterministe, MELODI applique une règle stricte de séparation :

1. **Emplacement obligatoire dans `static/libs/`** :
   - Toute bibliothèque CSS ou JavaScript tierce (ex: Bootstrap, HTMX, Chart.js, librairies d'icônes, plugins tiers) doit obligatoirement être placée dans un sous-dossier dédié sous **`static/libs/`** :
     - Pour le module système `base` : `base/static/libs/<nom_lib>/`
     - Pour un module métier : `modules/<nom_module>/static/libs/<nom_lib>/`
   - Le framework réactif interne **`base/static/melodiJS/`** est maintenu dans son répertoire dédié en lecture seule.

2. **Règle Git universelle et pérenne** :
   - Tous les fichiers `.js` et `.css` compilés issus des sources `.ts` et `.scss` de MELODI ERP sont **strictement ignorés par Git** et ne doivent jamais être commités dans le dépôt.
   - Tout contenu situé dans n'importe quel dossier `**/static/libs/**` ou `**/static/lib/**` ainsi que `base/static/melodiJS/**` est **systématiquement préservé et suivi par Git**, sans jamais nécessiter de modifier `.gitignore` lors de l'ajout d'une nouvelle bibliothèque tierce.

3. **Packaging de production (`scripts/build.py`)** :
   - Lors de la génération des archives de distribution (`python scripts/build.py --core` ou `--mod`), **tous les fichiers sources `.ts` et `.scss` de MELODI ERP sont automatiquement exclus** de l'archive (seuls les fichiers `.js` et `.css` compilés sont livrés).
   - Les dossiers de bibliothèques tierces (`libs/`, `lib/`, `melodiJS/`) sont automatiquement détectés et **préservés intacts** dans l'archive sans exclusion de typages ou de sources.

### 8.10 Standard universel de formatage des URLs et versioning des assets (`_url`)

Afin de garantir l'absence totale de cache périmé (*stale cache*), la standardisation du Design System et la protection contre les vulnérabilités de traversée de chemin ou d'injections de requêtes, MELODI impose l'utilisation systématique du helper universel `_url(scope: string, options: dict) -> string`.

Ce helper est disponible de manière rigoureusement identique dans l'ensemble des environnements de développement :
- **En Python backend** : importable via `from core.utils import _url` ou `from core.utils.url import _url`.
- **Dans les templates Jinja2** : accessible directement via la variable globale `{{ _url(scope, options) }}` dans tous les templates SSR et les composants PageBuilder (`Page.compile()`).
- **Côté frontend client** : exposé sur `window._url`, `window.melodi._url`, et importable sous forme de module ES depuis `/static/base/utils/url.js` (`import { _url } from '/static/base/utils/url.js'`).

#### 1. Scope `static` (Fichiers & assets statiques)
Formatage des URLs d'assets statiques avec résolution du module, normalisation des segments et **versioning automatique par hash de contenu** :
- **Options supportées** :
  - `module` (chaîne, obligatoire) : nom du module propriétaire (ex: `'base'`, `'melodi_product'`). Les caractères illégaux (`..`, espaces, délimiteurs de requête) sont strictement rejetés.
  - `path` (chaîne ou tableau de chaînes, obligatoire) : chemin relatif à `<module>/static/`. Exemple : `'css/app.css'` ou `['spa', 'appearance', 'app.js']`. Toute traversée de répertoire (`..`) est automatiquement neutralisée et rejetée.
  - `v` ou `version` (chaîne, optionnel) : surcharge manuelle du token de version. Si omis, le système calcule automatiquement le hash SHA-256 tronqué sur 8 caractères du fichier sur disque (avec cache en RAM `@lru_cache` ultra-rapide basé sur le mtime), ou bascule sur la version déclarée dans `infos.json`.

##### Exemples :
```python
# En Python :
from core.utils import _url
css_url = _url("static", {"module": "base", "path": "design_system/tokens.css"})
# Résultat -> "/static/base/design_system/tokens.css?v=a1b2c3d4"

# Avec un tableau de segments de chemin :
script_url = _url("static", {"module": "base", "path": ["spa", "settings", "app.js"]})
# Résultat -> "/static/base/spa/settings/app.js?v=9f8e7d6c"
```

```html
{# Dans un template Jinja2 : #}
<link rel="stylesheet" href="{{ _url('static', {'module': 'base', 'path': 'base.css'}) }}">
<script type="module" src="{{ _url('static', {'module': 'base', 'path': ['spa', 'contacts', 'app.js']}) }}"></script>
```

```typescript
// Côté Frontend TypeScript :
const bannerUrl = window._url("static", { module: "melodi_website", path: ["img", "hero.png"] });
```

#### 2. Scope `icons` (Icônes système du Design System)
Formatage des requêtes d'icônes vectorielles SVG vers le contrôleur dynamique `/static_base_icons` :
- **Options supportées** :
  - `name` (chaîne, obligatoire) : nom de l'icône dans `base/static/icons/` sans extension `.svg` (ex: `'search'`, `'check_circle'`, `'inventory_2'`).
  - `fill` ou `color` (chaîne, optionnel) : couleur SVG (nom CSS comme `'white'`, `'red'` ou code hexadécimal comme `'#10b981'`). Le symbole `#` est **automatiquement converti et encodé de manière sécurisée en `%23`** (ex: `%2310b981`) pour prévenir toute injection de paramètres d'URL.
  - `size` (entier ou chaîne, optionnel) : dimension en pixels (ex: `18` ou `'18px'`).
  - `raw` (booléen, optionnel) : si `True`, génère l'URL d'accès direct au fichier SVG brut `/static/base/icons/<name>.svg`.

##### Exemples :
```html
{# Dans un template Jinja2 : #}
<img src="{{ _url('icons', {'name': 'search'}) }}" alt="Recherche" style="width: 16px; height: 16px;">
<img src="{{ _url('icons', {'name': 'add', 'fill': 'white'}) }}" alt="Ajouter" style="width: 14px; height: 14px;">
<img src="{{ _url('icons', {'name': 'warning', 'fill': '#f59e0b', 'size': 20}) }}" alt="Attention">
```

```python
# Dans un service ou contrôleur API Python :
from core.utils import _url
service_descriptor = {
    "name": "Facturation",
    "icon": _url("icons", {"name": "receipt_long", "fill": "#0b5ed7"}),
}
```

```typescript
// Côté client TypeScript (MelodiJS / SPA) :
const iconUrl = window._url("icons", { name: step.icon, fill: step.color || "currentColor" });
```

#### 3. Extensibilité dynamique (`UrlRegistry`)
Le moteur d'URLs repose sur un registre extensible permettant d'ajouter de nouveaux scopes métiers sans modifier le code source du cœur :
- **En Python** :
  ```python
  from core.utils import register_scope
  register_scope("media", lambda opts: f"/api/media/{opts['id']}?thumb={opts.get('thumb', False)}")
  _url("media", {"id": "42", "thumb": True}) # -> "/api/media/42?thumb=True"
  ```
- **Côté Frontend TypeScript** :
  ```typescript
  window._url.registerScope("avatar", (opts) => `/avatars/${opts.userId}.png`);
  window._url("avatar", { userId: "user_42" }); // -> "/avatars/user_42.png"
  ```

#### 4. Règles d'or et interdictions formelles
- ❌ **Interdiction formelle de coder en dur des URLs statiques sans versioning** : écrire `<script src="/static/base/app.js"></script>` ou `<link href="/static/...css">` sans passer par `_url` est strictement interdit car cela entraîne des corruptions de cache chez les clients lors des mises à jour.
- ❌ **Interdiction formelle des concaténations manuelles d'icônes** : écrire `f"/static_base_icons?name={icon}&fill={color}"` ou `'/static_base_icons?name=' + name` est strictement prohibé en raison des risques d'oubli de `%23` sur les couleurs et d'injections de paramètres de requête.
- ✅ **Systématisme `_url`** : Utilisez systématiquement `_url("static", ...)` pour vos scripts/styles/images et `_url("icons", ...)` pour vos icônes Design System.

