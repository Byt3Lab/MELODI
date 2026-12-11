import asyncio
import decimal
import os
import unittest
import uuid
from datetime import date, datetime, timezone
from unittest.mock import patch

from quart import Quart

from core.adapters.json_provider import (
    OrjsonProvider,
    fast_json_dumps,
    fast_json_loads,
    install_json_provider,
    is_orjson_enabled,
)
from core.adapters.quart_adapter import QuartAdapter


class TestOrjsonProviderAndRuntime(unittest.TestCase):
    def setUp(self):
        self._orig_orjson = os.environ.get("MELODI_DISABLE_ORJSON")
        self._orig_uvloop = os.environ.get("MELODI_DISABLE_UVLOOP")
        os.environ.pop("MELODI_DISABLE_ORJSON", None)
        os.environ.pop("MELODI_DISABLE_UVLOOP", None)

    def tearDown(self):
        if self._orig_orjson is None:
            os.environ.pop("MELODI_DISABLE_ORJSON", None)
        else:
            os.environ["MELODI_DISABLE_ORJSON"] = self._orig_orjson
        if self._orig_uvloop is None:
            os.environ.pop("MELODI_DISABLE_UVLOOP", None)
        else:
            os.environ["MELODI_DISABLE_UVLOOP"] = self._orig_uvloop

    def test_orjson_provider_installed_by_default_on_quart_adapter(self):
        self.assertTrue(is_orjson_enabled())
        adapter = QuartAdapter()
        self.assertEqual(adapter.json_engine, "orjson")
        self.assertIsInstance(adapter.app.json, OrjsonProvider)

    def test_orjson_serializes_erp_types_and_utf8(self):
        uid = uuid.uuid4()
        now = datetime(2026, 12, 10, 15, 30, 0, tzinfo=timezone.utc)
        today = date(2026, 12, 10)
        payload = {
            "id": uid,
            "amount": decimal.Decimal("1250.75"),
            "created_at": now,
            "due_date": today,
            "tags": {"facture", "urgent"},
            "label": "Facture réglée — Société Byt3Lab",
            42: "int-key-ok",
        }
        raw = fast_json_dumps(payload)
        parsed = fast_json_loads(raw)
        self.assertEqual(parsed["id"], str(uid))
        self.assertAlmostEqual(parsed["amount"], 1250.75)
        self.assertEqual(parsed["due_date"], "2026-12-10")
        self.assertEqual(set(parsed["tags"]), {"facture", "urgent"})
        self.assertEqual(parsed["label"], "Facture réglée — Société Byt3Lab")
        self.assertEqual(parsed["42"], "int-key-ok")

    def test_orjson_quart_response_roundtrip(self):
        app = Quart(__name__)
        engine = install_json_provider(app)
        self.assertEqual(engine, "orjson")

        @app.route("/test-json", methods=["POST"])
        async def _echo():
            from quart import jsonify, request
            body = await request.get_json()
            return jsonify({"received": body, "price": decimal.Decimal("99.50")})

        async def _run():
            client = app.test_client()
            resp = await client.post("/test-json", json={"nom": "Éléonore"})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.mimetype, "application/json")
            data = await resp.get_json()
            self.assertEqual(data["received"]["nom"], "Éléonore")
            self.assertAlmostEqual(data["price"], 99.5)

        asyncio.run(_run())

    def test_disable_orjson_env_falls_back_to_stdlib(self):
        os.environ["MELODI_DISABLE_ORJSON"] = "1"
        self.assertFalse(is_orjson_enabled())
        app = Quart(__name__)
        engine = install_json_provider(app)
        self.assertEqual(engine, "stdlib")
        self.assertNotIsInstance(app.json, OrjsonProvider)
        raw = fast_json_dumps({"price": decimal.Decimal("12.5")})
        self.assertEqual(fast_json_loads(raw)["price"], 12.5)

    def test_uvloop_is_available_on_linux(self):
        if os.name == "posix":
            import uvloop
            self.assertTrue(hasattr(uvloop, "EventLoopPolicy"))


if __name__ == "__main__":
    unittest.main()
