import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from core.module.module_manager import ModuleManager
from core.routing import Request, Response
from modules.melodi_notifications.config import NotificationConfig, NotificationTables
from modules.melodi_notifications.controllers.api.notification_api import NotificationAPIController
from modules.melodi_notifications.controllers.web.notification_web import NotificationWebController
from modules.melodi_notifications.module import MelodiNotificationsModule
from modules.melodi_notifications.services.notification_service import NotificationService


class TestMelodiNotificationsModule(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.app = MagicMock()
        self.app.db = MagicMock()
        self.app.db.create_all = AsyncMock()
        self.app.server = MagicMock()
        self.app.server.app = MagicMock()
        self.app.server.app.debug = False
        self.app.websocket_service = AsyncMock()
        self.app.websocket_service.publish = AsyncMock()

        self.module = MagicMock()
        self.module.app = self.app

    def test_01_module_naming_and_table_prefix(self):
        """Vérifie la conformité du nommage et le préfixage dynamique des tables."""
        mm = ModuleManager.__new__(ModuleManager)
        self.assertTrue(mm.is_valid_module_name("melodi_notifications"))
        self.assertTrue(NotificationTables.NOTIFICATIONS.endswith("notifications"))

    async def test_02_module_load_registrations(self):
        """Vérifie l'enregistrement des routes, actions, widget statusbar et intégration base."""
        mod = MelodiNotificationsModule()
        mod.app = self.app
        mod.api_router = MagicMock()
        mod.api_admin_router = MagicMock()
        mod.admin_router = MagicMock()
        mod.add_action = MagicMock()
        mod.add_filter = MagicMock()
        mod.integration_with_module = AsyncMock()
        mod.register_statusbar_item = MagicMock()
        mod.render_widget_template = MagicMock(return_value="<div>bell</div>")
        mod.register_navigation = MagicMock()

        await mod.load()

        self.assertIsNotNone(mod.notification_service)
        self.assertGreaterEqual(mod.api_router.add_route.call_count, 7)
        mod.admin_router.add_route.assert_called_once()
        action_names = [call.args[0] for call in mod.add_action.call_args_list]
        self.assertIn("notify", action_names)
        self.assertIn("notify_many", action_names)
        self.assertIn("mark_read", action_names)
        mod.integration_with_module.assert_awaited_once()
        mod.register_statusbar_item.assert_called_once()
        mod.register_navigation.assert_called_once()

    async def test_03_service_notify_validation_and_ws_push(self):
        """Vérifie la validation, la normalisation et la diffusion WebSocket best-effort."""
        service = NotificationService(self.module)
        service.repo = MagicMock()
        fake_notif = MagicMock()
        fake_notif.to_dict.return_value = {
            "id": "n1",
            "user_id": "u42",
            "title": "Facture payée",
            "message": "INV-001 réglée",
            "severity": "info",
            "is_read": False,
        }
        service.repo.create = AsyncMock(return_value=fake_notif)
        service.repo.count_unread = AsyncMock(return_value=3)

        bad = await service.notify({"user_id": "u42", "title": "", "message": "x"})
        self.assertFalse(bad["success"])

        ok = await service.notify({
            "user_id": "u42",
            "title": "Facture payée",
            "message": "INV-001 réglée",
            "severity": "unknown_sev",
            "source_module": "melodi_invoicing",
        })
        self.assertTrue(ok["success"])
        self.assertEqual(ok["unread_count"], 3)
        created_arg = service.repo.create.call_args.args[0]
        self.assertEqual(created_arg["severity"], NotificationConfig.DEFAULT_SEVERITY)
        self.app.websocket_service.publish.assert_awaited_once()

    async def test_04_service_user_before_delete_virtual_fk(self):
        """Vérifie la cascade transactionnelle VirtualFK lors de la suppression d'un utilisateur."""
        service = NotificationService(self.module)
        service.repo = MagicMock()
        service.repo.delete_by_user_id = AsyncMock(return_value=5)
        fake_session = MagicMock()

        payload = {"entity_id": "u42", "session": fake_session}
        res = await service.handle_user_before_delete(payload)
        self.assertIs(res, payload)
        service.repo.delete_by_user_id.assert_awaited_once_with("u42", session=fake_session)

    async def test_05_api_controller_endpoints(self):
        """Vérifie les endpoints REST /unread-count, /, /send, /read, /read-all, /archive, DELETE."""
        service = MagicMock()
        service.get_unread_count = AsyncMock(return_value=2)
        service.list_notifications = AsyncMock(return_value={"items": [{"id": "n1"}], "total": 1, "unread_count": 1})
        service.notify = AsyncMock(return_value={"success": True, "notification": {"id": "n2"}, "unread_count": 3})
        service.mark_read = AsyncMock(return_value={"success": True, "notification": {"id": "n1", "is_read": True}, "unread_count": 1})
        service.mark_all_read = AsyncMock(return_value={"success": True, "updated_count": 2, "unread_count": 0})
        service.archive = AsyncMock(return_value={"success": True, "notification": {"id": "n1", "is_archived": True}, "unread_count": 1})
        service.delete_notification = AsyncMock(return_value={"success": True, "unread_count": 1})

        self.module.notification_service = service

        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.user = MagicMock(id="u42", is_superuser=True, permissions=["melodi_notifications.notifications:read", "melodi_notifications.notifications:write"])
        req.args = {"status": "unread", "limit": "10", "offset": "0"}
        req.get_json = AsyncMock(return_value={"title": "Test", "message": "Hello"})

        res = MagicMock(spec=Response)
        res.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))

        # unread_count
        data, status = await NotificationAPIController.unread_count(req, res)
        self.assertEqual(status, 200)
        self.assertEqual(data["unread_count"], 2)

        # list_notifications
        data, status = await NotificationAPIController.list_notifications(req, res)
        self.assertEqual(status, 200)
        self.assertEqual(data["total"], 1)

        # send_notification
        data, status = await NotificationAPIController.send_notification(req, res)
        self.assertEqual(status, 201)
        self.assertTrue(data["success"])

        # mark_read
        data, status = await NotificationAPIController.mark_read(req, res, notif_id="n1")
        self.assertEqual(status, 200)
        self.assertTrue(data["notification"]["is_read"])

        # mark_all_read
        data, status = await NotificationAPIController.mark_all_read(req, res)
        self.assertEqual(status, 200)
        self.assertEqual(data["unread_count"], 0)

        # archive
        data, status = await NotificationAPIController.archive(req, res, notif_id="n1")
        self.assertEqual(status, 200)
        self.assertTrue(data["notification"]["is_archived"])

        # delete
        data, status = await NotificationAPIController.delete_notification(req, res, notif_id="n1")
        self.assertEqual(status, 200)
        self.assertTrue(data["success"])

    async def test_06_web_controller_serves_spa_shell(self):
        """Vérifie que NotificationWebController.index sert la coquille SPA sans requête SQL."""
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.user = MagicMock(id="u42", is_superuser=True, permissions=["melodi_notifications.notifications:read"])

        res = MagicMock(spec=Response)
        res.render_page = AsyncMock(return_value="rendered_spa")

        with patch("modules.melodi_notifications.controllers.web.notification_web.admin_layout", return_value=MagicMock()):
            out = await NotificationWebController.index(req, res)

        self.assertEqual(out, "rendered_spa")
        res.render_page.assert_awaited_once()
        self.app.db.assert_not_called()


if __name__ == "__main__":
    unittest.main()
