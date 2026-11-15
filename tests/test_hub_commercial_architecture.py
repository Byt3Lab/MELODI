import unittest
import asyncio
import json
import uuid
from unittest.mock import MagicMock, AsyncMock
from modules.melodi_hub.models.models import (
    HubModuleModel,
    HubModuleReleaseModel,
    HubOrganizationModel,
    HubOrganizationMemberModel
)
from modules.melodi_hub.services.module_service import HubModuleService
from modules.melodi_hub.services.marketplace_service import HubMarketplaceService
from core.routing import Request, Response


class TestHubCommercialArchitecture(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

        self.mock_app = MagicMock()
        self.mock_app.db = MagicMock()
        self.mock_app.config = MagicMock()
        self.mock_app.config.PATH_DIR_STORAGE_UPLOADS = "/tmp/melodi_uploads"

        self.mock_module = MagicMock()
        self.mock_module.app = self.mock_app
        self.mock_module.name = "melodi_hub"

    def tearDown(self):
        self.loop.close()

    def test_hub_module_model_commercial_fields_and_defaults(self):
        """Vérifie que HubModuleModel intègre tous les champs du modèle commercial indépendant."""
        plans_meta = [
            {"id": "free", "name": "Standard", "price": 0},
            {"id": "pro", "name": "Professionnel", "price": 25000}
        ]
        mod = HubModuleModel(
            module_id="mod-comm-1",
            name="School Management",
            slug="school_management",
            commercial_model="freemium",
            commercial_pricing_url="https://edutech.example.com/pricing",
            commercial_billing_provider="external",
            commercial_metadata=json.dumps(plans_meta),
            commercial_terms="Offre par établissement scolaire",
            documentation_url="https://docs.edutech.example.com",
            support_url="https://edutech.example.com/support",
            price=25000.0,
            is_published=True
        )

        self.assertEqual(mod.commercial_model, "freemium")
        self.assertEqual(mod.commercial_pricing_url, "https://edutech.example.com/pricing")
        self.assertEqual(mod.commercial_billing_provider, "external")
        self.assertIn("Standard", mod.commercial_metadata)
        self.assertEqual(mod.commercial_terms, "Offre par établissement scolaire")
        self.assertEqual(mod.documentation_url, "https://docs.edutech.example.com")
        self.assertEqual(mod.support_url, "https://edutech.example.com/support")

    def test_module_service_to_dict_includes_commercial_metadata(self):
        """Vérifie que HubModuleService.to_dict sérialise fidèlement les métadonnées commerciales."""
        service = HubModuleService(self.mock_app)
        mod = HubModuleModel(
            module_id="mod-test-1",
            name="Facturation Avancée",
            slug="advanced_billing",
            commercial_model="subscription",
            commercial_pricing_url="https://byt3lab.com/billing/pricing",
            commercial_billing_provider="internal",
            commercial_metadata=json.dumps({"currency": "XAF", "cycle": "monthly"}),
            commercial_terms="Abonnement mensuel renouvelable",
            documentation_url="https://docs.byt3lab.com/billing",
            support_url="https://byt3lab.com/support",
            price=15000.0,
            is_published=True
        )

        data = service.to_dict(mod)
        self.assertEqual(data["module_id"], "mod-test-1")
        self.assertEqual(data["commercial_model"], "subscription")
        self.assertEqual(data["commercial_pricing_url"], "https://byt3lab.com/billing/pricing")
        self.assertEqual(data["commercial_billing_provider"], "internal")
        self.assertEqual(data["commercial_terms"], "Abonnement mensuel renouvelable")
        self.assertEqual(data["documentation_url"], "https://docs.byt3lab.com/billing")
        self.assertEqual(data["support_url"], "https://byt3lab.com/support")

    def test_module_service_create_and_update_module_commercial_data(self):
        """Vérifie la persistance et la mise à jour des données commerciales via HubModuleService."""
        async def run():
            service = HubModuleService(self.mock_app)
            mock_session = MagicMock()
            mock_session.flush = AsyncMock()

            # 1. get_module_by_id pour slug unique lors de create -> None
            res_create = MagicMock()
            res_create.scalar_one_or_none.return_value = None

            # 2. get_module_by_id pour update -> renvoie le module créé
            res_update = MagicMock()

            mock_session.execute = AsyncMock(side_effect=[res_create, res_update])

            data_in = {
                "name": "Fleet Management",
                "slug": "fleet_management",
                "price": 50000.0,
                "commercial_model": "one_time",
                "commercial_pricing_url": "https://softcraft.com/fleet/pricing",
                "commercial_billing_provider": "external",
                "commercial_terms": "Paiement unique avec support 1 an",
                "documentation_url": "https://docs.softcraft.com/fleet",
                "support_url": "https://softcraft.com/support"
            }

            mod = await service.create_module(mock_session, data_in)
            self.assertEqual(mod.name, "Fleet Management")
            self.assertEqual(mod.slug, "fleet-management")
            self.assertEqual(mod.commercial_model, "one_time")
            self.assertEqual(mod.commercial_pricing_url, "https://softcraft.com/fleet/pricing")
            self.assertEqual(mod.commercial_billing_provider, "external")
            self.assertEqual(mod.documentation_url, "https://docs.softcraft.com/fleet")

            # Configurer le retour de res_update
            res_update.scalar_one_or_none.return_value = mod

            # Test update_module avec l'ID du module
            updated_mod = await service.update_module(mock_session, mod.module_id, {
                "commercial_model": "freemium",
                "commercial_terms": "Nouvelles conditions 2026"
            })
            self.assertEqual(updated_mod.commercial_model, "freemium")
            self.assertEqual(updated_mod.commercial_terms, "Nouvelles conditions 2026")

        self.loop.run_until_complete(run())

    def test_marketplace_service_submit_module_commercial_model(self):
        """Vérifie la soumission d'un module par un éditeur avec déclaration de son modèle commercial."""
        async def run():
            mp_service = HubMarketplaceService(self.mock_app)
            mock_session = MagicMock()
            mock_session.commit = AsyncMock()

            # 1. Mock session get pour l'organisation
            approved_org = HubOrganizationModel(
                organization_id="org-publisher-1",
                name="EduTech SARL",
                slug="edutech",
                org_type="organization",
                status="approved",
                created_by_user_id="user-pub-1"
            )
            mock_session.get = AsyncMock(return_value=approved_org)

            # 2. Mock session.execute pour vérifier l'appartenance de l'utilisateur à l'organisation
            member = HubOrganizationMemberModel(
                member_id="mem-1",
                organization_id="org-publisher-1",
                user_id="user-pub-1",
                role="owner"
            )
            res_member = MagicMock()
            res_member.scalar_one_or_none.return_value = member

            # 3. Mock session.execute pour vérifier l'unicité du slug
            res_slug = MagicMock()
            res_slug.scalar_one_or_none.return_value = None

            # Enchaînement des retours de session.execute
            mock_session.execute = AsyncMock(side_effect=[res_member, res_slug])

            # Session context manager
            mock_ctx = MagicMock()
            mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
            mock_ctx.__aexit__ = AsyncMock(return_value=None)
            self.mock_app.db.get_session.return_value = mock_ctx

            ok, msg, new_mod = await mp_service.submit_module(
                org_id="org-publisher-1",
                user_id="user-pub-1",
                name="School Management",
                slug="school_management",
                price=30000.0,
                commercial_model="subscription",
                commercial_pricing_url="https://edutech.example.com/tarifs",
                commercial_billing_provider="external",
                commercial_terms="Abonnement annuel 30 000 XAF/école",
                documentation_url="https://docs.edutech.example.com",
                support_url="https://edutech.example.com/support"
            )

            self.assertTrue(ok)
            self.assertIsNotNone(new_mod)
            self.assertEqual(new_mod.commercial_model, "subscription")
            self.assertEqual(new_mod.commercial_pricing_url, "https://edutech.example.com/tarifs")
            self.assertEqual(new_mod.commercial_billing_provider, "external")
            self.assertEqual(new_mod.organization_id, "org-publisher-1")
            self.assertEqual(new_mod.review_status, "pending_review")
            self.assertFalse(new_mod.is_published)

        self.loop.run_until_complete(run())

    def test_marketplace_service_submit_module_non_member_blocked(self):
        """Vérifie qu'un utilisateur non membre ne peut pas soumettre un module pour une organisation."""
        async def run():
            mp_service = HubMarketplaceService(self.mock_app)
            mock_session = MagicMock()

            approved_org = HubOrganizationModel(
                organization_id="org-acme",
                name="Acme Inc",
                status="approved"
            )
            mock_session.get = AsyncMock(return_value=approved_org)

            # Membre non trouvé
            res_non_member = MagicMock()
            res_non_member.scalar_one_or_none.return_value = None
            mock_session.execute = AsyncMock(return_value=res_non_member)

            mock_ctx = MagicMock()
            mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
            mock_ctx.__aexit__ = AsyncMock(return_value=None)
            self.mock_app.db.get_session.return_value = mock_ctx

            ok, msg, mod = await mp_service.submit_module(
                org_id="org-acme",
                user_id="hacker-999",
                name="Trojan Module",
                slug="trojan_module"
            )

            self.assertFalse(ok)
            self.assertIn("pas membre", msg)
            self.assertIsNone(mod)

        self.loop.run_until_complete(run())


if __name__ == "__main__":
    unittest.main()
