from __future__ import annotations

import asyncio
import os
import unittest
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from core.error_tracking import (
    ErrorSource,
    ErrorTracker,
    MelodiBusinessError,
    MelodiIntegrationError,
    MelodiTechnicalError,
)
from core.error_tracking.scrubber import scrub_mapping, scrub_text
from core.routing.dispatcher import Dispatcher
from core.utils.hook_manager import HookManager
from base.models.error_event_model import ErrorEventModel
from base.models.setting_model import SettingModel
from base.services.error_tracking_service import ErrorTrackingService


class _FakeDB:
    def __init__(self, engine):
        self.engine = engine
        self._sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    @asynccontextmanager
    async def get_session(self):
        async with self._sessionmaker() as session:
            yield session


def _make_fake_app(db, *, env="prod", debug=False):
    mm = MagicMock()
    mm.get_module_infos.side_effect = lambda slug: {
        "base": {"version": "2.4.0"},
        "melodi_invoicing": {"version": "1.3.2"},
    }.get(slug, {"version": "1.0.0"})

    cfg = SimpleNamespace(
        ENV=env,
        APP_VERSION="2.4.0",
        PATH_DIR_RACINE=os.getcwd(),
        SERVER_MODE="central",
        TYPE_DISTRIBUTION="central",
        LOCAL_NODE_ID="",
    )
    server = SimpleNamespace(app=SimpleNamespace(debug=debug))
    app = SimpleNamespace(
        db=db,
        config=cfg,
        module_manager=mm,
        running_config={"env": env, "debug": debug},
        server=server,
        hook_manager=HookManager(),
    )
    app.error_tracker = ErrorTracker(app=app)
    return app


class TestErrorTrackingCoreAndBase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(SettingModel.__table__.create)
            await conn.run_sync(ErrorEventModel.__table__.create)

        self.db = _FakeDB(self.engine)
        self.app = _make_fake_app(self.db, env="prod", debug=False)
        self.base_module = SimpleNamespace(name="base", app=self.app)
        self.svc = ErrorTrackingService(self.base_module)
        self.app.error_tracker.set_local_sink(self.svc.record_event)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_scrubber_redacts_pii_and_secrets(self):
        raw = "Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3OCJ9.signature12345 user@example.com postgresql://admin:superpass@db:5432/melodi"
        cleaned = scrub_text(raw)
        self.assertNotIn("superpass", cleaned)
        self.assertNotIn("user@example.com", cleaned)
        self.assertNotIn("eyJhbGci", cleaned)
        self.assertIn("[REDACTED]", cleaned)
        self.assertIn("[REDACTED_EMAIL]", cleaned)

        cleaned_map = scrub_mapping({
            "password": "secret",
            "api_key": "hub_api_sec_1234567890",
            "nested": {"authorization": "Bearer abcdef12345", "invoice_id": "INV-42"},
        })
        self.assertEqual(cleaned_map["password"], "[REDACTED]")
        self.assertEqual(cleaned_map["api_key"], "[REDACTED]")
        self.assertEqual(cleaned_map["nested"]["authorization"], "[REDACTED]")
        self.assertEqual(cleaned_map["nested"]["invoice_id"], "INV-42")

    async def test_business_error_is_not_captured_while_technical_is_deduplicated(self):
        biz_id = await self.app.error_tracker.capture_exception(
            MelodiBusinessError("Solde insuffisant", code="melodi_wallet.balance.insufficient"),
            module="melodi_wallet",
        )
        self.assertIsNone(biz_id)

        captured_events = []

        async def _on_captured(payload):
            captured_events.append(payload)

        self.app.hook_manager.event_listener.add("core", "error_tracker.captured", _on_captured)

        # Deux occurrences de la même erreur technique => 1 seule ligne dédupliquée
        for _ in range(2):
            try:
                raise MelodiTechnicalError(
                    "Échec rendu PDF",
                    code="melodi_invoicing.pdf.render_failed",
                    context={"invoice_id": "INV-1", "token": "secret-xyz"},
                )
            except MelodiTechnicalError as exc:
                err_id = await self.app.error_tracker.capture_exception(
                    exc,
                    module="melodi_invoicing",
                    source=ErrorSource.API.value,
                )
                self.assertIsNotNone(err_id)
                self.assertTrue(err_id.startswith("ERR-"))

        await asyncio.sleep(0)
        self.assertEqual(len(captured_events), 2)
        listed = await self.svc.list_events()
        self.assertEqual(listed["total"], 1)
        item = listed["items"][0]
        self.assertEqual(item["module_slug"], "melodi_invoicing")
        self.assertEqual(item["module_version"], "1.3.2")
        self.assertEqual(item["occurrences_count"], 2)
        self.assertEqual(item["unsynced_count"], 2)
        self.assertEqual(item["sync_status"], "pending")

        detail = await self.svc.get_event(item["id"])
        self.assertEqual(detail["context"]["token"], "[REDACTED]")
        self.assertEqual(detail["context"]["invoice_id"], "INV-1")

    async def test_core_actions_filters_and_module_scoped_events(self):
        module_events = []

        async def _collect_ctx(payload):
            if payload.get("module_slug") == "melodi_invoicing":
                payload.setdefault("context", {})["engine"] = "weasyprint"
            return payload

        async def _before_capture(payload):
            if payload.get("error_code") == "melodi_invoicing.noise.skip":
                payload["skip"] = True
                return payload
            payload.setdefault("tags", {})["team"] = "billing"
            payload["severity"] = "critical"
            return payload

        async def _on_invoicing_error(payload):
            module_events.append(payload)

        self.app.hook_manager.filter.register("core", "error_tracker.collect_context", _collect_ctx)
        self.app.hook_manager.filter.register("core", "error_tracker.before_capture", _before_capture)
        self.app.hook_manager.event_listener.add("core", "error_tracker.captured.melodi_invoicing", _on_invoicing_error)

        # 1) Erreur ignorée par before_capture (skip=True) via action Core
        skipped = await self.app.hook_manager.action.execute(
            "core",
            "error_tracker.capture_message",
            {
                "message": "Bruit ignoré",
                "module": "melodi_invoicing",
                "error_code": "melodi_invoicing.noise.skip",
            },
        )
        self.assertFalse(skipped["captured"])
        self.assertIsNone(skipped["error_id"])

        # 2) Erreur enrichie et capturée via action Core
        res = await self.app.hook_manager.action.execute(
            "core",
            "error_tracker.capture_exception",
            {
                "exception": RuntimeError("PDF crash"),
                "module": "melodi_invoicing",
                "error_code": "melodi_invoicing.pdf.crash",
            },
        )
        await asyncio.sleep(0)
        self.assertTrue(res["captured"])
        self.assertEqual(len(module_events), 1)
        self.assertEqual(module_events[0]["severity"], "critical")
        self.assertEqual(module_events[0]["tags"]["team"], "billing")
        self.assertEqual(module_events[0]["context"]["module_diagnostic"]["engine"], "weasyprint")

    async def test_random_schedule_window_is_strictly_15_to_30_days(self):
        now = datetime(2026, 12, 11, 12, 0, 0, tzinfo=timezone.utc)
        for _ in range(50):
            nxt = ErrorTrackingService.compute_next_send_at(now=now)
            delta_days = (nxt - now).total_seconds() / 86400.0
            self.assertGreaterEqual(delta_days, 15.0)
            self.assertLessEqual(delta_days, 30.0)

    async def test_no_hub_request_when_no_pending_errors(self):
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            res_auto = await self.svc.send_pending_to_hub(manual=False)
            res_manual = await self.svc.send_pending_to_hub(manual=True)
            self.assertEqual(res_auto["status"], "skipped")
            self.assertEqual(res_manual["status"], "skipped")
            mock_post.assert_not_awaited()

        status = await self.svc.get_sync_status()
        self.assertFalse(status["can_send_now"])
        self.assertEqual(status["stats"]["pending_count"], 0)

    async def test_manual_send_to_hub_syncs_and_schedules_15_30_days(self):
        try:
            raise MelodiIntegrationError("Timeout prestataire", code="melodi_payment.stripe.timeout")
        except MelodiIntegrationError as exc:
            await self.app.error_tracker.capture_exception(exc, module="melodi_payment")

        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.json.return_value = {"status": "ok", "accepted": 1}

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=fake_resp) as mock_post:
            res = await self.svc.send_pending_to_hub(manual=True)
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["sent_count"], 1)
            mock_post.assert_awaited_once()
            sent_payload = mock_post.call_args.kwargs["json"]
            self.assertEqual(len(sent_payload["events"]), 1)
            self.assertEqual(sent_payload["events"][0]["module_slug"], "melodi_payment")

        status = await self.svc.get_sync_status()
        self.assertEqual(status["last_status"], "success")
        self.assertEqual(status["stats"]["pending_count"], 0)
        self.assertEqual(status["stats"]["synced_count"], 1)
        self.assertFalse(status["can_send_now"])  # plus rien en attente

        last_sent = datetime.fromisoformat(status["last_sent_at"])
        next_send = datetime.fromisoformat(status["next_send_at"])
        delta_days = (next_send - last_sent).total_seconds() / 86400.0
        self.assertGreaterEqual(delta_days, 15.0)
        self.assertLessEqual(delta_days, 30.0)

    async def test_admin_ignore_delete_and_purge_free_storage(self):
        await self.app.error_tracker.capture_message("Bug A", module="melodi_contacts", error_code="melodi_contacts.a")
        await self.app.error_tracker.capture_message("Bug B", module="melodi_product", error_code="melodi_product.b")
        await self.app.error_tracker.capture_message("Bug C", module="melodi_hr", error_code="melodi_hr.c")

        listed = await self.svc.list_events()
        self.assertEqual(listed["total"], 3)
        by_mod = {it["module_slug"]: it for it in listed["items"]}

        # Ignorer Bug A
        upd = await self.svc.update_event_status(by_mod["melodi_contacts"]["id"], "ignored")
        self.assertEqual(upd["sync_status"], "ignored")

        # Supprimer unitaire Bug B
        del_res = await self.svc.delete_event(by_mod["melodi_product"]["id"])
        self.assertTrue(del_res["deleted"])
        self.assertGreater(del_res["freed_bytes"], 0)

        # Purger ignorés (Bug A)
        purge_ign = await self.svc.purge_events(mode="ignored")
        self.assertEqual(purge_ign["deleted_count"], 1)
        self.assertGreater(purge_ign["freed_bytes"], 0)

        # Il ne reste que Bug C, puis purge 'all'
        remaining = await self.svc.list_events()
        self.assertEqual(remaining["total"], 1)
        purge_all = await self.svc.purge_events(mode="all")
        self.assertEqual(purge_all["deleted_count"], 1)
        self.assertEqual((await self.svc.list_events())["total"], 0)

    async def test_dispatcher_attaches_error_id_and_skips_business_error(self):
        from core.routing.request import Request
        from core.routing.response import Response

        class _FakeRouter:
            module = SimpleNamespace(name="melodi_invoicing")

            def __init__(self, handler):
                self._handler = handler

            def match(self, path, method):
                return self._handler, {}, [], {}, self.module

        class _FakeRequest(Request):
            def __init__(self, method="POST", path="/api/melodi_invoicing/pay"):
                self.method = method
                self.path = path
                self.headers = {}
                self.params = {}
                self.app = None
                self.module = None

            async def init_set(self):
                return None

        class _FakeResponse(Response):
            def __init__(self):
                self.headers = {}
                self.json_body = None

            def set_module(self, m):
                pass

            def set_header(self, k, v):
                self.headers[k] = v

            def send_json(self, body):
                self.json_body = body
                return body

            async def send_response(self, text):
                return text

        def _make_dispatcher(handler):
            disp = Dispatcher.__new__(Dispatcher)
            disp.app = self.app
            disp.router = _FakeRouter(handler)
            disp.type_dispatcher = "api"
            return disp

        # 1) MelodiBusinessError => 422 sans capture
        async def _biz_handler(req, res):
            raise MelodiBusinessError("Facture déjà réglée", code="melodi_invoicing.paid", http_status=422)

        disp_biz = _make_dispatcher(_biz_handler)
        req = _FakeRequest()
        res_biz = _FakeResponse()
        body, status_code = await disp_biz.dispatch("/api/melodi_invoicing/pay", req, res_biz)
        self.assertEqual(status_code, 422)
        self.assertEqual(body["code"], "melodi_invoicing.paid")
        self.assertEqual((await self.svc.list_events())["total"], 0)

        # 2) RuntimeError non gérée => 500 + error_id + header X-Error-Id + capture locale
        async def _crash_handler(req, res):
            raise RuntimeError("Division par zéro inattendue")

        disp_crash = _make_dispatcher(_crash_handler)
        res_crash = _FakeResponse()
        body, status_code = await disp_crash.dispatch("/api/melodi_invoicing/pay", req, res_crash)
        self.assertEqual(status_code, 500)
        self.assertIn("error_id", body)
        self.assertEqual(res_crash.headers.get("X-Error-Id"), body["error_id"])
        self.assertEqual((await self.svc.list_events())["total"], 1)


if __name__ == "__main__":
    unittest.main()
