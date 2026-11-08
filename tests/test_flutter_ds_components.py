import time
import pytest
from jinja2 import Template

from base.components.design_system import (
    ds_button,
    ds_card,
    ds_stat_card,
    ds_page_header,
    ds_row,
    ds_column,
    ds_stack,
    ds_empty_state,
    ds_form_field,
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
from core.page_builder.component import _get_ds_helpers


def test_flutter_style_tree_composition():
    """Vérifie l'imbrication déclarative en arbre façon Flutter (children, actions, footer)."""
    tree = ds_row(
        gutter=3,
        children=[
            ds_column(
                span=6,
                children=[
                    ds_card(
                        title="Carte Client",
                        subtitle="Détails principaux",
                        actions=[
                            ds_button(label="Éditer", variant="outline-primary", size="sm", icon="edit"),
                        ],
                        children=[
                            ds_info_tile(label="Email", value="client@melodi.io", icon="email", copyable=True),
                            ds_form_field(
                                name="name",
                                label="Nom",
                                value="Jean Dupont",
                                required=True,
                            ),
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

    html = str(tree)
    assert "Carte Client" in html
    assert "Détails principaux" in html
    assert "Éditer" in html
    assert "client@melodi.io" in html
    assert "Jean Dupont" in html
    assert "Sauvegarder" in html
    assert "Aucune facture" in html
    assert "Nouvelle facture" in html
    assert "col-6" in html


def test_jinja2_direct_invocation_and_nesting():
    """Vérifie l'appel direct {{ ds_*() }} dans un template Jinja2 grâce à Component.__html__()."""
    helpers = _get_ds_helpers()
    tpl = Template(
        """
        <div class="test-wrapper">
          {{ ds_page_header(
              title=t('page.title', 'Mon Titre'),
              subtitle='Sous-titre test',
              icon='contacts',
              actions=[
                ds_button(label=t('btn.add', 'Ajouter'), variant='primary', icon='add', extra_attrs='@click="onAdd"')
              ]
          ) }}
          {{ ds_stat_card(title='Revenus', value='125 000 FCFA', icon='payments', color='success', trend='up', trend_value='+12%') }}
        </div>
        """
    )

    # Render in FR
    html_fr = tpl.render(t=lambda k, d="": {"page.title": "Annuaire Français", "btn.add": "Ajouter Contact"}.get(k, d), **helpers)
    assert "Annuaire Français" in html_fr
    assert "Ajouter Contact" in html_fr
    assert '@click="onAdd"' in html_fr
    assert "125 000 FCFA" in html_fr
    assert "&lt;button" not in html_fr  # No HTML escaping of components

    # Render in EN using the exact same cached component templates
    html_en = tpl.render(t=lambda k, d="": {"page.title": "English Directory", "btn.add": "Add Contact"}.get(k, d), **helpers)
    assert "English Directory" in html_en
    assert "Add Contact" in html_en


def test_11_new_flutter_erp_components():
    """Vérifie le rendu HTML des 11 nouveaux composants Flutter/ERP."""
    # 1. ds_list_tile
    tile_html = str(
        ds_list_tile(
            title="Notifications Email",
            subtitle="Recevoir un résumé quotidien",
            leading_icon="notifications",
            leading_color="primary",
            trailing=[ds_button(label="Configurer", size="xs", variant="outline-secondary")],
        )
    )
    assert "ds-list-tile" in tile_html
    assert "Notifications Email" in tile_html
    assert "Configurer" in tile_html

    # 2. ds_segmented_control
    seg_html = str(
        ds_segmented_control(
            items=[
                {"value": "table", "label": "Table", "icon": "table_rows"},
                {"value": "cards", "label": "Cartes", "icon": "grid_view"},
            ],
            active_value="table",
            size="sm",
        )
    )
    assert "ds-segmented" in seg_html
    assert "Table" in seg_html
    assert "Cartes" in seg_html

    # 3. ds_info_tile
    info_html = str(ds_info_tile(label="Téléphone", value="+237 600 00 00", icon="phone", copyable=True))
    assert "ds-info-tile" in info_html
    assert "+237 600 00 00" in info_html
    assert "ds-info-tile-copy" in info_html

    # 4. ds_sticky_action_bar
    sticky_html = str(
        ds_sticky_action_bar(
            status_text="Modifications non enregistrées",
            actions=[
                ds_button(label="Annuler", variant="secondary"),
                ds_button(label="Enregistrer", variant="primary"),
            ],
        )
    )
    assert "ds-sticky-action-bar" in sticky_html
    assert "Modifications non enregistrées" in sticky_html
    assert "Enregistrer" in sticky_html

    # 5. ds_stepper
    stepper_html = str(
        ds_stepper(
            steps=[
                {"label": "Brouillon", "description": "Création"},
                {"label": "Validation", "description": "En cours"},
                {"label": "Payé", "description": "Terminé"},
            ],
            current_step=2,
        )
    )
    assert "ds-stepper" in stepper_html
    assert "is-completed" in stepper_html
    assert "is-active" in stepper_html

    # 6. ds_kanban_card
    kanban_html = str(
        ds_kanban_card(
            title="Commande #CMD-042",
            subtitle="SARL Alpha",
            badge_text="Urgent",
            badge_color="danger",
            amount="450 000 FCFA",
            status_color="primary",
        )
    )
    assert "ds-kanban-card" in kanban_html
    assert "Commande #CMD-042" in kanban_html
    assert "450 000 FCFA" in kanban_html

    # 7. ds_status_ribbon
    ribbon_html = str(ds_status_ribbon(text="PAYÉ", color="success", position="top-right"))
    assert "ds-status-ribbon" in ribbon_html
    assert "PAYÉ" in ribbon_html

    # 8. ds_quick_action_card
    qa_html = str(
        ds_quick_action_card(
            title="Nouveau Devis",
            description="Créer un devis client rapide",
            icon="add_shopping_cart",
            color="primary",
            href="/admin/sales/quotes/new",
        )
    )
    assert "ds-quick-action-card" in qa_html
    assert "Nouveau Devis" in qa_html

    # 9. ds_avatar_group
    ag_html = str(
        ds_avatar_group(
            items=[
                {"name": "Alice Martin"},
                {"name": "Bob Dupont"},
                {"name": "Charlie Durand"},
                {"name": "David Morel"},
                {"name": "Eva Petit"},
            ],
            max_visible=3,
        )
    )
    assert "ds-avatar-group" in ag_html
    assert "+2" in ag_html

    # 10. ds_callout
    callout_html = str(
        ds_callout(
            title="Astuce fiscale",
            message="Vérifiez le numéro contribuable avant validation.",
            variant="tip",
        )
    )
    assert "ds-callout" in callout_html
    assert "Astuce fiscale" in callout_html

    # 11. ds_secret_field
    secret_html = str(ds_secret_field(label="Clé API", value="sk_live_123456789", copyable=True))
    assert "ds-secret-field" in secret_html
    assert "sk_live_123456789" in secret_html


def test_ram_cache_performance():
    """Vérifie que le cache RAM (@lru_cache) permet de rendre 100 composants en quelques millisecondes."""
    # Warm up cache
    _ = str(ds_button(label="Warmup", icon="add"))
    _ = str(ds_stat_card(title="Warmup", value="10", icon="person"))

    start = time.perf_counter()
    for i in range(100):
        _ = str(ds_button(label=f"Btn {i}", variant="primary", icon="check"))
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    # Rendering 100 cached components in RAM should easily take < 30ms
    assert elapsed_ms < 30.0, f"Expected < 30ms for 100 components, got {elapsed_ms:.2f}ms"


@pytest.mark.anyio
async def test_jinja2_ds_calls_asset_unification_and_deduplication():
    """
    Vérifie que lorsque des fonctions ds_* (ex: ds_modal, ds_carousel, ds_button) sont appelées
    plusieurs fois directement dans un template Jinja2, Page.render() collecte automatiquement
    leurs fichiers CSS/JS et les unifie/déduplique (1 seule balise <link> et <script> par fichier).
    """
    from core.page_builder import Component, Page

    root = Component(
        module_name="base",
        name="test_page",
        template_str="""<!DOCTYPE html>
<html>
<head>
<!-- MELODI_HEAD_STYLES -->
</head>
<body>
  {{ ds_button(label='Bouton 1', variant='primary') }}
  {{ ds_button(label='Bouton 2', variant='secondary') }}
  {{ ds_button(label='Bouton 3', variant='danger') }}
  {{ ds_modal(modal_id='m1', title='Modale 1', children=[ds_button(label='OK')]) }}
  {{ ds_modal(modal_id='m2', title='Modale 2', children=[ds_button(label='Fermer')]) }}
<!-- MELODI_BODY_SCRIPTS -->
</body>
</html>""",
    )

    page = Page("Test Unification Assets", root)
    html = await page.render(inject_permissions=False)

    # Les fichiers CSS et JS spécifiques à button et modal ont été collectés depuis les appels Jinja2
    assert "/static/base/design_system/components/button/button.css" in html
    assert "/static/base/design_system/components/button/button.js" in html
    assert "/static/base/design_system/components/modal/modal.css" in html
    assert "/static/base/design_system/components/modal/modal.js" in html

    # Aucun doublon malgré 5 appels à ds_button et 2 appels à ds_modal
    assert html.count("/static/base/design_system/components/button/button.css") == 1
    assert html.count("/static/base/design_system/components/button/button.js") == 1
    assert html.count("/static/base/design_system/components/modal/modal.css") == 1
    assert html.count("/static/base/design_system/components/modal/modal.js") == 1
    assert html.count("/static/base/design_system/components.css") == 1
    assert html.count("/static/base/design_system/tokens.css") == 1

