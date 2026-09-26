import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime

from core.utils.hook_manager import HookManager
from modules.melodi_website.models.website_models import (
    SiteModel,
    PageModel,
    TemplateModel,
    MenuModel,
    MenuItemModel,
    PageRevisionModel,
)
from modules.melodi_website.config import PageStatus
from modules.melodi_website.blocks.registry import BlockRegistry
from modules.melodi_website.blocks.base_block import BaseBlock
from modules.melodi_website.blocks.standard import register_default_blocks
from modules.melodi_website.rendering.security import SecuritySanitizer
from modules.melodi_website.rendering.block_renderer import BlockRenderer
from modules.melodi_website.rendering.page_renderer import PageRenderer
from modules.melodi_website.repositories.site_repository import SiteRepository
from modules.melodi_website.repositories.page_repository import PageRepository
from modules.melodi_website.repositories.template_repository import TemplateRepository
from modules.melodi_website.repositories.menu_repository import MenuRepository
from modules.melodi_website.module import MelodiWebsiteModule
from modules.melodi_website.controllers.api import WebsiteAPIController
from modules.melodi_website.controllers.public_web import PublicWebController


class InMemoryAsyncSession:
    """Session asynchrone légère en mémoire pour tester les repositories sans base PostgreSQL."""

    def __init__(self, db_store):
        self.db_store = db_store
        self._new_objects = []

    def add(self, obj):
        if not hasattr(obj, "id") or obj.id is None:
            table_name = getattr(obj, "__tablename__", type(obj).__name__)
            self.db_store["_sequences"].setdefault(table_name, 1)
            obj.id = self.db_store["_sequences"][table_name]
            self.db_store["_sequences"][table_name] += 1
        self._new_objects.append(obj)

    async def flush(self):
        for obj in self._new_objects:
            table = self.db_store["tables"].setdefault(type(obj), {})
            table[obj.id] = obj
        self._new_objects.clear()

    async def commit(self):
        await self.flush()

    async def delete(self, obj):
        table = self.db_store["tables"].get(type(obj), {})
        table.pop(obj.id, None)

    async def execute(self, stmt):
        mock_result = MagicMock()
        stmt_str = str(stmt)
        for model_cls, table in self.db_store["tables"].items():
            if model_cls.__name__ in stmt_str or getattr(model_cls, "__tablename__", "xyz") in stmt_str:
                items = list(table.values())
                if "DESC" in stmt_str.upper():
                    items = list(reversed(items))
                mock_result.scalars = MagicMock(return_value=MagicMock(all=lambda it=items: it))
                mock_result.scalar_one_or_none = MagicMock(side_effect=lambda it=items: it[0] if it else None)
                mock_result.scalar = MagicMock(return_value=len(items))
                return mock_result
        mock_result.scalars = MagicMock(return_value=MagicMock(all=lambda: []))
        mock_result.scalar = MagicMock(return_value=0)
        mock_result.scalar_one_or_none = MagicMock(return_value=None)
        return mock_result

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass


class MockApp:
    def __init__(self):
        self.hook_manager = HookManager()
        self.website_manager = MagicMock()

        class MockPrefixTable:
            def get(self, module_name):
                return f"{module_name}_"
        self.prefix_table = MockPrefixTable()

        class MockConfig:
            LANG = "fr"
            PATH_DIR_MODULES = "modules"
            PATH_DIR_BASE_MODULE = "base"
        self.config = MockConfig()

        self.db_store = {
            "_sequences": {},
            "tables": {
                SiteModel: {},
                PageModel: {},
                TemplateModel: {},
                MenuModel: {},
                MenuItemModel: {},
                PageRevisionModel: {},
            },
        }

        class MockDB:
            def __init__(inner_self, store):
                inner_self.store = store

            def get_session(inner_self):
                return InMemoryAsyncSession(inner_self.store)

        self.db = MockDB(self.db_store)
        self.server = MagicMock()
        self.server.app = MagicMock(debug=False)


# =========================================================================
# 1. Tests Registre de Blocs et Blocs MVP
# =========================================================================

class TestBlockRegistryAndStandardBlocks(unittest.TestCase):

    def setUp(self):
        BlockRegistry.clear()
        register_default_blocks()

    def test_default_blocks_registration(self):
        """Vérifie que les 9 blocs standards sont bien enregistrés."""
        blocks = BlockRegistry.list_blocks()
        block_ids = [b["id"] for b in blocks]

        expected = [
            "website/container",
            "website/section",
            "website/columns",
            "website/heading",
            "website/text",
            "website/image",
            "website/media",
            "website/button",
            "website/divider",
            "website/spacer",
        ]
        for exp in expected:
            self.assertIn(exp, block_ids)

    def test_heading_block_render(self):
        block = BlockRegistry.get("website/heading")
        html = block.render({"text": "Bienvenue sur MELODI", "level": "h1", "align": "center"})
        self.assertIn("<h1", html)
        self.assertIn("Bienvenue sur MELODI", html)
        self.assertIn("text-align: center", html)

    def test_button_block_render_and_sanitization(self):
        block = BlockRegistry.get("website/button")
        html = block.render({"text": "Acheter", "url": "javascript:alert('xss')", "style_variant": "primary"})
        self.assertIn("Acheter", html)
        # L'URL malveillante javascript: doit être neutralisée
        self.assertNotIn("javascript:alert", html)
        self.assertIn('href="#"', html)

    def test_custom_block_extension_by_other_module(self):
        """Simule l'extension par le module Commerce ou CRM sans dépendance au Core."""
        class CommerceProductBlock(BaseBlock):
            id = "commerce/product_card"
            name = "Fiche Produit"
            category = "commerce"

            def render(self, props, children_html="", context=None):
                p_name = props.get("name", "Article")
                price = props.get("price", "0")
                return f'<div class="product-card"><h3>{p_name}</h3><span>{price} XAF</span></div>'

        BlockRegistry.register(CommerceProductBlock())
        card = BlockRegistry.get("commerce/product_card")
        self.assertIsNotNone(card)
        rendered = card.render({"name": "Produit ERP", "price": "15000"})
        self.assertIn("Produit ERP", rendered)
        self.assertIn("15000 XAF", rendered)

    def test_media_block_multi_types(self):
        """Vérifie le bloc polyvalent website/media pour les types vidéo, audio, doc et image."""
        block = BlockRegistry.get("website/media")
        self.assertIsNotNone(block)

        # 1. Type Vidéo
        video_html = block.render({
            "media_type": "video",
            "url": "https://melodi.local/uploads/demo.mp4",
            "controls": True,
            "autoplay": True,
            "aspect_ratio": "16/9",
        })
        self.assertIn("<video", video_html)
        self.assertIn("controls", video_html)
        self.assertIn("autoplay", video_html)
        self.assertIn("aspect-ratio: 16/9", video_html)
        self.assertIn("https://melodi.local/uploads/demo.mp4", video_html)

        # 2. Type Audio
        audio_html = block.render({
            "media_type": "audio",
            "url": "https://melodi.local/uploads/podcast.mp3",
            "title": "Épisode 1 ERP",
        })
        self.assertIn("<audio", audio_html)
        self.assertIn("Épisode 1 ERP", audio_html)

        # 3. Type Document
        doc_html = block.render({
            "media_type": "document",
            "url": "https://melodi.local/uploads/guide.pdf",
            "title": "Manuel Utilisateur",
            "download_label": "Télécharger le PDF",
        })
        self.assertIn("Manuel Utilisateur", doc_html)
        self.assertIn("Télécharger le PDF", doc_html)
        self.assertIn("download", doc_html)


# =========================================================================
# 2. Tests Sécurité & Moteur de Rendu (Renderer)
# =========================================================================

class TestRenderingAndSecurity(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        BlockRegistry.clear()
        register_default_blocks()

    def test_security_sanitizer(self):
        self.assertEqual(SecuritySanitizer.sanitize_text("<script>alert(1)</script>"), "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertEqual(SecuritySanitizer.sanitize_url("javascript:malicious()"), "#")
        self.assertEqual(SecuritySanitizer.sanitize_url("https://melodi.local/about"), "https://melodi.local/about")

    async def test_nested_blocks_rendering(self):
        """Vérifie le rendu récursif Section -> Colonnes -> Heading + Text."""
        tree = [
            {
                "id": "sec_1",
                "type": "website/section",
                "props": {"bg_color": "#f9fafb"},
                "children": [
                    {
                        "id": "cols_1",
                        "type": "website/columns",
                        "props": {"columns_count": 2},
                        "children": [
                            {
                                "id": "head_1",
                                "type": "website/heading",
                                "props": {"text": "Titre Colonne 1", "level": "h2"},
                            },
                            {
                                "id": "txt_1",
                                "type": "website/text",
                                "props": {"content": "Description Colonne 2"},
                            },
                        ],
                    }
                ],
            }
        ]

        rendered = await BlockRenderer.render_blocks_tree(tree)
        self.assertIn("website-block-section", rendered)
        self.assertIn("website-block-columns", rendered)
        self.assertIn("Titre Colonne 1", rendered)
        self.assertIn("Description Colonne 2", rendered)

    async def test_full_page_html_assembly(self):
        """Vérifie l'assemblage d'un document HTML5 complet avec Header, Body, Footer et SEO."""
        page = PageModel(
            id=1,
            site_id=1,
            title="Accueil",
            slug="home",
            status=PageStatus.PUBLISHED.value,
            content={"version": 1, "blocks": [{"id": "t1", "type": "website/heading", "props": {"text": "Corps Page"}}]},
            seo={"meta_description": "Description pour moteurs de recherche"},
        )
        site = SiteModel(id=1, name="Byt3Lab Digital", slug="byt3lab", theme="modern")
        template = TemplateModel(
            id=1,
            site_id=1,
            name="Principal",
            header_content=[{"id": "h1", "type": "website/heading", "props": {"text": "En-tête de site", "level": "h4"}}],
            footer_content=[{"id": "f1", "type": "website/text", "props": {"content": "Pied de page"}}],
        )

        html_doc = await PageRenderer.render_page_html(page, site=site, template=template)
        self.assertIn("<!DOCTYPE html>", html_doc)
        self.assertIn("<title>Accueil - Byt3Lab Digital</title>", html_doc)
        self.assertIn('meta name="description" content="Description pour moteurs de recherche"', html_doc)
        self.assertIn("En-tête de site", html_doc)
        self.assertIn("Corps Page", html_doc)
        self.assertIn("Pied de page", html_doc)

    async def test_deep_recursive_blocks_and_css_inheritance(self):
        """Vérifie l'imbrication récursive à 4 niveaux et l'héritage/surcharge des styles CSS."""
        tree = [
            {
                "id": "root_section",
                "type": "website/section",
                "props": {
                    "text_color": "#1e40af",  # Bleu hérité
                    "font_family": "Helvetica, Arial, sans-serif",
                },
                "children": [
                    {
                        "id": "sub_container",
                        "type": "website/container",
                        "props": {"max_width": "960px"},
                        "children": [
                            {
                                "id": "sub_columns",
                                "type": "website/columns",
                                "props": {"columns_count": 2},
                                "children": [
                                    {
                                        "id": "child_heading_inherited",
                                        "type": "website/heading",
                                        "props": {"text": "Titre hérite du bleu", "color": "inherit"},
                                    },
                                    {
                                        "id": "child_text_overridden",
                                        "type": "website/text",
                                        "props": {
                                            "content": "Texte avec propre couleur rouge",
                                            "color": "#dc2626",  # Rouge surchargeant le bleu
                                            "custom_css": "letter-spacing: 1px;",
                                        },
                                    },
                                ],
                            }
                        ],
                    }
                ],
            }
        ]

        rendered = await BlockRenderer.render_blocks_tree(tree)
        # Vérification de l'arborescence récursive
        self.assertIn("website-block-section", rendered)
        self.assertIn("website-block-container", rendered)
        self.assertIn("website-block-columns", rendered)
        self.assertIn("Titre hérite du bleu", rendered)
        self.assertIn("Texte avec propre couleur rouge", rendered)

        # Vérification de l'héritage et de la surcharge CSS
        # Le titre enfant doit avoir hérité de color: #1e40af
        self.assertIn("color: #1e40af", rendered)
        # Le paragraphe doit avoir surchargé avec color: #dc2626 et custom_css
        self.assertIn("color: #dc2626", rendered)
        self.assertIn("letter-spacing: 1px", rendered)


# =========================================================================
# 3. Tests Repositories (CRUD Sites, Pages, Menus, Revisions)
# =========================================================================

class TestWebsiteRepositories(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.store = {
            "_sequences": {},
            "tables": {
                SiteModel: {},
                PageModel: {},
                TemplateModel: {},
                MenuModel: {},
                MenuItemModel: {},
                PageRevisionModel: {},
            },
        }
        self.session = InMemoryAsyncSession(self.store)

    async def test_site_crud_and_lookup(self):
        site = await SiteRepository.create_site(
            self.session,
            name="Portail MELODI",
            slug="portail",
            domain="portail.melodi.local",
        )
        self.assertEqual(site.name, "Portail MELODI")
        self.assertEqual(site.slug, "portail")

        # Recherche par domaine
        found_by_domain = await SiteRepository.get_site_by_domain(self.session, "portail.melodi.local")
        self.assertIsNotNone(found_by_domain)
        self.assertEqual(found_by_domain.id, site.id)

        # Recherche par slug
        found_by_slug = await SiteRepository.get_site_by_slug(self.session, "portail")
        self.assertIsNotNone(found_by_slug)

        # Update
        updated = await SiteRepository.update_site(self.session, site.id, name="Nouveau Portail")
        self.assertEqual(updated.name, "Nouveau Portail")

    async def test_page_lifecycle_and_revisions(self):
        site = await SiteRepository.create_site(self.session, name="Site Test", slug="test")

        # 1. Création en brouillon
        page = await PageRepository.create_page(
            self.session,
            site_id=site.id,
            title="À Propos",
            slug="a-propos",
            status=PageStatus.DRAFT.value,
        )
        self.assertEqual(page.status, PageStatus.DRAFT.value)

        # 2. Révision initiale générée
        revs = await PageRepository.list_revisions(self.session, page.id)
        self.assertEqual(len(revs), 1)
        self.assertEqual(revs[0].revision_number, 1)

        # 3. Modification de contenu avec nouvelle révision
        new_content = {"version": 1, "blocks": [{"id": "b1", "type": "website/heading", "props": {"text": "Notre Histoire"}}]}
        await PageRepository.update_page_content(
            self.session,
            page_id=page.id,
            content=new_content,
            create_revision=True,
            revision_note="Ajout section histoire",
        )
        revs_after = await PageRepository.list_revisions(self.session, page.id)
        self.assertEqual(len(revs_after), 2)
        self.assertEqual(revs_after[0].revision_number, 2)

        # 4. Publication officielle
        await PageRepository.publish_page(self.session, page.id)
        self.assertEqual(page.status, PageStatus.PUBLISHED.value)
        self.assertIsNotNone(page.published_at)

    async def test_menu_hierarchy_tree(self):
        site = await SiteRepository.create_site(self.session, name="Site Menu", slug="menu-site")
        menu = await MenuRepository.create_menu(self.session, site_id=site.id, name="Header Nav", code="header")

        # Ajout d'un item parent
        parent_item = await MenuRepository.create_menu_item(
            self.session,
            menu_id=menu.id,
            title="Services",
            url="/services",
            order=0,
        )

        # Ajout d'items enfants
        await MenuRepository.create_menu_item(
            self.session,
            menu_id=menu.id,
            parent_id=parent_item.id,
            title="Audit",
            url="/services/audit",
            order=0,
        )
        await MenuRepository.create_menu_item(
            self.session,
            menu_id=menu.id,
            parent_id=parent_item.id,
            title="Conseil",
            url="/services/conseil",
            order=1,
        )

        # Construction de l'arbre
        tree = await MenuRepository.get_menu_tree(self.session, menu.id)
        self.assertEqual(len(tree), 1)
        self.assertEqual(tree[0]["title"], "Services")
        self.assertEqual(len(tree[0]["children"]), 2)
        self.assertEqual(tree[0]["children"][0]["title"], "Audit")
        self.assertEqual(tree[0]["children"][1]["title"], "Conseil")


# =========================================================================
# 4. Tests Cycle de Vie du Module & Découplage (Phase 11 & 12)
# =========================================================================

class TestMelodiWebsiteModuleDecoupling(unittest.IsolatedAsyncioTestCase):

    async def test_module_load_and_actions(self):
        """Vérifie le chargement autonome du module sans altérer le Core."""
        app = MockApp()
        mod = MelodiWebsiteModule()
        mod.init(app=app, dirname="melodi_website")

        await mod.load()

        # Permissions déclarées
        perm_ids = [p.id for p in mod.permissions]
        self.assertIn("melodi_website.website:pages:publish", perm_ids)
        self.assertIn("melodi_website.website:sites:read", perm_ids)

        # Déclaration de site auprès de WebSiteManager
        app.website_manager.register_site.assert_called_once()

        # Vérification des actions enregistrées sur le HookManager
        actions = app.hook_manager.action._actions.get("melodi_website", {})
        self.assertIn("register_block", actions)
        self.assertIn("list_blocks", actions)
        self.assertIn("get_page_by_slug", actions)

        # Test de l'exécution de l'action via le HookManager
        list_res = await app.hook_manager.action.execute("melodi_website", "list_blocks", {})
        self.assertEqual(list_res["status"], "success")
        self.assertTrue(len(list_res["blocks"]) >= 10)

    async def test_api_publish_and_unpublish_page_flow(self):
        """Vérifie que WebsiteAPIController.publish_page extrait l'ID depuis request.params et publie sans erreur."""
        app = MockApp()
        mod = MelodiWebsiteModule()
        mod.init(app=app, dirname="melodi_website")
        await mod.load()

        # Création préalable d'un site et d'une page
        async with app.db.get_session() as session:
            site = await SiteRepository.create_site(session, name="Site API Test", slug="site-api-test")
            page = await PageRepository.create_page(session, site_id=site.id, title="Page API Test", slug="page-api-test")
            page_id = page.id

        # Simulation d'une requête HTTP POST vers /api/melodi_website/pages/<id>/publish
        mock_req = MagicMock()
        mock_req.app = app
        mock_req.module = mod
        mock_req.params = {"id": str(page_id)}
        mock_req.query = {}
        mock_req.json = {}

        mock_resp = MagicMock()
        mock_resp.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))

        res, code = await WebsiteAPIController.publish_page(mock_req, mock_resp)
        self.assertEqual(code, 200)
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["page"]["status"], "published")
        self.assertIsNotNone(res["page"]["published_at"])

        # Test de l'unpublish via l'API
        unpub_res, unpub_code = await WebsiteAPIController.unpublish_page(mock_req, mock_resp)
        self.assertEqual(unpub_code, 200)
        self.assertEqual(unpub_res["status"], "success")
        self.assertEqual(unpub_res["page"]["status"], "draft")

    async def test_public_web_routing_and_preview_page(self):
        """Vérifie que /preview/page/<id> matche preview_page (et non render_page) et s'exécute sans erreur."""
        app = MockApp()
        mod = MelodiWebsiteModule()
        mod.init(app=app, dirname="melodi_website")
        await mod.load()

        # 1. Vérification de l'ordre de correspondance du routeur
        controller, params, _, _, _ = mod.router.match("/preview/page/1", "GET")
        self.assertIsNotNone(controller)
        self.assertEqual(controller, PublicWebController.preview_page)
        self.assertEqual(params.get("id"), "1")

        # 2. Création de données pour le rendu de la preview
        async with app.db.get_session() as session:
            site = await SiteRepository.create_site(session, name="Site Preview", slug="site-preview")
            page = await PageRepository.create_page(session, site_id=site.id, title="Brouillon Preview", slug="brouillon")
            page_id = page.id

        mock_req = MagicMock()
        mock_req.app = app
        mock_req.module = mod
        mock_req.params = {"id": str(page_id)}
        mock_req.query = {}

        mock_resp = MagicMock()
        mock_resp.make_response = AsyncMock(side_effect=lambda content, status=200, headers=None: (content, status))

        # 3. Test de l'appel direct sans argument positionnel (contrat du dispatcher MELODI)
        content, status = await PublicWebController.preview_page(mock_req, mock_resp)
        self.assertEqual(status, 200)
        self.assertIn("Brouillon Preview", content)

        # 4. Test de render_page sans argument positionnel (avec paramètre dans request.params)
        mock_req.params = {"page_slug": "brouillon"}
        content_page, status_page = await PublicWebController.render_page(mock_req, mock_resp)
        self.assertEqual(status_page, 200)
        self.assertIn("Brouillon Preview", content_page)


if __name__ == "__main__":
    unittest.main()
