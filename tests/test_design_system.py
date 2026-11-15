import unittest
import asyncio
from unittest.mock import MagicMock

from core.page_builder import (
    Component,
    Page,
    ComponentRegistry,
    AssetManager,
    ThemeManager,
    theme_manager
)
from base.components import (
    admin_layout,
    ds_button,
    ds_badge,
    ds_card,
    ds_stat_card,
    ds_data_table,
    ds_empty_state,
    ds_alert,
)


class TestDesignSystem(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.registry = ComponentRegistry()

    def test_01_component_creation_and_props(self):
        """1. Vérifie la création indépendante d'un composant et ses propriétés."""
        comp = Component(
            module_name="base",
            name="test_comp",
            context={"foo": "bar"},
            props={"size": "lg"},
            template_str="<div>{{ foo }} - {{ props.size }}</div>"
        )
        self.assertEqual(comp.module_name, "base")
        self.assertEqual(comp.context["foo"], "bar")
        self.assertEqual(comp.props["size"], "lg")

    def test_02_component_cloning_and_registry_isolation(self):
        """2. Vérifie que le registre retourne des copies indépendantes (anti-singleton)."""
        original = Component(
            module_name="base",
            name="shared_comp",
            context={"count": 0},
            template_str="<span>{{ count }}</span>"
        )
        self.registry.register("base", "shared_comp", original)

        # Première récupération et modification
        c1 = self.registry.get("base", "shared_comp")
        self.assertIsNotNone(c1)
        c1.context["count"] = 100
        c1.add(Component("base", "child", template_str="<i>child 1</i>"))

        # Seconde récupération
        c2 = self.registry.get("base", "shared_comp")
        self.assertIsNotNone(c2)

        # c2 ne doit PAS contenir les modifications de c1
        self.assertEqual(c2.context["count"], 0)
        self.assertEqual(len(c2.children), 0)
        self.assertNotEqual(c1, c2)

    async def test_03_recursive_composition(self):
        """3. Vérifie la composition récursive de sous-composants."""
        parent = Component(
            module_name="base",
            name="parent",
            template_str="<main><!-- MELODI_CHILDREN --></main>"
        )
        child = Component(
            module_name="base",
            name="child",
            template_str="<section><!-- MELODI_CHILDREN --></section>"
        )
        grandchild = Component(
            module_name="base",
            name="grandchild",
            template_str="<p>Deep content</p>"
        )

        child.add(grandchild)
        parent.add(child)

        html, _ = await parent.render()
        self.assertIn("<main><section><p>Deep content</p></section></main>", html)

    async def test_04_slot_insertion(self):
        """4. Vérifie l'insertion ciblée dans les slots nommés."""
        card = Component(
            module_name="base",
            name="card",
            template_str='<div class="card"><header><!-- MELODI_CHILDREN:actions --></header><body><!-- MELODI_CHILDREN --></body></div>'
        )
        body_content = Component("base", "body", template_str="<p>Texte principal</p>")
        action_btn = Component("base", "btn", template_str="<button>Fermer</button>")

        card.add(body_content)
        card.add(action_btn, slot="actions")

        html, _ = await card.render()
        self.assertIn("<header><button>Fermer</button></header>", html)
        self.assertIn("<body><p>Texte principal</p></body>", html)

    async def test_05_non_destructive_context_propagation(self):
        """5. Vérifie que la propagation du contexte parent ne détruit pas le contexte propre de l'enfant."""
        parent = Component(
            module_name="base",
            name="parent",
            context={"org_name": "MELODI Corp", "counter": 1},
            template_str="<div>{{ org_name }} - <!-- MELODI_CHILDREN --></div>"
        )
        child = Component(
            module_name="base",
            name="child",
            context={"counter": 99, "role": "admin"},
            template_str="<span>{{ org_name }} / {{ role }} / {{ counter }}</span>"
        )
        parent.add(child)

        html, _ = await parent.render()
        self.assertIn("MELODI Corp / admin / 99", html)

        # Le contexte d'origine de l'enfant ne doit pas avoir été pollué de manière permanente
        self.assertNotIn("org_name", child.context)
        self.assertEqual(child.context["counter"], 99)

    async def test_06_concurrent_request_isolation(self):
        """6. Vérifie l'absence de fuite ou de contamination entre requêtes concurrentes."""
        template_str = "<div>Utilisateur: {{ user_id }} - Message: {{ msg }}</div>"

        async def render_user(user_id: str, msg: str):
            comp = Component("base", "user_view", context={"user_id": user_id, "msg": msg}, template_str=template_str)
            page = Page(f"Page {user_id}", comp)
            return await page.render()

        res1, res2 = await asyncio.gather(
            render_user("alice", "Bonjour Alice"),
            render_user("bob", "Bonjour Bob")
        )

        self.assertIn("Utilisateur: alice - Message: Bonjour Alice", res1)
        self.assertNotIn("bob", res1)

        self.assertIn("Utilisateur: bob - Message: Bonjour Bob", res2)
        self.assertNotIn("alice", res2)

    async def test_07_jinja_rendering(self):
        """7. Vérifie le rendu complet des structures de contrôle Jinja2."""
        comp = Component(
            module_name="base",
            name="list_view",
            context={"items": ["Pomme", "Poire", "Banane"]},
            template_str="<ul>{% for i in items %}<li>{{ i }}</li>{% endfor %}</ul>"
        )
        html, _ = await comp.render()
        self.assertIn("<li>Pomme</li><li>Poire</li><li>Banane</li>", html)

    async def test_08_nonexistent_template_fallback(self):
        """8. Vérifie qu'un composant pointant vers un fichier inexistant renvoie une chaîne vide sans lever d'exception."""
        comp = Component(module_name="base", name="inexistant.path.xyz")
        html, ctx = await comp.render()
        self.assertEqual(html, "")

    def test_09_asset_manager_deduplication_and_priority(self):
        """9. Vérifie la déduplication et l'ordonnancement déterministe dans AssetManager."""
        assets = AssetManager()
        assets.add_css("/static/base/design_system/components.css", priority=20)
        assets.add_css("/static/base/design_system/tokens.css", priority=0)
        assets.add_css("/static/base/design_system/components.css", priority=10) # surclassement de priorité
        assets.add_js("/static/base/base.js", priority=10)
        assets.add_js("/static/base/base.js", priority=5)

        sorted_css = assets.get_sorted_css()
        self.assertEqual(len(sorted_css), 2)
        self.assertEqual(sorted_css[0].path, "/static/base/design_system/tokens.css")
        self.assertEqual(sorted_css[1].path, "/static/base/design_system/components.css")
        self.assertEqual(sorted_css[1].priority, 10)

        sorted_js = assets.get_sorted_js()
        self.assertEqual(len(sorted_js), 1)
        self.assertEqual(sorted_js[0].priority, 5)

    def test_10_theme_resolution_and_aliases(self):
        """10. Vérifie la cascade des thèmes et les alias de rétrocompatibilité."""
        tm = ThemeManager()

        # Défaut
        self.assertEqual(tm.resolve_theme(), "melodi")

        # Organisation
        self.assertEqual(tm.resolve_theme(org_pref="dark"), "dark")

        # Préférence utilisateur prioritaire
        self.assertEqual(tm.resolve_theme(user_pref="light", org_pref="dark"), "light")

        # Alias historique 'nigth'
        self.assertEqual(tm.normalize_theme_name("nigth"), "dark")
        self.assertEqual(tm.resolve_theme(user_pref="nigth"), "dark")

    async def test_11_backward_compatibility_with_admin_layout(self):
        """11. Vérifie la rétrocompatibilité parfaite de admin_layout et des contrôleurs existants."""
        content = Component(
            module_name="base",
            name="content",
            template_str="<section>Contenu Métier Facture</section>"
        )
        layout = admin_layout(content)
        page = Page("Factures", layout, context={"user_is_authenticated": True})

        html = await page.render()
        self.assertIn("Contenu Métier Facture", html)
        self.assertIn("<html", html)
        self.assertIn("data-theme=", html)

    async def test_12_response_render_page_integration(self):
        """12. Vérifie l'intégration de Response.render_page avec injection du thème de session."""
        from core.routing import Response

        response = Response()
        response.session = {"theme": "dark"}

        mock_module = MagicMock()
        mock_module.module_template_context = {}
        mock_app = MagicMock()
        mock_app.default_global_template_context = {"org_name": "ERP Test"}
        mock_app.module_manager.modules = {}
        mock_module.app = mock_app
        response.set_module(mock_module)

        comp = Component("base", "test", template_str="<div>{{ org_name }} - {{ active_theme }}</div>")
        page = Page("Test Page", comp)

        rendered = await response.render_page(page)
        self.assertIn("ERP Test", rendered)
        self.assertIn("dark", rendered)

    async def test_13_design_system_component_factories(self):
        """13. Vérifie le rendu HTML et l'attachement d'assets des helpers de composants universels."""
        btn = ds_button("Enregistrer", variant="success", icon="save")
        html_btn, _ = await btn.render()
        self.assertIn("ds-btn-success", html_btn)
        self.assertIn("Enregistrer", html_btn)
        self.assertTrue(any("tokens.css" in a.path for a in btn.assets.get_sorted_css()))

        badge = ds_badge("Validé", variant="success", pill=True, dot=True)
        html_badge, _ = await badge.render()
        self.assertIn("ds-badge-success", html_badge)
        self.assertIn("ds-badge-pill", html_badge)

        kpi = ds_stat_card("Ventes", "15 000 €", change="+5%", is_positive=True, icon="payments")
        html_kpi, _ = await kpi.render()
        self.assertIn("15 000 €", html_kpi)
        self.assertIn("+5%", html_kpi)

        alert = ds_alert("Message informatif", title="Note", variant="info")
        html_alert, _ = await alert.render()
        self.assertIn("ds-alert-info", html_alert)
        self.assertIn("Message informatif", html_alert)

    async def test_14_showcase_controller_assembly(self):
        """14. Vérifie l'assemblage complet de la page Showcase via DesignSystemWebController."""
        from base.controllers.web.design_system import DesignSystemWebController
        from core.routing import Request, Response

        request = MagicMock(spec=Request)
        request.query = {}
        request.args = {}
        response = Response()

        mock_module = MagicMock()
        mock_module.module_template_context = {"user_is_authenticated": True}
        mock_app = MagicMock()
        mock_app.default_global_template_context = {"org_name": "MELODI ERP"}
        mock_app.module_manager.modules = {}
        mock_module.app = mock_app
        mock_module.t = lambda key, default=None, **kwargs: default if default is not None else key
        mock_app.t = mock_module.t
        response.set_module(mock_module)

        html = await DesignSystemWebController.index(request, response)
        self.assertIn("MELODI Design System", html)
        self.assertIn("Boutons &amp; Variantes", html)
        self.assertIn("Tableau de Données", html)
        self.assertIn("tokens.css", html)

    async def test_15_no_duplicate_css_links(self):
        """15. Vérifie que tokens.css et components.css n'apparaissent qu'une seule et unique fois dans la page."""
        content = Component("base", "content", template_str="<div>Multi-composants</div>")
        # Ajout de plusieurs composants déclarant les mêmes assets
        content.add(ds_button("Bouton 1"))
        content.add(ds_button("Bouton 2"))
        content.add(ds_badge("Badge 1"))
        content.add(ds_badge("Badge 2"))
        content.add(ds_stat_card("KPI 1", 100))

        layout = admin_layout(content)
        page = Page("Test Unicité", layout, context={"user_is_authenticated": True})
        html = await page.render()

        # Vérification formelle : le fichier tokens.css ne doit être inclus qu'1 seule fois
        tokens_count = html.count("tokens.css")
        components_count = html.count("components.css")
        self.assertEqual(tokens_count, 1, f"tokens.css apparaît {tokens_count} fois dans le HTML !")
        self.assertEqual(components_count, 1, f"components.css apparaît {components_count} fois dans le HTML !")


    async def test_16_layout_components(self):
        """16. Vérifie le rendu des composants Layout & Structure (Container, Grid, Stack, PageHeader, Tabs)."""
        from base.components import ds_container, ds_grid, ds_stack, ds_page_header, ds_tabs, ds_accordion

        header = ds_page_header("Utilisateurs", subtitle="Gestion des accès", icon="group")
        html_h, _ = await header.render()
        self.assertIn("ds-page-header-title", html_h)
        self.assertIn("Utilisateurs", html_h)
        self.assertIn("Gestion des accès", html_h)

        grid = ds_grid(cols=3, gap=4)
        grid.add(Component("base", "c1", template_str="<div>Item 1</div>"))
        html_g, _ = await grid.render()
        self.assertIn("ds-grid-cols-3", html_g)
        self.assertIn("Item 1", html_g)

        tabs = ds_tabs(tabs=[{"id": "t1", "label": "Général", "active": True}, {"id": "t2", "label": "Sécurité"}])
        html_tabs, _ = await tabs.render()
        self.assertIn("Général", html_tabs)
        self.assertIn("Sécurité", html_tabs)

    async def test_17_navigation_and_actions(self):
        """17. Vérifie les composants Navigation et Actions (Dropdown, SearchBar, Pagination, IconButton, SplitButton)."""
        from base.components import ds_dropdown_menu, ds_search_bar, ds_pagination, ds_icon_button, ds_split_button

        search = ds_search_bar(placeholder="Recherche test...", shortcut="⌘K")
        html_s, _ = await search.render()
        self.assertIn("Recherche test...", html_s)
        self.assertIn("ds-search-bar", html_s)

        pag = ds_pagination(current_page=2, total_pages=5)
        html_p, _ = await pag.render()
        self.assertIn("ds-pagination", html_p)
        self.assertIn("page=2", html_p)

        ibtn = ds_icon_button(icon="edit", variant="primary", title="Modifier")
        html_ib, _ = await ibtn.render()
        self.assertIn("ds-icon-btn-primary", html_ib)
        self.assertIn("Modifier", html_ib)

        split = ds_split_button("Enregistrer", items=[{"label": "Enregistrer et nouveau"}])
        html_sp, _ = await split.render()
        self.assertIn("ds-split-btn", html_sp)
        self.assertIn("Enregistrer et nouveau", html_sp)

    async def test_18_forms_components(self):
        """18. Vérifie les composants Formulaires (Switch, Checkbox, Select, DatePicker, TagInput)."""
        from base.components import ds_switch, ds_checkbox, ds_select, ds_date_picker, ds_tag_input

        sw = ds_switch("is_active", label="Activer le compte", checked=True)
        html_sw, _ = await sw.render()
        self.assertIn("ds-switch", html_sw)
        self.assertIn("checked", html_sw)
        self.assertIn("Activer le compte", html_sw)

        cb = ds_checkbox("agree", label="Conditions d'utilisation", description="Accepter pour continuer")
        html_cb, _ = await cb.render()
        self.assertIn("ds-checkbox", html_cb)
        self.assertIn("Conditions d'utilisation", html_cb)

        sel = ds_select("country", options=[("fr", "France"), ("us", "USA")], label="Pays", selected="fr")
        html_sel, _ = await sel.render()
        self.assertIn("ds-select", html_sel)
        self.assertIn("France", html_sel)

    async def test_19_data_and_feedback(self):
        """19. Vérifie les composants Données et Feedback (StatusBadge, Timeline, ProgressBar, Toast, Skeleton)."""
        from base.components import ds_status_badge, ds_timeline, ds_progress_bar, ds_toast, ds_skeleton

        st_badge = ds_status_badge("active", label="Actif")
        html_st, _ = await st_badge.render()
        self.assertIn("ds-badge-success", html_st)
        self.assertIn("Actif", html_st)

        st_badge_danger = ds_status_badge("inactive", label="Désactivé")
        html_std, _ = await st_badge_danger.render()
        self.assertIn("ds-badge-danger", html_std)

        prog = ds_progress_bar(value=75, label="Progression")
        html_pr, _ = await prog.render()
        self.assertIn("width: 75%;", html_pr)
        self.assertIn("75%", html_pr)

        toast = ds_toast(title="Succès", message="Données enregistrées", variant="success")
        html_t, _ = await toast.render()
        self.assertIn("ds-toast-success", html_t)
        self.assertIn("Données enregistrées", html_t)

    async def test_20_erp_business_and_dashboards(self):
        """20. Vérifie les composants Métier ERP, Dashboards et Filtres (RecordHeader, KPIWidget, FilterBar, ThemeSwitcher)."""
        from base.components import ds_record_header, ds_record_details, ds_record_actions, ds_kpi_widget, ds_filter_bar, ds_theme_switcher

        rh = ds_record_header("Facture FAC-2026-001", record_id="001", status="Payée", status_variant="success")
        html_rh, _ = await rh.render()
        self.assertIn("ds-record-header", html_rh)
        self.assertIn("Facture FAC-2026-001", html_rh)
        self.assertIn("#001", html_rh)

        kpi = ds_kpi_widget(title="Chiffre d'affaires", value="45 200 €", change="+12%", is_positive=True)
        html_kpi, _ = await kpi.render()
        self.assertIn("ds-kpi-widget", html_kpi)
        self.assertIn("45 200 €", html_kpi)
        self.assertIn("+12%", html_kpi)

        fb = ds_filter_bar(search_query="Alpha", search_placeholder="Recherche client...")
        html_fb, _ = await fb.render()
        self.assertIn("ds-filter-bar", html_fb)
        self.assertIn("Alpha", html_fb)

        ts = ds_theme_switcher()
        html_ts, _ = await ts.render()
        self.assertIn("ds-theme-switcher", html_ts)

    async def test_21_zero_bootstrap_guarantee(self):
        """21. Vérifie l'absence totale de Bootstrap (CSS & JS) dans le rendu des pages."""
        from base.components import layout_comp, admin_layout, Component
        from core.page_builder import Page

        dummy_content = Component(module_name="base", name="admin_dashboard")
        page = Page("Test Zero Bootstrap", admin_layout(dummy_content))
        rendered_html = await page.render()

        # Strict checks: No Bootstrap stylesheet or script
        self.assertNotIn("bootstrap.min.css", rendered_html, "Bootstrap CSS ne doit plus être inclus !")
        self.assertNotIn("bootstrap.bundle.min.js", rendered_html, "Bootstrap JS ne doit plus être inclus !")

        # Checks: Native Design System is properly included
        self.assertIn("/static/base/design_system/tokens.css", rendered_html)
        self.assertIn("/static/base/design_system/components.css", rendered_html)
        self.assertIn("/static/base/base.js", rendered_html)

    async def test_22_native_sidebar_and_toggle(self):
        """22. Vérifie le rendu du composant native Sidebar et la présence du toggle fonctionnel."""
        from base.components import ds_sidebar, admin_layout, Component
        from core.page_builder import Page

        # 1. Desktop sidebar
        items = [
            {"id": "dashboard", "label": "Tableau de bord", "url": "/admin", "icon": "name=dashboard"},
            {"id": "contacts", "label": "Contacts", "url": "/admin/contacts", "children": [
                {"id": "list", "label": "Tous les contacts", "url": "/admin/contacts"}
            ]}
        ]
        sb = ds_sidebar(items=items, org_name="BYT3LAB TEST", is_mobile=False)
        html_sb, _ = await sb.render()
        self.assertIn("ds-sidebar", html_sb)
        self.assertIn("ds-sidebar-brand", html_sb)
        self.assertIn("BYT3LAB TEST", html_sb)
        self.assertIn("Tableau de bord", html_sb)
        self.assertIn("Contacts", html_sb)
        self.assertIn("has-flyout", html_sb)

        # Check alignment and subnav structures in ds_sidebar
        self.assertIn("sidebar-subnav", html_sb)
        self.assertIn("ds-nav-icon-wrapper", html_sb)
        self.assertIn("collapse-arrow", html_sb)

        # 2. Mobile sidebar (drawer/offcanvas)
        sb_mob = ds_sidebar(items=items, org_name="BYT3LAB TEST", is_mobile=True)
        html_mob, _ = await sb_mob.render()
        self.assertIn("ds-offcanvas", html_mob)
        self.assertIn("offcanvas-start", html_mob)
        self.assertIn('data-bs-dismiss="offcanvas"', html_mob)
        self.assertIn("sidebar-subnav", html_mob)
        self.assertIn("ds-nav-icon-wrapper", html_mob)

        # 3. Complete admin layout rendering with toggle
        class MockRegistry:
            def get_zone(self, zone_name, *args, **kwargs):
                return items if zone_name == "navigation" else []

        dummy = Component(module_name="base", name="admin_dashboard")
        page = Page("Test Sidebar Toggle", admin_layout(dummy), context={
            "user_is_authenticated": True,
            "registry": MockRegistry()
        })
        rendered_html = await page.render()

        # Must have toggle button with ds-sidebar-toggle and #sidebarToggle
        self.assertIn('id="sidebarToggle"', rendered_html)
        self.assertIn("ds-sidebar-toggle", rendered_html)
        # Must have mobile toggle
        self.assertIn('data-bs-target="#mobileSidebar"', rendered_html)
        # Must have admin-sidebar
        self.assertIn('id="admin-sidebar"', rendered_html)
        # Must have subnav and icon alignment structure
        self.assertIn("sidebar-subnav", rendered_html)
        self.assertIn("ds-nav-icon-wrapper", rendered_html)
        self.assertIn("collapse-arrow", rendered_html)
        self.assertIn("ds-sidebar", rendered_html)

    def test_23_modular_assets_auto_loading(self):
        """23. Vérifie que chaque composant charge automatiquement son CSS et JS dédié."""
        btn = ds_button("Test Button")
        # Vérification des assets attachés au composant
        css_paths = list(btn.assets._css_assets.keys())
        js_paths = list(btn.assets._js_assets.keys())

        # Doit contenir les assets communs
        self.assertIn("/static/base/design_system/tokens.css", css_paths)
        self.assertIn("/static/base/design_system/common.css", css_paths)
        self.assertIn("/static/base/design_system/common.js", js_paths)

        # Doit contenir les assets modulaires dédiés
        self.assertIn("/static/base/design_system/components/button/button.css", css_paths)
        self.assertIn("/static/base/design_system/components/button/button.js", js_paths)

        # Vérification d'un composant modal
        from base.components import ds_modal
        modal = ds_modal(modal_id="test_m", title="Test Modal")
        modal_css = list(modal.assets._css_assets.keys())
        modal_js = list(modal.assets._js_assets.keys())
        self.assertIn("/static/base/design_system/components/modal/modal.css", modal_css)
        self.assertIn("/static/base/design_system/components/modal/modal.js", modal_js)

    async def test_24_common_and_bootstrap_compatibility_assets(self):
        """24. Vérifie l'intégration dans Page.render sans duplication et avec ordre de priorité."""
        btn = ds_button("Test Page Render")
        page = Page("Test Modular Render", admin_layout(btn), context={"user_is_authenticated": True})
        html = await page.render()

        # Vérification de la présence des liens sans duplication
        self.assertIn('href="/static/base/design_system/tokens.css', html)
        self.assertIn('href="/static/base/design_system/common.css', html)
        self.assertIn('src="/static/base/design_system/common.js', html)
        self.assertIn('href="/static/base/design_system/components/button/button.css', html)
        self.assertIn('src="/static/base/design_system/components/button/button.js', html)

        # Vérifie qu'il n'y a pas de double inclusion de common.css ou common.js
        self.assertEqual(html.count('href="/static/base/design_system/common.css'), 1)
        self.assertEqual(html.count('src="/static/base/design_system/common.js'), 1)


    async def test_25_all_bootstrap_components_coverage(self):
        """25. Vérifie la disponibilité et l'auto-chargement modulaire des 23 composants Bootstrap."""
        from base.components import (
            ds_accordion, ds_alert, ds_badge, ds_breadcrumb, ds_button,
            ds_button_group, ds_card, ds_close_button, ds_collapse,
            ds_dropdown_menu, ds_list_group, ds_modal, ds_tabs,
            ds_navbar, ds_drawer, ds_pagination, ds_popover,
            ds_progress_bar, ds_scrollspy, ds_spinner, ds_toast,
            ds_tooltip, ds_carousel
        )

        # 1. Accordion & Collapse
        acc = ds_accordion(items=[{"title": "Section 1", "content": "Corps 1"}])
        self.assertIn("/static/base/design_system/components/collapse/collapse.css", acc.assets._css_assets)
        self.assertIn("/static/base/design_system/components/collapse/collapse.js", acc.assets._js_assets)

        # 2. Alert
        alert = ds_alert("Alerte info")
        self.assertIn("/static/base/design_system/components/alert/alert.css", alert.assets._css_assets)

        # 3. Badge
        badge = ds_badge("Statut")
        self.assertIn("/static/base/design_system/components/badge/badge.css", badge.assets._css_assets)

        # 4. Breadcrumb
        bc = ds_breadcrumb(items=[{"label": "Accueil", "url": "/"}])
        self.assertIn("/static/base/design_system/components/breadcrumb/breadcrumb.css", bc.assets._css_assets)

        # 5. Buttons & Button Group
        btn = ds_button("Action")
        self.assertIn("/static/base/design_system/components/button/button.css", btn.assets._css_assets)
        bg = ds_button_group()
        self.assertIn("/static/base/design_system/components/button_group/button_group.css", bg.assets._css_assets)

        # 6. Card
        card = ds_card(title="Titre Carte")
        self.assertIn("/static/base/design_system/components/card/card.css", card.assets._css_assets)

        # 7. Close button
        cb = ds_close_button()
        self.assertIn("/static/base/design_system/components/close_button/close_button.css", cb.assets._css_assets)

        # 8. Dropdown
        dd = ds_dropdown_menu(label="Options")
        self.assertIn("/static/base/design_system/components/dropdown/dropdown.css", dd.assets._css_assets)

        # 9. List group
        lg = ds_list_group(items=[{"label": "Élément 1"}])
        self.assertIn("/static/base/design_system/components/list_group/list_group.css", lg.assets._css_assets)

        # 10. Modal
        modal = ds_modal(modal_id="m1")
        self.assertIn("/static/base/design_system/components/modal/modal.css", modal.assets._css_assets)

        # 11. Navs & tabs
        tabs = ds_tabs(tabs=[{"id": "t1", "label": "Onglet 1"}])
        self.assertIn("/static/base/design_system/components/tabs/tabs.css", tabs.assets._css_assets)

        # 12. Navbar
        nav = ds_navbar(brand="MonERP")
        self.assertIn("/static/base/design_system/components/navbar/navbar.css", nav.assets._css_assets)

        # 13. Offcanvas / Drawer
        drawer = ds_drawer(id="d1")
        self.assertIn("/static/base/design_system/components/drawer/drawer.css", drawer.assets._css_assets)

        # 14. Pagination
        pag = ds_pagination(current_page=1, total_pages=5)
        self.assertIn("/static/base/design_system/components/pagination/pagination.css", pag.assets._css_assets)

        # 15. Popover
        pop = ds_popover(title="Titre", content="Contenu")
        self.assertIn("/static/base/design_system/components/popover/popover.css", pop.assets._css_assets)
        self.assertIn("/static/base/design_system/components/popover/popover.js", pop.assets._js_assets)

        # 16. Progress
        prog = ds_progress_bar(value=50)
        self.assertIn("/static/base/design_system/components/progress_bar/progress_bar.css", prog.assets._css_assets)

        # 17. Scrollspy
        spy = ds_scrollspy(target="#nav1")
        self.assertIn("/static/base/design_system/components/scrollspy/scrollspy.css", spy.assets._css_assets)
        self.assertIn("/static/base/design_system/components/scrollspy/scrollspy.js", spy.assets._js_assets)

        # 18. Spinner
        spin = ds_spinner()
        self.assertIn("/static/base/design_system/components/spinner/spinner.css", spin.assets._css_assets)

        # 19. Toast
        toast = ds_toast(title="Notification", message="Ok")
        self.assertIn("/static/base/design_system/components/toast/toast.css", toast.assets._css_assets)

        # 20. Tooltip
        tt = ds_tooltip(text="Infobulle")
        self.assertIn("/static/base/design_system/components/tooltip/tooltip.css", tt.assets._css_assets)

        # 21. Carousel
        car = ds_carousel(slides=[{"title": "Slide 1"}])
        self.assertIn("/static/base/design_system/components/carousel/carousel.css", car.assets._css_assets)
        self.assertIn("/static/base/design_system/components/carousel/carousel.js", car.assets._js_assets)


if __name__ == "__main__":
    unittest.main()



