import unittest
from pathlib import Path
from modules.autodidakt_plateforme.module import AutodidaktPlateformeModule
from modules.autodidakt_plateforme.services.prototype_data_service import PrototypeDataService


class TestAutodidaktPlateforme(unittest.TestCase):
    def test_module_structure_and_i18n(self):
        root = Path("modules/autodidakt_plateforme")
        self.assertTrue((root / "infos.json").is_file())
        self.assertTrue((root / "langs/fr/messages.json").is_file())
        self.assertTrue((root / "langs/en/messages.json").is_file())
        self.assertTrue((root / "static/img/logo-emblem.svg").is_file())
        self.assertTrue((root / "static/img/logo-horizontal.svg").is_file())
        self.assertTrue((root / "static/scss/public.css").is_file())
        self.assertTrue((root / "static/spa/member/app.js").is_file())
        self.assertTrue((root / "static/spa/admin/app.js").is_file())

    def test_permissions_and_roles(self):
        mod = AutodidaktPlateformeModule()
        perms = mod._get_permissions()
        roles = mod._get_roles()
        self.assertGreaterEqual(len(perms), 8)
        self.assertEqual(len(roles), 2)

    def test_prototype_data_and_workflows(self):
        overview = PrototypeDataService.get_public_overview()
        self.assertEqual(len(overview["categories"]), 7)
        self.assertGreaterEqual(len(overview["courses"]), 6)
        self.assertGreaterEqual(len(overview["club_profiles"]), 4)

        # Soumission projet -> en attente de modération
        prj = PrototypeDataService.submit_project({
            "title": "Projet Test Unitaire",
            "company_name": "Test SAS",
            "sector": "Technologie",
            "summary": "Test de workflow de modération",
        })
        self.assertEqual(prj["status"], "pending")

        # Validation admin -> approved
        moderated = PrototypeDataService.moderate_project(prj["id"], "approved")
        self.assertEqual(moderated["status"], "approved")

        # Candidature Club
        app_item = PrototypeDataService.submit_club_application({
            "full_name": "Test Candidat",
            "email": "test@autodidakt.cm",
            "profile_type": "Investisseur",
            "motivation": "Networking",
        })
        self.assertEqual(app_item["status"], "pending")


if __name__ == "__main__":
    unittest.main()
