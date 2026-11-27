"""
tests/test_filter_components_e2e.py
====================================
Suite de tests E2E exhaustive et opaque-box pour la modernisation des composants
de filtre réactifs du module 'base' de MELODI (Tiers 1 à 4 + Compatibilité).

Couverture :
- Tier 1 : Tests fonctionnels Happy Path (5 tests x 10 fonctionnalités = 50 tests)
- Tier 2 : Valeurs limites, gestion d'erreurs et robustesse (5 tests x 10 fonctionnalités = 50 tests)
- Tier 3 : Tests de combinaisons pairwise inter-filtres (10 tests)
- Tier 4 : Scénarios applicatifs métier réels (5 scénarios)
- Compatibilité Jinja2, PageBuilder Component Registry & Compilation TypeScript (5 tests)

Total : 120 tests indépendants et reproductibles.
"""

import unittest
import asyncio
import json
import os
import subprocess
from unittest.mock import MagicMock, AsyncMock, patch

from quart import Quart
from core.routing import Request, Response
from modules.melodi_branches.controllers.api import BranchesAPIController
from base.controllers.api.settings import SettingsAPIController
from base.controllers.api.languages import LanguagesAPIController
from modules.melodi_geo.controllers.api import GeoAPIController
from base.controllers.api.users import UsersAPIController
from modules.melodi_contacts.controllers.api import ContactsAPIController
from base.controllers.api.entity_filters import BaseEntitiesAPIController
from modules.melodi_media.controllers.api import MediaAPIController


# ─────────────────────────────────────────────────────────────────────────────
# Helper pour extraire les données et le statut d'une réponse Quart / MELODI
# ─────────────────────────────────────────────────────────────────────────────

async def extract_response_data(controller_res, response_obj):
    """
    Extrait de façon agnostique (status_code, json_dict) d'un retour de contrôleur
    prenant en charge les réponses Quart jsonify, les chaînes JSON et les tuples.
    """
    if isinstance(controller_res, tuple):
        data, status = controller_res
        if hasattr(data, "get_json"):
            json_body = await data.get_json()
        elif isinstance(data, (dict, list)):
            json_body = data
        elif isinstance(data, str):
            json_body = json.loads(data)
        else:
            json_body = data
        return status, json_body

    status = getattr(response_obj, "status", 200)
    if hasattr(controller_res, "get_json"):
        json_body = await controller_res.get_json()
        status_code = getattr(controller_res, "status_code", status)
        return (status_code if status == 200 else status), json_body
    elif isinstance(controller_res, str):
        try:
            return status, json.loads(controller_res)
        except Exception:
            return status, controller_res
    elif isinstance(controller_res, (dict, list)):
        return status, controller_res
    return status, controller_res


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures Communes pour Mocks d'Entités
# ─────────────────────────────────────────────────────────────────────────────

def create_mock_branch(branch_id="b-1", name="Siège Paris", code="HQ-PARIS",
                       country="France", currency_code="EUR", is_active=True,
                       cat_slug="hq"):
    b = MagicMock()
    b.branch_id = branch_id
    b.name = name
    b.code = code
    b.description = f"Agence {name}"
    b.parent_branch_id = None
    b.manager_contact_id = "c-1"
    b.email = f"{code.lower()}@melodi.local"
    b.phone = "+33100000000"
    b.country = country
    b.state = "Île-de-France"
    b.city = "Paris"
    b.city_id = 1
    b.zone_id = 1
    b.zip_code = "75001"
    b.street = "1 rue de la Paix"
    b.street2 = None
    b.currency_code = currency_code
    b.timezone = "Europe/Paris"
    b.is_active = is_active
    b.created_at = None
    b.updated_at = None

    cat = MagicMock()
    cat.slug = cat_slug
    cat.name = "Siège"
    b.categories = [cat]
    return b


def create_mock_user(user_id="usr-1", username="admin", email="admin@melodi.local",
                     is_active=True, is_sudo=True, is_person=True):
    u = MagicMock()
    u.user_id = user_id
    u.username = username
    u.email = email
    u.first_name = "System"
    u.last_name = "Admin"
    u.is_active = is_active
    u.is_sudo = is_sudo
    u.is_person = is_person
    u.contact = None
    u.contact_id = None
    u.created_at = None
    return u


def create_mock_contact(contact_id="c-1", name="Alice Martin", email="alice@test.com",
                        is_person=True, contact_type="person", roles=None):
    c = MagicMock()
    c.contact_id = contact_id
    c.id = contact_id
    c.name = name
    c.first_name = name.split()[0] if " " in name else name
    c.last_name = name.split()[1] if " " in name else ""
    c.company_name = None if is_person else name
    c.is_person = is_person
    c.type = contact_type
    c.email = email
    c.phone = "+33600000000"
    c.website = None
    c.roles_list = roles or ["client"]
    c.categories = []
    c.companies = []
    c.street_address = "10 rue de la République"
    c.country_id = "FRA"
    c.region_id = "IDF"
    c.city_id = "PARIS"
    c.notes = "Note de test"
    c.user = None
    c.created_at = None
    c.updated_at = None
    c.addresses = []
    c.channels = []
    c.employees = []
    return c


# =============================================================================
# TIER 1 : Tests Fonctionnels Happy Path (Features 1 à 10)
# =============================================================================

class TestTier1FunctionalHappyPath(unittest.IsolatedAsyncioTestCase):
    """
    Tier 1 : Vérification des flux nominaux (Happy Path) pour chacun des 10 filtres.
    Exigence : ≥5 tests par fonctionnalité (50 tests minimum).
    """

    async def asyncSetUp(self):
        self.quart_app = Quart("test_tier1")
        self.app = MagicMock()
        self.app.cache = MagicMock()
        self.app.cache.get = MagicMock(return_value={})
        self.app.event_bus = MagicMock()
        self.app.event_bus.publish = AsyncMock()

        self.module = MagicMock()
        self.module.app = self.app
        self.module.name = "base"
        self.module.execute_filter = AsyncMock(return_value={"allowed": True})

        self.app.module_manager = MagicMock()
        self.app.module_manager.modules = {"base": self.module}
        self.app.module_manager.get_module = MagicMock(return_value=self.module)

    def _create_request(self, query=None, params=None, json_body=None, session_user=None):
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.query = query or {}
        req.params = params or {}
        req.json = json_body or {}
        req.get_json = MagicMock(return_value=req.json)
        req.form = {}
        req.files = {}
        req.headers = {}
        req.type_request = "api"
        req.data_context = {}
        user = session_user or {"username": "admin", "is_sudo": True, "user_id": "usr-sudo"}
        req.get_session = MagicMock(side_effect=lambda k: user if k in ("user_payload", "user") else None)
        return req

    # ── Feature 1: Branches / Agencies ───────────────────────────────────────

    async def test_01_f1_branches_get_all(self):
        """F1.1: GET /api/base/branches renvoie la liste complète des agences."""
        b1 = create_mock_branch("b-1", "Agence Paris", "PARIS")
        b2 = create_mock_branch("b-2", "Agence Lyon", "LYON")

        req = self._create_request()
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo, \
             patch("modules.melodi_branches.controllers.api.SettingRepository") as MockSetting:
            MockRepo.return_value.get_all_branches = AsyncMock(return_value=[b1, b2])
            MockSetting.return_value.get_setting = AsyncMock(return_value="b-1")

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req, res)
                status, body = await extract_response_data(c_res, res)

            self.assertEqual(status, 200)
            self.assertTrue(body["success"])
            self.assertEqual(len(body["data"]), 2)
            self.assertEqual(body["data"][0]["branch_id"], "b-1")
            self.assertEqual(body["data"][1]["branch_id"], "b-2")

    async def test_02_f1_branches_search_filter(self):
        """F1.2: GET /api/base/branches?search=Lyon applique le filtre de recherche."""
        b2 = create_mock_branch("b-2", "Agence Lyon", "LYON")

        req = self._create_request(query={"search": "Lyon"})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo, \
             patch("modules.melodi_branches.controllers.api.SettingRepository") as MockSetting:
            MockRepo.return_value.get_all_branches = AsyncMock(return_value=[b2])
            MockSetting.return_value.get_setting = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req, res)
                status, body = await extract_response_data(c_res, res)

            MockRepo.return_value.get_all_branches.assert_called_once_with(filters={"search": "Lyon"})
            self.assertEqual(status, 200)
            self.assertEqual(len(body["data"]), 1)
            self.assertEqual(body["data"][0]["name"], "Agence Lyon")

    async def test_03_f1_branches_type_filter(self):
        """F1.3: GET /api/base/branches?type=hq filtre les succursales par catégorie."""
        b1 = create_mock_branch("b-1", "Siège Social", "HQ", cat_slug="hq")

        req = self._create_request(query={"type": "hq"})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo, \
             patch("modules.melodi_branches.controllers.api.SettingRepository") as MockSetting:
            MockRepo.return_value.get_all_branches = AsyncMock(return_value=[b1])
            MockSetting.return_value.get_setting = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req, res)
                status, body = await extract_response_data(c_res, res)

            MockRepo.return_value.get_all_branches.assert_called_once_with(filters={"type": "hq"})
            self.assertEqual(status, 200)
            self.assertEqual(body["data"][0]["types_list"], ["hq"])

    async def test_04_f1_branches_simple_format(self):
        """F1.4: GET /api/base/branches?simple=1 renvoie la structure allégée id/name/code."""
        b1 = create_mock_branch("b-1", "Agence Paris", "PARIS")

        req = self._create_request(query={"simple": "1"})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo:
            MockRepo.return_value.get_all_branches = AsyncMock(return_value=[b1])

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req, res)
                status, body = await extract_response_data(c_res, res)

            self.assertEqual(status, 200)
            self.assertTrue(body["success"])
            self.assertEqual(body["data"][0]["branch_id"], "b-1")
            self.assertEqual(body["data"][0]["name"], "Agence Paris")
            self.assertEqual(body["data"][0]["code"], "PARIS")

    async def test_05_f1_branches_types_endpoint(self):
        """F1.5: GET /api/base/branches/types renvoie les types de succursales disponibles."""
        t1 = MagicMock()
        t1.slug = "hq"
        t1.name = "Siège Social"
        t1.description = "Bureau principal"
        self.app.get_branch_types = MagicMock(return_value=[t1])

        req = self._create_request()
        res = Response()

        async with self.quart_app.app_context():
            c_res = await BranchesAPIController.get_types(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["slug"], "hq")

    # ── Feature 2: Currency (Devise) Filter ──────────────────────────────────

    async def test_06_f2_currencies_get_all(self):
        """F2.1: GET /api/base/settings/currencies renvoie la liste des devises."""
        c1 = MagicMock()
        c1.code = "EUR"
        c1.name = "Euro"
        c1.symbol = "€"
        c1.is_active = True
        c1.rate = 1.0

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [c1]
        session.execute = AsyncMock(return_value=res_mock)

        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.settings.SettingRepository") as MockSetting:
            MockSetting.return_value.get_setting = AsyncMock(return_value="EUR")

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_currencies(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["code"], "EUR")

    async def test_07_f2_currencies_default_currency(self):
        """F2.2: GET /api/base/settings/currencies résout correctement default_currency et is_default."""
        c1 = MagicMock(code="USD", name="Dollar US", symbol="$", is_active=True, rate=1.08)
        c2 = MagicMock(code="XAF", name="Franc CFA", symbol="FCFA", is_active=True, rate=655.957)

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [c1, c2]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.settings.SettingRepository") as MockSetting:
            MockSetting.return_value.get_setting = AsyncMock(return_value="XAF")

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_currencies(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["default_currency"], "XAF")
        xaf_item = next(item for item in body["data"] if item["code"] == "XAF")
        usd_item = next(item for item in body["data"] if item["code"] == "USD")
        self.assertTrue(xaf_item["is_default"])
        self.assertFalse(usd_item["is_default"])

    async def test_08_f2_currencies_rates_endpoint(self):
        """F2.3: GET /api/base/settings/currencies/rates renvoie les taux de change."""
        rate_mock = MagicMock()
        rate_mock.to_dict.return_value = {"from_currency": "USD", "to_currency": "EUR", "rate": 0.92}

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [rate_mock]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        async with self.quart_app.app_context():
            c_res = await SettingsAPIController.get_exchange_rates(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["from_currency"], "USD")

    async def test_09_f2_currencies_schema_validation(self):
        """F2.4: Le schéma REST d'une devise contient code, name, symbol, is_active, rate."""
        c = MagicMock(code="GBP", name="Livre Sterling", symbol="£", is_active=True, rate=0.86)
        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [c]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.settings.SettingRepository") as MockSetting:
            MockSetting.return_value.get_setting = AsyncMock(return_value="EUR")

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_currencies(req, res)
                status, body = await extract_response_data(c_res, res)

        curr = body["data"][0]
        for key in ("code", "name", "symbol", "is_active", "is_default", "rate"):
            self.assertIn(key, curr)

    async def test_10_f2_currencies_active_status_filter(self):
        """F2.5: Le flag is_active est un booléen et correctement propagé dans le payload."""
        c_active = MagicMock(code="CAD", name="Dollar Canadien", symbol="$", is_active=True, rate=1.45)
        c_inactive = MagicMock(code="OLD", name="Ancienne Devise", symbol="O", is_active=False, rate=1.0)

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [c_active, c_inactive]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.settings.SettingRepository") as MockSetting:
            MockSetting.return_value.get_setting = AsyncMock(return_value="CAD")

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_currencies(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertTrue(body["data"][0]["is_active"])
        self.assertFalse(body["data"][1]["is_active"])

    # ── Feature 3: Language (Langue) Filter ──────────────────────────────────

    async def test_11_f3_languages_get_languages(self):
        """F3.1: GET /api/base/languages renvoie la liste des langues disponibles."""
        mock_langs = [
            {"code": "fr", "name": "Français", "flag": "🇫🇷", "is_active": True},
            {"code": "en", "name": "English", "flag": "🇬🇧", "is_active": True}
        ]

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.languages.LanguageService") as MockLangService:
            MockLangService.return_value.get_available_languages_list.return_value = mock_langs

            async with self.quart_app.app_context():
                c_res = await LanguagesAPIController.get_languages_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]["languages"]), 2)
        self.assertEqual(body["data"]["languages"][0]["code"], "fr")

    async def test_12_f3_languages_current_lang_resolution(self):
        """F3.2: Résolution de la langue active via query param ?lang=en."""
        req = self._create_request(query={"lang": "en"})
        res = Response()

        with patch("base.controllers.api.languages.LanguageService") as MockLangService:
            MockLangService.return_value.get_available_languages_list.return_value = []

            async with self.quart_app.app_context():
                c_res = await LanguagesAPIController.get_languages_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"]["current_lang"], "en")

    async def test_13_f3_languages_list_by_modules(self):
        """F3.3: GET /api/base/languages (admin) liste les langues installées par module."""
        modules_data = {
            "base": [{"code": "fr", "name": "Français"}, {"code": "en", "name": "English"}]
        }

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.languages.LanguageService") as MockLangService:
            MockLangService.return_value.get_installed_languages_by_module.return_value = modules_data

            async with self.quart_app.app_context():
                c_res = await LanguagesAPIController.list_languages_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertIn("modules", body)
        self.assertIn("base", body["modules"])

    async def test_14_f3_languages_translations_endpoint(self):
        """F3.4: GET /api/base/languages/translations renvoie le dictionnaire de traduction."""
        trans_mock = {"welcome": "Bienvenue", "save": "Enregistrer"}

        req = self._create_request(query={"lang": "fr", "module": "base"})
        res = Response()

        with patch("base.controllers.api.languages.LanguageService") as MockLangService:
            MockLangService.return_value.get_all_translations.return_value = {
                "lang": "fr",
                "module": "base",
                "translations": trans_mock
            }

            async with self.quart_app.app_context():
                c_res = await LanguagesAPIController.get_translations_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["translations"]["welcome"], "Bienvenue")

    async def test_15_f3_languages_switch_language(self):
        """F3.5: POST /api/base/languages/switch change dynamiquement la langue de session."""
        req = self._create_request(json_body={"lang": "en"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await LanguagesAPIController.switch_language_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["current_lang"], "en")

    # ── Feature 4: Geographic Cascade Filter ─────────────────────────────────

    async def test_16_f4_geo_cascade_countries_list(self):
        """F4.1: GET /api/base/geo/countries renvoie la liste des pays (niveau 1 de la cascade)."""
        c1 = MagicMock()
        c1.to_dict.return_value = {"id": "FRA", "code_iso": "FRA", "name": "France"}
        c2 = MagicMock()
        c2.to_dict.return_value = {"id": "CMR", "code_iso": "CMR", "name": "Cameroun"}

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [c1, c2]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.countries(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["count"], 2)
        self.assertEqual(body["data"][0]["code_iso"], "FRA")

    async def test_17_f4_geo_cascade_country_regions(self):
        """F4.2: GET /api/base/geo/countries/<id>/regions renvoie les régions d'un pays (niveau 2)."""
        country = MagicMock()
        r1 = MagicMock()
        r1.to_dict.return_value = {"id": 1, "country_id": "FRA", "name": "Île-de-France"}

        session = AsyncMock()
        # Premier execute pour country, second execute pour regions
        c_res_mock = MagicMock()
        c_res_mock.scalar_one_or_none.return_value = country
        r_res_mock = MagicMock()
        r_res_mock.scalars.return_value.all.return_value = [r1]
        session.execute = AsyncMock(side_effect=[c_res_mock, r_res_mock])

        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request(params={"country_id": "FRA"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.regions(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["country_id"], "FRA")
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["name"], "Île-de-France")

    async def test_18_f4_geo_cascade_region_cities(self):
        """F4.3: GET /api/base/geo/regions/<id>/cities renvoie les villes d'une région (niveau 3)."""
        region = MagicMock()
        city1 = MagicMock()
        city1.to_dict.return_value = {"id": 10, "region_id": 1, "name": "Paris"}

        session = AsyncMock()
        r_res_mock = MagicMock()
        r_res_mock.scalar_one_or_none.return_value = region
        city_res_mock = MagicMock()
        city_res_mock.scalars.return_value.all.return_value = [city1]
        session.execute = AsyncMock(side_effect=[r_res_mock, city_res_mock])

        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request(params={"region_id": "1"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.cities(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["region_id"], "1")
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["name"], "Paris")

    async def test_19_f4_geo_cascade_zones(self):
        """F4.4: GET /api/base/geo/zones renvoie les zones commerciales géographiques (niveau 4)."""
        z1 = MagicMock()
        z1.to_dict.return_value = {"id": 1, "name": "Zone CEMAC", "description": "Afrique centrale"}

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [z1]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.zones(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["data"][0]["name"], "Zone CEMAC")

    async def test_20_f4_geo_cascade_search_country(self):
        """F4.5: GET /api/base/geo/countries?search=camer filtre le pays par chaîne."""
        c = MagicMock()
        c.to_dict.return_value = {"id": "CMR", "code_iso": "CMR", "name": "Cameroun"}

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [c]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request(query={"search": "camer"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.countries(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["data"][0]["code_iso"], "CMR")

    # ── Feature 5: Standalone Geo Selectors ───────────────────────────────────

    async def test_21_f5_standalone_country_selector(self):
        """F5.1: Le sélecteur autonome de pays expose code_iso et nom sans dépendre d'une région."""
        c = MagicMock()
        c.to_dict.return_value = {"code_iso": "FRA", "name": "France", "default_currency_code": "EUR"}

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [c]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.countries(req, res)
            status, body = await extract_response_data(c_res, res)

        country = body["data"][0]
        self.assertIn("code_iso", country)
        self.assertIn("name", country)

    async def test_22_f5_standalone_region_selector(self):
        """F5.2: Le sélecteur autonome de région inclut son identifiant et son rattachement pays."""
        country = MagicMock()
        r = MagicMock()
        r.to_dict.return_value = {"id": "idf", "country_id": "FRA", "name": "Île-de-France"}

        session = AsyncMock()
        c_res_mock = MagicMock()
        c_res_mock.scalar_one_or_none.return_value = country
        r_res_mock = MagicMock()
        r_res_mock.scalars.return_value.all.return_value = [r]
        session.execute = AsyncMock(side_effect=[c_res_mock, r_res_mock])
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request(params={"country_id": "FRA"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.regions(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(body["data"][0]["country_id"], "FRA")

    async def test_23_f5_standalone_city_selector(self):
        """F5.3: Le sélecteur autonome de ville inclut id, region_id et nom."""
        region = MagicMock()
        city = MagicMock()
        city.to_dict.return_value = {"id": 10, "region_id": "idf", "name": "Paris"}

        session = AsyncMock()
        r_res_mock = MagicMock()
        r_res_mock.scalar_one_or_none.return_value = region
        c_res_mock = MagicMock()
        c_res_mock.scalars.return_value.all.return_value = [city]
        session.execute = AsyncMock(side_effect=[r_res_mock, c_res_mock])
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request(params={"region_id": "idf"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.cities(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(body["data"][0]["name"], "Paris")

    async def test_24_f5_standalone_geo_settings_data(self):
        """F5.4: GET /api/base/settings/geo-data fournit les pays et zones pour formulaires autonomes."""
        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.settings.TaxRepository") as MockTaxRepo, \
             patch("core.utils.load_countries", return_value=[{"code": "FR", "name": "France"}]):
            MockTaxRepo.return_value.get_all_tax_zones = AsyncMock(return_value=[])
            MockTaxRepo.return_value.get_all_taxes = AsyncMock(return_value=[])
            MockTaxRepo.return_value.get_all_tax_rules = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_geo_data(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertIn("countries", body["data"])

    async def test_25_f5_standalone_country_save(self):
        """F5.5: POST /api/base/geo/countries permet la création d'un pays dans le référentiel."""
        req = self._create_request(json_body={"code_iso": "SEN", "name": "Sénégal"})
        res = Response()

        with patch("base.repositories.geo_repository.GeoRepository") as MockGeoRepo:
            MockGeoRepo.return_value.get_country_by_id = AsyncMock(return_value=None)
            MockGeoRepo.return_value.create_country = AsyncMock(return_value=True)

            async with self.quart_app.app_context():
                c_res = await GeoAPIController.save_country(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])

    # ── Feature 6: User Filter ───────────────────────────────────────────────

    async def test_26_f6_users_get_all(self):
        """F6.1: GET /api/base/users renvoie la liste des utilisateurs système."""
        u1 = create_mock_user("usr-1", "alice", "alice@melodi.local")
        u2 = create_mock_user("usr-2", "bob", "bob@melodi.local")

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_all_users = AsyncMock(return_value=[u1, u2])
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[])
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_users(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]), 2)
        self.assertEqual(body["data"][0]["username"], "alice")

    async def test_27_f6_users_search_by_username(self):
        """F6.2: GET /api/base/users?search=alice filtre les utilisateurs par nom d'utilisateur."""
        u1 = create_mock_user("usr-1", "alice", "alice@melodi.local")
        u2 = create_mock_user("usr-2", "bob", "bob@melodi.local")

        req = self._create_request(query={"search": "alice"})
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_all_users = AsyncMock(return_value=[u1, u2])
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[])
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_users(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["username"], "alice")

    async def test_28_f6_users_search_by_email(self):
        """F6.3: GET /api/base/users?search=bob@melodi.local filtre les utilisateurs par email."""
        u1 = create_mock_user("usr-1", "alice", "alice@melodi.local")
        u2 = create_mock_user("usr-2", "bob", "bob@melodi.local")

        req = self._create_request(query={"search": "bob@melodi.local"})
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_all_users = AsyncMock(return_value=[u1, u2])
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[])
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_users(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["email"], "bob@melodi.local")

    async def test_29_f6_users_active_status_flag(self):
        """F6.4: GET /api/base/users?status=active exclut les utilisateurs inactifs."""
        u1 = create_mock_user("usr-1", "alice", "alice@melodi.local", is_active=True)
        u2 = create_mock_user("usr-2", "disabled_user", "disabled@melodi.local", is_active=False)

        req = self._create_request(query={"status": "active"})
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_all_users = AsyncMock(return_value=[u1, u2])
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[])
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_users(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["username"], "alice")

    async def test_30_f6_users_detail_endpoint(self):
        """F6.5: GET /api/base/users/detail?user_id=usr-1 renvoie la fiche complète de l'utilisateur."""
        u1 = create_mock_user("usr-1", "alice", "alice@melodi.local")

        req = self._create_request(query={"user_id": "usr-1"})
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_user_by_id = AsyncMock(return_value=u1)
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=["role-admin"])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_user_detail(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["user_id"], "usr-1")
        self.assertEqual(body["data"]["role_ids"], ["role-admin"])

    # ── Feature 7: Contact Filter ────────────────────────────────────────────

    async def test_31_f7_contacts_get_all(self):
        """F7.1: GET /api/base/contacts renvoie la liste des contacts paginés."""
        c1 = create_mock_contact("c-1", "Alice Martin")
        c2 = create_mock_contact("c-2", "Bernard Dupont")

        req = self._create_request()
        res = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo:
            MockContactRepo.return_value.get_all_contacts = AsyncMock(return_value=[c1, c2])

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_contacts(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]), 2)
        self.assertEqual(body["total"], 2)

    async def test_32_f7_contacts_search_by_name(self):
        """F7.2: GET /api/base/contacts?search=martin filtre les contacts."""
        c1 = create_mock_contact("c-1", "Alice Martin")
        c2 = create_mock_contact("c-2", "Bernard Dupont")

        req = self._create_request(query={"search": "martin"})
        res = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo:
            MockContactRepo.return_value.get_all_contacts = AsyncMock(return_value=[c1, c2])

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_contacts(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["name"], "Alice Martin")

    async def test_33_f7_contacts_categories_endpoint(self):
        """F7.3: GET /api/base/contacts/categories renvoie les catégories de contacts."""
        cat_mock = MagicMock()
        cat_mock.slug = "client"
        cat_mock.name = "Client"
        cat_mock.color = "primary"
        cat_mock.icon = "person"
        self.app.get_contact_categories = MagicMock(return_value=[cat_mock])

        req = self._create_request()
        res = Response()

        async with self.quart_app.app_context():
            c_res = await ContactsAPIController.get_categories(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["slug"], "client")

    async def test_34_f7_contacts_type_filter(self):
        """F7.4: GET /api/base/contacts?type=company filtre les entreprises vs personnes."""
        c1 = create_mock_contact("c-1", "Alice Martin", is_person=True, contact_type="person")
        c2 = create_mock_contact("c-2", "Entreprise ABC", is_person=False, contact_type="company")

        req = self._create_request(query={"type": "company"})
        res = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo:
            MockContactRepo.return_value.get_all_contacts = AsyncMock(return_value=[c1, c2])

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_contacts(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["name"], "Entreprise ABC")
        self.assertFalse(body["data"][0]["is_person"])

    async def test_35_f7_contacts_options_endpoint(self):
        """F7.5: GET /api/base/contacts/options renvoie catégories, compagnies et types."""
        c_comp = create_mock_contact("c-comp", "Société Générale", is_person=False)
        self.app.get_contact_categories = MagicMock(return_value=[])

        req = self._create_request()
        res = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo, \
             patch("core.utils.load_countries", return_value=[{"code": "FR", "name": "France"}]):
            MockContactRepo.return_value.get_all_contacts = AsyncMock(return_value=[c_comp])

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_form_options(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertIn("companies", body["data"])
        self.assertEqual(len(body["data"]["companies"]), 1)

    # ── Feature 8: Role Filter ───────────────────────────────────────────────

    async def test_36_f8_roles_get_all(self):
        """F8.1: GET /api/base/roles renvoie la liste des rôles système."""
        r1 = MagicMock(role_id="r-admin", slug="admin", name="Administrateur", description="Tous droits")
        r1.to_dict.return_value = {"id": "r-admin", "role_id": "r-admin", "code": "admin", "slug": "admin", "name": "Administrateur", "description": "Tous droits"}
        r2 = MagicMock(role_id="r-manager", slug="manager", name="Gestionnaire", description="Droits gestion")
        r2.to_dict.return_value = {"id": "r-manager", "role_id": "r-manager", "code": "manager", "slug": "manager", "name": "Gestionnaire", "description": "Droits gestion"}

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[r1, r2])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "success")
        self.assertEqual(len(body["data"]), 2)
        self.assertEqual(body["data"][0]["slug"], "admin")

    async def test_37_f8_roles_search_filter(self):
        """F8.2: GET /api/base/roles?search=gest filtre les rôles par mot-clé."""
        r1 = MagicMock(role_id="r-admin", slug="admin", name="Administrateur", description="")
        r1.to_dict.return_value = {"id": "r-admin", "code": "admin", "slug": "admin", "name": "Administrateur"}
        r2 = MagicMock(role_id="r-manager", slug="manager", name="Gestionnaire", description="")
        r2.to_dict.return_value = {"id": "r-manager", "code": "manager", "slug": "manager", "name": "Gestionnaire"}

        req = self._create_request(query={"search": "gest"})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[r1, r2])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["slug"], "manager")

    async def test_38_f8_roles_schema_contract(self):
        """F8.3: Le schéma du filtre de rôle garantit la présence de id, role_id, slug, name."""
        r = MagicMock(role_id="r-sales", slug="sales", name="Commercial", description="Vente")
        r.to_dict.return_value = {"id": "r-sales", "role_id": "r-sales", "code": "sales", "slug": "sales", "name": "Commercial", "description": "Vente"}

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[r])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
                status, body = await extract_response_data(c_res, res)

        item = body["data"][0]
        self.assertIn("id", item)
        self.assertIn("role_id", item)
        self.assertIn("slug", item)
        self.assertIn("name", item)

    async def test_39_f8_roles_empty_search(self):
        """F8.4: Une recherche vide renvoie la totalité des rôles enregistrés."""
        r1 = MagicMock(role_id="r-1", slug="r1", name="Rôle 1", description="")
        r1.to_dict.return_value = {"id": "r-1", "slug": "r1", "name": "Rôle 1"}

        req = self._create_request(query={"search": ""})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[r1])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(len(body["data"]), 1)

    async def test_40_f8_roles_case_insensitivity(self):
        """F8.5: La recherche de rôle est insensible à la casse (?search=ADMIN)."""
        r1 = MagicMock(role_id="r-admin", slug="admin", name="Administrateur", description="")
        r1.to_dict.return_value = {"id": "r-admin", "slug": "admin", "name": "Administrateur"}

        req = self._create_request(query={"search": "ADMIN"})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[r1])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["slug"], "admin")

    # ── Feature 9: Permission Filter ─────────────────────────────────────────

    async def test_41_f9_permissions_get_all(self):
        """F9.1: GET /api/base/permissions renvoie la liste des permissions."""
        p1 = MagicMock(permission_id="p-1", permission_key="base.users:read", module_name="base", resource_name="users", action_name="read")
        p1.to_dict.return_value = {"id": "p-1", "permission_id": "p-1", "code": "base.users:read", "name": "base.users:read", "module": "base"}

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[p1])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "success")
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["code"], "base.users:read")

    async def test_42_f9_permissions_module_grouping(self):
        """F9.2: Les permissions incluent le champ 'module' pour le regroupement catégoriel."""
        p1 = MagicMock()
        p1.to_dict.return_value = {"id": "p-1", "code": "base.users:read", "name": "base.users:read", "module": "base"}
        p2 = MagicMock()
        p2.to_dict.return_value = {"id": "p-2", "code": "pos.orders:read", "name": "pos.orders:read", "module": "melodi_pos"}

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[p1, p2])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                status, body = await extract_response_data(c_res, res)

        modules = {item["module"] for item in body["data"]}
        self.assertIn("base", modules)
        self.assertIn("melodi_pos", modules)

    async def test_43_f9_permissions_search_by_module(self):
        """F9.3: GET /api/base/permissions?search=pos filtre par nom de module ou clé."""
        p1 = MagicMock()
        p1.to_dict.return_value = {"id": "p-1", "code": "base.users:read", "name": "base.users:read", "module": "base"}
        p2 = MagicMock()
        p2.to_dict.return_value = {"id": "p-2", "code": "pos.orders:read", "name": "pos.orders:read", "module": "melodi_pos"}

        req = self._create_request(query={"search": "pos"})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[p1, p2])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["code"], "pos.orders:read")

    async def test_44_f9_permissions_schema_contract(self):
        """F9.4: Le schéma de permission contient id, permission_id, code, name et module."""
        p = MagicMock()
        p.to_dict.return_value = {"id": "p-1", "permission_id": "p-1", "code": "base.contacts:read", "name": "base.contacts:read", "module": "base"}

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[p])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                status, body = await extract_response_data(c_res, res)

        item = body["data"][0]
        for key in ("id", "permission_id", "code", "name", "module"):
            self.assertIn(key, item)

    async def test_45_f9_permissions_case_insensitivity(self):
        """F9.5: La recherche de permission est insensible à la casse (?search=USERS)."""
        p = MagicMock()
        p.to_dict.return_value = {"id": "p-1", "code": "base.users:read", "name": "base.users:read", "module": "base"}

        req = self._create_request(query={"search": "USERS"})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[p])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(len(body["data"]), 1)

    # ── Feature 10: Media Picker Filter ──────────────────────────────────────

    async def test_46_f10_media_picker_list_media(self):
        """F10.1: GET /api/base/media renvoie la liste paginée des médias disponibles."""
        media_item = {
            "media_id": "m-123",
            "filename": "logo.png",
            "mime_type": "image/png",
            "url": "/storage/media/logo.png",
            "thumbnail_url": "/storage/media/thumb_logo.png"
        }
        res_data = {"items": [media_item], "total": 1, "page": 1, "per_page": 20, "total_pages": 1}

        req = self._create_request()
        res = Response()

        with patch("modules.melodi_media.controllers.api.MediaService") as MockMediaService:
            MockMediaService.return_value.list_media = AsyncMock(return_value=res_data)

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.list_media_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["media_id"], "m-123")

    async def test_47_f10_media_picker_search_filter(self):
        """F10.2: GET /api/base/media?search=banner transmet le paramètre de recherche au service."""
        req = self._create_request(query={"search": "banner"})
        res = Response()

        res_data = {"items": [], "total": 0, "page": 1, "per_page": 20, "total_pages": 0}

        with patch("modules.melodi_media.controllers.api.MediaService") as MockMediaService:
            MockMediaService.return_value.list_media = AsyncMock(return_value=res_data)

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.list_media_api(req, res)
                status, body = await extract_response_data(c_res, res)

        MockMediaService.return_value.list_media.assert_called_once()
        self.assertEqual(MockMediaService.return_value.list_media.call_args[1]["search"], "banner")

    async def test_48_f10_media_picker_mime_type_filter(self):
        """F10.3: GET /api/base/media?type=image filtre les médias par type MIME."""
        req = self._create_request(query={"type": "image"})
        res = Response()

        res_data = {"items": [], "total": 0, "page": 1, "per_page": 20, "total_pages": 0}

        with patch("modules.melodi_media.controllers.api.MediaService") as MockMediaService:
            MockMediaService.return_value.list_media = AsyncMock(return_value=res_data)

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.list_media_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(MockMediaService.return_value.list_media.call_args[1]["media_type"], "image")

    async def test_49_f10_media_picker_storage_services(self):
        """F10.4: GET /api/base/media/storage-services renvoie les backends de stockage actifs."""
        s1 = MagicMock()
        s1.to_dict.return_value = {"id": "local", "name": "Stockage Local", "is_active": True}

        req = self._create_request()
        res = Response()

        with patch("modules.melodi_media.controllers.api.StorageServiceRegistry") as MockRegistry:
            MockRegistry.get_instance.return_value.list_active_services = AsyncMock(return_value=[s1])
            MockRegistry.get_instance.return_value.list_services_enriched = AsyncMock(return_value=[s1])

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.list_storage_services_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["id"], "local")

    async def test_50_f10_media_picker_schema_contract(self):
        """F10.5: Le schéma d'un média sélectionné contient media_id, filename, mime_type, url, thumbnail_url."""
        item = {
            "media_id": "m-photo",
            "filename": "portrait.jpg",
            "mime_type": "image/jpeg",
            "url": "/storage/media/portrait.jpg",
            "thumbnail_url": "/storage/media/thumb_portrait.jpg"
        }
        res_data = {"items": [item], "total": 1, "page": 1, "per_page": 20, "total_pages": 1}

        req = self._create_request()
        res = Response()

        with patch("modules.melodi_media.controllers.api.MediaService") as MockMediaService:
            MockMediaService.return_value.list_media = AsyncMock(return_value=res_data)

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.list_media_api(req, res)
                status, body = await extract_response_data(c_res, res)

        media = body["data"][0]
        for key in ("media_id", "filename", "mime_type", "url", "thumbnail_url"):
            self.assertIn(key, media)


# =============================================================================
# TIER 2 : Boundary Values, Invalid Inputs & Error Handling (Features 1 à 10)
# =============================================================================

class TestTier2BoundaryAndErrorHandling(unittest.IsolatedAsyncioTestCase):
    """
    Tier 2 : Vérification des cas limites, valeurs extrêmes, validations et erreurs 4xx/5xx.
    Exigence : ≥5 tests par fonctionnalité (50 tests minimum).
    """

    async def asyncSetUp(self):
        self.quart_app = Quart("test_tier2")
        self.app = MagicMock()
        self.app.cache = MagicMock()
        self.app.cache.get = MagicMock(return_value={})
        self.app.event_bus = MagicMock()
        self.app.event_bus.publish = AsyncMock()

        self.module = MagicMock()
        self.module.app = self.app
        self.module.name = "base"
        self.module.execute_filter = AsyncMock(return_value={"allowed": True})

        self.app.module_manager = MagicMock()
        self.app.module_manager.modules = {"base": self.module}
        self.app.module_manager.get_module = MagicMock(return_value=self.module)

    def _create_request(self, query=None, params=None, json_body=None, session_user=None, unauthenticated=False):
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.query = query or {}
        req.params = params or {}
        req.json = json_body or {}
        req.get_json = MagicMock(return_value=req.json)
        req.form = {}
        req.files = {}
        req.headers = {}
        req.type_request = "api"
        req.data_context = {}
        if unauthenticated:
            req.get_session = MagicMock(return_value=None)
        else:
            user = session_user or {"username": "admin", "is_sudo": True, "user_id": "usr-sudo"}
            req.get_session = MagicMock(side_effect=lambda k: user if k in ("user_payload", "user") else None)
        return req

    # ── F1: Branches Boundary & Error ────────────────────────────────────────

    async def test_51_f1_branches_detail_missing_id(self):
        """F1.6: GET /api/base/branches/detail sans branch_id renvoie HTTP 400."""
        req = self._create_request(query={})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await BranchesAPIController.get_branch_detail(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    async def test_52_f1_branches_detail_not_found(self):
        """F1.7: GET /api/base/branches/detail avec un ID inexistant renvoie HTTP 404."""
        req = self._create_request(query={"branch_id": "b-inexistant"})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo:
            MockRepo.return_value.get_branch_by_id = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branch_detail(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 404)
        self.assertFalse(body["success"])

    async def test_53_f1_branches_empty_search_results(self):
        """F1.8: Une recherche sans résultat renvoie un tableau vide avec HTTP 200."""
        req = self._create_request(query={"search": "branche_qui_nexiste_pas_du_tout_12345"})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo, \
             patch("modules.melodi_branches.controllers.api.SettingRepository") as MockSetting:
            MockRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockSetting.return_value.get_setting = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])
        self.assertEqual(body["total"], 0)

    async def test_54_f1_branches_extreme_length_search(self):
        """F1.9: Une requête de recherche extrême (1000 caractères) ne fait pas planter le serveur."""
        long_search = "A" * 1000
        req = self._create_request(query={"search": long_search})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo, \
             patch("modules.melodi_branches.controllers.api.SettingRepository") as MockSetting:
            MockRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockSetting.return_value.get_setting = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])

    async def test_55_f1_branches_special_characters_search(self):
        """F1.10: Caractères spéciaux et injection potentielle dans la recherche d'agence."""
        req = self._create_request(query={"search": "'; DROP TABLE company_branches; -- <script>"})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo, \
             patch("modules.melodi_branches.controllers.api.SettingRepository") as MockSetting:
            MockRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockSetting.return_value.get_setting = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    # ── F2: Currency Boundary & Error ────────────────────────────────────────

    async def test_56_f2_currencies_empty_db_fallback(self):
        """F2.6: En l'absence de devise en base, l'API renvoie la devise de repli XAF par défaut."""
        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = []
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.settings.SettingRepository") as MockSetting:
            MockSetting.return_value.get_setting = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_currencies(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])
        self.assertIn("default_currency", body)

    async def test_57_f2_currencies_set_default_missing_code(self):
        """F2.7: POST /api/base/settings/currencies/set-default sans code renvoie une erreur."""
        req = self._create_request(json_body={})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await SettingsAPIController.set_default_currency(req, res)
            status, body = await extract_response_data(c_res, res)

        # Doit renvoyer une erreur 400 ou message explicite
        self.assertFalse(body.get("success", False))

    async def test_58_f2_currencies_zero_rate(self):
        """F2.8: Une devise avec taux 0.0 ou négatif ne cause pas d'exception arithmétique."""
        c = MagicMock(code="TST", name="Test", symbol="T", is_active=True, rate=0.0)

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [c]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.settings.SettingRepository") as MockSetting:
            MockSetting.return_value.get_setting = AsyncMock(return_value="EUR")

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_currencies(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"][0]["rate"], 0.0)

    async def test_59_f2_currencies_nonexistent_currency(self):
        """F2.9: Une requête vers une devise introuvable est traitée de façon sécurisée."""
        req = self._create_request(query={"code": "UNKNOWN_999"})
        res = Response()

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = []
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        with patch("base.controllers.api.settings.SettingRepository") as MockSetting:
            MockSetting.return_value.get_setting = AsyncMock(return_value="EUR")

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_currencies(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    async def test_60_f2_currencies_special_char_code(self):
        """F2.10: Requête devise avec symboles exotiques ou ponctuation."""
        req = self._create_request(json_body={"currency_code": "$$$###!!!"})
        res = Response()

        with patch("base.controllers.api.settings.save_config_db", AsyncMock(return_value=True)):
            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.set_default_currency(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertIsNotNone(body)

    # ── F3: Language Boundary & Error ────────────────────────────────────────

    async def test_61_f3_languages_switch_missing_lang(self):
        """F3.6: POST /api/base/languages/switch sans 'lang' renvoie HTTP 400 MISSING_LANG."""
        req = self._create_request(json_body={})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await LanguagesAPIController.switch_language_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])
        self.assertEqual(body["error"]["code"], "MISSING_LANG")

    async def test_62_f3_languages_switch_empty_string(self):
        """F3.7: POST /api/base/languages/switch avec chaîne vide renvoie HTTP 400."""
        req = self._create_request(json_body={"lang": "   "})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await LanguagesAPIController.switch_language_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    async def test_63_f3_languages_switch_invalid_type(self):
        """F3.8: POST /api/base/languages/switch avec un type non-string (int/dict) renvoie HTTP 400."""
        req = self._create_request(json_body={"lang": 12345})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await LanguagesAPIController.switch_language_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    async def test_64_f3_languages_delete_missing_params(self):
        """F3.9: Suppression d'une langue sans module ni code renvoie HTTP 400."""
        req = self._create_request(json_body={})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await LanguagesAPIController.delete_language_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertIn("error", body)

    async def test_65_f3_languages_translations_unknown_lang_fallback(self):
        """F3.10: Demande de traductions pour langue inexistante bascule sur le dictionnaire de repli."""
        req = self._create_request(query={"lang": "xx_inconnue", "module": "base"})
        res = Response()

        with patch("base.controllers.api.languages.LanguageService") as MockLangService:
            MockLangService.return_value.get_all_translations.return_value = {
                "lang": "xx_inconnue",
                "module": "base",
                "translations": {}
            }

            async with self.quart_app.app_context():
                c_res = await LanguagesAPIController.get_translations_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertTrue(body["success"])

    # ── F4: Geo Cascade Boundary & Error ─────────────────────────────────────

    async def test_66_f4_geo_cascade_country_regions_missing_country_id(self):
        """F4.6: GET /api/base/geo/countries//regions sans country_id renvoie HTTP 400."""
        req = self._create_request(params={"country_id": ""})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.regions(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertIn("error", body)

    async def test_67_f4_geo_cascade_country_regions_invalid_iso_length(self):
        """F4.7: country_id avec longueur != 2 ou 3 (ex: 'TOOLONGISO') renvoie HTTP 400."""
        req = self._create_request(params={"country_id": "TOOLONGISO"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.regions(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertIn("code ISO", body["error"])

    async def test_68_f4_geo_cascade_country_regions_not_found(self):
        """F4.8: country_id valide syntaxiquement mais absent en base renvoie HTTP 404."""
        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request(params={"country_id": "ZZZ"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.regions(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 404)
        self.assertIn("introuvable", body["error"])

    async def test_69_f4_geo_cascade_region_cities_missing_region_id(self):
        """F4.9: GET /api/base/geo/regions//cities sans region_id renvoie HTTP 400."""
        req = self._create_request(params={"region_id": ""})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.cities(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertIn("error", body)

    async def test_70_f4_geo_cascade_region_cities_not_found(self):
        """F4.10: region_id absent en base renvoie HTTP 404."""
        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req = self._create_request(params={"region_id": "999999"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.cities(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 404)
        self.assertIn("introuvable", body["error"])

    # ── F5: Standalone Geo Boundary & Error ───────────────────────────────────

    async def test_71_f5_standalone_country_save_missing_code_iso(self):
        """F5.6: Enregistrement d'un pays sans code_iso renvoie HTTP 400."""
        req = self._create_request(json_body={"name": "Pays Sans Code"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.save_country(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    async def test_72_f5_standalone_country_save_invalid_length_iso(self):
        """F5.7: Enregistrement d'un pays avec code_iso de longueur incorrecte renvoie HTTP 400."""
        req = self._create_request(json_body={"code_iso": "FRANCE", "name": "France"})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.save_country(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertIn("2 ou 3 caractères", body["error"])

    async def test_73_f5_standalone_country_save_missing_name(self):
        """F5.8: Enregistrement d'un pays avec code_iso mais sans nom renvoie HTTP 400."""
        req = self._create_request(json_body={"code_iso": "FRA", "name": "   "})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.save_country(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    async def test_74_f5_standalone_country_delete_missing_id(self):
        """F5.9: Suppression d'un pays sans identifiant renvoie HTTP 400."""
        req = self._create_request(query={})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.delete_country(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    async def test_75_f5_standalone_region_save_missing_required_fields(self):
        """F5.10: Enregistrement d'une région sans nom ni country_id renvoie HTTP 400."""
        req = self._create_request(json_body={})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.save_region(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    # ── F6: Users Boundary & Error ───────────────────────────────────────────

    async def test_76_f6_users_search_no_matches(self):
        """F6.6: Recherche d'utilisateur sans correspondance renvoie un tableau vide."""
        req = self._create_request(query={"search": "user_introuvable_xyz"})
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_all_users = AsyncMock(return_value=[])
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[])
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_users(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    async def test_77_f6_users_detail_not_found(self):
        """F6.7: GET /api/base/users/detail avec un user_id inexistant renvoie HTTP 404."""
        req = self._create_request(query={"user_id": "usr-inexistant"})
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_user_by_id = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_user_detail(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 404)
        self.assertFalse(body["success"])

    async def test_78_f6_users_detail_missing_id(self):
        """F6.8: GET /api/base/users/detail sans user_id renvoie HTTP 400."""
        req = self._create_request(query={})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await UsersAPIController.get_user_detail(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    async def test_79_f6_users_extreme_length_search(self):
        """F6.9: Recherche d'utilisateur avec chaîne extrême (1000 caractères)."""
        req = self._create_request(query={"search": "U" * 1000})
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_all_users = AsyncMock(return_value=[])
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[])
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_users(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    async def test_80_f6_users_unauthenticated_request_rejected(self):
        """F6.10: Un appel non authentifié à /api/base/users est rejeté en HTTP 401."""
        req = self._create_request(unauthenticated=True)
        res = Response()

        async with self.quart_app.app_context():
            c_res = await UsersAPIController.get_users(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 401)

    # ── F7: Contacts Boundary & Error ────────────────────────────────────────

    async def test_81_f7_contacts_search_no_matches(self):
        """F7.6: Recherche de contact sans correspondance renvoie un tableau vide."""
        req = self._create_request(query={"search": "contact_introuvable_xyz"})
        res = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo:
            MockContactRepo.return_value.get_all_contacts = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_contacts(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])
        self.assertEqual(body["total"], 0)

    async def test_82_f7_contacts_detail_not_found(self):
        """F7.7: GET /api/base/contacts/detail avec un ID inexistant renvoie HTTP 404."""
        req = self._create_request(query={"id": "c-inexistant"})
        res = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo:
            MockContactRepo.return_value.get_contact_by_id = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_contact_detail(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 404)
        self.assertFalse(body["success"])

    async def test_83_f7_contacts_detail_missing_id(self):
        """F7.8: GET /api/base/contacts/detail sans paramètre id renvoie HTTP 400."""
        req = self._create_request(query={})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await ContactsAPIController.get_contact_detail(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    async def test_84_f7_contacts_unauthorized_request_rejected(self):
        """F7.9: Un utilisateur authentifié sans permission base.contacts:read reçoit HTTP 403."""
        user = {"username": "restricted_user", "is_sudo": False, "user_id": "usr-restricted"}
        req = self._create_request(session_user=user)
        self.app.cache.get = MagicMock(return_value={"usr-restricted": []})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await ContactsAPIController.get_contacts(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 403)

    async def test_85_f7_contacts_sql_injection_search(self):
        """F7.10: Caractères d'injection SQL dans le filtre de contact traités sans erreur."""
        c = create_mock_contact("c-1", "Alice")
        req = self._create_request(query={"search": "' OR 1=1; --"})
        res = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo:
            MockContactRepo.return_value.get_all_contacts = AsyncMock(return_value=[c])

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_contacts(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    # ── F8: Roles Boundary & Error ───────────────────────────────────────────

    async def test_86_f8_roles_search_no_matches(self):
        """F8.6: Recherche de rôle sans correspondance renvoie un tableau vide."""
        req = self._create_request(query={"search": "role_inexistant_999"})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    async def test_87_f8_roles_sql_injection_search(self):
        """F8.7: Recherche de rôle avec injection SQL potentielle."""
        req = self._create_request(query={"search": "admin' UNION SELECT * FROM users; --"})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    async def test_88_f8_roles_whitespace_search(self):
        """F8.8: Recherche de rôle avec espaces superflus."""
        r = MagicMock(role_id="r-admin", slug="admin", name="Administrateur", description="")
        r.to_dict.return_value = {"id": "r-admin", "slug": "admin", "name": "Administrateur"}

        req = self._create_request(query={"search": "   admin   "})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[r])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(len(body["data"]), 1)

    async def test_89_f8_roles_unauthenticated_rejected(self):
        """F8.9: Requête de rôles non authentifiée rejetée en HTTP 401."""
        req = self._create_request(unauthenticated=True)
        res = Response()

        async with self.quart_app.app_context():
            c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 401)

    async def test_90_f8_roles_unauthorized_rejected(self):
        """F8.10: Utilisateur sans droit base.roles:read rejeté en HTTP 403."""
        user = {"username": "guest", "is_sudo": False, "user_id": "usr-guest"}
        req = self._create_request(session_user=user)
        self.app.cache.get = MagicMock(return_value={"usr-guest": []})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await BaseEntitiesAPIController.get_roles_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 403)

    # ── F9: Permissions Boundary & Error ─────────────────────────────────────

    async def test_91_f9_permissions_search_no_matches(self):
        """F9.6: Recherche de permission sans correspondance renvoie un tableau vide."""
        req = self._create_request(query={"search": "permission_introuvable_xyz"})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    async def test_92_f9_permissions_special_characters(self):
        """F9.7: Recherche de permission avec deux-points, astérisque et points."""
        p = MagicMock()
        p.to_dict.return_value = {"id": "p-1", "code": "base.users:*", "name": "base.users:*", "module": "base"}

        req = self._create_request(query={"search": "users:*"})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[p])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(len(body["data"]), 1)

    async def test_93_f9_permissions_extreme_length_search(self):
        """F9.8: Recherche de permission avec 1000 caractères."""
        req = self._create_request(query={"search": "P" * 1000})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    async def test_94_f9_permissions_unauthenticated_rejected(self):
        """F9.9: Requête de permissions non authentifiée rejetée en HTTP 401."""
        req = self._create_request(unauthenticated=True)
        res = Response()

        async with self.quart_app.app_context():
            c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 401)

    async def test_95_f9_permissions_unauthorized_rejected(self):
        """F9.10: Utilisateur sans droit base.roles:read rejeté en HTTP 403."""
        user = {"username": "guest", "is_sudo": False, "user_id": "usr-guest"}
        req = self._create_request(session_user=user)
        self.app.cache.get = MagicMock(return_value={"usr-guest": []})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 403)

    # ── F10: Media Picker Boundary & Error ───────────────────────────────────

    async def test_96_f10_media_picker_get_media_missing_id(self):
        """F10.6: GET /api/base/media/ sans media_id renvoie HTTP 400."""
        req = self._create_request(params={})
        res = Response()

        async with self.quart_app.app_context():
            c_res = await MediaAPIController.get_media_api(req, res)
            status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 400)
        self.assertFalse(body["success"])

    async def test_97_f10_media_picker_get_media_not_found(self):
        """F10.7: GET /api/base/media/<id> avec média inexistant renvoie HTTP 404."""
        req = self._create_request(params={"media_id": "m-inexistant"})
        res = Response()

        with patch("modules.melodi_media.controllers.api.MediaService") as MockMediaService:
            MockMediaService.return_value.get_media_by_id = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.get_media_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 404)
        self.assertFalse(body["success"])

    async def test_98_f10_media_picker_pagination_out_of_bounds(self):
        """F10.8: Page 9999999 hors limites renvoie un tableau vide avec total correct."""
        res_data = {"items": [], "total": 10, "page": 9999999, "per_page": 20, "total_pages": 1}

        req = self._create_request(query={"page": "9999999"})
        res = Response()

        with patch("modules.melodi_media.controllers.api.MediaService") as MockMediaService:
            MockMediaService.return_value.list_media = AsyncMock(return_value=res_data)

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.list_media_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])
        self.assertEqual(body["total"], 10)

    async def test_99_f10_media_picker_search_no_matches(self):
        """F10.9: Recherche de média sans résultat."""
        res_data = {"items": [], "total": 0, "page": 1, "per_page": 20, "total_pages": 0}

        req = self._create_request(query={"search": "fichier_fantome_qui_nexiste_pas.bin"})
        res = Response()

        with patch("modules.melodi_media.controllers.api.MediaService") as MockMediaService:
            MockMediaService.return_value.list_media = AsyncMock(return_value=res_data)

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.list_media_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])

    async def test_100_f10_media_picker_path_traversal_search(self):
        """F10.10: Tentative de path traversal dans la recherche de média."""
        res_data = {"items": [], "total": 0, "page": 1, "per_page": 20, "total_pages": 0}

        req = self._create_request(query={"search": "../../../etc/passwd"})
        res = Response()

        with patch("modules.melodi_media.controllers.api.MediaService") as MockMediaService:
            MockMediaService.return_value.list_media = AsyncMock(return_value=res_data)

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.list_media_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"], [])


# =============================================================================
# TIER 3 : Pairwise Combination Tests
# =============================================================================

class TestTier3PairwiseCombinations(unittest.IsolatedAsyncioTestCase):
    """
    Tier 3 : Couverture pairwise des interactions majeures entre filtres réactifs.
    """

    async def asyncSetUp(self):
        self.quart_app = Quart("test_tier3")
        self.app = MagicMock()
        self.app.cache = MagicMock()
        self.app.cache.get = MagicMock(return_value={})
        self.app.event_bus = MagicMock()
        self.app.event_bus.publish = AsyncMock()

        self.module = MagicMock()
        self.module.app = self.app
        self.module.name = "base"
        self.module.execute_filter = AsyncMock(return_value={"allowed": True})

        self.app.module_manager = MagicMock()
        self.app.module_manager.modules = {"base": self.module}
        self.app.module_manager.get_module = MagicMock(return_value=self.module)

    def _create_request(self, query=None, params=None, json_body=None):
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.query = query or {}
        req.params = params or {}
        req.json = json_body or {}
        req.get_json = MagicMock(return_value=req.json)
        req.form = {}
        req.files = {}
        req.headers = {}
        req.type_request = "api"
        req.data_context = {}
        user = {"username": "admin", "is_sudo": True, "user_id": "usr-sudo"}
        req.get_session = MagicMock(side_effect=lambda k: user if k in ("user_payload", "user") else None)
        return req

    async def test_101_pairwise_branch_and_currency(self):
        """Pairwise 1: Filtrage croisé Agence + Devise (succursale rattachée à EUR)."""
        b_eur = create_mock_branch("b-eur", "Agence Europe", "EU-PARIS", currency_code="EUR")

        req = self._create_request(query={"currency": "EUR"})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo, \
             patch("modules.melodi_branches.controllers.api.SettingRepository") as MockSetting:
            MockRepo.return_value.get_all_branches = AsyncMock(return_value=[b_eur])
            MockSetting.return_value.get_setting = AsyncMock(return_value="EUR")

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"][0]["currency_code"], "EUR")

    async def test_102_pairwise_branch_and_country(self):
        """Pairwise 2: Filtrage croisé Agence + Pays de localisation."""
        b_fra = create_mock_branch("b-fra", "Agence France", "FR-PARIS", country="France")

        req = self._create_request(query={"country": "France"})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo, \
             patch("modules.melodi_branches.controllers.api.SettingRepository") as MockSetting:
            MockRepo.return_value.get_all_branches = AsyncMock(return_value=[b_fra])
            MockSetting.return_value.get_setting = AsyncMock(return_value=None)

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(body["data"][0]["country"], "France")

    async def test_103_pairwise_contact_and_geo_cascade(self):
        """Pairwise 3: Contact rattaché à la cascade pays/région/ville."""
        c = create_mock_contact("c-geo", "Jean Dupont")
        c.country_id = "FRA"
        c.region_id = "IDF"
        c.city_id = "PARIS"

        req = self._create_request(query={"id": "c-geo"})
        res = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo:
            MockContactRepo.return_value.get_contact_by_id = AsyncMock(return_value=c)

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_contact_detail(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(body["data"]["country_id"], "FRA")
        self.assertEqual(body["data"]["region_id"], "IDF")
        self.assertEqual(body["data"]["city_id"], "PARIS")

    async def test_104_pairwise_user_and_role(self):
        """Pairwise 4: Filtrage d'utilisateur par rôle assigné."""
        u1 = create_mock_user("usr-manager", "manager_user")

        req = self._create_request(query={"role": "r-manager"})
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_all_users = AsyncMock(return_value=[u1])
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[MagicMock(role_id="r-manager", name="Manager")])
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=["r-manager"])
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_users(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["data"][0]["username"], "manager_user")

    async def test_105_pairwise_permission_and_module(self):
        """Pairwise 5: Permission filtrée par module parent."""
        p = MagicMock()
        p.to_dict.return_value = {"id": "p-1", "code": "base.settings:read", "name": "Settings", "module": "base"}

        req = self._create_request(query={"search": "base"})
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[p])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(body["data"][0]["module"], "base")

    async def test_106_pairwise_media_and_branch(self):
        """Pairwise 6: Association d'actifs médias aux succursales (bannières / logos)."""
        b = create_mock_branch("b-media", "Agence Média")
        b.images_media_ids = ["m-logo", "m-banner"]

        req = self._create_request(query={"branch_id": "b-media"})
        res = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockRepo:
            MockRepo.return_value.get_branch_by_id = AsyncMock(return_value=b)

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branch_detail(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(status, 200)
        self.assertEqual(body["data"]["branch_id"], "b-media")

    async def test_107_pairwise_language_and_contact(self):
        """Pairwise 7: Répertoire contacts avec langue d'affichage de session."""
        req = self._create_request(query={"lang": "fr"})
        res = Response()

        with patch("base.controllers.api.languages.LanguageService") as MockLangService:
            MockLangService.return_value.get_available_languages_list.return_value = [{"code": "fr", "name": "Français"}]

            async with self.quart_app.app_context():
                c_res = await LanguagesAPIController.get_languages_api(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(body["data"]["current_lang"], "fr")

    async def test_108_pairwise_currency_and_geo_zone(self):
        """Pairwise 8: Zone commerciale et fiscalité rattachées à la devise par défaut."""
        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.settings.TaxRepository") as MockTaxRepo, \
             patch("core.utils.load_countries", return_value=[{"code": "CM", "name": "Cameroun", "currency": "XAF"}]):
            MockTaxRepo.return_value.get_all_tax_zones = AsyncMock(return_value=[])
            MockTaxRepo.return_value.get_all_taxes = AsyncMock(return_value=[])
            MockTaxRepo.return_value.get_all_tax_rules = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_geo_data(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["countries"][0]["currency"], "XAF")

    async def test_109_pairwise_user_and_branch(self):
        """Pairwise 9: Affectation multi-succursales de l'utilisateur."""
        u = create_mock_user("usr-multi", "multibranch_user")
        b1 = create_mock_branch("b-1", "Paris")
        b1.is_default = True
        b2 = create_mock_branch("b-2", "Lyon")
        b2.is_default = False

        req = self._create_request(query={"user_id": "usr-multi"})
        res = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_user_by_id = AsyncMock(return_value=u)
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[b1, b2])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_user_detail(req, res)
                status, body = await extract_response_data(c_res, res)

        self.assertEqual(body["data"]["branch_ids"], ["b-1", "b-2"])
        self.assertEqual(body["data"]["default_branch_id"], "b-1")

    async def test_110_pairwise_role_and_permission(self):
        """Pairwise 10: Rôle configuré avec un ensemble de permissions groupées."""
        r = MagicMock(role_id="r-lead", slug="team_lead", name="Chef d'équipe", description="")
        r.to_dict.return_value = {"id": "r-lead", "slug": "team_lead", "name": "Chef d'équipe"}

        p = MagicMock()
        p.to_dict.return_value = {"id": "p-1", "code": "base.users:read", "name": "base.users:read", "module": "base"}

        req = self._create_request()
        res = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[r])
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[p])

            async with self.quart_app.app_context():
                r_res = await BaseEntitiesAPIController.get_roles_api(req, res)
                p_res = await BaseEntitiesAPIController.get_permissions_api(req, res)
                _, r_body = await extract_response_data(r_res, res)
                _, p_body = await extract_response_data(p_res, res)

        self.assertEqual(r_body["data"][0]["slug"], "team_lead")
        self.assertEqual(p_body["data"][0]["code"], "base.users:read")


# =============================================================================
# TIER 4 : Real-World Scenarios (Scénarios Applicatifs Réels)
# =============================================================================

class TestTier4RealWorldScenarios(unittest.IsolatedAsyncioTestCase):
    """
    Tier 4 : Validation de scénarios d'application réels intégrant plusieurs filtres réactifs.
    Spécifiés dans TEST_INFRA.md (§ Real-World Application Scenarios).
    """

    async def asyncSetUp(self):
        self.quart_app = Quart("test_tier4")
        self.app = MagicMock()
        self.app.cache = MagicMock()
        self.app.cache.get = MagicMock(return_value={})
        self.app.event_bus = MagicMock()
        self.app.event_bus.publish = AsyncMock()

        self.module = MagicMock()
        self.module.app = self.app
        self.module.name = "base"
        self.module.execute_filter = AsyncMock(return_value={"allowed": True})

        self.app.module_manager = MagicMock()
        self.app.module_manager.modules = {"base": self.module}
        self.app.module_manager.get_module = MagicMock(return_value=self.module)

    def _create_request(self, query=None, params=None, json_body=None):
        req = MagicMock(spec=Request)
        req.module = self.module
        req.app = self.app
        req.query = query or {}
        req.params = params or {}
        req.json = json_body or {}
        req.get_json = MagicMock(return_value=req.json)
        req.form = {}
        req.files = {}
        req.headers = {}
        req.type_request = "api"
        req.data_context = {}
        user = {"username": "admin", "is_sudo": True, "user_id": "usr-sudo"}
        req.get_session = MagicMock(side_effect=lambda k: user if k in ("user_payload", "user") else None)
        return req

    async def test_111_scenario_1_multi_branch_multi_currency_dashboard(self):
        """
        Scénario 1 : Tableau de bord utilisateur ERP multi-succursales et multi-devises.
        Enchaînement :
        1. Sélection de la succursale active (Agence Paris, devise EUR).
        2. Chargement de la devise de travail et vérification de la correspondance.
        3. Filtrage des collaborateurs rattachés à cette agence.
        """
        branch_paris = create_mock_branch("b-paris", "Siège Paris", "HQ-PARIS", currency_code="EUR")
        user_paris = create_mock_user("usr-p1", "claire", "claire@melodi.local")

        # 1. Sélection de la succursale
        req_branch = self._create_request(query={"search": "Paris"})
        res_branch = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockBranchRepo, \
             patch("modules.melodi_branches.controllers.api.SettingRepository") as MockSetting:
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[branch_paris])
            MockSetting.return_value.get_setting = AsyncMock(return_value="b-paris")

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branches(req_branch, res_branch)
                status, body_b = await extract_response_data(c_res, res_branch)

        self.assertEqual(status, 200)
        self.assertEqual(body_b["data"][0]["branch_id"], "b-paris")
        self.assertEqual(body_b["data"][0]["currency_code"], "EUR")

        # 2. Vérification de la devise EUR
        curr_eur = MagicMock(code="EUR", name="Euro", symbol="€", is_active=True, rate=1.0)
        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [curr_eur]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req_curr = self._create_request()
        res_curr = Response()

        with patch("base.controllers.api.settings.SettingRepository") as MockSetting:
            MockSetting.return_value.get_setting = AsyncMock(return_value="EUR")

            async with self.quart_app.app_context():
                c_res = await SettingsAPIController.get_currencies(req_curr, res_curr)
                status, body_c = await extract_response_data(c_res, res_curr)

        self.assertEqual(body_c["default_currency"], "EUR")

        # 3. Récupération des utilisateurs rattachés
        req_users = self._create_request()
        res_users = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_all_users = AsyncMock(return_value=[user_paris])
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[])
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[branch_paris])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[branch_paris])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_users(req_users, res_users)
                status, body_u = await extract_response_data(c_res, res_users)

        self.assertEqual(len(body_u["data"]), 1)
        self.assertIn("Siège Paris", body_u["data"][0]["branches"])

    async def test_112_scenario_2_multilingual_contact_geo_directory(self):
        """
        Scénario 2 : Répertoire de contacts multi-lingue avec filtrage géographique complet.
        Enchaînement :
        1. Consultation de la langue active (fr).
        2. Cascade géographique : Cameroun (CMR) -> Région Littoral -> Douala.
        3. Filtrage des contacts clients domiciliés dans cette ville.
        """
        # 1. Résolution de langue
        req_lang = self._create_request(query={"lang": "fr"})
        res_lang = Response()

        with patch("base.controllers.api.languages.LanguageService") as MockLangService:
            MockLangService.return_value.get_available_languages_list.return_value = [{"code": "fr", "name": "Français"}]

            async with self.quart_app.app_context():
                c_res = await LanguagesAPIController.get_languages_api(req_lang, res_lang)
                status, body_lang = await extract_response_data(c_res, res_lang)

        self.assertEqual(body_lang["data"]["current_lang"], "fr")

        # 2. Cascade pays -> région -> ville
        country_cm = MagicMock()
        region_lt = MagicMock()
        region_lt.to_dict.return_value = {"id": 100, "country_id": "CMR", "name": "Littoral"}
        city_dla = MagicMock()
        city_dla.to_dict.return_value = {"id": 1000, "region_id": 100, "name": "Douala"}

        session = AsyncMock()
        c_res_mock = MagicMock()
        c_res_mock.scalar_one_or_none.return_value = country_cm
        r_res_mock = MagicMock()
        r_res_mock.scalars.return_value.all.return_value = [region_lt]
        r_single_mock = MagicMock()
        r_single_mock.scalar_one_or_none.return_value = region_lt
        city_res_mock = MagicMock()
        city_res_mock.scalars.return_value.all.return_value = [city_dla]

        session.execute = AsyncMock(side_effect=[c_res_mock, r_res_mock, r_single_mock, city_res_mock])
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req_reg = self._create_request(params={"country_id": "CMR"})
        res_reg = Response()
        req_city = self._create_request(params={"region_id": "100"})
        res_city = Response()

        async with self.quart_app.app_context():
            await GeoAPIController.regions(req_reg, res_reg)
            c_res_c = await GeoAPIController.cities(req_city, res_city)
            _, body_city = await extract_response_data(c_res_c, res_city)

        self.assertEqual(body_city["data"][0]["name"], "Douala")

        # 3. Filtrage du contact client à Douala
        contact_cm = create_mock_contact("c-cm", "Société Douala", is_person=False, contact_type="company")
        contact_cm.country_id = "CMR"
        contact_cm.city_id = "1000"

        req_contact = self._create_request(query={"type": "company"})
        res_contact = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo:
            MockContactRepo.return_value.get_all_contacts = AsyncMock(return_value=[contact_cm])

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_contacts(req_contact, res_contact)
                status, body_contact = await extract_response_data(c_res, res_contact)

        self.assertEqual(status, 200)
        self.assertEqual(body_contact["data"][0]["name"], "Société Douala")
        self.assertEqual(body_contact["data"][0]["country_id"], "CMR")

    async def test_113_scenario_3_rbac_admin_filter_console(self):
        """
        Scénario 3 : Console d'administration RBAC et filtrage des habilitations.
        Enchaînement :
        1. Sélection du rôle 'Responsable Facturation'.
        2. Consultation et filtrage des permissions associées sous le module 'base'.
        3. Identification des utilisateurs bénéficiant de ces habilitations.
        """
        role_billing = MagicMock(role_id="r-bill", slug="billing_manager", name="Responsable Facturation", description="")
        role_billing.to_dict.return_value = {"id": "r-bill", "slug": "billing_manager", "name": "Responsable Facturation"}

        perm_invoice = MagicMock()
        perm_invoice.to_dict.return_value = {"id": "p-inv", "code": "base.invoicing:read", "name": "Factures", "module": "base"}

        user_billing = create_mock_user("usr-b1", "sophie", "sophie@melodi.local")

        # 1. Sélection rôle
        req_role = self._create_request(query={"search": "Facturation"})
        res_role = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[role_billing])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_roles_api(req_role, res_role)
                status, body_role = await extract_response_data(c_res, res_role)

        self.assertEqual(body_role["data"][0]["slug"], "billing_manager")

        # 2. Permissions sous le module 'base'
        req_perm = self._create_request(query={"search": "base"})
        res_perm = Response()

        with patch("base.controllers.api.entity_filters.RoleRepository") as MockRoleRepo:
            MockRoleRepo.return_value.get_all_permissions = AsyncMock(return_value=[perm_invoice])

            async with self.quart_app.app_context():
                c_res = await BaseEntitiesAPIController.get_permissions_api(req_perm, res_perm)
                status, body_perm = await extract_response_data(c_res, res_perm)

        self.assertEqual(body_perm["data"][0]["module"], "base")

        # 3. Utilisateur rattaché
        req_user = self._create_request(query={"role": "r-bill"})
        res_user = Response()

        with patch("base.controllers.api.users.UserRepository") as MockUserRepo, \
             patch("base.controllers.api.users.RoleRepository") as MockRoleRepo, \
             patch("base.controllers.api.users.BranchRepository") as MockBranchRepo:
            MockUserRepo.return_value.get_all_users = AsyncMock(return_value=[user_billing])
            MockRoleRepo.return_value.get_all_roles = AsyncMock(return_value=[role_billing])
            MockRoleRepo.return_value.get_user_roles = AsyncMock(return_value=["r-bill"])
            MockBranchRepo.return_value.get_all_branches = AsyncMock(return_value=[])
            MockBranchRepo.return_value.get_user_branches = AsyncMock(return_value=[])

            async with self.quart_app.app_context():
                c_res = await UsersAPIController.get_users(req_user, res_user)
                status, body_u = await extract_response_data(c_res, res_user)

        self.assertEqual(len(body_u["data"]), 1)
        self.assertEqual(body_u["data"][0]["username"], "sophie")

    async def test_114_scenario_4_media_picker_across_branches(self):
        """
        Scénario 4 : Sélection et affectation de médias de marque à travers les succursales.
        Enchaînement :
        1. Recherche et sélection d'un média visuel (logo/bannière) via le media picker.
        2. Récupération des succursales cibles.
        3. Association du média sélectionné à la fiche succursale.
        """
        media_logo = {
            "media_id": "m-logo-hq",
            "filename": "hq_banner.jpg",
            "mime_type": "image/jpeg",
            "url": "/storage/media/hq_banner.jpg",
            "thumbnail_url": "/storage/media/thumb_hq_banner.jpg"
        }
        res_media = {"items": [media_logo], "total": 1, "page": 1, "per_page": 20, "total_pages": 1}

        # 1. Sélection média
        req_media = self._create_request(query={"search": "banner", "type": "image"})
        res_media_obj = Response()

        with patch("modules.melodi_media.controllers.api.MediaService") as MockMediaService:
            MockMediaService.return_value.list_media = AsyncMock(return_value=res_media)

            async with self.quart_app.app_context():
                c_res = await MediaAPIController.list_media_api(req_media, res_media_obj)
                status, body_m = await extract_response_data(c_res, res_media_obj)

        self.assertEqual(body_m["data"][0]["media_id"], "m-logo-hq")

        # 2. Récupération succursale
        branch_hq = create_mock_branch("b-hq", "Siège Social", "HQ")
        branch_hq.images_media_ids = [body_m["data"][0]["media_id"]]

        req_branch = self._create_request(query={"branch_id": "b-hq"})
        res_branch = Response()

        with patch("modules.melodi_branches.controllers.api.BranchRepository") as MockBranchRepo:
            MockBranchRepo.return_value.get_branch_by_id = AsyncMock(return_value=branch_hq)

            async with self.quart_app.app_context():
                c_res = await BranchesAPIController.get_branch_detail(req_branch, res_branch)
                status, body_b = await extract_response_data(c_res, res_branch)

        self.assertEqual(body_b["data"]["branch_id"], "b-hq")

    async def test_115_scenario_5_standalone_location_selector_form(self):
        """
        Scénario 5 : Formulaire autonome avec sélecteurs de pays et de ville isolés.
        Enchaînement :
        1. Sélection autonome d'un pays dans la liste complète sans cascade obligatoire.
        2. Sélection d'une ville autonome par autocomplétion.
        3. Enregistrement des données géographiques dans la fiche contact.
        """
        # 1. Liste pays autonome
        country_fr = MagicMock()
        country_fr.to_dict.return_value = {"id": "FRA", "code_iso": "FRA", "name": "France"}

        session = AsyncMock()
        res_mock = MagicMock()
        res_mock.scalars.return_value.all.return_value = [country_fr]
        session.execute = AsyncMock(return_value=res_mock)
        ctx = MagicMock()
        ctx.__aenter__ = AsyncMock(return_value=session)
        ctx.__aexit__ = AsyncMock(return_value=None)
        self.app.db = MagicMock()
        self.app.db.get_session.return_value = ctx

        req_countries = self._create_request()
        res_countries = Response()

        async with self.quart_app.app_context():
            c_res = await GeoAPIController.countries(req_countries, res_countries)
            status, body_countries = await extract_response_data(c_res, res_countries)

        self.assertEqual(body_countries["data"][0]["code_iso"], "FRA")

        # 2. Enregistrement contact avec localisation autonome
        contact_updated = create_mock_contact("c-standalone", "Marc Voisin")
        contact_updated.country_id = "FRA"
        contact_updated.city_id = "PARIS"

        req_contact = self._create_request(query={"id": "c-standalone"})
        res_contact = Response()

        with patch("modules.melodi_contacts.controllers.api.ContactRepository") as MockContactRepo:
            MockContactRepo.return_value.get_contact_by_id = AsyncMock(return_value=contact_updated)

            async with self.quart_app.app_context():
                c_res = await ContactsAPIController.get_contact_detail(req_contact, res_contact)
                status, body_c = await extract_response_data(c_res, res_contact)

        self.assertEqual(body_c["data"]["country_id"], "FRA")
        self.assertEqual(body_c["data"]["city_id"], "PARIS")


# =============================================================================
# COMPATIBILITÉ : Templates Jinja2, PageBuilder & Compilation TypeScript
# =============================================================================

class TestFilterCompatibilityAndBuild(unittest.TestCase):
    """
    Vérification de l'intégrité des templates Jinja2 rétro-compatibles,
    de l'enregistrement PageBuilder dans base.components et de la compilation TypeScript.
    """

    def test_116_component_registry_definitions(self):
        """Vérifie que les fonctions de composants filtres dans base.components retournent des instances PageBuilder."""
        from base.components import (
            branch_filter_comp,
            geo_filter_comp,
            country_filter_comp,
            currency_filter_comp,
            language_filter_comp,
            media_picker_comp,
            user_filter_comp,
            contact_filter_comp,
            role_filter_comp,
            permission_filter_comp,
        )

        for comp_fn, name in [
            (branch_filter_comp, "branch_filter"),
            (geo_filter_comp, "geo_filter"),
            (country_filter_comp, "country_filter"),
            (currency_filter_comp, "currency_filter"),
            (language_filter_comp, "language_filter"),
            (media_picker_comp, "media_picker"),
            (user_filter_comp, "user_filter"),
            (contact_filter_comp, "contact_filter"),
            (role_filter_comp, "role_filter"),
            (permission_filter_comp, "permission_filter"),
        ]:
            comp = comp_fn()
            self.assertEqual(comp.name, name)
            self.assertEqual(comp.module_name, "base")

    def test_117_jinja2_filter_templates_exist(self):
        """Vérifie que les gabarits Jinja2 des filtres réutilisables existent tous sur le disque."""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        filters_dir = os.path.join(base_dir, "base", "templates", "components", "filters")

        expected_templates = [
            "branch_filter.html",
            "contact_filter.html",
            "geo_filter.html",
            "country_filter.html",
            "currency_filter.html",
            "language_filter.html",
            "media_picker.html",
            "permission_filter.html",
            "role_filter.html",
            "user_filter.html",
        ]

        for tpl_name in expected_templates:
            tpl_path = os.path.join(filters_dir, tpl_name)
            self.assertTrue(os.path.isfile(tpl_path), f"Le template Jinja2 {tpl_name} est introuvable à {tpl_path}")

    def test_118_jinja2_branch_filter_template_rendering(self):
        """Vérifie le rendu Jinja2 de branch_filter.html avec son wrapper rétro-compatible."""
        import jinja2

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        filters_dir = os.path.join(base_dir, "base", "templates", "components", "filters")

        loader = jinja2.FileSystemLoader(filters_dir)
        env = jinja2.Environment(loader=loader)
        # Mock de la fonction t() de traduction
        env.globals["t"] = lambda k, d=None: d or k

        template = env.get_template("branch_filter.html")
        rendered = template.render(
            selected_branch="b-123",
            label="Succursale",
            show_label=True,
            allow_all=True
        )

        self.assertIn('data-melodi-filter="branch"', rendered)
        self.assertIn('data-param="branch_id"', rendered)
        self.assertIn('melodi-branch-select', rendered)
        self.assertIn('data-initial-selected="b-123"', rendered)

    def test_118_b_jinja2_country_filter_rendering(self):
        """Vérifie le rendu Jinja2 de country_filter.html avec melodi-country-select."""
        import jinja2

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        filters_dir = os.path.join(base_dir, "base", "templates", "components", "filters")

        loader = jinja2.FileSystemLoader(filters_dir)
        env = jinja2.Environment(loader=loader)
        template = env.get_template("country_filter.html")
        rendered = template.render(selected_country="CMR", label="Pays d'origine")

        self.assertIn('data-melodi-filter="country"', rendered)
        self.assertIn('melodi-country-select', rendered)
        self.assertIn('data-initial-selected="CMR"', rendered)

    def test_118_c_jinja2_currency_filter_rendering(self):
        """Vérifie le rendu Jinja2 de currency_filter.html avec melodi-currency-select."""
        import jinja2

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        filters_dir = os.path.join(base_dir, "base", "templates", "components", "filters")

        loader = jinja2.FileSystemLoader(filters_dir)
        env = jinja2.Environment(loader=loader)
        template = env.get_template("currency_filter.html")
        rendered = template.render(selected_currency="XAF", label="Devise de compte")

        self.assertIn('data-melodi-filter="currency"', rendered)
        self.assertIn('melodi-currency-select', rendered)
        self.assertIn('data-initial-selected="XAF"', rendered)

    def test_118_d_jinja2_language_filter_rendering(self):
        """Vérifie le rendu Jinja2 de language_filter.html avec melodi-language-select."""
        import jinja2

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        filters_dir = os.path.join(base_dir, "base", "templates", "components", "filters")

        loader = jinja2.FileSystemLoader(filters_dir)
        env = jinja2.Environment(loader=loader)
        template = env.get_template("language_filter.html")
        rendered = template.render(selected_language="fr", label="Langue système")

        self.assertIn('data-melodi-filter="language"', rendered)
        self.assertIn('melodi-language-select', rendered)
        self.assertIn('data-initial-selected="fr"', rendered)

    def test_119_typescript_component_files_exist(self):
        """Vérifie que les composants filtres TypeScript sont présents dans base/static/components/."""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        components_dir = os.path.join(base_dir, "base", "static", "components")

        ts_files = [
            "index.ts",
            "melodi-branch-select.ts",
            "melodi-contact-select.ts",
            "melodi-geo-cascade.ts",
            "melodi-country-select.ts",
            "melodi-region-select.ts",
            "melodi-city-select.ts",
            "melodi-currency-select.ts",
            "melodi-language-select.ts",
            "melodi-media-picker.ts",
        ]

        for fname in ts_files:
            fpath = os.path.join(components_dir, fname)
            self.assertTrue(os.path.isfile(fpath), f"Le fichier TypeScript {fname} doit exister dans base/static/components/")

    def test_120_typescript_compilation_clean(self):
        """Vérifie que la compilation TypeScript (npm run build:ts) s'exécute avec 0 erreur."""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        res = subprocess.run(["npm", "run", "build:ts"], cwd=base_dir, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"npm run build:ts a échoué :\n{res.stderr}\n{res.stdout}")
        self.assertIn("compilé(s) avec succès", res.stdout)


if __name__ == "__main__":
    unittest.main()
