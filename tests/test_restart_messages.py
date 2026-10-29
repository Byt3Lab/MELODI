import unittest
from unittest import mock
from core.utils import get_os_type, is_docker, get_restart_command, get_restart_instructions


class TestRestartPlatformAdaptation(unittest.TestCase):
    def test_docker_environment(self):
        class MockApp:
            running_config = {"plateform": "docker"}

        app = MockApp()
        self.assertTrue(is_docker(app))
        self.assertEqual(get_os_type(app), "docker")
        self.assertEqual(get_restart_command(app), "docker compose restart melodi_app")

        fr_enroll = get_restart_instructions(app, target_mode="finish_install", lang="fr")
        self.assertIn("conteneur Docker", fr_enroll["subtitle"])
        self.assertEqual(fr_enroll["command"], "docker compose restart melodi_app")

        en_normal = get_restart_instructions(app, target_mode="normal", lang="en")
        self.assertIn("Docker container", en_normal["subtitle"])
        self.assertEqual(en_normal["command"], "docker compose restart melodi_app")

    def test_windows_environment(self):
        with mock.patch("platform.system", return_value="Windows"), \
             mock.patch("sys.platform", "win32"), \
             mock.patch("core.utils.is_docker", return_value=False):
            self.assertEqual(get_os_type(), "windows")
            self.assertEqual(get_restart_command(), "python main.py")

            fr_enroll = get_restart_instructions(target_mode="finish_install", lang="fr")
            self.assertIn("Windows", fr_enroll["subtitle"])
            self.assertEqual(fr_enroll["command"], "python main.py")

            en_normal = get_restart_instructions(target_mode="normal", lang="en")
            self.assertIn("Windows", en_normal["subtitle"])

    def test_mac_environment(self):
        with mock.patch("platform.system", return_value="Darwin"), \
             mock.patch("sys.platform", "darwin"), \
             mock.patch("core.utils.is_docker", return_value=False):
            self.assertEqual(get_os_type(), "mac")
            self.assertEqual(get_restart_command(), "python3 main.py")

            fr_enroll = get_restart_instructions(target_mode="finish_install", lang="fr")
            self.assertIn("macOS", fr_enroll["subtitle"])
            self.assertEqual(fr_enroll["command"], "python3 main.py")

            en_normal = get_restart_instructions(target_mode="normal", lang="en")
            self.assertIn("macOS", en_normal["subtitle"])

    def test_linux_environment(self):
        with mock.patch("platform.system", return_value="Linux"), \
             mock.patch("sys.platform", "linux"), \
             mock.patch("core.utils.is_docker", return_value=False):
            self.assertEqual(get_os_type(), "linux")
            self.assertEqual(get_restart_command(), "python3 main.py")

            fr_enroll = get_restart_instructions(target_mode="finish_install", lang="fr")
            self.assertIn("Linux", fr_enroll["subtitle"])
            self.assertEqual(fr_enroll["command"], "python3 main.py")

            en_normal = get_restart_instructions(target_mode="normal", lang="en")
            self.assertIn("Linux", en_normal["subtitle"])


if __name__ == "__main__":
    unittest.main()
