import pytest
import os
import sys
import tempfile
import json
from pathlib import Path
from core.module.vendor_manager import CentralVendorManager, ScopedVendorImporter

def test_central_vendor_manager_lifecycle():
    with tempfile.TemporaryDirectory() as tmpdir:
        vendor_mgr = CentralVendorManager(tmpdir)
        vendor_mgr.init_environment()

        assert vendor_mgr.vendor_dir.is_dir()
        assert vendor_mgr.isolated_dir.is_dir()
        assert vendor_mgr.manifest_file.is_file()

        manifest = vendor_mgr.load_manifest()
        assert "packages" in manifest
        assert "isolated" in manifest

        # Create a mock module folder with infos.json
        mod_dir = Path(tmpdir) / "modules" / "melodi_dummy"
        mod_dir.mkdir(parents=True)
        infos_path = mod_dir / "infos.json"
        infos_path.write_text(json.dumps({
            "name": "melodi_dummy",
            "depends_python": ["fakepkg>=1.0.0"]
        }))

        # Test parsing dependencies
        deps = vendor_mgr.parse_module_dependencies(mod_dir)
        assert deps == ["fakepkg>=1.0.0"]

        # Resolve dependencies (auto_install=False so we don't call pip)
        res = vendor_mgr.resolve_module_dependencies("melodi_dummy", mod_dir, auto_install=False)
        assert "resolved" in res
        assert "isolated" in res
        assert "errors" in res

        # Test get_status
        status = vendor_mgr.get_status()
        assert "shared_packages" in status
        assert "isolated_modules" in status

        # Test unregister
        vendor_mgr.unregister_module("melodi_dummy", clean_orphans=False)
        manifest_after = vendor_mgr.load_manifest()
        assert "melodi_dummy" not in manifest_after.get("isolated", {})
