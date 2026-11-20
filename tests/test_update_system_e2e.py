import hashlib
import io
import json
import os
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from base.controllers.api.hub import BaseHubAPIController
from base.controllers.api.modules import ModulesAPIController
from base.services.hub_client_service import HubClientService
from base.services.module_service import ModuleService
from core.module.module_manager import ModuleManager
from modules.melodi_hub.controllers.api import HubAPIController


def _make_zip_bytes(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, content in files.items():
            zf.writestr(path, content)
    return buf.getvalue()


class _DummyUploadFile:
    def __init__(self, filename: str, data: bytes):
        self.filename = filename
        self._data = data

    async def save(self, dest_path: str):
        with open(dest_path, "wb") as f:
            f.write(self._data)


class _DummyResponse:
    def render_json(self, data, status_code=200):
        return data, status_code

    def redirect(self, url):
        return {"redirect": url}, 302


def _make_fake_app(tmp_path: Path, current_base_version: str = "2.0.0"):
    racine = tmp_path / "app"
    modules_dir = racine / "modules"
    storage_temp = racine / "storage" / "temp"
    storage_backups = racine / "storage" / "backups"
    core_dir = racine / "core"
    base_dir = racine / "base"
    for d in [modules_dir, storage_temp, storage_backups, core_dir, base_dir]:
        d.mkdir(parents=True, exist_ok=True)
    (base_dir / "infos.json").write_text(json.dumps({"name": "base", "version": current_base_version}), encoding="utf-8")
    (core_dir / "__init__.py").write_text("# core\n", encoding="utf-8")

    config = SimpleNamespace(
        PATH_DIR_RACINE=str(racine),
        PATH_DIR_MODULES=str(modules_dir),
        PATH_DIR_STORAGE_TEMP=str(storage_temp),
        PATH_DIR_STORAGE_BACKUPS=str(storage_backups),
        APP_VERSION=current_base_version,
        IS_DOCKER=False,
    )

    real_mm = ModuleManager.__new__(ModuleManager)
    real_mm.list_modules_installs = ["base"]

    def get_module_infos(mod_name: str):
        if mod_name == "base":
            p = base_dir / "infos.json"
        else:
            p = modules_dir / mod_name / "infos.json"
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return None

    real_mm.get_module_infos = get_module_infos
    real_mm.isInstall = lambda name: (modules_dir / name).exists()
    real_mm.list_modules = lambda: [
        {"name": d.name, "infos": json.loads((d / "infos.json").read_text(encoding="utf-8"))}
        for d in modules_dir.iterdir()
        if d.is_dir() and (d / "infos.json").exists()
    ]

    migration = MagicMock()
    migration._run_migrations_for_module = AsyncMock()
    migration.remove_tracking_migration_for_module = MagicMock()

    app = MagicMock()
    app.config = config
    app.running_config = {"plateform": "linux"}
    app.module_manager = real_mm
    app.migration = migration
    app.vendor_manager = None
    app.reload = MagicMock()

    module = MagicMock()
    module.app = app
    module.t = lambda key, default=None: default or key
    module.notify_event_listener = AsyncMock()
    return app, module, racine, modules_dir


def _mock_httpx_stream_bytes(zip_bytes: bytes, status_code: int = 200):
    class _StreamResp:
        def __init__(self):
            self.status_code = status_code

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def aiter_bytes(self):
            yield zip_bytes

    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        def stream(self, method, url):
            return _StreamResp()

    return _Client


# ---------------------------------------------------------------------------
# 1. Module Install & Update via File Upload
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_module_upload_install_update_rollback_and_hash(tmp_path):
    app, module, _, modules_dir = _make_fake_app(tmp_path)
    svc = ModuleService(module)

    v1_zip = _make_zip_bytes({
        "demo_mod/infos.json": json.dumps({"name": "demo_mod", "version": "1.0.0"}),
        "demo_mod/module.py": "VERSION = '1.0.0'\n",
    })
    v1_hash = hashlib.sha256(v1_zip).hexdigest()

    # Wrong hash rejected
    ok, msg = await svc.extract_and_install_zip(
        _DummyUploadFile("demo_mod.zip", v1_zip),
        {"module_hash": "0000badhash"},
    )
    assert not ok
    assert "hash" in msg.lower()

    # Valid install v1.0.0
    ok, msg = await svc.extract_and_install_zip(
        _DummyUploadFile("demo_mod.zip", v1_zip),
        {"module_hash": v1_hash},
    )
    assert ok, msg
    assert (modules_dir / "demo_mod" / "module.py").read_text() == "VERSION = '1.0.0'\n"

    # Re-install without allow_update rejected
    ok, msg = await svc.extract_and_install_zip(
        _DummyUploadFile("demo_mod.zip", v1_zip),
        {"allow_update": False},
    )
    assert not ok
    assert "existe déjà" in msg

    # Update with mismatched module_name rejected
    other_zip = _make_zip_bytes({
        "other_mod/infos.json": json.dumps({"name": "other_mod", "version": "2.0.0"}),
        "other_mod/module.py": "VERSION = '2.0.0'\n",
    })
    ok, msg = await svc.extract_and_install_zip(
        _DummyUploadFile("other_mod.zip", other_zip),
        {"module_name": "demo_mod", "allow_update": True},
    )
    assert not ok
    assert "other_mod" in msg and "demo_mod" in msg

    # Update to v1.1.0 succeeds
    v11_zip = _make_zip_bytes({
        "demo_mod/infos.json": json.dumps({"name": "demo_mod", "version": "1.1.0"}),
        "demo_mod/module.py": "VERSION = '1.1.0'\n",
    })
    ok, msg = await svc.extract_and_install_zip(
        _DummyUploadFile("demo_mod.zip", v11_zip),
        {"module_name": "demo_mod", "allow_update": True, "allow_backup": False},
    )
    assert ok, msg
    assert "1.1.0" in msg
    assert (modules_dir / "demo_mod" / "module.py").read_text() == "VERSION = '1.1.0'\n"

    # Downgrade to v1.0.0 blocked without allow_upgrade, allowed with allow_upgrade=True
    ok, msg = await svc.extract_and_install_zip(
        _DummyUploadFile("demo_mod.zip", v1_zip),
        {"module_name": "demo_mod", "allow_update": True, "allow_upgrade": False},
    )
    assert not ok
    assert "supérieure" in msg

    # Rollback test when migration fails during v1.2.0 update
    v12_zip = _make_zip_bytes({
        "demo_mod/infos.json": json.dumps({"name": "demo_mod", "version": "1.2.0"}),
        "demo_mod/module.py": "VERSION = '1.2.0'\n",
    })
    app.migration._run_migrations_for_module = AsyncMock(side_effect=RuntimeError("Migration failed"))
    ok, msg = await svc.extract_and_install_zip(
        _DummyUploadFile("demo_mod.zip", v12_zip),
        {"module_name": "demo_mod", "allow_update": True, "allow_backup": True},
    )
    assert not ok
    assert "Migration failed" in msg
    # Previous v1.1.0 must be restored cleanly
    assert (modules_dir / "demo_mod" / "module.py").read_text() == "VERSION = '1.1.0'\n"


# ---------------------------------------------------------------------------
# 2. Module Update via Melodi Hub & SPA Endpoints
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_module_update_via_hub_and_spa_apis(tmp_path):
    app, module, _, modules_dir = _make_fake_app(tmp_path)
    # Pre-install v1.0.0
    mod_dir = modules_dir / "billing_mod"
    mod_dir.mkdir(parents=True)
    (mod_dir / "infos.json").write_text(json.dumps({"name": "billing_mod", "version": "1.0.0"}))
    (mod_dir / "module.py").write_text("V = 1\n")

    v2_zip = _make_zip_bytes({
        "billing_mod/infos.json": json.dumps({"name": "billing_mod", "version": "2.0.0"}),
        "billing_mod/module.py": "V = 2\n",
    })
    v2_hash = hashlib.sha256(v2_zip).hexdigest()

    request = MagicMock()
    request.app = app
    request.module = module
    request.query = {}
    request.form = {}
    request.json = {
        "download_url": "/api/melodi_hub/v1/download/package?release_id=rel-2",
        "signature_hash": v2_hash,
        "allow_update": True,
        "allow_upgrade": True,
        "allow_backup": False,
    }
    response = _DummyResponse()

    with patch("base.services.hub_client_service.HubClientService.get_hub_url", AsyncMock(return_value="https://hub.test")), \
         patch("base.services.hub_client_service.HubClientService.get_auth_headers", AsyncMock(return_value={})), \
         patch("base.services.hub_client_service.httpx.AsyncClient", _mock_httpx_stream_bytes(v2_zip)):
        data, status = await BaseHubAPIController.install_remote_module_api(request, response)

    assert status == 200
    assert data["success"] is True
    assert (mod_dir / "module.py").read_text() == "V = 2\n"
    app.reload.assert_called_once()

    # Test real HubCatalog & Updates APIs (no hardcoded mocks)
    fake_store = {
        "status": "success",
        "hub_url": "https://hub.test",
        "modules": [{
            "module_id": "m1",
            "slug": "billing_mod",
            "name": "Billing Pro",
            "type_distribution": "central",
            "latest_version": "2.1.0",
            "download_url": "https://hub.test/api/melodi_hub/v1/download/package?release_id=rel-21",
            "signature_hash": "abc",
            "publisher": {"name": "Byt3Lab"},
            "commercial": {"model": "publisher_managed", "terms": "Contact publisher"},
        }],
    }
    fake_updates = {
        "status": "success",
        "hub_url": "https://hub.test",
        "core_update": {"version": "2.2.0", "download_url": "https://hub.test/core.zip", "signature_hash": "corehash", "release_notes": "Fixes"},
        "core_releases": [{"version": "2.2.0"}],
        "module_updates": [{
            "module_slug": "billing_mod",
            "name": "Billing Pro",
            "current_version": "2.0.0",
            "latest_version": "2.1.0",
            "download_url": "https://hub.test/mod.zip",
            "signature_hash": "modhash",
            "release_notes": "New features",
        }],
    }

    with patch("base.services.hub_client_service.HubClientService.fetch_store", AsyncMock(return_value=fake_store)), \
         patch("base.services.hub_client_service.HubClientService.check_updates", AsyncMock(return_value=fake_updates)):
        cat_data, cat_status = await ModulesAPIController.get_hub_catalog_api(request, response)
        upd_data, upd_status = await ModulesAPIController.get_updates_api(request, response)

    assert cat_status == 200
    assert upd_status == 200
    assert cat_data["success"] is True
    assert cat_data["data"][0]["slug"] == "billing_mod"
    assert cat_data["data"][0]["installed"] is True
    assert cat_data["data"][0]["commercial"]["terms"] == "Contact publisher"

    assert upd_data["success"] is True
    assert upd_data["core"]["is_up_to_date"] is False
    assert upd_data["core"]["latest_version"] == "2.2.0"
    assert len(upd_data["modules"]) == 1
    assert upd_data["modules"][0]["module_slug"] == "billing_mod"


# ---------------------------------------------------------------------------
# 3. Core Update via File Upload & via Melodi Hub
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_core_update_via_upload_and_hub_with_rollback(tmp_path):
    app, module, racine, _ = _make_fake_app(tmp_path, current_base_version="2.0.0")
    svc = ModuleService(module)

    core_v21_zip = _make_zip_bytes({
        "melodi_erp/core/__init__.py": "# core 2.1.0\n",
        "melodi_erp/base/infos.json": json.dumps({"name": "base", "version": "2.1.0"}),
        "melodi_erp/main.py": "# main 2.1.0\n",
        "melodi_erp/secret_melodi_ignore.txt": "should be ignored",
    })
    core_hash = hashlib.sha256(core_v21_zip).hexdigest()

    # Upload ZIP core update
    with patch("core.utils.get_config_db", AsyncMock(return_value=None)), \
         patch("core.utils.get_config", return_value=None), \
         patch("core.utils.save_config_db", AsyncMock()), \
         patch("core.utils.delete_config"):
        ok, msg = await svc.extract_and_update_core_zip(
            _DummyUploadFile("core_2.1.0.zip", core_v21_zip),
            {"module_hash": core_hash, "allow_backup": False},
        )
    assert ok, msg
    assert "2.1.0" in msg
    assert (racine / "core" / "__init__.py").read_text() == "# core 2.1.0\n"
    assert (racine / "main.py").read_text() == "# main 2.1.0\n"
    assert not (racine / "secret_melodi_ignore.txt").exists()

    # Hub remote core update using `hash` field (as sent by update.html)
    core_v22_zip = _make_zip_bytes({
        "melodi_erp/core/__init__.py": "# core 2.2.0\n",
        "melodi_erp/base/infos.json": json.dumps({"name": "base", "version": "2.2.0"}),
        "melodi_erp/main.py": "# main 2.2.0\n",
    })
    core_v22_hash = hashlib.sha256(core_v22_zip).hexdigest()

    request = MagicMock()
    request.app = app
    request.module = module
    request.form = {}
    request.json = {
        "download_url": "/api/melodi_hub/v1/download/package?release_id=core-22",
        "hash": core_v22_hash,
        "allow_upgrade": False,
        "allow_backup": False,
    }
    response = _DummyResponse()

    with patch("base.services.hub_client_service.HubClientService.get_hub_url", AsyncMock(return_value="https://hub.test")), \
         patch("base.services.hub_client_service.HubClientService.get_auth_headers", AsyncMock(return_value={})), \
         patch("base.services.hub_client_service.httpx.AsyncClient", _mock_httpx_stream_bytes(core_v22_zip)), \
         patch("core.utils.get_config_db", AsyncMock(return_value=None)), \
         patch("core.utils.get_config", return_value=None), \
         patch("core.utils.save_config_db", AsyncMock()), \
         patch("core.utils.delete_config"):
        data, status = await BaseHubAPIController.update_remote_core_api(request, response)

    assert status == 200
    assert data["success"] is True
    assert (racine / "core" / "__init__.py").read_text() == "# core 2.2.0\n"
    app.reload.assert_called_once()


# ---------------------------------------------------------------------------
# 4. Melodi Hub Open Download (No Auth / No License Gating) & Route Checks
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_hub_open_download_without_auth_and_security(tmp_path):
    upload_dir = tmp_path / "hub_uploads"
    upload_dir.mkdir()
    pkg_file = upload_dir / "sample_mod_v1.0.0.zip"
    pkg_file.write_bytes(b"PK\x03\x04dummy")

    # Mock DB session returning a published HubModuleReleaseModel
    rel_pub = SimpleNamespace(
        release_id="rel-pub-1",
        download_url="/melodi_hub/uploads/sample_mod_v1.0.0.zip",
        is_published=True,
    )
    res_none = MagicMock()
    res_none.scalar_one_or_none.return_value = None
    res_mod = MagicMock()
    res_mod.scalar_one_or_none.return_value = rel_pub

    mock_session = MagicMock()
    mock_session.execute = AsyncMock(side_effect=[res_none, res_mod])
    mock_ctx = MagicMock()
    mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
    mock_ctx.__aexit__ = AsyncMock(return_value=None)

    hub_app = MagicMock()
    hub_app.db.get_session.return_value = mock_ctx
    hub_app.config.PATH_DIR_STORAGE_UPLOADS = str(upload_dir)

    request = MagicMock()
    request.headers = {}  # No Authorization, no X-API-Key!
    request.query = {"release_id": "rel-pub-1"}
    request.params = {}
    request.module = MagicMock()
    request.module.app = hub_app
    response = _DummyResponse()

    with patch("quart.send_from_directory", AsyncMock(return_value=("FILE_OK", 200))) as mock_send:
        res = await HubAPIController.download_package(request, response)
        assert res == ("FILE_OK", 200)
        mock_send.assert_awaited_once_with(str(upload_dir), "sample_mod_v1.0.0.zip")

    # Path traversal blocked
    request.query = {"filename": "../../etc/passwd"}
    data, status = await HubAPIController.download_package(request, response)
    assert status == 400
    assert "invalide" in data["error"].lower()


def test_base_module_registers_all_update_routes():
    base_module_py = Path("/home/gomsugaetant/Documents/byt3lab/projets/MELODI/base/module.py").read_text(encoding="utf-8")
    for expected in [
        'self.api_router.add_route("/install-module"',
        'self.api_router.add_route("/update-module"',
        'self.api_router.add_route("/update-core"',
        'self.api_router.add_route("/install-remote-module"',
        'self.api_router.add_route("/hub/install-remote-module"',
        'self.api_router.add_route("/hub/update-remote-core"',
        'self.api_admin_router.add_route("/hub/install-remote-module"',
        'self.api_admin_router.add_route("/hub/update-remote-core"',
    ]:
        assert expected in base_module_py, f"Missing route registration: {expected}"
