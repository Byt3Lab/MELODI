import unittest
import asyncio
from unittest.mock import MagicMock, AsyncMock
from modules.melodi_hub.models.models import (
    HubOrganizationModel,
    HubOrganizationMemberModel,
    HubModuleModel
)
from modules.melodi_hub.services.marketplace_service import HubMarketplaceService
from modules.melodi_hub.controllers.web import HubWebController


class TestHubMarketplaceAndI18n(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def test_marketplace_models_and_defaults(self):
        # 1. HubOrganizationModel
        org = HubOrganizationModel(
            organization_id="org-acme-1",
            name="Acme Studio",
            slug="acme-studio",
            org_type="organization",
            email="contact@acme.com",
            website="https://acme.com",
            description="Leading ERP modules publisher",
            status="pending",
            created_by_user_id="user-123",
            max_members=10
        )
        self.assertEqual(org.name, "Acme Studio")
        self.assertEqual(org.slug, "acme-studio")
        self.assertEqual(org.org_type, "organization")
        self.assertEqual(org.status, "pending")
        self.assertEqual(org.max_members, 10)

        # 2. HubOrganizationMemberModel
        member = HubOrganizationMemberModel(
            member_id="mem-1",
            organization_id="org-acme-1",
            user_id="user-123",
            username="john_doe",
            role="owner"
        )
        self.assertEqual(member.organization_id, "org-acme-1")
        self.assertEqual(member.role, "owner")

        # 3. HubModuleModel with marketplace fields
        mod = HubModuleModel(
            module_id="mod-inventory-1",
            name="Smart Inventory",
            slug="smart_inventory",
            organization_id="org-acme-1",
            review_status="pending_review",
            author_type="organization",
            submitted_by_user_id="user-123",
            is_published=False,
            price=25000.0
        )
        self.assertEqual(mod.organization_id, "org-acme-1")
        self.assertEqual(mod.review_status, "pending_review")
        self.assertFalse(mod.is_published)
        self.assertEqual(float(mod.price), 25000.0)

    def test_seo_root_redirect_default_fr(self):
        async def run_test():
            mock_request = MagicMock()
            mock_request.get_session.return_value = None  # No session set -> defaults to 'fr'

            mock_response = MagicMock()
            mock_response.redirect.side_effect = lambda url: {"redirect": url}

            res = await HubWebController.root_redirect(mock_request, mock_response)
            self.assertEqual(res, {"redirect": "/lg-fr/"})

        self.loop.run_until_complete(run_test())

    def test_seo_root_redirect_with_en_session(self):
        async def run_test():
            mock_request = MagicMock()
            mock_request.get_session.return_value = "en"  # Active English session

            mock_response = MagicMock()
            mock_response.redirect.side_effect = lambda url: {"redirect": url}

            res = await HubWebController.root_redirect(mock_request, mock_response)
            self.assertEqual(res, {"redirect": "/lg-en/"})

        self.loop.run_until_complete(run_test())

    def test_marketplace_service_max_members_limit(self):
        async def run_test():
            app = MagicMock()
            db_session = MagicMock()
            db_session.commit = AsyncMock()
            app.db.get_session.return_value.__aenter__.return_value = db_session

            service = HubMarketplaceService(app)

            # 1. Org found via session.get (async in sqlalchemy 2 async session)
            fake_org = HubOrganizationModel(organization_id="org-1", max_members=10)
            db_session.get = AsyncMock(return_value=fake_org)

            # 2. Requester permission check: owner found
            mock_res_perm = MagicMock()
            mock_res_perm.scalar_one_or_none.return_value = HubOrganizationMemberModel(
                member_id="mem-owner", organization_id="org-1", user_id="user-owner", role="owner"
            )

            # 3. Count query: 10 existing members
            mock_res_cnt = MagicMock()
            mock_res_cnt.scalar.return_value = 10

            db_session.execute = AsyncMock(side_effect=[mock_res_perm, mock_res_cnt])

            # Trying to add an 11th member must return (False, error_msg)
            ok, msg = await service.add_member(
                org_id="org-1",
                requesting_user_id="user-owner",
                target_user_id="user-11",
                username="user_11",
                role="member"
            )
            self.assertFalse(ok)
            self.assertIn("10 personnes", msg)

        self.loop.run_until_complete(run_test())

    def test_marketplace_service_submit_module_requires_approved_org(self):
        async def run_test():
            app = MagicMock()
            db_session = MagicMock()
            db_session.commit = AsyncMock()
            app.db.get_session.return_value.__aenter__.return_value = db_session

            service = HubMarketplaceService(app)

            # Org is pending (not approved yet)
            fake_org = HubOrganizationModel(
                organization_id="org-pending",
                name="Pending Org",
                slug="pending-org",
                status="pending",
                max_members=10
            )
            db_session.get = AsyncMock(return_value=fake_org)

            # Submitting module on unapproved org must fail
            ok, msg, mod = await service.submit_module(
                org_id="org-pending",
                user_id="user-1",
                name="Test Module",
                slug="test_module"
            )
            self.assertFalse(ok)
            self.assertIsNone(mod)
            self.assertIn("approuvée par l'administration", msg)

        self.loop.run_until_complete(run_test())

    def test_marketplace_service_admin_review_org_and_module(self):
        async def run_test():
            app = MagicMock()
            db_session = MagicMock()
            db_session.commit = AsyncMock()
            app.db.get_session.return_value.__aenter__.return_value = db_session

            service = HubMarketplaceService(app)

            # 1. Review Organization (Approve)
            fake_org = HubOrganizationModel(
                organization_id="org-1",
                name="My Org",
                status="pending"
            )
            db_session.get = AsyncMock(return_value=fake_org)

            ok_org, msg_org = await service.admin_review_organization("org-1", "approve")
            self.assertTrue(ok_org)
            self.assertEqual(fake_org.status, "approved")
            self.assertIsNone(fake_org.rejection_reason)

            # 2. Review Module (Approve -> is_published=True)
            fake_mod = HubModuleModel(
                module_id="mod-1",
                name="My Module",
                review_status="pending_review",
                is_published=False
            )
            db_session.get = AsyncMock(return_value=fake_mod)

            ok_mod, msg_mod = await service.admin_review_module("mod-1", "approve")
            self.assertTrue(ok_mod)
            self.assertEqual(fake_mod.review_status, "approved")
            self.assertTrue(fake_mod.is_published)

            # 3. Review Module (Reject -> is_published=False with reason)
            ok_rej, msg_rej = await service.admin_review_module("mod-1", "reject", rejection_reason="Insecure dependencies")
            self.assertTrue(ok_rej)
            self.assertEqual(fake_mod.review_status, "rejected")
            self.assertFalse(fake_mod.is_published)
            self.assertEqual(fake_mod.rejection_reason, "Insecure dependencies")

        self.loop.run_until_complete(run_test())


if __name__ == "__main__":
    unittest.main()
