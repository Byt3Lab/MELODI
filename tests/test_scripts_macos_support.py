import os
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from scripts import delete_service, install_service, start, utils


class TestScriptsMacOSSupport(unittest.TestCase):
    def test_utils_is_admin_mac(self):
        with patch.object(os, "getuid", return_value=0, create=True):
            self.assertTrue(utils.is_admin("mac"))
            self.assertTrue(utils.is_admin("darwin"))
        with patch.object(os, "getuid", return_value=501, create=True):
            self.assertFalse(utils.is_admin("mac"))

    def test_utils_mac_service_label_and_detection(self):
        self.assertEqual(utils.get_mac_service_label("melodi"), "com.melodi.melodi")
        self.assertEqual(utils.get_mac_service_label("com.custom.svc"), "com.custom.svc")

        with patch("scripts.utils.os.path.exists", return_value=False), patch(
            "scripts.utils.subprocess.run", return_value=MagicMock(returncode=0)
        ) as mock_run:
            self.assertTrue(utils.is_service_installed("melodi", "mac"))
            mock_run.assert_called_once()
            self.assertEqual(mock_run.call_args[0][0], ["launchctl", "list", "com.melodi.melodi"])

    def test_start_server_auto_darwin(self):
        with patch.object(sys, "platform", "darwin"), patch(
            "scripts.start.subprocess.run"
        ) as mock_run:
            start.start_server("0.0.0.0", 3000, "prod", "auto", "melodi", mode="central")
            mock_run.assert_called_once()
            cmd = mock_run.call_args[0][0]
            self.assertIn("hypercorn", cmd)
            self.assertEqual(mock_run.call_args[1]["env"]["MELODI_PLATFORM"], "mac")

    def test_install_service_resolve_python_mac(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            py_path = os.path.join(tmpdir, "venv", "bin", "python3")
            os.makedirs(os.path.dirname(py_path), exist_ok=True)
            with open(py_path, "w", encoding="utf-8") as f:
                f.write("")

            with patch.object(install_service, "base_dir", tmpdir):
                resolved = install_service.resolve_python_executable("mac")
                self.assertEqual(resolved, py_path)

    def test_install_and_delete_mac_service(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            plist_file = os.path.join(tmpdir, "com.melodi.melodi.plist")
            py_path = os.path.join(tmpdir, "python3")
            with open(py_path, "w", encoding="utf-8") as f:
                f.write("")

            real_open = open
            real_exists = os.path.exists
            real_remove = os.remove

            def fake_open(path, *args, **kwargs):
                if path == "/Library/LaunchDaemons/com.melodi.melodi.plist":
                    return real_open(plist_file, *args, **kwargs)
                return real_open(path, *args, **kwargs)

            with patch.object(install_service, "os_type", "mac"), patch.object(
                install_service, "base_dir", tmpdir
            ), patch("scripts.install_service.is_admin", return_value=True), patch(
                "scripts.install_service.is_service_installed", return_value=False
            ), patch(
                "scripts.install_service.os.path.exists",
                side_effect=lambda p: real_exists(plist_file)
                if p == "/Library/LaunchDaemons/com.melodi.melodi.plist"
                else real_exists(p),
            ), patch("builtins.open", side_effect=fake_open), patch(
                "scripts.install_service.os.chmod"
            ), patch(
                "scripts.install_service.subprocess.run", return_value=MagicMock(returncode=0)
            ):
                ok = install_service.install_service(
                    port=5000,
                    service_name="melodi",
                    host="0.0.0.0",
                    env="prod",
                    python_path=py_path,
                    user="melodiuser",
                )
                self.assertTrue(ok)
                self.assertTrue(real_exists(plist_file))
                with real_open(plist_file, "rb") as f:
                    data = plistlib.load(f)
                self.assertEqual(data["Label"], "com.melodi.melodi")
                self.assertEqual(data["UserName"], "melodiuser")
                self.assertEqual(data["ProgramArguments"][0], py_path)
                self.assertIn("--plateform", data["ProgramArguments"])
                self.assertIn("mac", data["ProgramArguments"])

            with patch.object(delete_service, "os_type", "mac"), patch(
                "scripts.delete_service.is_admin", return_value=True
            ), patch(
                "scripts.delete_service.is_service_installed", return_value=True
            ), patch(
                "scripts.delete_service.os.path.exists",
                side_effect=lambda p: real_exists(plist_file)
                if p == "/Library/LaunchDaemons/com.melodi.melodi.plist"
                else real_exists(p),
            ), patch(
                "scripts.delete_service.os.remove",
                side_effect=lambda p: real_remove(plist_file)
                if p == "/Library/LaunchDaemons/com.melodi.melodi.plist"
                else real_remove(p),
            ), patch(
                "scripts.delete_service.subprocess.run", return_value=MagicMock(returncode=0)
            ):
                ok = delete_service.delete_service("melodi")
                self.assertTrue(ok)
                self.assertFalse(real_exists(plist_file))


if __name__ == "__main__":
    unittest.main()
