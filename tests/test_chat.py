import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from modules.melodi_chat.module import MelodiChatModule
from modules.melodi_chat.models.chat_model import ChatConversationModel, ChatMessageModel
from modules.melodi_chat.services.chat_service import ChatService
from modules.melodi_chat.services.chat_server_client import ChatServerClient
from modules.melodi_chat.controllers.settings import ChatSettingsController
from modules.melodi_chat.config import get_chat_settings, save_chat_settings


class TestMelodiChat(unittest.TestCase):
    """Tests unitaires pour le module WhatsApp Chat et sa délégation à melodi_chat_server (Port 7070)."""

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_01_module_declaration(self):
        mod = MelodiChatModule(name="melodi_chat", router_name="melodi_chat_router")
        mod.dirname = "melodi_chat"
        self.assertEqual(mod.name, "melodi_chat")
        perms = mod._get_permissions()
        self.assertTrue(any("chat:read" in p.id for p in perms))
        self.assertTrue(any("chat:write" in p.id for p in perms))
        self.assertTrue(any("chat:admin" in p.id for p in perms))

    def test_02_model_serialization(self):
        conv = ChatConversationModel(
            id=1,
            code="test_channel",
            title="Salon Test",
            type="channel",
            description="Salon de test unitaire",
            last_message_text="Hello world"
        )
        d = conv.to_dict()
        self.assertEqual(d["id"], 1)
        self.assertEqual(d["code"], "test_channel")
        self.assertEqual(d["title"], "Salon Test")
        self.assertEqual(d["last_message_text"], "Hello world")

        msg = ChatMessageModel(
            id=42,
            conversation_id=1,
            sender_id=7,
            sender_name="Mamadou",
            message="Message de test",
            status="read"
        )
        md = msg.to_dict()
        self.assertEqual(md["id"], 42)
        self.assertEqual(md["sender_name"], "Mamadou")
        self.assertEqual(md["message"], "Message de test")
        self.assertEqual(md["status"], "read")

    def test_03_chat_service_delegates_to_chat_server(self):
        fake_msg = {
            "id": 101,
            "conversation_id": 1,
            "sender_id": "1",
            "sender_name": "Alice",
            "message": "Hello from 7070!"
        }
        with patch.object(ChatServerClient, "send_message", AsyncMock(return_value=fake_msg)):
            result = self.loop.run_until_complete(
                ChatService.send_message(
                    conversation_id=1,
                    sender_id="1",
                    sender_name="Alice",
                    text="Hello from 7070!"
                )
            )
            self.assertEqual(result["id"], 101)
            self.assertEqual(result["message"], "Hello from 7070!")

    def test_04_chat_service_get_conversations(self):
        fake_convs = [
            {"id": 1, "code": "general", "title": "Équipe Générale", "type": "channel"},
            {"id": 2, "code": "direct_1_2", "title": "Bob", "type": "direct"}
        ]
        with patch.object(ChatServerClient, "get_conversations", AsyncMock(return_value=fake_convs)):
            res = self.loop.run_until_complete(ChatService.get_conversations(current_user_id="1"))
            self.assertEqual(len(res), 2)
            self.assertEqual(res[0]["code"], "general")

    def test_05_chat_settings_save_and_read(self):
        updated = save_chat_settings({
            "server_url": "http://127.0.0.1:7070",
            "scale_mode": "scalable",
            "redis_port": 6390
        })
        self.assertEqual(updated["server_url"], "http://127.0.0.1:7070")
        self.assertEqual(updated["scale_mode"], "scalable")
        self.assertEqual(updated["redis_port"], 6390)

        read = get_chat_settings()
        self.assertEqual(read["server_url"], "http://127.0.0.1:7070")
        self.assertEqual(read["scale_mode"], "scalable")

    def test_06_delete_operations(self):
        with patch.object(ChatServerClient, "delete_message", AsyncMock(return_value=True)):
            ok = self.loop.run_until_complete(ChatService.delete_message(message_id=42))
            self.assertTrue(ok)

        with patch.object(ChatServerClient, "delete_conversation", AsyncMock(return_value=True)):
            ok = self.loop.run_until_complete(ChatService.delete_conversation(conv_id=5))
            self.assertTrue(ok)
