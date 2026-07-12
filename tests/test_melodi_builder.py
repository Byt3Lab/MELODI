import os
import shutil
import sys
import unittest
from unittest.mock import MagicMock, patch

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Mock Quart request contexts and app config to prevent context errors during tests
sys.modules['quart'] = MagicMock()
import quart
# Let's define abort on our mock quart to raise an exception we can catch
class HTTP403(Exception):
    pass
quart.abort = MagicMock(side_effect=HTTP403)

from melodi_builder import Component, Page, PagesManager, component_registry
from melodi_builder.engine import resolve_template_path

class TestMelodiBuilder(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        # Create temporary component templates for testing
        cls.temp_dirs = ["templates/components", "base/templates/components", "modules/crm/templates/components", "modules/billing/templates/components"]
        for d in cls.temp_dirs:
            os.makedirs(d, exist_ok=True)
            
        # Write dummy templates
        with open("templates/components/main_layout.html", "w", encoding="utf-8") as f:
            f.write("<html><head><title>{{ page_title }}</title></head><body><!-- [[MELODI_CHILDREN]] --></body></html>")
            
        with open("templates/components/sidebar_layout.html", "w", encoding="utf-8") as f:
            f.write("<div><!-- [[MELODI_CHILDREN:sidebar]] --></div><main><!-- [[MELODI_CHILDREN:main]] --></main>")

        with open("base/templates/components/navbar.html", "w", encoding="utf-8") as f:
            f.write("<nav>Brand: {{ brand_name }}</nav>")

        with open("modules/crm/templates/components/form.html", "w", encoding="utf-8") as f:
            f.write("<form>User: {{ user_name }}<!-- [[MELODI_CHILDREN]] --></form>")

        with open("modules/billing/templates/components/invoice.html", "w", encoding="utf-8") as f:
            f.write("<div>Invoice #{{ invoice_id }}</div>")

    @classmethod
    def tearDownClass(cls):
        # Clean up temporary templates
        for d in ["templates", "base", "modules"]:
            if os.path.exists(d):
                shutil.rmtree(d)

    def setUp(self):
        component_registry.clear()
        quart.abort.reset_mock()

    def test_basic_assembly(self):
        # Create root component
        root = Component("main_layout")
        # Add a navbar child
        navbar = Component("navbar", context={"brand_name": "Melodi Corp"}, module="base")
        root.add(navbar)
        
        page = Page(title="Home", root_component=root)
        manager = PagesManager(global_context={"global_var": "val"})
        
        html = manager.render(page, user_permissions=[])
        self.assertIn("<html>", html)
        self.assertIn("<nav>Brand: Melodi Corp</nav>", html)
        self.assertIn("<title>Home</title>", html)

    def test_slot_based_assembly(self):
        # Create parent component with slots
        parent = Component("sidebar_layout")
        
        # Add sidebar component to the 'sidebar' slot
        sb_child = Component("navbar", context={"brand_name": "Sidebar Nav"}, module="base")
        parent.add(sb_child, slot="sidebar")
        
        # Add form component to the 'main' slot
        main_child = Component("crm/form", context={"user_name": "Alice"}, module="crm")
        # Expose CRM module first
        component_registry.expose_module("crm")
        parent.add(main_child, slot="main")
        
        page = Page(title="Dashboard", root_component=parent)
        manager = PagesManager()
        
        html = manager.render(page, user_permissions=[])
        self.assertIn("<div><nav>Brand: Sidebar Nav</nav></div>", html)
        self.assertIn("<main><form>User: Alice", html)
        self.assertIn("</main>", html)

    def test_permissions_authorization(self):
        # Setup component with required permissions
        root = Component("main_layout")
        secret_widget = Component("navbar", module="base", required_permissions=["admin"])
        root.add(secret_widget)
        
        page = Page("Secret", root)
        manager = PagesManager()
        
        # Authorized
        html_authorized = manager.render(page, user_permissions=["admin"])
        self.assertIn("<nav>Brand: </nav>", html_authorized)
        
        # Unauthorized (should omit the component from assembly)
        html_unauthorized = manager.render(page, user_permissions=["user"])
        self.assertNotIn("<nav>", html_unauthorized)

    def test_page_level_permissions(self):
        root = Component("main_layout")
        page = Page("Secret Page", root, required_permissions=["admin"])
        manager = PagesManager()
        
        # When user doesn't have permissions, it should call abort(403)
        with self.assertRaises(Exception):
            manager.render(page, user_permissions=["user"])
        quart.abort.assert_called_with(403)

    def test_visible_if_callback(self):
        root = Component("main_layout")
        
        def only_if_active(current_user=None, *args, **kwargs):
            return current_user.get("is_active", False) if current_user else False
            
        conditional = Component("navbar", module="base", visible_if=only_if_active)
        root.add(conditional)
        
        page = Page("Conditional", root)
        manager = PagesManager()
        
        # User is active -> Visible
        html_visible = manager.render(page, user_permissions=[], current_user={"is_active": True})
        self.assertIn("<nav>", html_visible)
        
        # User is inactive -> Hidden
        html_hidden = manager.render(page, user_permissions=[], current_user={"is_active": False})
        self.assertNotIn("<nav>", html_hidden)

    def test_context_merging_hierarchy(self):
        root = Component("main_layout", context={"theme": "dark", "version": "1.0"})
        child = Component("navbar", module="base", context={"theme": "light", "brand_name": "Demo"})
        root.add(child)
        
        page = Page("Title", root)
        # Global context vs Collected context vs Local context
        manager = PagesManager(global_context={"app_env": "production", "version": "0.9"})
        
        # Render with local context overrides
        final_html = manager.render(page, user_permissions=[], local_context={"brand_name": "Overridden"})
        
        # To inspect contexts directly, we'll verify via collect_contexts
        ctx = root.collect_contexts(user_permissions=[])
        self.assertEqual(ctx["theme"], "light") # Child overrides parent
        self.assertEqual(ctx["version"], "1.0") # Parent context
        self.assertEqual(ctx["brand_name"], "Demo")

    def test_cross_module_permission_registry(self):
        # CRM module tries to load Billing module's component
        # root is a CRM component
        root = Component("crm/form", module="crm")
        # child is a Billing component
        child = Component("billing/invoice", module="billing")
        root.add(child)
        
        page = Page("Cross Module", root)
        manager = PagesManager()
        
        # Billing not exposed yet
        with self.assertRaises(PermissionError):
            manager.render(page, user_permissions=[])
            
        # Expose billing module
        component_registry.expose_module("billing")
        
        # Now it should assemble successfully
        html = manager.render(page, user_permissions=[])
        self.assertIn("Invoice #", html)

    def test_missing_template_file(self):
        # Component pointing to a file that does not exist
        bad_component = Component("does_not_exist")
        
        with self.assertRaises(FileNotFoundError):
            bad_component.assemble(user_permissions=[])

if __name__ == '__main__':
    unittest.main()
