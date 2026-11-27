from __future__ import annotations

import pytest
from base.services.install_service import InstallService


class DummyModule:
    class DummyApp:
        class DummyConfig:
            LANG = "fr"
            TIME_ZONE = "UTC"
            PREFIX_TABLE = "ml_"
            CURRENCY = "XAF"
            infos_org = {}
            def is_installed(self):
                return False
            def is_finish_install(self):
                return False
            def is_installing(self):
                return True
            def set_db_config(self, mapping):
                pass
        config = DummyConfig()
        booted_mode = "installer"
    app = DummyApp()


def test_validate_form_data_with_lang_and_timezone_only():
    service = InstallService(DummyModule())
    
    # Valid payload with only language and timezone in app_config (no org / hq info needed)
    valid_payload = {
        "db_config": {
            "provider": "postgresql",
            "host": "localhost",
            "port": "5432",
            "user": "gaetant",
            "password": "root",
            "name": "melodi_db"
        },
        "admin_user": {
            "username": "admin",
            "email": "admin@example.com",
            "password": "password123",
            "first_name": "John",
            "last_name": "Doe"
        },
        "app_config": {
            "lang": "fr",
            "time_zone": "Africa/Douala"
        }
    }
    
    assert service.validate_form_data(valid_payload) is True
    # Verify defaults were added to app_config
    assert valid_payload["app_config"]["country"] == "CM"
    assert valid_payload["app_config"]["prefix_table"] == "ml_"


def test_validate_form_data_rejects_missing_lang_or_timezone():
    service = InstallService(DummyModule())
    
    # Missing time_zone
    invalid_payload = {
        "db_config": {
            "provider": "postgresql",
            "host": "localhost",
            "port": "5432",
            "user": "gaetant",
            "password": "root",
            "name": "melodi_db"
        },
        "admin_user": {
            "username": "admin",
            "email": "admin@example.com",
            "password": "password123",
            "first_name": "John",
            "last_name": "Doe"
        },
        "app_config": {
            "lang": "fr",
            "time_zone": ""
        }
    }
    
    assert service.validate_form_data(invalid_payload) is False


def test_validate_form_data_rejects_missing_admin():
    service = InstallService(DummyModule())
    
    invalid_payload = {
        "db_config": {
            "provider": "postgresql",
            "host": "localhost",
            "port": "5432",
            "user": "gaetant",
            "password": "root",
            "name": "melodi_db"
        },
        "admin_user": {
            "username": "",
            "email": "admin@example.com",
            "password": "123",
            "first_name": "John",
            "last_name": "Doe"
        },
        "app_config": {
            "lang": "en",
            "time_zone": "UTC"
        }
    }
    
    assert service.validate_form_data(invalid_payload) is False
