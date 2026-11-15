from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from importlib.abc import MetaPathFinder
from importlib.machinery import PathFinder
from pathlib import Path
from typing import Any

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import Version

logger = logging.getLogger("core.vendor_manager")


class ScopedVendorImporter(MetaPathFinder):
    """
    Hook d'import contextuel (sys.meta_path).
    Lorsqu'un module est isolé dans /vendor/isolated/<module_name>/,
    tous les imports exécutés depuis 'modules/<module_name>/' pour ce paquet
    sont automatiquement résolus dans son dossier privé.
    """

    def __init__(self, vendor_manager: "CentralVendorManager"):
        self.vendor_manager = vendor_manager

    def find_spec(self, fullname: str, path: Any = None, target: Any = None):
        isolated_map = self.vendor_manager.get_isolated_map()
        if not isolated_map:
            return None

        # Identifier le module appelant depuis la pile d'exécution
        top_name = fullname.split(".")[0]
        caller_module_name = self._detect_caller_module()
        if not caller_module_name:
            return None

        isolated_pkgs = isolated_map.get(caller_module_name, {})
        if top_name not in isolated_pkgs:
            return None

        # Le paquet est isolé pour ce module spécifique
        isolated_dir = self.vendor_manager.isolated_dir / caller_module_name
        if not isolated_dir.is_dir():
            return None

        # Déléguer la recherche à PathFinder sur le chemin privé
        search_paths = [str(isolated_dir)]
        if path:
            search_paths = list(path) + search_paths
        return PathFinder.find_spec(fullname, search_paths, target)

    def _detect_caller_module(self) -> str | None:
        """Détecte si l'appel d'import courant provient de modules/<nom_module>/..."""
        frame = sys._getframe(2)
        while frame:
            filename = frame.f_code.co_filename
            if "modules" in filename:
                norm = os.path.normpath(filename)
                parts = norm.split(os.sep)
                if "modules" in parts:
                    idx = parts.index("modules")
                    if idx + 1 < len(parts):
                        return parts[idx + 1]
            frame = frame.f_back
        return None


class CentralVendorManager:
    """
    Gestionnaire centralisé des dépendances Python pour les modules MELODI.
    Architecture hybride : Mutualisé par défaut dans /vendor/, Isolé sur conflit dans /vendor/isolated/<module>/.
    """

    _instance: "CentralVendorManager | None" = None

    def __init__(self, base_dir: str | Path | None = None):
        if base_dir:
            self.base_dir = Path(base_dir).resolve()
        else:
            self.base_dir = Path(__file__).resolve().parent.parent.parent

        self.vendor_dir = self.base_dir / "vendor"
        self.isolated_dir = self.vendor_dir / "isolated"
        self.manifest_file = self.vendor_dir / "manifest.json"
        self._importer: ScopedVendorImporter | None = None

    @classmethod
    def get_instance(cls, base_dir: str | Path | None = None) -> "CentralVendorManager":
        if cls._instance is None:
            cls._instance = cls(base_dir)
        return cls._instance

    def init_environment(self) -> None:
        """Initialise le dossier /vendor/, l'ajoute à sys.path et enregistre l'import hook."""
        self.vendor_dir.mkdir(parents=True, exist_ok=True)
        self.isolated_dir.mkdir(parents=True, exist_ok=True)

        vendor_str = str(self.vendor_dir)
        if vendor_str not in sys.path:
            # Inséré en début de sys.path (après le répertoire de base)
            sys.path.insert(1, vendor_str)

        if not self._importer:
            self._importer = ScopedVendorImporter(self)
            if self._importer not in sys.meta_path:
                sys.meta_path.insert(0, self._importer)

        if not self.manifest_file.is_file():
            self._save_manifest({"packages": {}, "isolated": {}})

    def load_manifest(self) -> dict[str, Any]:
        """Charge le manifest JSON."""
        if not self.manifest_file.is_file():
            return {"packages": {}, "isolated": {}}
        try:
            with open(self.manifest_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning("Erreur lors de la lecture de %s: %s", self.manifest_file, e)
            return {"packages": {}, "isolated": {}}

    def _save_manifest(self, data: dict[str, Any]) -> None:
        """Sauvegarde le manifest JSON."""
        self.vendor_dir.mkdir(parents=True, exist_ok=True)
        with open(self.manifest_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get_isolated_map(self) -> dict[str, dict[str, str]]:
        """Retourne la table de routage des paquets isolés {module_name: {pkg_name: version}}."""
        manifest = self.load_manifest()
        return manifest.get("isolated", {})

    def parse_module_dependencies(self, module_path: Path) -> list[str]:
        """Extrait les dépendances déclarées dans infos.json (depends_python) ou requirements.txt."""
        deps: list[str] = []
        infos_path = module_path / "infos.json"
        if infos_path.is_file():
            try:
                with open(infos_path, "r", encoding="utf-8") as f:
                    infos = json.load(f)
                    raw = infos.get("depends_python") or infos.get("python_dependencies") or []
                    if isinstance(raw, list):
                        deps.extend([str(item).strip() for item in raw if str(item).strip()])
            except Exception as e:
                logger.error("Erreur lecture infos.json pour %s: %s", module_path, e)

        req_path = module_path / "requirements.txt"
        if req_path.is_file():
            try:
                with open(req_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#"):
                            if line not in deps:
                                deps.append(line)
            except Exception as e:
                logger.error("Erreur lecture requirements.txt pour %s: %s", module_path, e)

        return deps

    def resolve_module_dependencies(self, module_name: str, module_path: Path, auto_install: bool = True) -> dict[str, Any]:
        """
        Résout et installe si nécessaire les dépendances du module :
        - Mutualise dans /vendor/ si compatible
        - Isole dans /vendor/isolated/<module_name>/ en cas de conflit bloquant
        """
        self.init_environment()
        deps = self.parse_module_dependencies(module_path)
        manifest = self.load_manifest()
        packages = manifest.setdefault("packages", {})
        isolated = manifest.setdefault("isolated", {})

        results: dict[str, Any] = {"resolved": [], "isolated": [], "errors": []}

        for dep_str in deps:
            try:
                req = Requirement(dep_str)
                pkg_name = req.name.lower().replace("-", "_")
            except Exception as e:
                logger.error("Spécification de dépendance invalide '%s' dans %s: %s", dep_str, module_name, e)
                results["errors"].append({"dep": dep_str, "error": str(e)})
                continue

            # Cas 1 : Le paquet est déjà présent dans le vendor partagé
            if pkg_name in packages:
                existing = packages[pkg_name]
                installed_version_str = existing.get("version", "0.0.0")
                installed_version = Version(installed_version_str)

                # Vérifier si la version installée satisfait la contrainte
                if req.specifier.contains(installed_version):
                    if module_name not in existing.get("used_by", []):
                        existing.setdefault("used_by", []).append(module_name)
                    results["resolved"].append({"name": pkg_name, "version": installed_version_str, "mode": "shared"})
                    continue

                # Incompatibilité : isolation pour ce module
                logger.warning(
                    "Conflit de dépendance pour '%s': %s exige '%s', mais la version partagée est %s. BASCULE EN ISOLATION.",
                    pkg_name, module_name, dep_str, installed_version_str
                )
                if auto_install:
                    target_dir = self.isolated_dir / module_name
                    target_dir.mkdir(parents=True, exist_ok=True)
                    success, installed_ver = self._install_package(dep_str, target_dir)
                    if success:
                        isolated.setdefault(module_name, {})[pkg_name] = installed_ver or str(req.specifier)
                        results["isolated"].append({"name": pkg_name, "version": installed_ver, "mode": "isolated"})
                    else:
                        results["errors"].append({"dep": dep_str, "error": "Échec pip install dans isolation"})
                continue

            # Cas 2 : Le paquet n'est pas encore présent dans le vendor partagé
            if auto_install:
                success, installed_ver = self._install_package(dep_str, self.vendor_dir)
                if success:
                    packages[pkg_name] = {
                        "version": installed_ver or "unknown",
                        "raw_req": dep_str,
                        "used_by": [module_name]
                    }
                    results["resolved"].append({"name": pkg_name, "version": installed_ver, "mode": "shared_new"})
                else:
                    results["errors"].append({"dep": dep_str, "error": "Échec installation dans /vendor/"})

        self._save_manifest(manifest)
        return results

    def unregister_module(self, module_name: str, clean_orphans: bool = False) -> None:
        """Retire un module du manifest et supprime son isolation éventuelle."""
        manifest = self.load_manifest()
        packages = manifest.get("packages", {})
        isolated = manifest.get("isolated", {})

        # Retirer de used_by
        for pkg_info in packages.values():
            if module_name in pkg_info.get("used_by", []):
                pkg_info["used_by"].remove(module_name)

        # Supprimer le dossier d'isolation du module
        if module_name in isolated:
            del isolated[module_name]
            module_isolated_dir = self.isolated_dir / module_name
            if module_isolated_dir.is_dir():
                shutil.rmtree(module_isolated_dir, ignore_errors=True)

        self._save_manifest(manifest)

        if clean_orphans:
            self.clean_orphans()

    def clean_orphans(self) -> list[str]:
        """Supprime du vendor partagé les paquets qui ne sont plus utilisés par aucun module."""
        manifest = self.load_manifest()
        packages = manifest.get("packages", {})
        removed: list[str] = []

        to_delete = [name for name, data in packages.items() if not data.get("used_by")]
        for pkg_name in to_delete:
            pkg_dir = self.vendor_dir / pkg_name
            if pkg_dir.is_dir():
                shutil.rmtree(pkg_dir, ignore_errors=True)
            # Supprimer les .dist-info associés
            for dist in self.vendor_dir.glob(f"{pkg_name}-*.dist-info"):
                if dist.is_dir():
                    shutil.rmtree(dist, ignore_errors=True)
            del packages[pkg_name]
            removed.append(pkg_name)

        if removed:
            self._save_manifest(manifest)
            logger.info("Paquets orphelins supprimés de /vendor/ : %s", removed)

        return removed

    def _install_package(self, requirement_str: str, target_dir: Path) -> tuple[bool, str | None]:
        """Installe un paquet via pip --target."""
        try:
            cmd = [
                sys.executable, "-m", "pip", "install",
                requirement_str,
                "--target", str(target_dir),
                "--no-user",
                "--upgrade"
            ]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
            # Détecter la version installée
            installed_version = self._detect_installed_version(requirement_str, target_dir)
            return True, installed_version
        except subprocess.CalledProcessError as e:
            logger.error("Erreur pip install '%s' vers %s: %s", requirement_str, target_dir, e.stderr)
            return False, None

    def _detect_installed_version(self, requirement_str: str, target_dir: Path) -> str | None:
        """Détecte la version d'un paquet installé dans un target_dir en lisant les dossiers .dist-info."""
        try:
            req = Requirement(requirement_str)
            clean_name = req.name.lower().replace("-", "_")
            for entry in target_dir.glob("*.dist-info"):
                stem = entry.name.lower().replace("-", "_")
                if stem.startswith(clean_name + "_") or stem.startswith(clean_name + "-"):
                    parts = entry.stem.split("-")
                    if len(parts) >= 2:
                        return parts[1]
        except Exception:
            pass
        return None

    def get_status(self) -> dict[str, Any]:
        """Retourne l'état complet du gestionnaire vendor pour l'UI et la CLI."""
        manifest = self.load_manifest()
        return {
            "vendor_path": str(self.vendor_dir),
            "isolated_path": str(self.isolated_dir),
            "shared_packages": manifest.get("packages", {}),
            "isolated_modules": manifest.get("isolated", {})
        }
