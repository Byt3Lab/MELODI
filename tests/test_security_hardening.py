"""Bank-grade security hardening regression tests (Zip-Slip, SSRF, Security Headers, Hub JWT Secret)."""
import asyncio
import os
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace

from core.utils.zip_security import safe_extract_zip, ZipSecurityError
from core.adapters.quart_adapter import QuartAdapter
from base.services.hub_client_service import HubClientService


class TestSecurityHardening(unittest.TestCase):
    def test_zip_slip_traversal_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            zpath = Path(td) / "evil.zip"
            out = Path(td) / "out"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("../../pwned.txt", "owned")
            with self.assertRaises(ZipSecurityError):
                safe_extract_zip(zpath, out)
            self.assertFalse((Path(td) / "pwned.txt").exists())

    def test_zip_absolute_path_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            zpath = Path(td) / "abs.zip"
            out = Path(td) / "out"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("/tmp/melodi_abs_pwn.txt", "owned")
            with self.assertRaises(ZipSecurityError):
                safe_extract_zip(zpath, out)

    def test_zip_symlink_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            zpath = Path(td) / "sym.zip"
            out = Path(td) / "out"
            with zipfile.ZipFile(zpath, "w") as zf:
                zi = zipfile.ZipInfo("link_to_etc")
                zi.create_system = 3
                zi.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(zi, "/etc/passwd")
            with self.assertRaises(ZipSecurityError):
                safe_extract_zip(zpath, out)

    def test_zip_valid_archive_extracts_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            zpath = Path(td) / "good.zip"
            out = Path(td) / "out"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("mod/infos.json", '{"name":"ok"}')
            safe_extract_zip(zpath, out)
            self.assertTrue((out / "mod" / "infos.json").is_file())

    def test_hub_resolve_url_ssrf_and_exfiltration_blocked(self):
        svc = HubClientService(SimpleNamespace(app=SimpleNamespace()))
        hub = "https://hub.melodi.example"
        # Relative and same-origin allowed
        self.assertEqual(svc.resolve_url(hub, "/api/download/1.zip"), "https://hub.melodi.example/api/download/1.zip")
        self.assertEqual(svc.resolve_url(hub, "https://hub.melodi.example/dl.zip"), "https://hub.melodi.example/dl.zip")
        # Cloud metadata SSRF blocked
        with self.assertRaises(ValueError):
            svc.resolve_url(hub, "http://169.254.169.254/latest/meta-data/")
        # Arbitrary external origin (JWT exfiltration) blocked
        with self.assertRaises(ValueError):
            svc.resolve_url(hub, "https://attacker.evil/steal.zip")
        # Non-HTTP scheme blocked
        with self.assertRaises(ValueError):
            svc.resolve_url(hub, "file:///etc/passwd")

    def test_quart_adapter_security_headers_and_cookie_flags(self):
        adapter = QuartAdapter()
        self.assertTrue(adapter.app.config.get("SESSION_COOKIE_HTTPONLY"))
        self.assertEqual(adapter.app.config.get("SESSION_COOKIE_SAMESITE"), "Lax")

        @adapter.app.route("/sec-ping")
        async def sec_ping():
            return "ok", 200

        async def _check():
            client = adapter.app.test_client()
            resp = await client.get("/sec-ping")
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(resp.headers.get("X-Frame-Options"), "SAMEORIGIN")
            self.assertEqual(resp.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
            self.assertIn("geolocation=()", resp.headers.get("Permissions-Policy", ""))

        asyncio.run(_check())

    def test_hub_jwt_secret_not_hardcoded(self):
        from modules.melodi_hub.controllers.api import HubJwtManager
        secret = asyncio.run(HubJwtManager.get_jwt_secret(SimpleNamespace()))
        self.assertNotEqual(secret, "melodi_hub_jwt_secret_key_byt3lab_2026")
        self.assertGreaterEqual(len(secret), 32)


if __name__ == "__main__":
    unittest.main()
