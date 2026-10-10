import os
import json
import zipfile
import tempfile
import pytest
from core.utils.translation import Translation
from base.services.language_service import LanguageService
from core.page_builder import Page, Component
from core.routing import Request, Response


def test_translation_basic_and_cache(tmp_path):
    # Créer un faux dossier de langue
    langs_dir = tmp_path / "langs"
    fr_dir = langs_dir / "fr"
    fr_dir.mkdir(parents=True)
    en_dir = langs_dir / "en"
    en_dir.mkdir(parents=True)

    # Ecrire messages.json en fr et en
    (fr_dir / "messages.json").write_text(json.dumps({"btn.save": "Sauvegarder", "welcome": "Bienvenue"}), encoding="utf-8")
    (en_dir / "messages.json").write_text(json.dumps({"btn.save": "Save", "welcome": "Welcome"}), encoding="utf-8")

    # Ecrire infos.json
    (fr_dir / "infos.json").write_text(json.dumps({
        "code": "fr", "name": "Français", "version": "1.0.0", "min_module_version": "1.0.0", "max_module_version": "2.0.0"
    }), encoding="utf-8")

    tr = Translation(str(langs_dir), default_lang="fr")

    # Test méthode t()
    assert tr.t("btn.save", lang="fr") == "Sauvegarder"
    assert tr.t("btn.save", lang="en") == "Save"

    # Test fallback vers default_lang si clé absente en 'en'
    (fr_dir / "only_fr.json").write_text(json.dumps({"unique_key": "Unique FR"}), encoding="utf-8")
    assert tr.t("unique_key", lang="en") == "Unique FR"

    # Test fallback vers default string
    assert tr.t("missing.key", default="Par Défaut", lang="en") == "Par Défaut"

    # Test list_available_languages
    available = tr.list_available_languages()
    codes = [l["code"] for l in available]
    assert "fr" in codes
    assert "en" in codes

    fr_info = next(l for l in available if l["code"] == "fr")
    assert fr_info["name"] == "Français"
    assert fr_info["min_module_version"] == "1.0.0"


def test_language_service_compatibility():
    # Instancier sans module pour tester la logique pure de compatibilité
    svc = object.__new__(LanguageService)

    # 1. Compatible
    compat, msg = svc.check_version_compatibility("1.5.0", "1.0.0", "2.0.0")
    assert compat is True

    # 2. Trop ancien (< min)
    compat, msg = svc.check_version_compatibility("0.9.0", "1.0.0", "2.0.0")
    assert compat is False
    assert "minimum" in msg

    # 3. Trop récent (> max)
    compat, msg = svc.check_version_compatibility("2.5.0", "1.0.0", "2.0.0")
    assert compat is False
    assert "maximum" in msg

    # 4. Bornes non spécifiées
    compat, msg = svc.check_version_compatibility("3.0.0", None, None)
    assert compat is True


@pytest.mark.anyio
async def test_jinja2_translation_helpers_in_response(tmp_path):
    # Simuler un faux module avec translation
    langs_dir = tmp_path / "langs"
    fr_dir = langs_dir / "fr"
    fr_dir.mkdir(parents=True)
    (fr_dir / "messages.json").write_text(json.dumps({"hello": "Bonjour le monde"}), encoding="utf-8")

    class FakeApp:
        class Config:
            LANG = "fr"
        config = Config()
        class ModuleManager:
            modules = {}
        module_manager = ModuleManager()
        default_global_template_context = {}

    class FakeModule:
        app = FakeApp()
        translation = Translation(str(langs_dir), default_lang="fr")
        module_template_context = {}
        def t(self, key, default=None, filename=None, lang=None):
            return self.translation.t(key, default=default, filename=filename, lang=lang)

    fake_mod = FakeModule()
    fake_mod.app.module_manager.modules["test_mod"] = fake_mod

    # Tester le Response.render_page avec composant Jinja2
    res = Response()
    res.set_module(fake_mod)
    res.session = {"lang": "fr"}

    comp = Component("test_mod", "dummy", template_str="<h1>{{ t('hello') }}</h1><span>{{ _('hello') }}</span>")
    page = Page("Test", comp)

    html = await res.render_page(page)
    assert "Bonjour le monde" in html


@pytest.mark.anyio
async def test_switch_session_language_controller():
    from quart import Quart, session
    from base.controllers.web.languages import LanguagesWebController

    app = Quart(__name__)
    app.secret_key = "test-secret"

    async with app.test_request_context("/set-language?lang=en&redirect=/admin/base/languages"):
        req = object.__new__(Request)
        req.query = {"lang": "en", "redirect": "/admin/base/languages"}
        req.referrer = None

        res = Response()
        redirect_res = await LanguagesWebController.switch_session_language(req, res)

        assert session.get("lang") == "en"
        assert redirect_res.status_code == 302
        assert redirect_res.headers.get("Location") == "/admin/base/languages"


def test_set_language_route_registration():
    from base.module import Base
    from core.routing import Router, AdminRouter

    # Mock module and app
    class MockApp:
        class Config:
            LANG = "fr"
            PATH_DIR_BASE_MODULE = "base"
            PATH_DIR_MODULES = "modules"
        config = Config()
        class MockPrefixTable:
            def get(self, module_name):
                return "base_"
        prefix_table = MockPrefixTable()
        admin_router = AdminRouter(id="admin")
        public_router = Router(id="public")
        api_router = Router(id="api")
        api_admin_router = AdminRouter(id="api_admin", type_router="api")

    app = MockApp()
    mod = Base(name="base", router_name="base")
    mod.app = app
    mod.init(app, "base")

    mod.register_special_routes()

    # Verify /set-language is in public_router
    matched_handler, _, _, _, _ = app.public_router.match("set-language", "GET")
    assert matched_handler is not None

    # Verify /set-language is in admin_router
    matched_admin_handler, _, _, _ = app.admin_router.match("set-language", "GET")
    assert matched_admin_handler is not None


def test_base_page_dictionaries_and_translation():
    from core.utils.translation import t
    import os

    # Test global messages.json lookup
    assert t("common.users", lang="fr") == "Utilisateurs"
    assert t("common.users", lang="en") == "Users"

    # Test page-specific file admin_dashboard.json
    assert t("dashboard.title", lang="fr") == "Tableau de Bord"
    assert t("dashboard.title", lang="en") == "Dashboard"

    # Test page-specific file admin_modules.json
    assert t("modules.title", lang="fr") == "Gestion des modules"
    assert t("modules.title", lang="en") == "Module Management"

    # Test page-specific file admin_settings.json
    assert t("settings.title", lang="fr") == "Paramètres globaux"
    assert t("settings.title", lang="en") == "Global Settings"

    # Test page-specific file admin_users.json
    assert t("users.title", lang="fr") == "Utilisateurs & Agences"
    assert t("users.title", lang="en") == "Users & Branches"

