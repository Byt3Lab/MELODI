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

    def inspect_module_python_dependencies(self, module_name: str, module_path: Path | None = None) -> list[dict[str, Any]]:
        """
        Inspecte en profondeur les dépendances Python déclarées par un module :
        - Détecte l'emplacement d'installation (shared, isolated, system, missing).
        - Teste la compatibilité avec la contrainte de version spécifiée.
        - Identifie les conflits potentiels.
        - Récupère la liste de tous les autres modules qui utilisent chaque paquet.
        """
        if module_path is None:
            module_path = self.base_dir / "modules" / module_name
            if not module_path.is_dir():
                module_path = self.base_dir / module_name

        deps = self.parse_module_dependencies(module_path)
        manifest = self.load_manifest()
        packages = manifest.get("packages", {})
        isolated = manifest.get("isolated", {})

        results: list[dict[str, Any]] = []

        for dep_str in deps:
            try:
                req = Requirement(dep_str)
                pkg_name = req.name.lower().replace("-", "_")
            except Exception as e:
                results.append({
                    "raw": dep_str,
                    "package_name": dep_str,
                    "display_name": dep_str,
                    "specifier": "*",
                    "location": "error",
                    "is_installed": False,
                    "installed_version": None,
                    "is_compatible": False,
                    "is_isolated": False,
                    "conflict": True,
                    "conflict_details": f"Spécification invalide : {str(e)}",
                    "used_by": [],
                    "can_isolate": False,
                })
                continue

            isolated_version = isolated.get(module_name, {}).get(pkg_name)
            location = "missing"
            installed_version: str | None = None
            is_isolated = False

            # Cas 1 : Paquet isolé pour ce module
            if isolated_version:
                location = "isolated"
                installed_version = isolated_version
                is_isolated = True
            # Cas 2 : Paquet présent dans le vendor partagé
            elif pkg_name in packages:
                location = "shared"
                installed_version = packages[pkg_name].get("version")
                is_isolated = False
            # Cas 3 : Paquet présent dans l'environnement Python d'exécution (venv/système)
            else:
                try:
                    import importlib.metadata
                    installed_version = importlib.metadata.version(req.name)
                    location = "system"
                    is_isolated = False
                except Exception:
                    # Tenter avec le nom normalisé
                    try:
                        import importlib.metadata
                        installed_version = importlib.metadata.version(pkg_name)
                        location = "system"
                        is_isolated = False
                    except Exception:
                        location = "missing"
                        installed_version = None
                        is_isolated = False

            # Vérification de compatibilité
            is_installed = bool(installed_version)
            is_compatible = False
            if is_installed and installed_version:
                try:
                    is_compatible = req.specifier.contains(Version(installed_version))
                except Exception:
                    is_compatible = True

            # Analyse des conflits
            conflict = False
            conflict_details: str | None = None

            if location == "shared" and not is_compatible:
                conflict = True
                conflict_details = f"La version partagée ({installed_version}) ne satisfait pas l'exigence {dep_str}."
            elif location == "system" and not is_compatible:
                conflict = True
                conflict_details = f"La version système ({installed_version}) ne satisfait pas l'exigence {dep_str}."
            elif location == "missing":
                conflict = False
                conflict_details = "Bibliothèque non installée."

            # Liste des modules consommateurs
            used_by = []
            if pkg_name in packages:
                used_by = list(packages[pkg_name].get("used_by", []))
            elif is_installed and location == "system":
                used_by = ["system"]

            results.append({
                "raw": dep_str,
                "package_name": pkg_name,
                "display_name": req.name,
                "specifier": str(req.specifier) if str(req.specifier) else "*",
                "location": location,
                "is_installed": is_installed,
                "installed_version": installed_version,
                "is_compatible": is_compatible,
                "is_isolated": is_isolated,
                "conflict": conflict,
                "conflict_details": conflict_details,
                "used_by": used_by,
                "can_isolate": True,
            })

        return results

    def isolate_package(self, module_name: str, package_spec: str) -> tuple[bool, str, str | None]:
        """
        Isole une bibliothèque Python spécifiquement pour un module dans /vendor/isolated/<module_name>/.
        Met à jour le manifest.
        """
        self.init_environment()
        try:
            req = Requirement(package_spec)
            pkg_name = req.name.lower().replace("-", "_")
        except Exception as e:
            return False, f"Spécification de paquet invalide '{package_spec}': {e}", None

        target_dir = self.isolated_dir / module_name
        target_dir.mkdir(parents=True, exist_ok=True)

        success, installed_ver = self._install_package(package_spec, target_dir)
        if not success:
            return False, f"Échec de l'installation du paquet isolé '{package_spec}'.", None

        manifest = self.load_manifest()
        manifest.setdefault("isolated", {}).setdefault(module_name, {})[pkg_name] = installed_ver or str(req.specifier)

        # Retirer le module de 'used_by' du paquet partagé s'il y était
        packages = manifest.get("packages", {})
        if pkg_name in packages and module_name in packages[pkg_name].get("used_by", []):
            packages[pkg_name]["used_by"].remove(module_name)

        self._save_manifest(manifest)
        logger.info("Paquet '%s' isolé avec succès pour le module '%s' (version %s)", pkg_name, module_name, installed_ver)
        return True, f"Paquet '{pkg_name}' isolé avec succès pour '{module_name}' (v{installed_ver}).", installed_ver

    def unisolate_package(self, module_name: str, package_name: str) -> tuple[bool, str]:
        """
        Supprime l'isolation d'un paquet pour un module et tente de le reconnecter au vendor mutualisé.
        """
        manifest = self.load_manifest()
        isolated = manifest.get("isolated", {})
        packages = manifest.get("packages", {})

        clean_name = package_name.lower().replace("-", "_")

        if module_name not in isolated or clean_name not in isolated[module_name]:
            return False, f"Le paquet '{clean_name}' n'est pas isolé pour le module '{module_name}'."

        # Supprimer l'entrée du manifest
        del isolated[module_name][clean_name]
        if not isolated[module_name]:
            del isolated[module_name]

        # Supprimer les fichiers physiques du paquet dans le dossier isolé du module
        module_isolated_dir = self.isolated_dir / module_name
        if module_isolated_dir.is_dir():
            pkg_dir = module_isolated_dir / clean_name
            if pkg_dir.is_dir():
                shutil.rmtree(pkg_dir, ignore_errors=True)
            for dist in module_isolated_dir.glob(f"{clean_name}-*.dist-info"):
                if dist.is_dir():
                    shutil.rmtree(dist, ignore_errors=True)
            # Si le dossier du module est vide, le supprimer
            try:
                if not os.listdir(module_isolated_dir):
                    shutil.rmtree(module_isolated_dir, ignore_errors=True)
            except Exception:
                pass

        # Rapprocher du paquet partagé s'il existe
        if clean_name in packages:
            if module_name not in packages[clean_name].get("used_by", []):
                packages[clean_name].setdefault("used_by", []).append(module_name)

        self._save_manifest(manifest)
        logger.info("Isolation supprimée pour '%s' sur le module '%s'.", clean_name, module_name)
        return True, f"Isolation révoquée pour '{clean_name}'. Le module utilise désormais la version mutualisée si compatible."

    def install_package_for_module(self, package_spec: str, mode: str = "shared", module_name: str | None = None) -> tuple[bool, str, str | None]:
        """
        Installe un paquet Python manuellement soit en mode 'shared' dans /vendor/, soit en mode 'isolated'.
        """
        self.init_environment()
        try:
            req = Requirement(package_spec)
            pkg_name = req.name.lower().replace("-", "_")
        except Exception as e:
            return False, f"Spécification invalide '{package_spec}': {e}", None

        if mode == "isolated" and module_name:
            return self.isolate_package(module_name, package_spec)

        # Mode partagé
        success, installed_ver = self._install_package(package_spec, self.vendor_dir)
        if not success:
            return False, f"Échec de l'installation dans /vendor/ pour '{package_spec}'.", None

        manifest = self.load_manifest()
        packages = manifest.setdefault("packages", {})
        used_by = [module_name] if module_name else []
        if pkg_name in packages:
            existing_used = packages[pkg_name].get("used_by", [])
            if module_name and module_name not in existing_used:
                existing_used.append(module_name)
            used_by = existing_used

        packages[pkg_name] = {
            "version": installed_ver or "unknown",
            "raw_req": package_spec,
            "used_by": used_by
        }
        self._save_manifest(manifest)
        return True, f"Paquet '{pkg_name}' (v{installed_ver}) installé avec succès dans /vendor/ partagé.", installed_ver

    def get_status(self) -> dict[str, Any]:
        """Retourne l'état complet du gestionnaire vendor pour l'UI et la CLI."""
        manifest = self.load_manifest()
        packages = manifest.get("packages", {})
        isolated = manifest.get("isolated", {})
        orphans = [name for name, data in packages.items() if not data.get("used_by")]

        return {
            "vendor_path": str(self.vendor_dir),
            "isolated_path": str(self.isolated_dir),
            "shared_packages": packages,
            "isolated_modules": isolated,
            "orphans": orphans,
            "total_shared": len(packages),
            "total_isolated": sum(len(pkgs) for pkgs in isolated.values()),
            "total_orphans": len(orphans),
        }
