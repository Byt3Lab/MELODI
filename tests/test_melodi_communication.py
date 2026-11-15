import asyncio
import os
import unittest
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

from modules.melodi_communication.models import (
    CommunicationObjectiveModel,
    CommunicationPersonaModel,
    CommunicationThemeModel,
    CommunicationCampaignModel,
    CommunicationContentModel,
    CommunicationContentVariantModel,
    CommunicationValidationModel,
    CommunicationAudienceModel,
    CommunicationAudienceMemberModel,
    CommunicationChannelModel,
    CommunicationBroadcastModel,
    CommunicationInteractionModel,
)
from modules.melodi_communication.services import (
    StrategyService,
    CampaignService,
    ContentService,
    AudienceService,
    ChannelService,
    BroadcastService,
    InteractionService,
    AnalyticsService,
    AiService,
)
from modules.melodi_communication.hooks.filters import CommunicationFilters


class TestMelodiCommunicationModule(unittest.TestCase):

    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

        # Mock de session de base de données
        self.mock_session = MagicMock()
        self.mock_session.flush = AsyncMock()
        self.mock_session.commit = AsyncMock()
        self.mock_session.rollback = AsyncMock()

        # Mock de l'instance de module et de l'event bus
        self.mock_module = MagicMock()
        self.mock_module.execute_filter = AsyncMock(side_effect=lambda name, payload: payload)
        self.mock_app = MagicMock()
        self.mock_app.event_bus.publish = AsyncMock()
        self.mock_module.app = self.mock_app

    def tearDown(self):
        self.loop.close()

    def test_01_strategy_service(self):
        """Test de la gestion stratégique : Objectifs, Personas et Thèmes."""
        async def run_test():
            # 1. Création d'un objectif
            obj = await StrategyService.create_objective(
                session=self.mock_session,
                title="Développer la notoriété 2027",
                category="awareness",
                description="Augmenter la visibilité de l'organisation",
                target_kpi_name="reach",
                target_value=50000.0,
                unit="personnes",
            )
            self.assertIsNotNone(obj.id)
            self.assertEqual(obj.category, "awareness")
            self.assertEqual(obj.title, "Développer la notoriété 2027")

            # 2. Création d'un persona
            persona = await StrategyService.create_persona(
                session=self.mock_session,
                name="Sarah Parent",
                title="Mère active de 2 enfants",
                age_range="35-45",
                preferred_channels=["facebook", "whatsapp"],
            )
            self.assertEqual(persona.name, "Sarah Parent")
            self.assertIn("whatsapp", persona.preferred_channels)

            # 3. Création d'un thème
            theme = await StrategyService.create_theme(
                session=self.mock_session,
                name="Rentrée Scolaire",
                color="#0284c7"
            )
            self.assertEqual(theme.slug, "rentree-scolaire")

        self.loop.run_until_complete(run_test())

    def test_02_campaign_lifecycle_and_deletion_filter(self):
        """Test du cycle de vie des campagnes et du filtre séquentiel transactionnel de suppression."""
        async def run_test():
            # Création campagne
            cmp = await CampaignService.create_campaign(
                session=self.mock_session,
                name="Campagne Inscriptions 2027",
                type="commercial",
                planned_budget=1500000.0,
                currency="XAF",
                selected_channels=["facebook", "whatsapp", "sms"],
                module_instance=self.mock_module,
            )
            self.assertIsNotNone(cmp.id)
            self.assertEqual(cmp.status, "draft")

            # Mock pour get_by_id
            mock_res = MagicMock()
            mock_res.scalar_one_or_none.return_value = cmp
            self.mock_session.execute = AsyncMock(return_value=mock_res)

            # Lancement de la campagne
            await CampaignService.update_campaign(
                session=self.mock_session,
                campaign_id=cmp.id,
                data={"status": "active", "spent_budget": 500000.0},
                module_instance=self.mock_module,
            )
            self.assertEqual(cmp.status, "active")
            self.assertEqual(cmp.budget_usage_percent, 33)

            # Test du filtre séquentiel obligatoire avant suppression
            # Simulation d'un refus (RESTRICT) par un module dépendant
            self.mock_module.execute_filter = AsyncMock(
                return_value={"allowed": False, "reason": "Campagne active avec des diffusions en cours."}
            )
            with self.assertRaises(Exception) as ctx:
                await CampaignService.delete_campaign(self.mock_session, cmp.id, module_instance=self.mock_module)
            self.assertIn("Campagne active", str(ctx.exception))

            # Autorisation de suppression
            self.mock_module.execute_filter = AsyncMock(return_value={"allowed": True})
            del_res = MagicMock()
            del_res.rowcount = 1
            self.mock_session.execute = AsyncMock(return_value=del_res)
            # Re-mock get_by_id
            self.mock_session.execute = AsyncMock(side_effect=[mock_res, del_res])
            deleted = await CampaignService.delete_campaign(self.mock_session, cmp.id, module_instance=self.mock_module)
            self.assertTrue(deleted)

        self.loop.run_until_complete(run_test())

    def test_03_content_and_channel_variants(self):
        """Test du contenu Master et des déclinaisons spécifiques aux canaux."""
        async def run_test():
            # Création contenu
            cnt = await ContentService.create_content(
                session=self.mock_session,
                title="Offre Spéciale Rentrée",
                master_text="Inscrivez vos enfants dès maintenant et bénéficiez de 15% de réduction.",
                category="promotion",
                module_instance=self.mock_module,
            )
            self.assertIsNotNone(cnt.id)
            self.assertEqual(cnt.status, "draft")

            # Mock get_variant
            mock_none = MagicMock()
            mock_none.scalar_one_or_none.return_value = None
            self.mock_session.execute = AsyncMock(return_value=mock_none)

            # Sauvegarde d'une déclinaison SMS
            var_sms = await ContentService.save_or_update_variant(
                session=self.mock_session,
                content_id=cnt.id,
                channel_type="sms",
                variant_text="Inscriptions 2027 : -15% sur les frais jusqu'au 31 août. Réservez vite !",
                channel_specific_params={"sender_id": "MELODI"},
            )
            self.assertEqual(var_sms.channel_type, "sms")
            self.assertLessEqual(var_sms.char_count, 160)

            # Validation workflow
            cnt_mock = MagicMock()
            cnt_mock.scalar_one_or_none.return_value = cnt
            self.mock_session.execute = AsyncMock(return_value=cnt_mock)

            await ContentService.submit_for_review(self.mock_session, cnt.id, user_name="Éditeur", module_instance=self.mock_module)
            self.assertEqual(cnt.status, "pending_review")

            await ContentService.approve_content(self.mock_session, cnt.id, reviewer_name="Directrice", module_instance=self.mock_module)
            self.assertEqual(cnt.status, "approved")

        self.loop.run_until_complete(run_test())

    def test_04_channel_discovery_and_broadcast_dispatch(self):
        """Test de la découverte dynamique des canaux et de l'envoi de diffusion."""
        async def run_test():
            from modules.melodi_communication.repositories.channel_repository import ChannelRepository
            from modules.melodi_communication.repositories.broadcast_repository import BroadcastRepository
            from modules.melodi_communication.repositories.content_repository import ContentRepository

            ch_list = [
                CommunicationChannelModel(id="ch_1", channel_type="whatsapp", name="WhatsApp", module_name="melodi_whatsapp"),
                CommunicationChannelModel(id="ch_2", channel_type="facebook", name="Facebook", module_name="melodi_facebook"),
            ]
            ChannelRepository.get_channel_by_type_and_account = AsyncMock(return_value=None)
            ChannelRepository.save_channel = AsyncMock(side_effect=lambda s, c: c)
            ChannelRepository.list_channels = AsyncMock(return_value=ch_list)

            channels = await ChannelService.discover_and_sync_channels(self.mock_session, module_instance=self.mock_module)
            self.assertGreaterEqual(len(channels), 2)

            # Création d'une diffusion
            broadcast = await BroadcastService.create_broadcast(
                session=self.mock_session,
                content_id="cnt_123",
                channel_type="whatsapp",
            )
            self.assertEqual(broadcast.status, "draft")

            # Mock dispatch
            cnt = CommunicationContentModel(
                id="cnt_123", title="Titre", master_text="Texte", category="announcement"
            )
            BroadcastRepository.get_by_id = AsyncMock(return_value=broadcast)
            ContentRepository.get_content_by_id = AsyncMock(return_value=cnt)
            ContentRepository.get_variant_by_id = AsyncMock(return_value=None)
            ContentRepository.get_variant_by_content_and_channel = AsyncMock(return_value=None)

            self.mock_module.execute_filter = AsyncMock(
                return_value={
                    "success": True,
                    "external_id": "WA-MSG-9988",
                    "success_count": 42,
                    "failure_count": 0,
                }
            )

            dispatched = await BroadcastService.dispatch_broadcast(self.mock_session, broadcast.id, module_instance=self.mock_module)
            self.assertEqual(dispatched.status, "sent")
            self.assertEqual(dispatched.external_broadcast_id, "WA-MSG-9988")
            self.assertEqual(dispatched.success_count, 42)

        self.loop.run_until_complete(run_test())

    def test_05_unified_inbox_and_interactions(self):
        """Test de la boîte de réception unifiée et des réponses."""
        async def run_test():
            msg = await InteractionService.record_interaction(
                session=self.mock_session,
                channel_type="facebook",
                sender_identifier="user_fb_123",
                sender_name="Jean Dupont",
                content_text="Bonjour, proposez-vous des facilités de paiement ?",
                module_instance=self.mock_module,
            )
            self.assertEqual(msg.status, "unread")

            # Envoi d'une réponse
            msg_mock = MagicMock()
            msg_mock.scalar_one_or_none.return_value = msg
            self.mock_session.execute = AsyncMock(return_value=msg_mock)
            self.mock_module.execute_filter = AsyncMock(return_value={"success": True})

            replied = await InteractionService.reply_interaction(
                session=self.mock_session,
                interaction_id=msg.id,
                reply_text="Bonjour Jean, oui nous proposons un paiement en 3 fois sans frais.",
                user_id="user_admin",
                module_instance=self.mock_module,
            )
            self.assertEqual(replied.status, "replied")
            self.assertIn("3 fois", replied.reply_text)

        self.loop.run_until_complete(run_test())

    def test_06_ai_assistant_service(self):
        """Test de l'assistant IA (génération d'idées, adaptation de texte, suggestions)."""
        async def run_test():
            master = "Rejoignez notre séminaire annuel le 15 décembre."
            adapted = await AiService.adapt_content_for_channels(
                master_text=master,
                target_channels=["sms", "whatsapp", "facebook", "instagram", "email"],
                module_instance=self.mock_module,
            )
            self.assertIn("sms", adapted)
            self.assertIn("whatsapp", adapted)
            self.assertIn("email", adapted)
            self.assertLessEqual(len(adapted["sms"]["text"]), 160)

            reply = await AiService.suggest_interaction_reply(
                interaction_text="Quels sont vos horaires ?",
                channel_type="whatsapp",
                sender_name="Alice",
                module_instance=self.mock_module,
            )
            self.assertIn("Alice", reply)

        self.loop.run_until_complete(run_test())

    def test_07_analytics_service(self):
        """Test des agrégations analytiques globales."""
        async def run_test():
            from modules.melodi_communication.repositories.campaign_repository import CampaignRepository
            from modules.melodi_communication.repositories.broadcast_repository import BroadcastRepository
            from modules.melodi_communication.repositories.interaction_repository import InteractionRepository

            CampaignRepository.count_by_status = AsyncMock(return_value={"active": 3, "planned": 2, "draft": 1})
            BroadcastRepository.count_by_status = AsyncMock(return_value={"sent": 15, "scheduled": 4, "failed": 1})
            InteractionRepository.count_by_status = AsyncMock(return_value={"unread": 5, "replied": 10, "resolved": 8})
            BroadcastRepository.aggregate_kpis = AsyncMock(return_value={
                "total_broadcasts": 20,
                "total_recipients": 1500,
                "total_success": 1420,
                "total_failures": 80,
                "delivery_rate": 95,
            })

            # Mock execute for content count, channel count, and budget
            mock_cnt = MagicMock()
            mock_cnt.scalar.return_value = 12
            mock_ch = MagicMock()
            mock_ch.scalar.return_value = 5
            mock_b = MagicMock()
            mock_b.one_or_none.return_value = (5000000.0, 2100000.0)

            self.mock_session.execute = AsyncMock(side_effect=[mock_cnt, mock_ch, mock_b])

            summary = await AnalyticsService.get_dashboard_summary(self.mock_session)
            self.assertEqual(summary["campaigns"]["active"], 3)
            self.assertEqual(summary["broadcasts"]["delivery_rate"], 95)
            self.assertEqual(summary["finance"]["planned_budget"], 5000000.0)
            self.assertEqual(summary["finance"]["spent_budget"], 2100000.0)

        self.loop.run_until_complete(run_test())

    def test_08_i18n_parity(self):
        """Test de parité stricte à 100% entre les fichiers de langues fr et en."""
        fr_path = "modules/melodi_communication/langs/fr/messages.json"
        en_path = "modules/melodi_communication/langs/en/messages.json"
        with open(fr_path, "r", encoding="utf-8") as f:
            fr_data = json.load(f)
        with open(en_path, "r", encoding="utf-8") as f:
            en_data = json.load(f)

        diff = set(fr_data.keys()) ^ set(en_data.keys())
        self.assertEqual(len(diff), 0, f"Différences de clés i18n détectées: {diff}")


if __name__ == "__main__":
    unittest.main()
