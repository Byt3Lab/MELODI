import asyncio
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from base.controllers.api.modules import ModulesAPIController
from base.controllers.api.hub import BaseHubAPIController


class _DummyResponse:
    def __init__(self):
        self.payload = None
        self.status_code = None

    def render_json(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code
        return payload


class TestBaseModuleActivationWizard(unittest.TestCase):
    def test_activation_plan_transitive_missing_modules_python_and_inactive(self):
        """
        Scenario:
        - target_mod depends on dep_inactive (installed, inactive) and dep_missing (not installed)
        - dep_inactive depends on dep_sub_missing (not installed) and Python lib 'httpx>=0.27' (missing)
        - target_mod also has Python lib 'stripe>=10.0' (conflict)
        """
        readiness_map = {
            "target_mod": {
                "module_name": "target_mod",
                "is_ready": False,
                "module_dependencies": [
                    {"name": "dep_inactive", "title": "Dep Inactive", "raw": "dep_inactive", "constraints": [], "is_optional": False, "is_installed": True, "is_active": False, "installed_version": "1.0.0", "status": "inactive"},
                    {"name": "dep_missing", "title": "dep_missing", "raw": "dep_missing>=1.0", "constraints": [{"operator": ">=", "version": "1.0"}], "is_optional": False, "is_installed": False, "is_active": False, "installed_version": None, "status": "missing"},
                ],
                "python_dependencies": [
                    {"package_name": "stripe", "display_name": "stripe", "raw": "stripe>=10.0", "specifier": ">=10.0", "installed_version": "9.0.0", "location": "shared", "conflict": True, "conflict_details": "Version 9.0.0 incompatible", "is_compatible": False},
                ],
            },
            "dep_inactive": {
                "module_name": "dep_inactive",
                "is_ready": False,
                "module_dependencies": [
                    {"name": "dep_sub_missing", "title": "dep_sub_missing", "raw": "dep_sub_missing", "constraints": [], "is_optional": False, "is_installed": False, "is_active": False, "installed_version": None, "status": "missing"},
                ],
                "python_dependencies": [
                    {"package_name": "httpx", "display_name": "httpx", "raw": "httpx>=0.27", "specifier": ">=0.27", "installed_version": None, "location": "missing", "conflict": False, "conflict_details": None, "is_compatible": False},
                ],
            },
        }

        infos_map = {
            "target_mod": {"title": "Target Module", "version": "2.0.0"},
            "dep_inactive": {"title": "Dep Inactive", "version": "1.0.0"},
        }

        mm = SimpleNamespace(
            isInstall=lambda name: name in ("target_mod", "dep_inactive"),
            check_module_readiness=lambda name: readiness_map[name],
            check_module_distribution_compatibility=lambda name: True,
            get_module_infos=lambda name: infos_map.get(name, {}),
        )
        req = SimpleNamespace(
            params={},
            query={"mod": "target_mod"},
            module=SimpleNamespace(),
            app=SimpleNamespace(module_manager=mm, config=SimpleNamespace(SERVER_MODE="central")),
        )
        resp = _DummyResponse()

        fake_hub_store = {
            "status": "success",
            "modules": [
                {
                    "slug": "dep_missing",
                    "name": "Dep Missing",
                    "title": "Module manquant disponible sur le Hub.",
                    "latest_version": "1.4.0",
                    "download_url": "https://hub.example/dep_missing.zip",
                    "signature_hash": "abc123",
                    "publisher": {"name": "Byt3Lab"},
                }
            ],
        }

        async def run():
            with patch("base.services.hub_client_service.HubClientService.fetch_store", new=AsyncMock(return_value=fake_hub_store)):
                await ModulesAPIController.get_activation_plan_api(req, resp)

        asyncio.run(run())

        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.payload["success"])
        data = resp.payload["data"]

        missing_by_name = {m["name"]: m for m in data["missing_modules"]}
        self.assertIn("dep_missing", missing_by_name)
        self.assertTrue(missing_by_name["dep_missing"]["hub_available"])
        self.assertEqual(missing_by_name["dep_missing"]["hub_module"]["title"], "Module manquant disponible sur le Hub.")
        self.assertIn("dep_sub_missing", missing_by_name)
        self.assertFalse(missing_by_name["dep_sub_missing"]["hub_available"])

        py_by_pkg = {p["package_name"]: p for p in data["missing_python"]}
        self.assertIn("stripe", py_by_pkg)
        self.assertEqual(py_by_pkg["stripe"]["recommended_mode"], "isolated")
        self.assertIn("httpx", py_by_pkg)
        self.assertEqual(py_by_pkg["httpx"]["recommended_mode"], "shared")

        self.assertEqual([m["name"] for m in data["inactive_modules"]], ["dep_inactive"])
        self.assertFalse(data["summary"]["all_dependencies_installed"])
        self.assertTrue(data["summary"]["requires_cascade_confirmation"])
        self.assertFalse(data["summary"]["can_activate"])

    def test_activation_plan_only_inactive_dependencies(self):
        readiness_map = {
            "target_mod": {
                "module_name": "target_mod",
                "is_ready": False,
                "module_dependencies": [
                    {"name": "dep_a", "title": "Dep A", "raw": "dep_a", "constraints": [], "is_optional": False, "is_installed": True, "is_active": False, "installed_version": "1.0.0", "status": "inactive"},
                ],
                "python_dependencies": [],
            },
            "dep_a": {
                "module_name": "dep_a",
                "is_ready": True,
                "module_dependencies": [],
                "python_dependencies": [],
            },
        }
        mm = SimpleNamespace(
            isInstall=lambda name: True,
            check_module_readiness=lambda name: readiness_map[name],
            check_module_distribution_compatibility=lambda name: True,
            get_module_infos=lambda name: {"title": name, "version": "1.0.0"},
        )
        req = SimpleNamespace(
            params={},
            query={"mod": "target_mod"},
            module=SimpleNamespace(),
            app=SimpleNamespace(module_manager=mm, config=SimpleNamespace(SERVER_MODE="central")),
        )
        resp = _DummyResponse()
        asyncio.run(ModulesAPIController.get_activation_plan_api(req, resp))

        self.assertEqual(resp.status_code, 200)
        summary = resp.payload["data"]["summary"]
        self.assertTrue(summary["all_dependencies_installed"])
        self.assertTrue(summary["requires_cascade_confirmation"])
        self.assertTrue(summary["can_activate"])

    def test_vendor_install_skip_reload_flag(self):
        reload_mock = MagicMock()
        vm = SimpleNamespace(
            install_package_for_module=MagicMock(return_value=(True, "Installed", "1.0.0"))
        )
        req_skip = SimpleNamespace(
            json={"package_spec": "httpx>=0.27", "mode": "shared", "module_name": "byt3lab_bws", "skip_reload": True},
            app=SimpleNamespace(vendor_manager=vm, reload=reload_mock),
        )
        resp = _DummyResponse()
        asyncio.run(ModulesAPIController.vendor_install_api(req_skip, resp))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.payload["success"])
        self.assertFalse(resp.payload["restarting"])
        reload_mock.assert_not_called()

        req_reload = SimpleNamespace(
            json={"package_spec": "httpx>=0.27", "mode": "shared", "module_name": "byt3lab_bws", "skip_reload": False},
            app=SimpleNamespace(vendor_manager=vm, reload=reload_mock),
        )
        resp2 = _DummyResponse()
        asyncio.run(ModulesAPIController.vendor_install_api(req_reload, resp2))
        self.assertTrue(resp2.payload["restarting"])
        reload_mock.assert_called_once()

    def test_install_remote_module_skip_reload_flag(self):
        reload_mock = MagicMock()
        req = SimpleNamespace(
            json={"download_url": "https://hub.example/mod.zip", "skip_reload": True},
            form={},
            module=SimpleNamespace(),
            app=SimpleNamespace(supervision_mode="standalone", reload=reload_mock),
        )
        resp = _DummyResponse()

        async def run():
            with patch(
                "base.services.hub_client_service.HubClientService.download_and_install_module",
                new=AsyncMock(return_value=(True, "OK")),
            ):
                await BaseHubAPIController.install_remote_module_api(req, resp)

        asyncio.run(run())
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.payload["success"])
        self.assertFalse(resp.payload["restarting"])
        reload_mock.assert_not_called()

    def test_module_service_does_not_auto_install_python_deps(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        svc_path = os.path.join(root, "base", "services", "module_service.py")
        with open(svc_path, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("auto_install=True", src)
        self.assertIn("auto_install=False", src)

    def test_template_and_i18n_keys_for_activation_wizard(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        shell_path = os.path.join(root, "base", "templates", "spa", "modules_shell.html")
        with open(shell_path, "r", encoding="utf-8") as f:
            shell = f.read()

        for snippet in [
            "showActivationModal && activationTarget",
            "installMissingModuleDep(dep)",
            "installMissingPythonDep(pdep)",
            'v-model="confirmAutoActivateDeps"',
            ':disabled="!canConfirmWizardActivation"',
            "confirmActivationFromWizard",
        ]:
            self.assertIn(snippet, shell)

        for lang in ("fr", "en"):
            i18n_path = os.path.join(root, "base", "langs", lang, "admin_modules.json")
            with open(i18n_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for key in [
                "modules.activation_wizard_title",
                "modules.activation_step_missing_modules",
                "modules.activation_step_missing_python",
                "modules.activation_step_inactive_deps",
                "modules.activation_confirm_cascade_checkbox",
                "modules.activation_install_from_hub",
                "modules.activation_install_in_vendor",
            ]:
                self.assertIn(key, data, f"Missing key {key} in {lang}/admin_modules.json")


if __name__ == "__main__":
    unittest.main()
