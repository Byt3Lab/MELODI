import os
import hashlib
from core.config import Config
from core.application import Application
from core.utils import get_config

def test_startup_generates_requirements_hash():
    app = Application()
    config_file = os.path.join(app.config.PATH_DIR_CONFIG, "core_requirements_hash.config")
    assert os.path.exists(config_file)
    
    val = get_config("requirements_hash")
    assert val is not None
    
    req_file = os.path.join(app.config.PATH_DIR_RACINE, "requirements.txt")
    if os.path.exists(req_file):
        with open(req_file, "rb") as f:
            expected = hashlib.sha256(f.read()).hexdigest().strip()
        assert expected == val.strip()

if __name__ == "__main__":
    test_startup_generates_requirements_hash()
    print("test_startup_generates_requirements_hash passed!")

