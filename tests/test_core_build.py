import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.build import build_core, get_core_version


class TestCoreBuild(unittest.TestCase):
    def test_core_build_contains_all_required_files(self):
        root_dir = Path(__file__).resolve().parent.parent
        version = get_core_version(root_dir)

        with tempfile.TemporaryDirectory() as tmp_dir:
            dist_dir = Path(tmp_dir)
            build_core(root_dir, dist_dir, skip_obfuscate=True)

            zip_path = dist_dir / f"melodi_{version}.zip"
            self.assertTrue(zip_path.exists(), f"Archive introuvable: {zip_path}")

            with zipfile.ZipFile(zip_path, "r") as zipf:
                names = set(zipf.namelist())

                # 1. Fichiers racine indispensables (incluant docker-compose postgres & redis)
                required_root_files = [
                    "melodi/main.py",
                    "melodi/requirements.txt",
                    "melodi/Dockerfile",
                    "melodi/docker-compose.yml",
                    "melodi/docker-compose-postgres.yml",
                    "melodi/docker-compose-redis.yml",
                    "melodi/start.sh",
                ]
                for req in required_root_files:
                    self.assertIn(req, names, f"Fichier racine manquant dans le build: {req}")

                # 2. Répertoires essentiels du cœur, du module base et des scripts
                required_prefixes = [
                    "melodi/core/",
                    "melodi/base/",
                    "melodi/base/templates/",
                    "melodi/base/static/",
                    "melodi/base/static/melodiJS/",
                    "melodi/base/langs/fr/",
                    "melodi/base/langs/en/",
                    "melodi/scripts/",
                ]
                for prefix in required_prefixes:
                    self.assertTrue(
                        any(n.startswith(prefix) for n in names),
                        f"Répertoire manquant dans le build: {prefix}",
                    )

                # 3. Fichiers clés de core, base et scripts
                required_app_files = [
                    "melodi/core/__init__.py",
                    "melodi/base/__init__.py",
                    "melodi/base/infos.json",
                    "melodi/base/module.py",
                    "melodi/base/static/base.js",
                    "melodi/base/static/base.css",
                    "melodi/scripts/start.py",
                ]
                for req in required_app_files:
                    self.assertIn(req, names, f"Fichier applicatif manquant dans le build: {req}")

                # 4. Vérification des exclusions (.pyc, __pycache__, .git, sources .ts/.scss hors libs/melodiJS)
                for n in names:
                    self.assertNotIn("__pycache__", n)
                    self.assertFalse(n.endswith(".pyc"), f"Fichier .pyc ne doit pas être inclus: {n}")
                    if n.endswith(".ts") or n.endswith(".scss"):
                        self.assertTrue(
                            "/libs/" in n or "/lib/" in n or "/melodiJS/" in n,
                            f"Source TS/SCSS non compilée incluse hors libs/melodiJS: {n}",
                        )

                # 5. Vérification de l'intégrité du zip
                self.assertIsNone(zipf.testzip(), "Archive ZIP corrompue")


if __name__ == "__main__":
    unittest.main()
