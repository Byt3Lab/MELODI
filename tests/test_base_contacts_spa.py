import unittest
from unittest.mock import MagicMock, AsyncMock
import json

from core.routing import Request, Response
from modules.melodi_contacts.controllers.api import ContactsAPIController
from modules.melodi_contacts.controllers.web import ContactsWebController


class TestBaseContactsSPA(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.app.event_bus = MagicMock()
        self.app.event_bus.publish = AsyncMock()

        self.module = MagicMock()
        self.module.app = self.app
        self.module.execute_filter = AsyncMock(return_value={"allowed": True})

        # Mock category
        cat_mock = MagicMock()
        cat_mock.slug = "client"
        cat_mock.name = "Client"
        cat_mock.color = "primary"
        cat_mock.icon = "person"
        self.app.get_contact_categories = MagicMock(return_value=[cat_mock])

    def test_01_serialize_contact(self):
        """Vérifie la sérialisation propre d'un contact pour l'API REST."""
        mock_contact = MagicMock()
        mock_contact.contact_id = "c-123"
        mock_contact.name = "Alice Martin"
        mock_contact.first_name = "Alice"
        mock_contact.last_name = "Martin"
        mock_contact.company_name = None
        mock_contact.is_person = True
        mock_contact.type = "person"
        mock_contact.email = "alice@test.com"
        mock_contact.phone = "+33600000000"
        mock_contact.website = None
        mock_contact.roles_list = ["client"]
        mock_contact.categories = []
        mock_contact.companies = []
        mock_contact.street_address = "10 rue de Paris"
        mock_contact.country_id = "FRA"
        mock_contact.region_id = None
        mock_contact.city_id = "PARIS"
        mock_contact.notes = "Note test"
        mock_contact.created_at = None
        mock_contact.updated_at = None

        data = ContactsAPIController._serialize_contact(mock_contact, full=False)
        self.assertEqual(data["contact_id"], "c-123")
        self.assertEqual(data["name"], "Alice Martin")
        self.assertTrue(data["is_person"])
        self.assertEqual(data["roles"], ["client"])
        self.assertEqual(data["email"], "alice@test.com")

    async def test_02_get_categories_api(self):
        """Vérifie l'endpoint /api/base/contacts/categories."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.get_session = MagicMock(return_value={"username": "admin", "is_sudo": True})
        req.data_context = {}
        req.type_request = "api"

        res = MagicMock(spec=Response)
        res.send_json = MagicMock(side_effect=lambda data, status=200: (data, status))

        data, status = await ContactsAPIController.get_categories(req, res)
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])
        self.assertEqual(len(data["data"]), 1)
        self.assertEqual(data["data"][0]["slug"], "client")

    async def test_03_web_controller_serves_spa_shell(self):
        """Vérifie que ContactsWebController.admin_contacts sert la coquille SPA sans requêtes SQL directes."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.get_session = MagicMock(return_value={"username": "admin", "is_sudo": True})
        req.data_context = {}
        req.type_request = "web"

        base_mock = MagicMock()
        base_mock.inject_user_context = AsyncMock(return_value={})
        base_mock.t = MagicMock(return_value=None)
        self.app.module_manager.modules = {"base": base_mock}

        res = Response()
        res.set_module(self.module)
        res.global_template_context = {
            "user_is_authenticated": True,
            "current_user": {"username": "admin", "is_sudo": True}
        }

        html = await ContactsWebController.admin_contacts(req, res)
        # Vérifie la présence de l'ancre et du script SPA
        self.assertIn('id="contacts-app"', html)
        self.assertIn('/static/base/spa/contacts/app.js', html)
        self.assertIn('id="tpl-contacts-list"', html)
        self.assertIn('id="tpl-contact-form"', html)
        self.assertIn('id="tpl-contact-detail"', html)
        self.assertIn('Gestion des Contacts', html)

    def test_04_response_send_json_supports_status(self):
        """Vérifie que Response.send_json supporte le paramètre status sans lever de TypeError."""
        res = Response()
        self.assertEqual(res.status, 200)
        res.send_json({"error": "test"}, status=400)
        self.assertEqual(res.status, 400)
        res.send_json({"created": True}, status=201)
        self.assertEqual(res.status, 201)

    async def test_05_update_contact_api_payload_parsing(self):
        """Vérifie que update_contact extrait correctement le payload JSON synchrone."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.query = {"id": "c-123"}
        req.json = {"name": "Updated Name", "email": "updated@test.com"}
        req.get_json = MagicMock(return_value=req.json)
        req.form = {}
        req.get_session = MagicMock(return_value={"username": "admin", "is_sudo": True})
        req.data_context = {}
        req.type_request = "api"

        res = Response()

        with unittest.mock.patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockRepo:
            instance = MockRepo.return_value
            instance.update_contact = AsyncMock(return_value=True)
            mock_c = MagicMock()
            mock_c.contact_id = "c-123"
            mock_c.name = "Updated Name"
            mock_c.first_name = "Updated"
            mock_c.last_name = "Name"
            mock_c.company_name = None
            mock_c.is_person = True
            mock_c.type = "person"
            mock_c.email = "updated@test.com"
            mock_c.phone = None
            mock_c.website = None
            mock_c.roles_list = []
            mock_c.categories = []
            mock_c.companies = []
            mock_c.street_address = None
            mock_c.country_id = None
            mock_c.region_id = None
            mock_c.city_id = None
            mock_c.notes = None
            mock_c.created_at = None
            mock_c.updated_at = None
            instance.get_contact_by_id = AsyncMock(return_value=mock_c)

            json_res = await ContactsAPIController.update_contact(req, res)
            self.assertIsNotNone(json_res)
            self.assertEqual(res.status, 200)


if __name__ == "__main__":
    unittest.main()
