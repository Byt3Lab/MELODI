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


def test_transitive_dependencies_and_isolation_runtime():
    """
    Vérifie la détection des dépendances transitives (Requires-Dist)
    et l'isolation contextuelle multi-versions (ex: Pillow 13.0.0 partagé vs Pillow 10.4.0 isolé).
    """
    base_dir = Path(__file__).resolve().parent.parent
    cvm = CentralVendorManager.get_instance(base_dir)
    cvm.init_environment()

    # 1. Vérifier le graphe transitif
    status = cvm.get_status()
    shared = status["shared_packages"]
    assert "fpdf2" in shared
    assert "pillow" in shared
    assert "fonttools" in shared

    # Pillow et fonttools doivent être identifiés comme transitifs requis par fpdf2
    assert shared["pillow"]["is_transitive"] is True
    assert "fpdf2" in shared["pillow"]["required_by_packages"]
    assert shared["fonttools"]["is_transitive"] is True
    assert "fpdf2" in shared["fonttools"]["required_by_packages"]

    # Zéro faux orphelin
    assert "pillow" not in status["orphans"]
    assert "fonttools" not in status["orphans"]

    # 2. Vérifier l'isolation de melodi_barcode
    isolated = status["isolated_modules"]
    if "melodi_barcode" in isolated:
        assert "pillow" in isolated["melodi_barcode"]

        # 3. Vérifier le runtime dual-version
        import PIL
        shared_ver = getattr(PIL, "__version__", None)
        assert shared_ver is not None

        from modules.melodi_barcode.module import BarcodeModule
        isolated_info = BarcodeModule.check_pillow_runtime()

        # Le module melodi_barcode doit utiliser sa version privée
        assert isolated_info["pil_version"] == "10.4.0"
        assert "vendor/isolated/melodi_barcode" in isolated_info["pil_file"]

        # Le scope global doit toujours être intact sur la version partagée
        import PIL
        assert getattr(PIL, "__version__", None) == shared_ver

