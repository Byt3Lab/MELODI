import pytest
import os
import json
from base.services.theme_service import ThemeService, SYSTEM_THEMES
from core.page_builder.theme import theme_manager


class MockSettingRepository:
    def __init__(self):
        self.store = {}

    async def get_setting(self, key, default=None):
        return self.store.get(key, default)

    async def set_setting(self, key, value):
        self.store[key] = value


@pytest.mark.anyio
async def test_theme_service_default_themes():
    service = ThemeService()
    service.setting_repo = MockSettingRepository()

    all_themes = await service.get_all_themes()
    assert "melodi" in all_themes
    assert "light" in all_themes
    assert "dark" in all_themes

    org_theme = await service.get_org_theme()
    assert org_theme == "melodi"
    assert all_themes["melodi"]["is_org_default"] is True


@pytest.mark.anyio
async def test_theme_service_toggle_and_set_org():
    service = ThemeService()
    service.setting_repo = MockSettingRepository()

    # Le thème melodi ne peut pas être désactivé
    cannot_disable_melodi = await service.toggle_theme("melodi", enable=False)
    assert cannot_disable_melodi is False

    # Désactiver le thème light
    res = await service.toggle_theme("light", enable=False)
    assert res is True
    disabled = await service.get_disabled_themes()
    assert "light" in disabled

    # Changer le thème de l'organisation en dark
    success = await service.set_org_theme("dark")
    assert success is True
    assert await service.get_org_theme() == "dark"

    # Vérifier que le thème de l'organisation actif ne peut pas être désactivé
    cannot_disable_org = await service.toggle_theme("dark", enable=False)
    assert cannot_disable_org is False


@pytest.mark.anyio
async def test_theme_service_save_and_delete_custom():
    service = ThemeService()
    service.setting_repo = MockSettingRepository()

    tokens = {
        "color_primary": "#059669",
        "color_primary_hover": "#047857",
        "color_accent": "#10b981",
        "color_bg": "#f0fdf4",
        "color_surface": "#ffffff",
        "color_text": "#064e3b",
        "color_border": "#a7f3d0",
        "radius_md": "12px"
    }

    # Tentative d'écraser un thème système -> interdit
    fail_res, msg = await service.save_theme("melodi", "Mon Melodi", "", tokens)
    assert fail_res is False

    # Sauvegarde d'un nouveau thème custom
    ok_res, msg = await service.save_theme(
        name="emerald_test",
        title="Thème Émeraude Test",
        description="Thème vert émeraude",
        tokens=tokens,
        is_dark=False
    )
    assert ok_res is True

    all_themes = await service.get_all_themes()
    assert "emerald_test" in all_themes
    assert all_themes["emerald_test"]["title"] == "Thème Émeraude Test"
    assert all_themes["emerald_test"]["is_system"] is False

    # Vérifier enregistrement dans theme_manager
    tm_def = theme_manager.get_theme("emerald_test")
    assert tm_def.name == "emerald_test"
    assert tm_def.title == "Thème Émeraude Test"

    # Suppression du thème custom
    del_ok, _ = await service.delete_custom_theme("emerald_test")
    assert del_ok is True

    all_themes_after = await service.get_all_themes()
    assert "emerald_test" not in all_themes_after


@pytest.mark.anyio
async def test_theme_translations_lookup():
    from core.utils.translation import t
    assert t("themes.title", lang="fr") == "Thèmes & Apparence"
    assert t("themes.title", lang="en") == "Themes & Appearance"
    assert t("themes.btn_new", lang="fr") == "Créer un thème"
    assert t("themes.btn_new", lang="en") == "Create Theme"
