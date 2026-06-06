
import asyncio
import os
import shutil
import json
import zipfile
from unittest.mock import MagicMock, AsyncMock

# Add current dir to path to import local modules
import sys
sys.path.append(os.getcwd())

from base.services.module_service import ModuleService

async def test_update():
    print("Starting verification test...")
    
    # Mocking self.app and dependencies
    app = MagicMock()
    app.config = MagicMock()
    app.config.PATH_DIR_RACINE = os.getcwd()
    app.config.PATH_DIR_CORE = os.path.join(app.config.PATH_DIR_RACINE, "core")
    app.config.PATH_DIR_BASE = os.path.join(app.config.PATH_DIR_RACINE, "base")
    app.config.PATH_DIR_STORAGE_TEMP = os.path.join(app.config.PATH_DIR_RACINE, "storage", "temp")
    app.config.PATH_DIR_STORAGE_BACKUPS = os.path.join(app.config.PATH_DIR_RACINE, "storage", "backups")
    
    app.module_manager = MagicMock()
    app.module_manager.get_module_infos.return_value = {"version": "1.0.0"}
    app.module_manager.check_compatibility.return_value = False # i.e. NOT <= (new version is higher)
    app.module_manager.list_modules_installs = ["base"]

    service = ModuleService(module=MagicMock(app=app))

    # Mock file_storage
    file_storage = AsyncMock()
    file_storage.filename = "test_core_update.zip"
    
    # Use the zip we just created
    zip_path = os.path.abspath("storage/temp/test_core_update.zip")
    
    async def mock_save(path):
        shutil.copy2(zip_path, path)
    
    file_storage.save = mock_save

    # Test 1: Successful update (superior version)
    print("\nTest 1: Normal update (v1.1.0 > v1.0.0)")
    success, message = await service.extract_and_update_core_zip(file_storage, options={"allow_backup": True, "allow_upgrade": False})
    print(f"Success: {success}, Message: {message}")
    
    # Verification of files
    if success:
        # Check if main.py content changed
        with open("main.py", "r") as f:
            content = f.read()
            if "updated main" in content:
                print("main.py updated successfully!")
            else:
                print("main.py NOT updated!")
                
        # Check backup
        backups = os.listdir("storage/backups")
        if any("melodi_erp_backup" in b for b in backups):
            print(f"Backup created: {backups}")
        else:
            print("Backup NOT found!")

    # Test 2: Downgrade attempt without allow_upgrade
    print("\nTest 2: Downgrade attempt (v0.9.0 < v1.1.0)")
    # Re-mock current version
    app.module_manager.get_module_infos.return_value = {"version": "1.1.0"}
    app.module_manager.check_compatibility.return_value = True # i.e. IS <= (v0.9.0 <= v1.1.0)
    
    # Create a downgrade zip
    os.makedirs("storage/temp/test_update_downgrade/melodi_erp/base", exist_ok=True)
    with open("storage/temp/test_update_downgrade/melodi_erp/base/infos.json", "w") as f:
        json.dump({"name": "base", "version": "0.9.0"}, f)
    with open("storage/temp/test_update_downgrade/melodi_erp/base/module.py", "w") as f: f.write("")
    os.makedirs("storage/temp/test_update_downgrade/melodi_erp/core", exist_ok=True)
    
    downgrade_zip = os.path.abspath("storage/temp/test_downgrade.zip")
    with zipfile.ZipFile(downgrade_zip, 'w') as z:
        for root, dirs, files in os.walk("storage/temp/test_update_downgrade"):
            for file in files:
                rel_path = os.path.relpath(os.path.join(root, file), "storage/temp/test_update_downgrade")
                z.write(os.path.join(root, file), rel_path)
    
    file_storage.filename = "test_downgrade.zip"
    file_storage.save = lambda path: shutil.copy2(downgrade_zip, path)

    success, message = await service.extract_and_update_core_zip(file_storage, options={"allow_backup": True, "allow_upgrade": False})
    print(f"Success: {success}, Message: {message}")
    if not success and "n'est pas supérieure" in message:
        print("Downgrade blocked correctly.")

    # Cleanup: restore main.py if it was changed (or just let the user know)
    print("\nTests completed.")

if __name__ == "__main__":
    # Create a backup of current main.py to be safe
    shutil.copy2("main.py", "main.py.bak")
    try:
        asyncio.run(test_update())
    finally:
        # Restore main.py
        shutil.move("main.py.bak", "main.py")
