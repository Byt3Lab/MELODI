import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from base.services.install_service import InstallService
from base.services.module_service import ModuleService
from core.db.database import DataBase
from core.db.migration import Migration
from core.module.module_manager import ModuleManager
from core.module.vendor_manager import CentralVendorManager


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


def _build_real_test_app(tmp_path: Path, db_provider: str = "sqlite"):
    racine = tmp_path / "erp"
    modules_dir = racine / "modules"
    base_dir = racine / "base"
    core_dir = racine / "core"
    storage_dir = racine / "storage"
    temp_dir = storage_dir / "temp"
    backups_dir = storage_dir / "backups"
    for d in [modules_dir, base_dir, core_dir, temp_dir, backups_dir]:
        d.mkdir(parents=True, exist_ok=True)

    (base_dir / "infos.json").write_text(json.dumps({"name": "base", "version": "0.1.0"}), encoding="utf-8")
    db_file = storage_dir / "test_e2e.db"

    config = SimpleNamespace(
        PATH_DIR_RACINE=str(racine),
        PATH_DIR_MODULES=str(modules_dir),
        PATH_DIR_BASE_MODULE=str(base_dir),
        PATH_DIR_STORAGE_TEMP=str(temp_dir),
        PATH_DIR_STORAGE_BACKUPS=str(backups_dir),
        PREFIX_TABLE="ml_",
        SERVER_MODE="central" if db_provider == "postgresql" else "local",
        DB_PROVIDER=db_provider,
        SQLITE_DB_PATH=str(db_file),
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
    mm.list_modules_installs = []
    mm.modules_on = []
    mm.modules = {}
    mm.modules_infos = {}
    mm.save_modules_on_db = AsyncMock()

    def get_module_infos(mod_name: str):
        p = base_dir / "infos.json" if mod_name == "base" else modules_dir / mod_name / "infos.json"
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        return None

    mm.get_module_infos = get_module_infos
    mm.isInstall = lambda name: (modules_dir / name).is_dir()
    mm.isOn = lambda name: name in mm.modules_on
    mm.off_module = AsyncMock(side_effect=lambda name: mm.modules_on.remove(name) if name in mm.modules_on else None)
    app.module_manager = mm

    app.migration = Migration(app)
    app.vendor_manager = CentralVendorManager(str(racine))
    app.vendor_manager.init_environment()

    module = MagicMock()
    module.app = app
    module.t = lambda key, default=None: default or key
    module.notify_event_listener = AsyncMock()
    return app, module, db, mm, modules_dir


def test_central_install_validation_and_defaults():
    app = MagicMock()
    app.config = SimpleNamespace(LANG="fr", TIME_ZONE="UTC", PREFIX_TABLE="ml_", CURRENCY="XAF")
    mod = MagicMock()
    mod.app = app
    svc = InstallService(mod)

    payload = {
        "db_config": {
            "provider": "postgresql",
            "host": "localhost",
            "port": "5432",
            "user": "gaetant",
            "password": "root",
            "name": "melodi_test_central",
        },
        "admin_user": {
            "username": "gaetant",
            "email": "gaetant@melodi.local",
            "password": "admin",
            "first_name": "Gaetant",
            "last_name": "Admin",
        },
        "app_config": {
            "lang": "fr",
            "time_zone": "Africa/Douala",
        },
    }
    assert svc.validate_form_data(payload) is True
    assert payload["app_config"]["prefix_table"] == "ml_"


@pytest.mark.anyio
async def test_module_v1_to_v2_real_migrations_rollback_and_uninstall(tmp_path):
    app, module, db, mm, modules_dir = _build_real_test_app(tmp_path)
    svc = ModuleService(module)

    try:
        # 1. Install v1.0.0 (with .py + .sql + _data.json)
        v1_zip = _make_zip_bytes({
            "demo_mig/infos.json": json.dumps({"name": "demo_mig", "version": "1.0.0"}),
            "demo_mig/module.py": "VERSION = '1.0.0'\n",
            "demo_mig/migrations/v1_data.json": json.dumps({"prefix": "ml_"}),
            "demo_mig/migrations/v1_init.sql": (
                "CREATE TABLE IF NOT EXISTS {+prefix+}demo_mig_items "
                "(id INTEGER PRIMARY KEY, label VARCHAR(100) NOT NULL);"
            ),
        })
        ok, msg = await svc.extract_and_install_zip(_DummyUploadFile("demo_mig_1.0.0.zip", v1_zip))
        assert ok is True, msg
        mm.modules_on.append("demo_mig")

        ver = await app.migration._get_current_module_version("demo_mig")
        assert ver == 1

        # 2. Update v1 -> v2 (Python pre-migration + SQL ALTER TABLE)
        v2_zip = _make_zip_bytes({
            "demo_mig/infos.json": json.dumps({"name": "demo_mig", "version": "2.0.0"}),
            "demo_mig/module.py": "VERSION = '2.0.0'\n",
            "demo_mig/migrations/v1_data.json": json.dumps({"prefix": "ml_"}),
            "demo_mig/migrations/v1_init.sql": (
                "CREATE TABLE IF NOT EXISTS {+prefix+}demo_mig_items "
                "(id INTEGER PRIMARY KEY, label VARCHAR(100) NOT NULL);"
            ),
            "demo_mig/migrations/v2_add_note.py": (
                "async def migrate(options):\n"
                "    m = options['migration']\n"
                "    await m.execute_safe_query(\n"
                "        'INSERT INTO ml_demo_mig_items (id, label) VALUES (:id, :label)',\n"
                "        params={'id': 1, 'label': 'from_v1_py'},\n"
                "        query_type='write'\n"
                "    )\n"
                "    return True\n"
            ),
            "demo_mig/migrations/v2_add_note.sql": "ALTER TABLE ml_demo_mig_items ADD COLUMN note VARCHAR(255);",
        })
        ok2, msg2 = await svc.extract_and_install_zip(
            _DummyUploadFile("demo_mig_2.0.0.zip", v2_zip),
            options={"allow_update": True},
        )
        assert ok2 is True, msg2

        ver2 = await app.migration._get_current_module_version("demo_mig")
        assert ver2 == 2

        rows = await db.execute("SELECT id, label, note FROM ml_demo_mig_items", query_type="read")
        assert len(rows) == 1
        assert rows[0]["label"] == "from_v1_py"
        assert rows[0]["note"] is None

        # 3. Attempt v3 where Python migration returns False -> rollback & stay at version 2
        v3_fail_zip = _make_zip_bytes({
            "demo_mig/infos.json": json.dumps({"name": "demo_mig", "version": "3.0.0"}),
            "demo_mig/module.py": "VERSION = '3.0.0'\n",
            "demo_mig/migrations/v1_init.sql": "SELECT 1;",
            "demo_mig/migrations/v2_add_note.sql": "SELECT 1;",
            "demo_mig/migrations/v3_fail.py": "async def migrate(options):\n    return False\n",
            "demo_mig/migrations/v3_fail.sql": "ALTER TABLE ml_demo_mig_items ADD COLUMN broken TEXT;",
        })
        ok3, _ = await svc.extract_and_install_zip(
            _DummyUploadFile("demo_mig_3.0.0.zip", v3_fail_zip),
            options={"allow_update": True},
        )
        assert ok3 is True
        assert await app.migration._get_current_module_version("demo_mig") == 2
        assert "demo_mig" not in mm.modules_on  # off_module called on migration failure

        # 4. Uninstall cleans tracking table
        rem_ok, rem_msg = await svc.remove_module("demo_mig")
        assert rem_ok is True, rem_msg
        assert await app.migration._get_current_module_version("demo_mig") == 0
    finally:
        await db.close_engine()


@pytest.mark.anyio
async def test_module_dependencies_readiness_topological_sort_and_off_module(tmp_path):
    app, _, db, mm, modules_dir = _build_real_test_app(tmp_path, db_provider="postgresql")

    try:
        # Install mod_core and mod_child (without activating mod_core yet)
        (modules_dir / "mod_core").mkdir()
        (modules_dir / "mod_core" / "infos.json").write_text(
            json.dumps({"name": "mod_core", "version": "1.0.0", "depends": ["base"]}),
            encoding="utf-8",
        )
        (modules_dir / "mod_child").mkdir()
        (modules_dir / "mod_child" / "infos.json").write_text(
            json.dumps({"name": "mod_child", "version": "1.0.0", "depends": ["mod_core>=1.0.0"]}),
            encoding="utf-8",
        )
        mm.list_modules_installs = ["mod_child", "mod_core"]

        # Inactive dependency check
        readiness_inactive = mm.check_module_readiness("mod_child")
        assert readiness_inactive["is_ready"] is False
        assert "mod_core" in readiness_inactive["inactive_dependencies"]

        # Activate both
        mm.modules_on.extend(["mod_core", "mod_child"])
        readiness_ok = mm.check_module_readiness("mod_child")
        assert readiness_ok["is_ready"] is True

        # Topological sort places mod_core before mod_child
        sorted_mods = [name for name, _ in app.migration._get_modules_to_migrate()]
        assert sorted_mods.index("mod_core") < sorted_mods.index("mod_child")

        # Real off_module on mod_child MUST NOT deactivate parent mod_core
        real_off = ModuleManager.off_module.__get__(mm, ModuleManager)
        await real_off("mod_child")
        assert "mod_child" not in mm.modules_on
        assert "mod_core" in mm.modules_on
    finally:
        await db.close_engine()


def test_python_vendor_dependencies_lifecycle(tmp_path):
    vendor_mgr = CentralVendorManager(str(tmp_path))
    vendor_mgr.init_environment()

    mod_dir = tmp_path / "modules" / "demo_py"
    mod_dir.mkdir(parents=True)
    (mod_dir / "infos.json").write_text(
        json.dumps({"name": "demo_py", "version": "1.0.0", "depends_python": ["six>=1.16.0"]}),
        encoding="utf-8",
    )

    deps = vendor_mgr.parse_module_dependencies(mod_dir)
    assert deps == ["six>=1.16.0"]
    res = vendor_mgr.resolve_module_dependencies("demo_py", mod_dir, auto_install=False)
    assert "resolved" in res and "isolated" in res and "errors" in res
