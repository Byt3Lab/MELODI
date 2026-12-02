# Guide Technique — MELODI ERP Design System

Ce document constitue la référence officielle pour les développeurs travaillant sur le cœur de MELODI ERP ainsi que pour les auteurs de modules tiers. Il détaille l'architecture, les conventions visuelles, l'utilisation des composants et les règles d'extension du Design System.

---

## 1. Principes d'architecture

Le Design System de MELODI ERP repose sur 4 piliers :

1. **Tokens CSS centralisés** : hiérarchie en trois couches (Primitives $\rightarrow$ Sémantiques $\rightarrow$ Composants) pour piloter l'apparence sans modifier le balisage des templates.
2. **Isolation stricte des instances** : chaque composant est clonable et ne conserve aucun état transitoire ou contexte partagé entre deux requêtes.
3. **Déduplication automatique des assets** : les composants déclarent leurs styles (`.require_css()`) et leurs scripts (`.require_js()`), le moteur `AssetManager` se chargeant d'ordonner et dédupliquer les inclusions.
4. **Multi-thème natif** : support des thèmes officiel (`melodi`), clair (`light`) et sombre (`dark`), avec cascade de résolution (Défaut $\rightarrow$ Organisation $\rightarrow$ Préférence utilisateur).

---

## 2. Système de Tokens CSS

Les tokens sont définis dans `/static/base/design_system/tokens.css`.

### 2.1 Couche 1 : Primitives
Valeurs brutes d'échelle (couleurs, espacements, typographie, ombres, rayons) :
- Espacements : `--ds-space-1` (4px), `--ds-space-2` (8px), `--ds-space-4` (16px), `--ds-space-6` (24px), `--ds-space-8` (32px).
- Typographie : `--ds-font-sans`, `--ds-font-size-xs` à `--ds-font-size-3xl`.
- Rayons de bordure : `--ds-radius-sm` (4px), `--ds-radius-md` (8px), `--ds-radius-lg` (12px), `--ds-radius-full` (9999px).
- Ombres : `--ds-shadow-xs`, `--ds-shadow-sm`, `--ds-shadow-md`, `--ds-shadow-lg`.

### 2.2 Couche 2 : Tokens Sémantiques
À privilégier systématiquement dans vos règles CSS et composants :
- `--ds-color-primary` : couleur d'action et d'identité dominante.
- `--ds-color-accent` : couleur de surbrillance et liens.
- `--ds-color-surface` : arrière-plan des cartes, panneaux et modales.
- `--ds-color-surface-subtle` : arrière-plan secondaire/alterné.
- `--ds-color-bg` : arrière-plan général de page.
- `--ds-color-text` : texte principal (contraste élevé).
- `--ds-color-text-muted` : texte secondaire et libellés d'aide.
- `--ds-color-border` : bordures de séparation standards.
- Statuts métier : `--ds-color-success`, `--ds-color-warning`, `--ds-color-danger`, `--ds-color-info` (et leurs variantes `-bg` et `-border`).

### 2.3 Règle d'or pour les modules
> **Ne déclarez jamais de couleurs hexadécimales brutes dans vos feuilles de style.** Utilisez toujours `var(--ds-color-...)` pour garantir la compatibilité immédiate avec le mode sombre et les thèmes personnalisés.

---

## 3. Utilisation de la classe `Component`

### 3.1 Création et chargement
```python
from core.page_builder import Component

# Charge le template 'modules/crm/templates/contacts_list.html'
comp = Component(
    module_name="crm",
    name="contacts_list",
    context={"contacts": contacts_data}
)
```

### 3.2 Déclaration et déduplication des assets (`AssetManager`)
Le socle visuel (`tokens.css`, `components.css` et la feuille de style du thème actif) est automatiquement pris en charge par `AssetManager` via le layout (`layout_comp()`) et `Page.render()`.

Si un composant spécifique nécessite une feuille de style ou un script dédié :
```python
comp.require_css("/static/crm/contacts.css", priority=30)
comp.require_js("/static/crm/contacts.js", priority=30, defer=True)
```
**Garantie anti-doublon** :
- `AssetManager` normalise les URLs (en ignorant les query strings comme `?v=...`).
- Même si 50 instances du même composant sont présentes sur une page, chaque fichier CSS ou JS n'est émis **qu'une seule et unique fois**.
- `layout.html` délègue l'insertion des styles à `<!-- MELODI_HEAD_STYLES -->`, garantissant un code HTML épuré sans balise `<link>` en double.

### 3.3 Composition Déclarative Style Flutter (`children`, `actions`, `footer`) & Slots
Vous pouvez imbriquer vos composants de façon déclarative **comme en Flutter** directement lors de l'appel des fonctions `ds_*`, ou via `.add(child, slot)` :

```python
from base.components import (
    ds_row, ds_column, ds_card, ds_button,
    ds_info_tile, ds_form_field, ds_empty_state
)

view_tree = ds_row(
    gutter=3,
    children=[
        ds_column(
            span=6,
            children=[
                ds_card(
                    title="Fiche Client",
                    subtitle="Détails principaux",
                    actions=[
                        ds_button(label="Éditer", variant="outline-primary", size="sm", icon="edit"),
                    ],
                    children=[
                        ds_info_tile(label="Email", value="client@melodi.io", icon="email", copyable=True),
                        ds_form_field(name="name", label="Raison sociale", value="SARL Alpha", required=True),
                    ],
                    footer=[
                        ds_button(label="Sauvegarder", variant="primary", icon="save"),
                    ],
                )
            ],
        ),
        ds_column(
            span=6,
            children=[
                ds_empty_state(
                    title="Aucune facture",
                    description="Créez une première facture pour ce client.",
                    icon="receipt_long",
                    children=[
                        ds_button(label="Nouvelle facture", variant="primary", icon="add"),
                    ],
                )
            ],
        ),
    ],
)
```

Dans le template Jinja2 du parent, les emplacements d'insertion sont matérialisés par :
```html
<!-- MELODI_CHILDREN -->           {# Slot principal par défaut (children) #}
<!-- MELODI_CHILDREN:actions -->   {# Slot nommé 'actions' #}
<!-- MELODI_CHILDREN:footer -->    {# Slot nommé 'footer' #}
<!-- MELODI_CHILDREN:trailing -->  {# Slot nommé 'trailing' #}
```

### 3.4 Appel Direct dans les Templates Jinja2 (`{{ ds_*() }}`) & Cache RAM (`@lru_cache`)
Grâce à `Component.__html__()` et à l'injection automatique des fonctions `ds_*` dans le contexte Jinja2, vous pouvez appeler et imbriquer n'importe quel composant `ds_*` directement dans vos fichiers `.html` (MPA comme coquilles SPA `<template id="tpl-...">`) :

```jinja2
{{ ds_page_header(
    title=t('contacts.title', 'Annuaire des Contacts'),
    subtitle=t('contacts.subtitle', 'Gérez vos clients et partenaires.'),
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
```

- **Zéro impact sur la vitesse (`@lru_cache` en RAM)** : La lecture disque (`_cached_read_template`) et la compilation du bytecode Jinja2 (`_cached_jinja_template`) sont mises en cache en mémoire vive.
- **100 % compatible avec le multilingue dynamique (`t()`)** : Le cache conserve le bytecode compilé contenant l'appel `t('key')`, et non le texte traduit figé. Le changement de langue (`fr` $\leftrightarrow$ `en`) est donc pris en compte instantanément à chaque requête sans jamais invalider le cache.

---

## 4. Bibliothèque de Composants Prêts à l'Emploi (95+ composants `ds_*`)

Le module `base.components` propose plus de 95 fonctions usines Python organisées en 14 catégories :

```python
from base.components import (
    # Fondamentaux & Layout
    ds_container, ds_row, ds_column, ds_grid, ds_stack,
    ds_page_header, ds_card, ds_stat_card, ds_data_table, ds_empty_state,
    ds_button, ds_badge, ds_alert, ds_modal, ds_form_field, ds_avatar,
    # Composants Style Flutter & ERP Avancés
    ds_list_tile,
    ds_segmented_control,
    ds_info_tile,
    ds_sticky_action_bar,
    ds_stepper,
    ds_kanban_card,
    ds_status_ribbon,
    ds_quick_action_card,
    ds_avatar_group,
    ds_callout,
    ds_secret_field,
)
```

### Nouveaux Composants Style Flutter & ERP Avancés :
1. **`ds_list_tile`** : Élément de liste universel (`icon`/`avatar_text`, `title`, `subtitle`, `badge`, slot `trailing=[...]`).
2. **`ds_segmented_control`** : Sélecteur segmenté fluide (`CupertinoSegmentedControl`) pour filtrer ou basculer entre vues (`Table` / `Cartes`).
3. **`ds_info_tile`** : Tuile clé/valeur avec médaillon d'icône et bouton de copie rapide (`copyable=True`) pour les fiches 360°.
4. **`ds_sticky_action_bar`** : Barre d'action flottante glassmorphique en bas d'écran (`Annuler` / `Enregistrer`).
5. **`ds_stepper`** : Pipeline d'étapes de processus ERP (`Brouillon` $\rightarrow$ `Validation` $\rightarrow$ `Payé`).
6. **`ds_kanban_card`** : Carte métier structurée pour vues Grille / Kanban.
7. **`ds_status_ribbon`** : Ruban d'état diagonal ou supérieur (`PAYÉ`, `VALIDÉ`).
8. **`ds_quick_action_card`** : Carte raccourci d'action rapide avec flèche animée.
9. **`ds_avatar_group`** : Avatars empilés avec compteur `+N`.
10. **`ds_callout`** : Encart pédagogique / astuce métier avec bordure d'accentuation.
11. **`ds_secret_field`** : Champ clé API / token masqué avec bascule œil et copie.

---

## 5. Les 4 Architectures de Création de Pages dans MELODI ERP

| Mode | Description | Utilisation des composants `ds_*` |
| :--- | :--- | :--- |
| **1. Style MPA pur** | Rendu serveur classique (`PageBuilder`) sans routeur client. Utilisé pour Login, Installation, pages d'erreurs ou états imprimables. | En arbre Python (`children=[...]`) dans le contrôleur Web **ou** via `{{ ds_*() }}` dans un template Jinja2. |
| **2. Style MPA + Réactivité locale** | Page serveur enrichie d'un îlot réactif MelodiJS (`createApp` sans `MelodiRouter`) ou d'un composant partagé (`page.require_component`). | `{{ ds_*() }}` dans le template avec expressions `[[ ... ]]` et `extra_attrs='@click="..."'`. |
| **3. Style SPA complet (*Standard par défaut*)** | 1 seule route serveur pour la coquille (`0 requête SQL`) + `MelodiRouter` (`mode: 'hash'`) + `MelodiStore` + `melodi.api`. | `{{ ds_page_header(...) }}`, `{{ ds_stat_card(...) }}`, `{{ ds_segmented_control(...) }}`, `{{ ds_empty_state(...) }}` à l'intérieur des `<template id="tpl-...">`. |
| **4. Style Hybride MPA + Multi-SPA** | Pour les grands modules (> 15 vues ou rôles distincts, comme `base`) : routage serveur entre domaines + 1 SPA autonome par domaine partageant la même API REST. | `ds_*` dans chaque coquille `<domaine>_shell.html` et dans les pages MPA annexes. |

### Exemple en Mode SPA (Coquille HTML + MelodiJS + `ds_*`) :
```html
<template id="tpl-contacts-list">
  <div class="contacts-list-view">
    {{ ds_page_header(
      title=t('contacts.title', 'Annuaire des Contacts'),
      subtitle=t('contacts.subtitle', 'Gérez vos contacts commerciaux.'),
      icon='contacts',
      actions=[
        ds_button(label=t('contacts.new_contact', 'Nouveau Contact'), variant='primary', icon='add', extra_attrs='@click="goToNew"')
      ]
    ) }}

    <div class="row g-3 mb-4">
      <div class="col-md-4">
        {{ ds_stat_card(title=t('contacts.kpi_total', 'Total Contacts'), value='[[ total ]]', icon='contacts', color='primary') }}
      </div>
    </div>
  </div>
</template>
```

---

## 6. Système de Thèmes et Personnalisation

### 6.1 Thèmes intégrés
- **`melodi`** : identité officielle, bleu nuit `#002a4e`, contraste moderne.
- **`light`** : thème clair pur, fond lumineux `#f8fafc`.
- **`dark`** (ou alias `nigth`) : thème ardoise sobre `#0b0f19`, préserve la lisibilité sans éblouir.

### 6.2 Définir un thème personnalisé dans un module
```python
from core.page_builder import theme_manager

theme_manager.register_theme(
    name="mon_theme",
    title="Mon Thème Sur-Mesure",
    css_path="/static/mon_module/mon_theme.css",
    is_dark=False
)
```

Dans votre fichier CSS :
```css
[data-theme="mon_theme"] {
  --ds-color-primary: #6366f1;
  --ds-color-bg: #f9fafb;
  --ds-color-surface: #ffffff;
}
```

### 6.3 Changement de thème
La méthode `response.render_page()` inspecte automatiquement la session utilisateur (`session['theme']`) ou le paramètre d'organisation.
L'utilisateur peut également basculer de thème depuis l'interface ou via l'endpoint dédié :
```text
POST /admin/design-system/set-theme?theme=dark
```

---

## 7. Showcase et Validation Visuelle

Le Design System propose une page de prévisualisation interactive accessible aux administrateurs :
```text
URL : /admin/design-system
Menu : Système > Design System
```
Cette page permet de :
- Tester le basculement dynamique de thème en temps réel.
- Visualiser tous les composants (boutons, badges, alertes, cartes, KPIs, tableaux, formulaires).
- Vérifier le rendu des tokens de couleurs et d'espacements.

---

## 8. Guide Conception Mobile-First

Toutes les interfaces MELODI ERP doivent être conçues **mobile d'abord** (`< 576px`), puis enrichies progressivement pour tablette (`>= 768px`) et desktop (`>= 992px`).

### 8.1 Règles d'ergonomie intégrées au Design System
- **Cibles tactiles (`--ds-touch-target-min: 44px`)** : sur les écrans tactiles (`@media (pointer: coarse)`), `.ds-btn`, `.ds-input`, `.ds-select`, `.ds-close-btn`, `.ds-dropdown-item`, `.ds-nav-link` et `.ds-pagination-link` garantissent automatiquement une zone tactile minimale de `44 × 44px`.
- **Unités de hauteur dynamiques (`dvh`)** : les drawers (`.ds-drawer`, `.ds-offcanvas`) utilisent `height: 100dvh` et `max-width: min(92vw, 420px)` afin de ne jamais être tronqués par la barre d'adresse mobile.
- **Modales en Bottom-Sheet sur mobile** : en dessous de `576px`, `.ds-modal` / `.modal` s'ancrent automatiquement en bas d'écran (`max-height: 92dvh`, coins supérieurs arrondis, `overscroll-behavior: contain`).
- **Toasts pleine largeur sur mobile** : en dessous de `576px`, `.ds-toast-container` s'adapte à `calc(100vw - 24px)`.
- **Carrousel tactile (`ds_carousel`)** : glissement tactile gauche/droite natif (`touchstart`/`touchend`, seuil `40px`).
- **Container Queries opt-in (`.ds-card-container`)** : ajoutez la classe `.ds-card-container` sur un conteneur pour activer `container-type: inline-size` et empiler automatiquement `.ds-card-header` lorsque le conteneur passe sous `360px` (idéal pour les widgets dashboard ou sidebars).

### 8.2 Pattern Grille & Actions Mobile-First
```html
<!-- Empilement mobile par défaut (col-12) -> grille desktop (col-md-6 / col-lg-3) -->
<div class="row g-3">
  <div class="col-12 col-md-6 col-lg-3">
    <div class="ds-card ds-card-container p-3">...</div>
  </div>
</div>

<!-- Boutons pleine largeur sur mobile, largeur auto dès sm -->
<div class="d-flex flex-column flex-sm-row gap-2">
  <button type="button" class="ds-btn ds-btn-primary w-100 w-sm-auto">Enregistrer</button>
  <button type="button" class="ds-btn ds-btn-outline w-100 w-sm-auto">Annuler</button>
</div>
```

---

## 9. Sécurité Frontend des Composants

- **Zéro `innerHTML` sur données dynamiques** : `Toast.notify`, `Tooltip` et `Popover` construisent leur DOM exclusivement via `document.createElement` + `textContent`. Tout texte provenant d'une API ou d'un utilisateur est systématiquement neutralisé contre les injections XSS.
- **Nettoyage DOM sécurisé** : privilégiez `element.replaceChildren()` au lieu de `element.innerHTML = ''`.
- **Intégrité des scripts externes (SRI)** : toute dépendance tierce chargée depuis un CDN (lorsqu'elle n'est pas hébergée dans `base/static/libs/`) doit impérativement inclure `integrity="sha384-..."`, `crossorigin="anonymous"` et `referrerpolicy="no-referrer"`.
- **Contrôles natifs & Mode sombre (`color-scheme`)** : `:root` déclare `color-scheme: light` et `[data-theme="dark"]` déclare `color-scheme: dark`, assurant un rendu sécurisé et cohérent des `<select>`, `<input type="date">` et scrollbars natifs.

---

## 10. Accessibilité (WCAG 2.1 AA) — Matrice Clavier & ARIA

Le Design System intègre un anneau `:focus-visible` global cohérent (`var(--ds-color-focus-ring)`) et respecte automatiquement `@media (prefers-reduced-motion: reduce)` (désactivation des transitions/animations non essentielles et de l'auto-rotation du carrousel).

| Composant | Rôles & Attributs ARIA gérés | Raccourcis Clavier supportés |
| :--- | :--- | :--- |
| **Modal** (`MelodiUI.Modal`) | `role="dialog"`, `aria-modal="true"`, `aria-hidden` | `Escape` (fermer), `Tab` / `Shift+Tab` (focus trap), restauration du focus au déclencheur |
| **Drawer / Offcanvas** (`MelodiUI.Drawer`) | `role="dialog"`, `aria-modal="true"`, `aria-hidden` | `Escape` (fermer), `Tab` / `Shift+Tab` (focus trap), restauration du focus |
| **Dropdown** (`MelodiUI.Dropdown`) | `aria-haspopup="true"`, `aria-expanded` | `ArrowDown` / `ArrowUp` / `Home` / `End`, `Escape` (fermer + focus déclencheur) |
| **Tabs** (`MelodiUI.Tab`) | `aria-selected`, roving `tabindex="0"/"-1"` | `ArrowLeft` / `ArrowRight` / `Home` / `End` |
| **Tooltip** (`MelodiUI.Tooltip`) | `role="tooltip"`, `aria-describedby` | `Focus` (afficher), `Blur` / `Escape` (masquer) |
| **Popover** (`MelodiUI.Popover`) | `role="dialog"`, `aria-haspopup="dialog"`, `aria-expanded`, `aria-controls` | `Escape` (fermer + focus déclencheur), clic extérieur |
| **Toast** (`Toast.notify`) | `aria-live="polite"` sur conteneur, `role="alert"` (`danger`/`warning`) ou `role="status"` (`info`/`success`) | Bouton fermer accessible (`aria-label="Fermer"`) |
| **Collapse** (`MelodiUI.Collapse`) | `aria-expanded="true"/"false"` synchronisé sur le déclencheur | `Enter` / `Space` (bouton natif) |
| **Carousel** (`MelodiUI.Carousel`) | `role="region"`, `aria-roledescription="carousel"`, `aria-current` sur indicateurs | `ArrowLeft` / `ArrowRight`, pause auto sur `focusin` et `prefers-reduced-motion` |
| **Formulaires & Switchs** | `autocomplete="new-password"` / `"postal-code"`, `<input type="checkbox" role="switch" switch>` | Navigation `Tab` + `Space` |

---

## 11. Référence Rapide — API JavaScript (`MelodiUI.*`)

Tous les composants interactifs sont automatiquement enregistrés sur `window.MelodiUI` (et alias `window.melodi`).

### 11.1 Notifications Toast (XSS-safe)
```ts
window.melodi.Toast.notify({
  title: 'Enregistré',
  message: 'La configuration a été mise à jour.',
  variant: 'success', // 'info' | 'success' | 'warning' | 'danger'
  delay: 4000,
  container: 'top-end',
});
```

### 11.2 Modale & Drawer (avec Focus Trap & Échap)
```ts
// Modale
const modal = window.MelodiUI.Modal.getOrCreateInstance('#myModal');
modal?.show();
modal?.hide();

// Drawer / Offcanvas
const drawer = window.MelodiUI.Drawer.getOrCreateInstance('#myDrawer');
drawer?.toggle();
```

### 11.3 Tooltip & Popover (clampés dans le viewport mobile)
```html
<!-- Tooltip -->
<button type="button" class="ds-btn ds-btn-outline" data-ds-tooltip="Information contextuelle">
  Aide
</button>

<!-- Popover -->
<button
  type="button"
  class="ds-btn ds-btn-outline"
  data-ds-toggle="popover"
  data-ds-title="Détails"
  data-ds-content="Texte affiché de façon sécurisée (textContent)."
>
  Infos
</button>
```

### 11.4 Pagination & Carrousel (Jinja2 / Python `ds_*`)
```jinja2
{# Pagination multilingue #}
{{ ds_pagination(current_page=page, total_pages=total_pages, base_url='/admin/items?') }}

{# Carrousel accessible + swipe tactile #}
{{ ds_carousel(
  carousel_id='promoCarousel',
  interval=5000,
  slides=[
    {'image': '/static/demo/slide1.jpg', 'title': 'Slide 1', 'description': 'Description 1'},
    {'image': '/static/demo/slide2.jpg', 'title': 'Slide 2', 'description': 'Description 2'}
  ]
) }}
```
