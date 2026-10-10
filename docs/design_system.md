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

### 3.3 Composition récursive via Slots
Pour imbriquer un composant dans un emplacement précis :
```python
card = Component("base", "design_system.components.card", context={"title": "Statistiques"})
chart = Component("crm", "widgets.contacts_chart")

# Insère 'chart' dans le corps principal (slot par défaut)
card.add(chart)

# Insère un bouton d'action dans le slot 'actions'
action_btn = Component("base", "design_system.components.button", context={"label": "Rafraîchir"})
card.add(action_btn, slot="actions")
```

Dans le template Jinja2 du parent, les emplacements d'insertion sont matérialisés par :
```html
<!-- MELODI_CHILDREN -->           {# Slot principal par défaut #}
<!-- MELODI_CHILDREN:actions -->   {# Slot nommé 'actions' #}
<!-- MELODI_CHILDREN:footer -->    {# Slot nommé 'footer' #}
```

---

## 4. Bibliothèque de Composants Prêts à l'Emploi

Le module `base.components` propose des fonctions usines Python rapides :

```python
from base.components import (
    ds_button,
    ds_badge,
    ds_card,
    ds_stat_card,
    ds_data_table,
    ds_empty_state,
    ds_alert,
    ds_modal,
    ds_form_field,
    ds_avatar,
    ds_spinner,
    ds_divider,
    ds_breadcrumb
)
```

### Exemples d'utilisation courante :

#### 1. Bouton universel (`ds_button`)
```python
btn = ds_button(
    label="Créer une facture",
    variant="primary", # primary, secondary, outline, ghost, success, danger
    size="sm",         # sm, md, lg
    icon="add",
    href="/admin/melodi_invoicing/invoices/create"
)
```

#### 2. Badge de statut (`ds_badge`)
```python
badge = ds_badge(label="Payée", variant="success", pill=True, dot=True)
```

#### 3. Carte indicateur KPI (`ds_stat_card`)
```python
kpi = ds_stat_card(
    label="Chiffre d'Affaires",
    value="124 500 €",
    change="+12.4%",
    is_positive=True,
    change_period="M-1",
    icon="payments"
)
```

#### 4. Tableau de données (`ds_data_table`)
```python
columns = [
    {"key": "ref", "label": "Référence"},
    {"key": "client", "label": "Client"},
    {"key": "total", "label": "Total TTC", "align": "right"},
]
rows = [
    {"ref": "FAC-2025-001", "client": "Acme Corp", "total": "1 250,00 €"},
]
table = ds_data_table(columns=columns, rows=rows, empty_message="Aucune facture.")
```

#### 5. État vide (`ds_empty_state`)
```python
empty = ds_empty_state(
    title="Aucun contact",
    description="Commencez par ajouter votre premier client ou fournisseur.",
    icon="contact_page",
    action_label="Nouveau Contact",
    action_url="/admin/base/contacts/add"
)
```

---

## 5. Rendu d'une page dans un Contrôleur Web

Pour assembler une vue administrative complète :

```python
from core.routing import Request, Response
from core.page_builder import Page, Component
from base.components import admin_layout, ds_button

class InvoiceWebController:

    @classmethod
    async def index(cls, request: Request, response: Response):
        # 1. Composant métier
        content = Component(
            module_name="melodi_invoicing",
            name="admin_invoices",
            context={"invoices": await get_invoices()}
        )

        # 2. Ajout éventuel de composants UI
        content.add(ds_button("Nouvelle Facture", icon="add", href="/admin/invoicing/new"), "header_actions")

        # 3. Assemblage avec le layout admin officiel
        layout = admin_layout(content)

        # 4. Orchestration dans Page
        page = Page("Facturation | MELODI ERP", layout)

        # 5. Rendu final avec injection automatique du thème et des assets
        return await response.render_page(page)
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
