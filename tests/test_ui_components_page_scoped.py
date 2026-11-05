import unittest
from unittest.mock import MagicMock
import tempfile
import os

from core.page_builder import Component, Page, ComponentRegistry
from core.module.application_module import ApplicationModule


class TestUIComponentsPageScoped(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.registry = ComponentRegistry()
        ComponentRegistry.set_default(self.registry)

        self.app = MagicMock()
        self.app.component_registry = self.registry

    def test_01_component_identity_and_registration(self):
        """Vérifie le nom sémantique, tag par défaut et enregistrement strict (name, component)."""
        mod = ApplicationModule(name="melodi_product", router_name="product")
        mod.init(app=self.app, dirname="melodi_product")

        comp = Component(
            module_name="melodi_product",
            name="card",
            props={"category": "tools"}
        )
        comp.require_js(["/static/melodi_product/js/card.js", "/static/melodi_product/js/vendor.js"])
        comp.require_css(["/static/melodi_product/css/card.css"])

        mod.register_component("card", comp)

        # Récupération depuis le registre
        retrieved = self.registry.get("melodi_product", "card", extra="val")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.name, "card")
        self.assertEqual(retrieved.tag, "melodi-product-card")
        self.assertEqual(retrieved.context.get("extra"), "val")

        # Vérification des assets en liste
        collector = retrieved.collect_all_assets()
        js_list = [a.path for a in collector.get_sorted_js()]
        self.assertIn("/static/melodi_product/js/card.js", js_list)
        self.assertIn("/static/melodi_product/js/vendor.js", js_list)

    def test_02_anti_collision_between_modules(self):
        """Vérifie que deux modules ayant un composant de même nom 'card' ne se parasitent pas."""
        mod1 = ApplicationModule(name="melodi_product", router_name="product")
        mod1.init(app=self.app, dirname="melodi_product")
        comp1 = Component("melodi_product", "card")
        comp1.require_js("/static/melodi_product/js/card.js")
        mod1.register_component("card", comp1)

        mod2 = ApplicationModule(name="melodi_pos", router_name="pos")
        mod2.init(app=self.app, dirname="melodi_pos")
        comp2 = Component("melodi_pos", "card")
        comp2.require_js("/static/melodi_pos/js/card.js")
        mod2.register_component("card", comp2)

        c1 = self.registry.get("melodi_product", "card")
        c2 = self.registry.get("melodi_pos", "card")

        self.assertIsNotNone(c1)
        self.assertIsNotNone(c2)
        self.assertEqual(c1.tag, "melodi-product-card")
        self.assertEqual(c2.tag, "melodi-pos-card")
        self.assertNotEqual(c1.tag, c2.tag)

    async def test_03_ssr_vs_ejected_template(self):
        """
        Vérifie qu'un template avec as_template=False est rendu directement en SSR
        tandis qu'un template avec as_template=True est éjecté dans <template id="...">.
        """
        with tempfile.NamedTemporaryFile("w+", suffix=".html", delete=False) as f_ssr:
            f_ssr.write('<div class="ssr-box">Contenu SSR: {{ heading }}</div>')
            ssr_tpl = f_ssr.name

        with tempfile.NamedTemporaryFile("w+", suffix=".html", delete=False) as f_client:
            f_client.write('<div class="client-box">Client: [[ clientMsg ]]</div>')
            client_tpl = f_client.name

        try:
            comp = Component("melodi_test", "widget")
            # SSR template
            comp.add_template(ssr_tpl, as_template=False)
            # Ejected client template
            comp.add_template(client_tpl, as_template=True, template_id="tpl-custom-widget")

            self.registry.register("melodi_test", "widget", comp)

            root = Component("base", "root", template_str="""
            <html>
            <body>
              <!-- MELODI_CHILDREN -->
              <!-- MELODI_COMPONENT_TEMPLATES -->
            </body>
            </html>
            """)

            page = Page("Test Templates", root, context={
                "component_registry": self.registry,
                "heading": "Mon Titre SSR"
            })
            page.require_component("melodi_test", "widget", slot=None)
            root.require_component("melodi_test", "widget")

            html = await page.render()

            # 1. Le contenu SSR doit être rendu en direct
            self.assertIn("Contenu SSR: Mon Titre SSR", html)

            # 2. Le template client doit être éjecté dans <template id="tpl-custom-widget">
            self.assertIn('<template id="tpl-custom-widget">', html)
            self.assertIn('Client: [[ clientMsg ]]', html)
        finally:
            if os.path.exists(ssr_tpl):
                os.remove(ssr_tpl)
            if os.path.exists(client_tpl):
                os.remove(client_tpl)

    async def test_04_require_component_shortcuts_and_context(self):
        """Vérifie le fonctionnement de page.require_component et container.require_component avec injection de contexte."""
        child_comp = Component("demo", "user_pill")
        child_comp.add_template("", as_template=False, template_str='<span class="user">[[ name ]] / {{ role }}</span>')
        self.registry.register("demo", "user_pill", child_comp)

        container = Component("demo", "profile_card", template_str='<div class="card"><!-- MELODI_CHILDREN:badge --></div>')

        # Utilisation fluide de container.require_component
        container.require_component("demo", "user_pill", slot="badge", role="Directeur")

        root = Component("base", "root", template_str='<div><!-- MELODI_CHILDREN:content --></div>')
        root.add(container, slot="content")

        page = Page("Demo Context", root, context={"component_registry": self.registry})
        html = await page.render()

        self.assertIn('<span class="user">[[ name ]] / Directeur</span>', html)

    async def test_05_transitive_dependency_resolution(self):
        """Vérifie que comp.add_dependency() résout automatiquement et transitivement assets et templates éjectés."""
        sub_child = Component("demo", "badge", tag="demo-badge")
        sub_child.add_template("", as_template=True, template_id="tpl-demo-badge", template_str="<div>Badge Éjecté</div>")
        sub_child.require_css("/static/demo/css/badge.css")
        sub_child.require_js("/static/demo/js/badge.js")
        self.registry.register("demo", "badge", sub_child)

        parent = Component("demo", "panel", tag="demo-panel")
        parent.require_css("/static/demo/css/panel.css")
        parent.add_dependency("demo", "badge")
        self.registry.register("demo", "panel", parent)

        root = Component("base", "root", template_str="<div><!-- MELODI_HEAD_STYLES --> <!-- MELODI_BODY_SCRIPTS --> <!-- MELODI_COMPONENT_TEMPLATES --></div>")
        page = Page("Test Dependencies", root, context={"component_registry": self.registry})

        # On requiert SEULEMENT le parent
        page.require_component("demo", "panel")

        html = await page.render()

        # Les assets du parent ET du sous-composant sont injectés
        self.assertIn("/static/demo/css/panel.css", html)
        self.assertIn("/static/demo/css/badge.css", html)
        self.assertIn("/static/demo/js/badge.js", html)

        # Le template éjecté de la dépendance est également injecté
        self.assertIn('<template id="tpl-demo-badge">', html)
        self.assertIn('<div>Badge Éjecté</div>', html)

    async def test_06_translation_scoping_for_ejected_templates(self):
        """Vérifie que le scope de traduction cible automatiquement le module propriétaire du composant."""
        with tempfile.NamedTemporaryFile("w+", suffix=".html", delete=False) as f:
            f.write('<button>{{ t("validate_btn") }}</button>')
            tpl_path = f.name

        try:
            mod_a = ApplicationModule(name="supplier_mod", router_name="supplier")
            mod_a.init(app=self.app, dirname="supplier_mod")
            mod_a.t = MagicMock(side_effect=lambda k, **kw: "Valider Fournisseur" if k == "validate_btn" else k)

            self.app.module_manager.modules = {"supplier_mod": mod_a}

            comp = Component("supplier_mod", "btn_comp", tag="supplier-btn")
            comp.add_template(tpl_path, as_template=True)
            self.registry.register("supplier_mod", "btn_comp", comp)

            def t_helper(key, default=None, module=None, **kw):
                if module and module in self.app.module_manager.modules:
                    return self.app.module_manager.modules[module].t(key)
                return default or key

            root = Component("consumer_mod", "root", template_str="<div><!-- MELODI_COMPONENT_TEMPLATES --></div>")
            page = Page("Test Scope", root, context={
                "component_registry": self.registry,
                "t": t_helper,
                "_": t_helper
            })
            page.require_component("supplier_mod", "btn_comp")

            html = await page.render()
            self.assertIn('<template id="tpl-supplier-btn">', html)
            self.assertIn("Valider Fournisseur", html)
        finally:
            if os.path.exists(tpl_path):
                os.remove(tpl_path)


if __name__ == "__main__":
    unittest.main()
