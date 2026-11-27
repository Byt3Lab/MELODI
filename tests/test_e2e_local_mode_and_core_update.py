import io
import json
import sqlite3
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from base.services.backup_service import BackupService
from base.services.install_service import InstallService
from base.services.module_service import ModuleService
from base.services.sync_client_service import SyncClientService
from core.db.database import DataBase
from core.db.migration import Migration
from core.module.module_manager import ModuleManager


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
        Path(dest_path).write_bytes(self._data)


def _make_local_app(tmp_path: Path):
    racine = tmp_path / "local_erp"
    modules_dir = racine / "modules"
    base_dir = racine / "base"
    core_dir = racine / "core"
    scripts_dir = racine / "scripts"
    storage_dir = racine / "storage"
    temp_dir = storage_dir / "temp"
    backups_dir = storage_dir / "backups"
    for d in [modules_dir, base_dir, core_dir, scripts_dir, temp_dir, backups_dir]:
        d.mkdir(parents=True, exist_ok=True)

    (base_dir / "infos.json").write_text(json.dumps({"name": "base", "version": "0.1.0"}), encoding="utf-8")
    (core_dir / "__init__.py").write_text("# core 0.1.0\n", encoding="utf-8")
    (scripts_dir / "start.py").write_text("# start\n", encoding="utf-8")
    (racine / "main.py").write_text("# main 0.1.0\n", encoding="utf-8")

    db_file = storage_dir / "melodi_local.db"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE IF NOT EXISTS sample_state (id INTEGER PRIMARY KEY, val TEXT);")
    conn.execute("INSERT INTO sample_state (id, val) VALUES (1, 'initial');")
    conn.commit()
    conn.close()

    config = SimpleNamespace(
        PATH_DIR_RACINE=str(racine),
        PATH_DIR_MODULES=str(modules_dir),
        PATH_DIR_BASE_MODULE=str(base_dir),
        PATH_DIR_STORAGE_TEMP=str(temp_dir),
        PATH_DIR_STORAGE_BACKUPS=str(backups_dir),
        PREFIX_TABLE="ml_",
        SERVER_MODE="local",
        DB_PROVIDER="sqlite",
        SQLITE_DB_PATH=str(db_file),
        CENTRAL_SERVER_URL="http://localhost:3010",
        LOCAL_API_KEY="ml_sec_test_key",
        LOCAL_JWT_TOKEN="jwt_test",
        LOCAL_NODE_ID="srv_loc_1",
        LOCAL_NODE_NAME="Caisse Test",
        APP_VERSION="0.1.0",
        IS_DOCKER=False,
        get_db_url=lambda: f"sqlite+aiosqlite:///{db_file}",
    )

    app = MagicMock()
    app.config = config
    app.running_config = {"plateform": "linux"}

    db = DataBase(app)
    db.init_database()
    app.db = db

    mm = ModuleManager.__new__(ModuleManager)
    mm.app = app
    mm.PATH_DIR_MODULES = str(modules_dir)
    mm.list_modules_installs = ["base"]
    mm.modules_on = ["base"]

    def get_module_infos(mod_name: str):
        p = base_dir / "infos.json" if mod_name == "base" else modules_dir / mod_name / "infos.json"
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return None

    mm.get_module_infos = get_module_infos
    mm.isInstall = lambda name: (modules_dir / name).is_dir()
    mm.isOn = lambda name: name in mm.modules_on
    mm.off_module = AsyncMock()
    app.module_manager = mm
    app.migration = Migration(app)
    app.vendor_manager = None
    app.reload = MagicMock()

    module = MagicMock()
    module.app = app
    module.t = lambda key, default=None: default or key
    module.notify_event_listener = AsyncMock()
    return app, module, db, racine, db_file


@pytest.mark.anyio
async def test_local_install_pair_central_mocked():
    app = MagicMock()
    app.config = SimpleNamespace(SERVER_MODE="local")
    mod = MagicMock()
    mod.app = app
    svc = InstallService(mod)
    svc.response = lambda data=None, status_code=200: {"data": data, "status_code": status_code}

    class _Resp:
        status_code = 200
        headers = {"content-type": "application/json"}

        def json(self):
            return {
                "status": "ok",
                "server": {"id": "srv_loc_1", "name": "Caisse 1", "code": "POS-01", "api_key": "ml_sec_abc"},
                "org_config": {"org_name": "Ma Boutique", "currency": "XAF", "lang": "fr"},
            }

    class _Client:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None):
            return _Resp()

    with patch("httpx.AsyncClient", _Client):
        res = await svc.pair_central({
            "central_url": "http://localhost:3010",
            "admin_username": "gaetant",
            "admin_password": "admin",
            "node_name": "Caisse 1",
        })
    assert res["status_code"] == 200
    assert res["data"]["server"]["api_key"] == "ml_sec_abc"


@pytest.mark.anyio
async def test_central_to_local_module_download_and_v1_v2_migration(tmp_path):
    app, module, db, racine, _ = _make_local_app(tmp_path)

    try:
        v1_zip = _make_zip_bytes({
            "local_pos_demo/infos.json": json.dumps({
                "name": "local_pos_demo",
                "version": "1.0.0",
                "type_distribution": "local",
            }),
            "local_pos_demo/module.py": "VERSION = '1.0.0'\n",
            "local_pos_demo/migrations/v1_init.sql": (
                "CREATE TABLE IF NOT EXISTS ml_pos_tickets (id INTEGER PRIMARY KEY, code TEXT);"
            ),
        })
        v2_zip = _make_zip_bytes({
            "local_pos_demo/infos.json": json.dumps({
                "name": "local_pos_demo",
                "version": "2.0.0",
                "type_distribution": "local",
            }),
            "local_pos_demo/module.py": "VERSION = '2.0.0'\n",
            "local_pos_demo/migrations/v1_init.sql": (
                "CREATE TABLE IF NOT EXISTS ml_pos_tickets (id INTEGER PRIMARY KEY, code TEXT);"
            ),
            "local_pos_demo/migrations/v2_add_total.sql": (
                "ALTER TABLE ml_pos_tickets ADD COLUMN total REAL DEFAULT 0;"
            ),
        })

        current_zip = {"data": v1_zip}

        class _Resp:
            status_code = 200

            @property
            def content(self):
                return current_zip["data"]

        class _Client:
            def __init__(self, *a, **kw):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def get(self, url, headers=None):
                return _Resp()

        sync_svc = SyncClientService(module)
        with patch("base.services.sync_client_service.httpx.AsyncClient", _Client):
            r1 = await sync_svc.download_and_install_module("local_pos_demo")
            assert r1["status"] == "ok", r1
            assert await app.migration._get_current_module_version("local_pos_demo") == 1
            assert app.module_manager.check_module_distribution_compatibility("local_pos_demo") is True

            current_zip["data"] = v2_zip
            r2 = await sync_svc.download_and_install_module("local_pos_demo")
            assert r2["status"] == "ok", r2
            assert await app.migration._get_current_module_version("local_pos_demo") == 2

        rows = await db.execute("PRAGMA table_info(ml_pos_tickets)", query_type="read")
        col_names = {r["name"] for r in rows}
        assert {"id", "code", "total"}.issubset(col_names)
    finally:
        await db.close_engine()


@pytest.mark.anyio
async def test_complete_core_backup_sqlite_backup_and_core_update_restore(tmp_path):
    app, module, db, racine, db_file = _make_local_app(tmp_path)

    try:
        # Keep an existing module to verify Core update/restore never deletes modules/
        existing_mod = racine / "modules" / "keep_me"
        existing_mod.mkdir(parents=True)
        (existing_mod / "infos.json").write_text(json.dumps({"name": "keep_me", "version": "1.0.0"}), encoding="utf-8")

        bsvc = BackupService(app=app, root_dir=racine)

        # 1. Complete Core backup must include core/, base/, scripts/, main.py (and NOT modules/ or storage/)
        core_manifest = await bsvc.create_core_backup(note="Pre-update Core", created_by="gaetant")
        assert core_manifest["version"] == "0.1.0"
        core_zip_path, _ = bsvc.get_backup_file_path(core_manifest["backup_id"])
        with zipfile.ZipFile(core_zip_path, "r") as zf:
            names = set(zf.namelist())
        assert "base/infos.json" in names
        assert "core/__init__.py" in names
        assert "scripts/start.py" in names
        assert "main.py" in names
        assert not any(n.startswith("modules/") or n.startswith("storage/") for n in names)

        # 2. SQLite database backup & restore
        db_manifest = await bsvc.create_database_backup(note="SQLite snapshot", created_by="gaetant")
        assert db_manifest["db_provider"] == "sqlite"

        conn = sqlite3.connect(db_file)
        conn.execute("UPDATE sample_state SET val = 'modified' WHERE id = 1;")
        conn.commit()
        conn.close()

        restore_db_res = await bsvc.restore_backup(db_manifest["backup_id"], create_safety_backup=False)
        assert restore_db_res["success"] is True

        conn = sqlite3.connect(db_file)
        val_after = conn.execute("SELECT val FROM sample_state WHERE id = 1;").fetchone()[0]
        conn.close()
        assert val_after == "initial"

        # 3. Core Update 0.1.0 -> 0.2.0 via ModuleService
        core_v2_zip = _make_zip_bytes({
            "melodi/base/infos.json": json.dumps({"name": "melodi base", "version": "0.2.0"}),
            "melodi/core/__init__.py": "# core 0.2.0\n",
            "melodi/scripts/start.py": "# start 0.2.0\n",
            "melodi/main.py": "# main 0.2.0\n",
        })
        msvc = ModuleService(module)
        with patch("core.utils.get_config", return_value=None), patch("core.utils.get_config_db", AsyncMock(return_value=None)), patch("core.utils.save_config_db", AsyncMock()), patch("core.utils.delete_config"):
            ok, msg = await msvc.extract_and_update_core_zip(
                _DummyUploadFile("melodi_0.2.0.zip", core_v2_zip),
                options={"allow_backup": True},
            )
        assert ok is True, msg
        assert json.loads((racine / "base" / "infos.json").read_text(encoding="utf-8"))["version"] == "0.2.0"
        assert (existing_mod / "infos.json").is_file()

        # 4. Restore Core backup back to 0.1.0
        restore_core_res = await bsvc.restore_backup(core_manifest["backup_id"], create_safety_backup=True)
        assert restore_core_res["success"] is True
        assert json.loads((racine / "base" / "infos.json").read_text(encoding="utf-8"))["version"] == "0.1.0"
        assert (existing_mod / "infos.json").is_file()
    finally:
        await db.close_engine()
