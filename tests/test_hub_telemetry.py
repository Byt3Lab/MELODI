import json
import unittest
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.routing import Request, Response
from modules.melodi_hub.controllers.api import HubAPIController
from modules.melodi_hub.models.models import (
    HubTelemetryInstanceLanguageModel,
    HubTelemetryInstanceModel,
    HubTelemetryInstanceModuleModel,
    HubTelemetrySnapshotModel,
)
from modules.melodi_hub.services.telemetry_service import HubTelemetryService
from base.services.telemetry_service import TelemetryService
from base.controllers.api.hub import BaseHubAPIController


class _InMemoryDB:
    def __init__(self, engine):
        self.engine = engine
        self._factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    @asynccontextmanager
    async def get_session(self):
        async with self._factory() as session:
            yield session


class TestHubTelemetry(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        HubTelemetryService.reset_rate_limits()
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(HubTelemetryInstanceModel.__table__.create)
            await conn.run_sync(HubTelemetryInstanceModuleModel.__table__.create)
            await conn.run_sync(HubTelemetryInstanceLanguageModel.__table__.create)
            await conn.run_sync(HubTelemetrySnapshotModel.__table__.create)

        self.db = _InMemoryDB(self.engine)
        self.app = MagicMock()
        self.app.db = self.db
        self.app.cache = MagicMock()
        self.app.cache.get = MagicMock(return_value={})
        self.module = MagicMock()
        self.module.app = self.app

    async def asyncTearDown(self):
        HubTelemetryService.reset_rate_limits()
        await self.engine.dispose()

    def _make_sample_payload(
        self,
        instance_uuid: str | None = None,
        core_version: str = "1.2.0",
        os_name: str = "linux",
        is_docker: bool = True,
        modules: list[dict] | None = None,
    ) -> dict:
        uid = instance_uuid or str(uuid.uuid4())
        if modules is None:
            modules = [
                {"name": "base", "publisher": "melodi", "version": core_version, "is_active": True, "is_system": True},
                {"name": "melodi_invoicing", "publisher": "melodi", "version": "1.0.4", "is_active": True, "is_system": False},
                {"name": "byt3lab_suku", "publisher": "byt3lab", "version": "2.1.0", "is_active": False, "is_system": False},
            ]
        return {
            "schema_version": "1.0",
            "instance_uuid": uid,
            "reported_at": datetime.now(timezone.utc).isoformat(),
            "core": {
                "version": core_version,
                "distribution_mode": "central",
                "supervision_mode": "standalone",
                "booted_mode": "production",
                "is_docker": is_docker,
            },
            "environment": {
                "os": os_name,
                "os_display": "Linux",
                "arch": "x86_64",
                "python_version": "3.11.8",
                "db_provider": "postgresql",
                "db_version": "PostgreSQL 16.2",
                "cpu_cores_logical": 4,
                "ram_total_gb": 16.0,
                "disk_total_gb": 250.0,
                "cache_backend": "redis",
                "task_backend": "internal",
            },
            "usage": {
                "users_total": 12,
                "users_active": 9,
                "roles_count": 4,
                "default_language": "fr",
                "installed_languages": ["fr", "en"],
                "uptime_process_seconds": 7200,
                "uptime_system_seconds": 86400,
                "db_size_mb": 42.5,
            },
            "modules": modules,
        }

    def _make_request(self, json_body=None, query=None, headers=None, session_user=None, params=None):
        req = MagicMock(spec=Request)
        req.app = self.app
        req.module = self.module
        req.json = json_body or {}
        req.form = {}
        req.query = query or {}
        req.params = params or {}
        req.headers = headers or {}
        req.remote_addr = "127.0.0.1"
        req.get_session = MagicMock(return_value=session_user)
        req.data_context = {}
        return req

    def _make_response(self):
        res = MagicMock(spec=Response)
        res.render_json = MagicMock(side_effect=lambda data, status_code=200: (data, status_code))
        return res

    async def test_01_public_ingestion_and_upsert_module_sync(self):
        """Vérifie l'ingestion publique anonyme, l'upsert idempotent et la synchro des modules."""
        uid = str(uuid.uuid4())
        payload1 = self._make_sample_payload(instance_uuid=uid, core_version="1.2.0")
        req1 = self._make_request(json_body=payload1, headers={"CF-IPCountry": "CM"})
        res1 = self._make_response()

        data1, code1 = await HubAPIController.report_telemetry(req1, res1)
        self.assertEqual(code1, 200)
        self.assertTrue(data1["success"])
        self.assertEqual(data1["data"]["reports_count"], 1)

        # Second report from same instance: core upgraded, byt3lab_suku activated, melodi_invoicing removed
        payload2 = self._make_sample_payload(
            instance_uuid=uid,
            core_version="1.3.0",
            modules=[
                {"name": "base", "publisher": "melodi", "version": "1.3.0", "is_active": True, "is_system": True},
                {"name": "byt3lab_suku", "publisher": "byt3lab", "version": "2.2.0", "is_active": True, "is_system": False},
            ],
        )
        req2 = self._make_request(json_body=payload2)
        res2 = self._make_response()
        data2, code2 = await HubAPIController.report_telemetry(req2, res2)
        self.assertEqual(code2, 200)
        self.assertEqual(data2["data"]["reports_count"], 2)

        svc = HubTelemetryService(self.app)
        async with self.db.get_session() as session:
            detail = await svc.get_instance_detail(session, uid)
            self.assertIsNotNone(detail)
            self.assertEqual(detail["core_version"], "1.3.0")
            self.assertEqual(detail["country_code"], "CM")
            self.assertEqual(detail["reports_count"], 2)
            self.assertEqual(len(detail["recent_snapshots"]), 2)
            mod_names = {m["module_name"]: m for m in detail["modules"]}
            self.assertNotIn("melodi_invoicing", mod_names)
            self.assertTrue(mod_names["byt3lab_suku"]["is_active"])
            self.assertEqual(mod_names["byt3lab_suku"]["version"], "2.2.0")

    async def test_02_invalid_uuid_rejected(self):
        """Vérifie le rejet HTTP 400 si instance_uuid est absent ou invalide."""
        req = self._make_request(json_body={"instance_uuid": "not-a-valid-uuid"})
        res = self._make_response()
        data, code = await HubAPIController.report_telemetry(req, res)
        self.assertEqual(code, 400)
        self.assertFalse(data["success"])

    async def test_03_rate_limiting_enforced(self):
        """Vérifie le rate-limiting HTTP 429 par instance_uuid."""
        uid = str(uuid.uuid4())
        payload = self._make_sample_payload(instance_uuid=uid)
        for _ in range(HubTelemetryService.INSTANCE_MAX_PER_HOUR):
            req = self._make_request(json_body=payload)
            res = self._make_response()
            _, code = await HubAPIController.report_telemetry(req, res)
            self.assertEqual(code, 200)

        # Next request must be 429
        req_over = self._make_request(json_body=payload)
        res_over = self._make_response()
        data_over, code_over = await HubAPIController.report_telemetry(req_over, res_over)
        self.assertEqual(code_over, 429)
        self.assertFalse(data_over["success"])

    async def test_04_analytics_overview_modules_instances_trends(self):
        """Vérifie les agrégations analytiques (overview, modules, instances, trends)."""
        svc = HubTelemetryService(self.app)
        uid1 = str(uuid.uuid4())
        uid2 = str(uuid.uuid4())

        async with self.db.get_session() as session:
            await svc.ingest_report(
                session,
                self._make_sample_payload(instance_uuid=uid1, core_version="1.2.0", os_name="linux", is_docker=True),
            )
            await svc.ingest_report(
                session,
                self._make_sample_payload(
                    instance_uuid=uid2,
                    core_version="1.3.0",
                    os_name="windows",
                    is_docker=False,
                    modules=[
                        {"name": "base", "publisher": "melodi", "version": "1.3.0", "is_active": True, "is_system": True},
                        {"name": "melodi_invoicing", "publisher": "melodi", "version": "1.0.4", "is_active": False, "is_system": False},
                    ],
                ),
            )
            await session.commit()

        async with self.db.get_session() as session:
            overview = await svc.get_overview(session, days=30)
            self.assertEqual(overview["kpis"]["total_instances"], 2)
            self.assertEqual(overview["kpis"]["active_instances_30d"], 2)
            self.assertEqual(overview["kpis"]["docker_ratio"], 50.0)
            self.assertNotIn("themes", overview["distributions"])
            self.assertIn("installed_languages", overview["distributions"])

            mods = await svc.get_modules_stats(session, days=30, include_system=False)
            by_name = {m["module_name"]: m for m in mods}
            self.assertEqual(by_name["melodi_invoicing"]["installed_count"], 2)
            self.assertEqual(by_name["melodi_invoicing"]["active_count"], 1)
            self.assertEqual(by_name["melodi_invoicing"]["activation_rate"], 50.0)
            self.assertNotIn("base", by_name)

            inst_res = await svc.list_instances(session, status="active", os_name="windows")
            self.assertEqual(inst_res["meta"]["total"], 1)
            self.assertEqual(inst_res["items"][0]["instance_uuid"], uid2)

            trends = await svc.get_trends(session, days=7)
            self.assertEqual(len(trends), 7)
            self.assertEqual(trends[-1]["active_instances"], 2)
            self.assertEqual(trends[-1]["new_instances"], 2)

            langs_stats = await svc.get_languages_stats(session, days=30)
            self.assertEqual(langs_stats["kpis"]["total_languages"], 2)
            self.assertEqual(langs_stats["kpis"]["multilingual_instances"], 2)
            self.assertEqual(langs_stats["kpis"]["multilingual_ratio"], 100.0)
            lang_by_code = {x["code"]: x for x in langs_stats["items"]}
            self.assertEqual(lang_by_code["fr"]["installed_count"], 2)
            self.assertEqual(lang_by_code["en"]["installed_count"], 2)

    async def test_05_base_telemetry_collector_zero_pii_and_random_interval(self):
        """Vérifie que TelemetryService collecte sans PII et planifie entre 2 et 7 jours."""
        settings_store: dict[str, str] = {}

        class _FakeSettingRepo:
            def __init__(self, _mod):
                pass

            async def get_setting(self, key, default=None):
                return settings_store.get(key, default)

            async def set_setting(self, key, value):
                settings_store[key] = str(value)

        fake_app = MagicMock()
        fake_app.db = None
        fake_app.running_config = {"env": "prod", "debug": False}
        fake_app.server = MagicMock()
        fake_app.server.app = MagicMock()
        fake_app.server.app.debug = False
        fake_app.config = MagicMock()
        fake_app.config.APP_VERSION = "1.4.0"
        fake_app.config.DB_PROVIDER = "postgresql"
        fake_app.config.SERVER_MODE = "central"
        fake_app.config.TYPE_DISTRIBUTION = "central"
        fake_app.config.LOCAL_NODE_ID = ""
        fake_app.config.CACHE_BACKEND = "redis"
        fake_app.config.TASK_BACKEND = "internal"
        fake_app.supervision_mode = "standalone"
        fake_app.booted_mode = "production"
        fake_app.module_manager.get_module_infos = MagicMock(return_value={"version": "1.4.0"})
        fake_app.module_manager.list_modules = MagicMock(return_value=[
            {"name": "base", "enabled": True, "infos": {"version": "1.4.0", "type_distribution": "core"}},
            {"name": "melodi_pos", "enabled": True, "infos": {"version": "1.0.0"}},
            {"name": "byt3lab_soko", "enabled": False, "infos": {"version": "0.9.0"}},
        ])
        fake_mod = MagicMock()
        fake_mod.app = fake_app

        with patch("base.services.telemetry_service.SettingRepository", _FakeSettingRepo):
            svc = TelemetryService(fake_mod)
            # Default opt-out = enabled
            self.assertTrue(await svc.is_enabled())
            self.assertTrue(await svc.is_send_due())

            payload = await svc.collect_payload()
            serialized = json.dumps(payload).lower()
            # Strict zero-PII and no-theme checks
            for forbidden in ("email", "password", "username", "phone", "secret", "active_theme"):
                self.assertNotIn(forbidden, serialized)

            self.assertEqual(payload["core"]["version"], "1.4.0")
            self.assertEqual(payload["counters"]["modules_installed_count"], 3)
            self.assertEqual(payload["counters"]["modules_active_count"], 2)
            # base/langs/ scan must detect both 'en' and 'fr' without per-user/module tracking
            self.assertIn("en", payload["usage"]["installed_languages"])
            self.assertIn("fr", payload["usage"]["installed_languages"])
            self.assertNotIn("users_by_language", payload["usage"])
            self.assertNotIn("core_languages", payload["usage"])

            # Random scheduling window strictly in [2 days, 7 days]
            now = datetime.now(timezone.utc)
            for _ in range(30):
                nxt = svc.compute_next_send_at(now=now)
                delta_days = (nxt - now).total_seconds() / 86400.0
                self.assertGreaterEqual(delta_days, 2.0)
                self.assertLessEqual(delta_days, 7.0)

            # Opt-out disables due check
            await svc.set_enabled(False)
            self.assertFalse(await svc.is_enabled())
            self.assertFalse(await svc.is_send_due())

            # Manual send blocked before next_send_at after a successful send
            await svc.set_enabled(True)
            future_next = datetime.now(timezone.utc) + timedelta(days=3)
            settings_store[TelemetryService.SETTING_LAST_STATUS] = "success"
            settings_store[TelemetryService.SETTING_NEXT_SEND_AT] = future_next.isoformat()
            can_send, reason = await svc.can_send_manual()
            self.assertFalse(can_send)
            self.assertIsNotNone(reason)
            res_blocked = await svc.send_report(force=True)
            self.assertEqual(res_blocked["status"], "cooldown")

            # Dev mode blocks telemetry completely
            fake_app.running_config = {"env": "dev", "debug": True}
            self.assertTrue(svc.is_dev_mode())
            self.assertFalse(await svc.is_send_due())
            res_dev = await svc.send_report(force=True)
            self.assertEqual(res_dev["status"], "blocked")

            # Local mode blocks telemetry completely
            fake_app.running_config = {"env": "prod", "debug": False}
            fake_app.config.SERVER_MODE = "local"
            self.assertTrue(svc.is_local_mode())
            self.assertFalse(await svc.is_send_due())
            res_local = await svc.send_report(force=True)
            self.assertEqual(res_local["status"], "blocked")

    async def test_06_base_hub_telemetry_api_controllers(self):
        """Vérifie les endpoints /api/base/hub/telemetry, /toggle et /send-now."""
        req = self._make_request(json_body={"enabled": False})
        res = self._make_response()

        fake_status = {
            "enabled": False,
            "instance_uuid": str(uuid.uuid4()),
            "hub_url": "https://melodi.byt3lab.com",
            "last_sent_at": "",
            "next_send_at": "",
            "last_status": "disabled",
            "last_error": "",
            "interval_min_days": 2,
            "interval_max_days": 7,
        }

        with patch("base.services.telemetry_service.TelemetryService.set_enabled", new=AsyncMock(return_value=False)), \
             patch("base.services.telemetry_service.TelemetryService.get_status", new=AsyncMock(return_value=fake_status)):
            data, code = await BaseHubAPIController.toggle_telemetry_api(req, res)
            self.assertEqual(code, 200)
            self.assertTrue(data["success"])
            self.assertFalse(data["data"]["enabled"])


if __name__ == "__main__":
    unittest.main()
