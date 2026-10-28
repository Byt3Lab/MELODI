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
