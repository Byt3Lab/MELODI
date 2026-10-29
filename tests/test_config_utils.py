import os
import pytest
from core.utils import save_config, get_config, delete_config, config_exists
from core.config import PATH_DIR_CONFIG

def test_save_and_get_config():
    param = "test_custom_param"
    value = "test_custom_value_123"

    try:
        # Save config
        save_config(param, value)
        
        # Verify file on disk
        expected_file = os.path.join(PATH_DIR_CONFIG, f"core_{param}.config")
        assert os.path.exists(expected_file)
        
        # Verify no .txt / .json duplicate was created
        assert not os.path.exists(os.path.join(PATH_DIR_CONFIG, f"{param}.txt"))
        assert not os.path.exists(os.path.join(PATH_DIR_CONFIG, f"{param}.json"))

        # Verify get_config
        assert get_config(param) == value
        assert config_exists(param) is True

    finally:
        # Cleanup
        assert delete_config(param) is True
        assert config_exists(param) is False
        assert get_config(param) is None
        assert not os.path.exists(os.path.join(PATH_DIR_CONFIG, f"core_{param}.config"))

def test_delete_non_existent_config():
    assert delete_config("non_existent_param_999xyz") is False
    assert config_exists("non_existent_param_999xyz") is False
    assert get_config("non_existent_param_999xyz", default="fallback") == "fallback"

def test_install_three_states_and_prefix():
    from core.config import Config
    from core import get_prefix_table

    cfg = Config()
    original_install = get_config("install")

    try:
        # 1. State: finish_install
        save_config("install", "finish_install")
        assert cfg.is_finish_install() is True
        assert cfg.is_installed() is False
        assert cfg.is_installing() is True

        # 2. State: finish
        save_config("install", "finish")
        assert cfg.is_finish_install() is False
        assert cfg.is_installed() is True
        assert cfg.is_installing() is False

        # 3. State: installing
        save_config("install", "installing")
        assert cfg.is_finish_install() is False
        assert cfg.is_installed() is False
        assert cfg.is_installing() is True

        # Prefix fallback test
        assert get_prefix_table("base").endswith("base_")

    finally:
        if original_install is not None:
            save_config("install", original_install)
        else:
            delete_config("install")
