import pytest
import asyncio
from core.application import Application
from core import (
    save_config_db,
    get_config_db,
    delete_config_db,
    config_exists_db,
)
from core.module import Module


@pytest.fixture
async def app_instance():
    app = Application()
    app.db.init_database()
    yield app
    await app.db.close_engine()


@pytest.mark.anyio
async def test_save_and_get_config_db(app_instance):
    key = "test_config_db_simple"
    value = "simple_value_12345"

    try:
        # 1. Sauvegarde
        await save_config_db(key, value)

        # 2. Vérification d'existence
        exists = await config_exists_db(key)
        assert exists is True

        # 3. Récupération
        fetched = await get_config_db(key)
        assert fetched == value

    finally:
        # 4. Suppression et nettoyage
        deleted = await delete_config_db(key)
        assert deleted is True
        assert await config_exists_db(key) is False
        assert await get_config_db(key) is None


@pytest.mark.anyio
async def test_json_serialization_and_auto_json(app_instance):
    key = "test_config_db_json"
    data = {
        "version": 1,
        "features": ["billing", "pos"],
        "enabled": True,
        "meta": {"threshold": 42.5}
    }

    try:
        # 1. Sauvegarde d'un dict (auto-sérialisé en JSON)
        await save_config_db(key, data)

        # 2. Lecture brute (doit être une chaîne JSON)
        raw = await get_config_db(key)
        assert isinstance(raw, str)
        assert '"billing"' in raw

        # 3. Lecture avec auto_json=True
        parsed = await get_config_db(key, auto_json=True)
        assert isinstance(parsed, dict)
        assert parsed == data
        assert parsed["features"] == ["billing", "pos"]
        assert parsed["enabled"] is True

    finally:
        await delete_config_db(key)


@pytest.mark.anyio
async def test_prefix_handling_and_fallback(app_instance):
    param = "test_item"
    prefix = "melodi_unit_test"
    expected_full_key = "melodi_unit_test_test_item"
    val_pref = "value_with_prefix"

    try:
        # 1. Sauvegarde avec préfixe
        await save_config_db(param, val_pref, prefix=prefix)

        # 2. Récupération avec préfixe
        fetched = await get_config_db(param, prefix=prefix)
        assert fetched == val_pref

        # 3. Récupération directe avec la clé complète
        fetched_direct = await get_config_db(expected_full_key)
        assert fetched_direct == val_pref

        # 4. Test du fallback : clé sauvegardée sans préfixe
        bare_param = "test_bare_fallback"
        bare_val = "bare_value_99"
        await save_config_db(bare_param, bare_val)

        # Lecture avec préfixe inexistant -> retombe sur bare_param
        fallback_val = await get_config_db(bare_param, prefix="some_non_existing_prefix")
        assert fallback_val == bare_val

        await delete_config_db(bare_param)

    finally:
        await delete_config_db(param, prefix=prefix)
        assert await config_exists_db(param, prefix=prefix) is False


@pytest.mark.anyio
async def test_default_value_when_not_found(app_instance):
    non_existing = "param_completely_unknown_9999"
    default_val = {"status": "default_fallback"}

    # Ne doit pas exister
    assert await config_exists_db(non_existing) is False

    # Doit retourner le default
    val = await get_config_db(non_existing, default=default_val)
    assert val == default_val

    # Suppression d'une clé inexistante retourne False
    deleted = await delete_config_db(non_existing)
    assert deleted is False


@pytest.mark.anyio
async def test_transactional_session_support(app_instance):
    key = "test_transac_key"
    val = "transac_value"

    async with app_instance.db.get_session() as session:
        # Sauvegarde sur la session
        await save_config_db(key, val, session=session)
        await session.commit()

    async with app_instance.db.get_session() as session:
        # Lecture sur la session
        fetched = await get_config_db(key, session=session)
        assert fetched == val

        # Suppression sur la session
        deleted = await delete_config_db(key, session=session)
        assert deleted is True
        await session.commit()

    assert await config_exists_db(key) is False


@pytest.mark.anyio
async def test_application_helper_methods(app_instance):
    key = "test_app_helper"
    val = "app_level_value"

    try:
        await app_instance.save_config_db(key, val)
        assert await app_instance.config_exists_db(key) is True
        assert await app_instance.get_config_db(key) == val
    finally:
        assert await app_instance.delete_config_db(key) is True
        assert await app_instance.config_exists_db(key) is False


@pytest.mark.anyio
async def test_module_helper_methods(app_instance):
    # Simuler une instance de Module
    class DummyModule(Module):
        def __init__(self):
            super().__init__(name="dummy", type_module="business", router_name="dummy")
            self.dirname = "melodi_dummy"
            self.app = app_instance

    module = DummyModule()
    param = "dummy_token"
    val = "secret_tok_777"

    try:
        # Sauvegarde via le module (préfixe automatique 'melodi_dummy')
        await module.save_config_db(param, val)

        # Vérification via le module
        assert await module.config_exists_db(param) is True
        assert await module.get_config_db(param) == val

        # Vérification que la clé en base porte bien le préfixe du module
        global_val = await get_config_db("melodi_dummy_dummy_token")
        assert global_val == val

    finally:
        assert await module.delete_config_db(param) is True
        assert await module.config_exists_db(param) is False


@pytest.mark.anyio
async def test_migrated_core_configs(app_instance):
    # Exécuter l'injection et la migration des settings
    await app_instance.inject_org_settings()

    # Vérifier que les paramètres régionaux et applicatifs sont chargés
    assert app_instance.config.CURRENCY == "XAF"
    assert app_instance.config.LANG == "fr"
    assert app_instance.config.TIME_ZONE == "Africa/Douala"
    assert app_instance.config.COUNTRY == "CM"
    assert app_instance.website_manager.site_active in ("melodi_hub", "byt3lab", "base")

    # Vérifier que les configurations migrées sont lisibles via l'API DB
    assert await get_config_db("currency") == "XAF"
    assert (await get_config_db("site_active")) in ("melodi_hub", "byt3lab", "base")
    assert await get_config_db("task_backend") == "internal"
    
    modules_on = await get_config_db("modules_on", auto_json=True)
    assert isinstance(modules_on, list)
    assert "melodi_treasury" in modules_on

