import os
import hashlib
from core.config import Config
from core.application import Application

def test_startup_generates_requirements_hash():
    app = Application()
    hash_file = os.path.join(app.config.PATH_DIR_CONFIG, "requirements.hash")
    assert os.path.exists(hash_file)
    
    req_file = os.path.join(app.config.PATH_DIR_RACINE, "requirements.txt")
    if os.path.exists(req_file):
        with open(req_file, "rb") as f:
            expected = hashlib.sha256(f.read()).hexdigest().strip()
        with open(hash_file, "r") as f:
            actual = f.read().strip()
        assert expected == actual

if __name__ == "__main__":
    test_startup_generates_requirements_hash()
    print("test_startup_generates_requirements_hash passed!")

