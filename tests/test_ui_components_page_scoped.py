import unittest
from unittest.mock import MagicMock

from core.page_builder import Component, Page, ComponentRegistry
from core.module.application_module import ApplicationModule


class TestUIComponentsPageScoped(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.registry = ComponentRegistry()
        ComponentRegistry.set_default(self.registry)

        # Mock application with component_registry
        self.app = MagicMock()
        self.app.component_registry = self.registry

    def test_01_automatic_prefixing_and_registration(self):
        """Vérifie le calcul automatique du tag préfixé {module}-{name}."""
        mod = ApplicationModule(name="melodi_product", router_name="product")
        mod.init(app=self.app, dirname="melodi_product")

        mod.register_ui_component(
            name="card",
            js="/static/melodi_product/js/card.js",
            css="/static/melodi_product/css/card.css",
            props=["productId", "showPrice"]
        )

        # Vérifie l'indexation dans le registre
        meta = self.registry.get_ui("melodi_product", "card")
        self.assertIsNotNone(meta)
        self.assertEqual(meta.tag, "melodi-product-card")
        self.assertEqual(meta.js, "/static/melodi_product/js/card.js")
        self.assertEqual(meta.css, "/static/melodi_product/css/card.css")

        # Vérifie la recherche par tag
        by_tag = self.registry.get_ui_by_tag("melodi-product-card")
        self.assertEqual(by_tag, meta)

    def test_02_anti_collision_between_modules(self):
        """Vérifie que deux modules ayant un composant de même nom 'card' ne se parasitent pas."""
        mod1 = ApplicationModule(name="melodi_product", router_name="product")
        mod1.init(app=self.app, dirname="melodi_product")
        mod1.register_ui_component(name="card", js="/static/melodi_product/js/card.js")

        mod2 = ApplicationModule(name="melodi_pos", router_name="pos")
        mod2.init(app=self.app, dirname="melodi_pos")
        mod2.register_ui_component(name="card", js="/static/melodi_pos/js/card.js")

        meta1 = self.registry.get_ui("melodi_product", "card")
        meta2 = self.registry.get_ui("melodi_pos", "card")

        self.assertIsNotNone(meta1)
        self.assertIsNotNone(meta2)
        self.assertEqual(meta1.tag, "melodi-product-card")
        self.assertEqual(meta2.tag, "melodi-pos-card")
        self.assertNotEqual(meta1.tag, meta2.tag)
        self.assertNotEqual(meta1.js, meta2.js)

    def test_03_python_factory_component_generation(self):
        """Vérifie qu'appeler get_module_component génère le Component avec attributs et assets."""
        mod = ApplicationModule(name="melodi_catalog", router_name="catalog")
        mod.init(app=self.app, dirname="melodi_catalog")
        mod.register_ui_component(
            name="item",
            js="/static/melodi_catalog/js/item.js",
            css="/static/melodi_catalog/css/item.css"
        )

        comp = mod.get_module_ui_component("melodi_catalog", "item", item_id="42", active="true")
        self.assertIsNotNone(comp)
        self.assertIn("melodi-catalog-item", comp._template_override)
        self.assertIn('item-id="42"', comp._template_override)
        self.assertIn('active="true"', comp._template_override)

        # Vérifie les assets portés par le composant
        collector = comp.collect_all_assets()
        js_paths = [a.path for a in collector.get_sorted_js()]
        css_paths = [a.path for a in collector.get_sorted_css()]
        self.assertIn("/static/melodi_catalog/js/item.js", js_paths)
        self.assertIn("/static/melodi_catalog/css/item.css", css_paths)

    async def test_04_page_scoped_isolation(self):
        """Vérifie que seuls les composants demandés pour une page ont leurs assets injectés."""
        mod = ApplicationModule(name="melodi_stock", router_name="stock")
        mod.init(app=self.app, dirname="melodi_stock")
        mod.register_ui_component(
            name="gauge",
            js="/static/melodi_stock/js/gauge.js",
            css="/static/melodi_stock/css/gauge.css"
        )

        # Page A : Demande explicitement le composant gauge
        root_a = Component("base", "test_root", template_str="<div>Page A <!-- MELODI_BODY_SCRIPTS --></div>")
        page_a = Page("Page A", root_a, context={"component_registry": self.registry})
        page_a.require_ui_component("melodi_stock", "gauge")

        rendered_a = await page_a.render()
        self.assertIn("/static/melodi_stock/js/gauge.js", rendered_a)
        self.assertIn("Page A", rendered_a)

        # Page B : Ne demande PAS le composant gauge
        root_b = Component("base", "test_root_b", template_str="<div>Page B <!-- MELODI_BODY_SCRIPTS --></div>")
        page_b = Page("Page B", root_b, context={"component_registry": self.registry})

        rendered_b = await page_b.render()
        self.assertNotIn("/static/melodi_stock/js/gauge.js", rendered_b)
        self.assertIn("Page B", rendered_b)

    async def test_05_ssr_template_injection(self):
        """Vérifie qu'un composant déclarant un template HTML voit son template injecté dans <template id='tpl-...'>."""
        import tempfile
        import os

        # Création d'un template temporaire simulant un template Jinja2
        with tempfile.NamedTemporaryFile("w+", suffix=".html", delete=False) as f:
            f.write('<div class="badge">Bonjour {{ user_name|default("Inconnu") }}</div>')
            tmp_tpl_path = f.name

        try:
            mod = ApplicationModule(name="melodi_auth", router_name="auth")
            mod.init(app=self.app, dirname="melodi_auth")
            mod.register_ui_component(
                name="user_badge",
                template=tmp_tpl_path,
                js="/static/melodi_auth/js/user_badge.js"
            )

            root = Component("base", "test_root", template_str="""
            <html>
            <body>
              <melodi-auth-user-badge></melodi-auth-user-badge>
              <!-- MELODI_COMPONENT_TEMPLATES -->
              <!-- MELODI_BODY_SCRIPTS -->
            </body>
            </html>
            """)

            page = Page("Test SSR", root, context={
                "component_registry": self.registry,
                "user_name": "Antigravity"
            })
            page.require_ui_component("melodi_auth", "user_badge")

            html = await page.render()
            # Le template doit être injecté avec l'ID du tag et les variables Jinja compilées
            self.assertIn('<template id="tpl-melodi-auth-user-badge">', html)
            self.assertIn('Bonjour Antigravity', html)
            self.assertIn('/static/melodi_auth/js/user_badge.js', html)
        finally:
            if os.path.exists(tmp_tpl_path):
                os.remove(tmp_tpl_path)

    async def test_06_cross_module_translation_scoping(self):
        """Vérifie que t('cle_locale') dans le template du module A trouve automatiquement la traduction du module A même si la page est rendue par le module B."""
        import tempfile
        import os

        # Template du module A avec une clé locale SANS préfixe
        with tempfile.NamedTemporaryFile("w+", suffix=".html", delete=False) as f:
            f.write('<button>{{ t("action_validate") }}</button>')
            tpl_path = f.name

        try:
            # Module A (fournisseur) qui a sa propre traduction pour 'action_validate'
            mod_a = ApplicationModule(name="supplier_mod", router_name="supplier")
            mod_a.init(app=self.app, dirname="supplier_mod")
            mod_a.t = MagicMock(side_effect=lambda k, **kw: "Valider Fournisseur" if k == "action_validate" else k)

            self.app.module_manager.modules = {
                "supplier_mod": mod_a
            }

            mod_a.register_ui_component(
                name="btn_comp",
                template=tpl_path,
                js="/static/supplier_mod/js/btn.js"
            )

            # Simulation de la fonction t_helper globale venant de response.py
            def t_helper(key, default=None, module=None, **kw):
                if module and module in self.app.module_manager.modules:
                    return self.app.module_manager.modules[module].t(key)
                return default or key

            # Page du Module B qui utilise le composant du Module A
            root_b = Component("consumer_mod", "root", template_str="<div><!-- MELODI_COMPONENT_TEMPLATES --></div>")
            page_b = Page("Page Module B", root_b, context={
                "component_registry": self.registry,
                "t": t_helper,
                "_": t_helper
            })
            page_b.require_ui_component("supplier_mod", "btn_comp")

            html = await page_b.render()
            # Le bouton doit avoir été traduit via mod_a.t("action_validate") !
            self.assertIn('<template id="tpl-supplier-mod-btn-comp">', html)
            self.assertIn("Valider Fournisseur", html)
        finally:
            if os.path.exists(tpl_path):
                os.remove(tpl_path)

    async def test_07_child_components_transitive_loading(self):
        """Vérifie que les composants enfants (imbrication arbre ou dépendances déclarées) sont automatiquement chargés."""
        mod = ApplicationModule(name="melodi_composite", router_name="composite")
        mod.init(app=self.app, dirname="melodi_composite")

        # 1. Enregistrement d'un sous-composant enfant (ex: badge)
        mod.register_ui_component(
            name="child_badge",
            js="/static/melodi_composite/js/child_badge.js",
            css="/static/melodi_composite/css/child_badge.css"
        )

        # 2. Enregistrement d'un composant parent qui déclare l'enfant comme dépendance
        mod.register_ui_component(
            name="parent_panel",
            js="/static/melodi_composite/js/parent_panel.js",
            css="/static/melodi_composite/css/parent_panel.css",
            dependencies=[("melodi_composite", "child_badge")]
        )

        # 3. Test sur une page qui ne demande QUE le parent
        root = Component("base", "test_root", template_str="<div><!-- MELODI_BODY_SCRIPTS --> <!-- MELODI_HEAD_STYLES --></div>")
        page = Page("Test Composite", root, context={"component_registry": self.registry})
        page.require_ui_component("melodi_composite", "parent_panel")

        rendered = await page.render()

        # Les assets du parent ET de l'enfant doivent être présents tous les deux !
        self.assertIn("/static/melodi_composite/js/parent_panel.js", rendered)
        self.assertIn("/static/melodi_composite/css/parent_panel.css", rendered)
        self.assertIn("/static/melodi_composite/js/child_badge.js", rendered)
        self.assertIn("/static/melodi_composite/css/child_badge.css", rendered)

        # 4. Test avec arborescence d'enfants PageBuilder Python (parent.add(child))
        parent_comp = mod.get_module_ui_component("melodi_composite", "parent_panel")
        child_comp = mod.get_module_ui_component("melodi_composite", "child_badge")
        parent_comp.add(child_comp, slot="badge_slot")

        root2 = Component("base", "test_root2", template_str="<div><!-- MELODI_CHILDREN:content --> <!-- MELODI_BODY_SCRIPTS --></div>")
        root2.add(parent_comp, slot="content")
        page2 = Page("Test Tree", root2, context={"component_registry": self.registry})

        rendered2 = await page2.render()
        self.assertIn("/static/melodi_composite/js/parent_panel.js", rendered2)
        self.assertIn("/static/melodi_composite/js/child_badge.js", rendered2)

    async def test_08_shared_child_component_deduplication(self):
        """Vérifie que deux composants différents utilisant le même sous-composant enfant ne provoquent aucun doublon ni conflit."""
        mod = ApplicationModule(name="melodi_shared", router_name="shared")
        mod.init(app=self.app, dirname="melodi_shared")

        # Sous-composant partagé par deux composants parents
        mod.register_ui_component(
            name="shared_child",
            tag="melodi-shared-child",
            template_str="<div class='child-content'>Child</div>",
            js="/static/melodi_shared/js/child.js",
            css="/static/melodi_shared/css/child.css"
        )

        # Parent A dépendant de shared_child
        mod.register_ui_component(
            name="parent_a",
            tag="melodi-shared-parent-a",
            js="/static/melodi_shared/js/parent_a.js",
            dependencies=[("melodi_shared", "shared_child")]
        )

        # Parent B dépendant également de shared_child
        mod.register_ui_component(
            name="parent_b",
            tag="melodi-shared-parent-b",
            js="/static/melodi_shared/js/parent_b.js",
            dependencies=[("melodi_shared", "shared_child")]
        )

        # Page requérant Parent A ET Parent B
        root = Component("base", "test_root", template_str="<div><!-- MELODI_BODY_SCRIPTS --> <!-- MELODI_HEAD_STYLES --></div>")
        page = Page("Test Shared Deduplication", root, context={"component_registry": self.registry})
        page.require_ui_component("melodi_shared", "parent_a")
        page.require_ui_component("melodi_shared", "parent_b")

        html = await page.render()

        # 1. Vérification que le script du sous-composant enfant n'est injecté qu'UNE SEULE FOIS
        self.assertEqual(html.count("/static/melodi_shared/js/child.js"), 1)

        # 2. Vérification que le style CSS n'est injecté qu'UNE SEULE FOIS
        self.assertEqual(html.count("/static/melodi_shared/css/child.css"), 1)

        # 3. Les parents sont également présents une seule fois
        self.assertEqual(html.count("/static/melodi_shared/js/parent_a.js"), 1)
        self.assertEqual(html.count("/static/melodi_shared/js/parent_b.js"), 1)


if __name__ == "__main__":
    unittest.main()
