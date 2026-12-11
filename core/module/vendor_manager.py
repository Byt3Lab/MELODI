from __future__ import annotations

import builtins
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


class ScopedVendorImporter:
    """
    Hook d'import contextuel (builtins.__import__).
    Lorsqu'un module est isolé dans /vendor/isolated/<module_name>/,
    tous les imports exécutés depuis 'modules/<module_name>/' ou depuis
    ses sous-dépendances privées sont automatiquement résolus dans son dossier privé,
    même si une autre version du paquet est déjà présente dans sys.modules.
    """

    def __init__(self, vendor_manager: "CentralVendorManager"):
        self.vendor_manager = vendor_manager
        self.orig_import = builtins.__import__
        self._installed = False
        self._in_scoped_import = False
        self._isolated_cache: dict[str, dict[str, Any]] = {}

    def install(self) -> None:
        """Active l'intercepteur d'import contextuel."""
        if not self._installed:
            builtins.__import__ = self._scoped_import
            self._installed = True

    def _scoped_import(self, name, globals=None, locals=None, fromlist=(), level=0):
        if self._in_scoped_import:
            return self.orig_import(name, globals, locals, fromlist, level)

        iso_map = self.vendor_manager.get_isolated_map()
        if not iso_map:
            return self.orig_import(name, globals, locals, fromlist, level)

        self._in_scoped_import = True
        try:
            caller = self._detect_caller_module()
            if caller and caller in iso_map:
                iso_dir = os.path.join(str(self.vendor_manager.isolated_dir), caller)
                if os.path.isdir(iso_dir):
                    top_name = name.split(".")[0]
                    clean_name = top_name.lower().replace("-", "_")

                    # Vérifier si ce package de premier niveau appartient au dossier isolé
                    pkg_isolated = (
                        os.path.isdir(os.path.join(iso_dir, top_name))
                        or os.path.isfile(os.path.join(iso_dir, f"{top_name}.py"))
                        or os.path.isdir(os.path.join(iso_dir, clean_name))
                        or os.path.isfile(os.path.join(iso_dir, f"{clean_name}.py"))
                    )

                    if not pkg_isolated:
                        for iso_pkg in iso_map[caller]:
                            if iso_pkg == clean_name or iso_pkg == top_name.lower():
                                pkg_isolated = True
                                break

                    if pkg_isolated:
                        # Identifier tous les paquets de premier niveau présents dans iso_dir
                        # (afin d'isoler aussi les sous-dépendances transitives comme urllib3, certifi, idna...)
                        iso_top_names = {top_name}
                        try:
                            for entry in os.scandir(iso_dir):
                                if entry.name.endswith(".dist-info") or entry.name.endswith(".libs") or entry.name in ("__pycache__", "bin"):
                                    continue
                                if entry.is_dir():
                                    iso_top_names.add(entry.name)
                                elif entry.is_file() and entry.name.endswith(".py"):
                                    iso_top_names.add(entry.name[:-3])
                        except OSError:
                            pass

                        def _matches_iso(mod_key: str) -> bool:
                            root = mod_key.split(".", 1)[0]
                            return root in iso_top_names

                        # Sauvegarder les modules partagés existants pour ce package et ses sous-dépendances isolées
                        saved = {k: v for k, v in list(sys.modules.items()) if _matches_iso(k)}
                        for k in saved:
                            del sys.modules[k]

                        sys.path.insert(0, iso_dir)
                        try:
                            # Réinjecter les sous-modules isolés déjà instanciés pour ce caller
                            for k, v in self._isolated_cache.get(caller, {}).items():
                                if _matches_iso(k):
                                    sys.modules[k] = v

                            mod = self.orig_import(name, globals, locals, fromlist, level)

                            # Mettre en cache les instances isolées créées
                            caller_cache = self._isolated_cache.setdefault(caller, {})
                            for k, v in list(sys.modules.items()):
                                if _matches_iso(k):
                                    caller_cache[k] = v

                            return mod
                        finally:
                            if iso_dir in sys.path:
                                sys.path.remove(iso_dir)
                            # Supprimer les modules isolés de sys.modules
                            for k in list(sys.modules.keys()):
                                if _matches_iso(k):
                                    del sys.modules[k]
                            # Restaurer les modules partagés dans sys.modules
                            for k, v in saved.items():
                                sys.modules[k] = v

            return self.orig_import(name, globals, locals, fromlist, level)
        finally:
            self._in_scoped_import = False

    def _detect_caller_module(self) -> str | None:
        """Détecte si l'appel d'import courant provient de modules/<nom_module>/ ou vendor/isolated/<nom_module>/..."""
        try:
            frame = sys._getframe(2)
        except (ValueError, AttributeError):
            return None

        while frame:
            code = getattr(frame, "f_code", None)
            if code:
                filename = code.co_filename
                if filename == "<string>":
                    f_globals = getattr(frame, "f_globals", {})
                    filename = f_globals.get("__file__") or filename
                if filename and isinstance(filename, str):
                    norm = os.path.normpath(filename)
                    parts = norm.split(os.sep)
                    if "modules" in parts:
                        idx = parts.index("modules")
                        if idx + 1 < len(parts):
                            return parts[idx + 1]
                    if "isolated" in parts and "vendor" in parts:
                        idx = parts.index("isolated")
                        if idx + 1 < len(parts):
                            return parts[idx + 1]
            frame = getattr(frame, "f_back", None)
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
        self._isolated_map_cache: dict[str, dict[str, str]] | None = None
        self._manifest_mtime: float = -1.0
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
            self._importer.install()

        if not self.manifest_file.is_file():
            self._save_manifest({"packages": {}, "isolated": {}})

    def get_vendor_package_version(self, pkg_name: str) -> str | None:
        """Retourne la version d'un paquet présent dans /vendor/ (direct ou sous-dépendance)."""
        clean_name = pkg_name.lower().replace("-", "_")
        manifest = self.load_manifest()
        packages = manifest.get("packages", {})
        if clean_name in packages and packages[clean_name].get("version"):
            return packages[clean_name]["version"]
        if self.vendor_dir.is_dir():
            for dist in self.vendor_dir.glob("*.dist-info"):
                parts = dist.stem.split("-")
                if len(parts) >= 2 and parts[0].lower().replace("-", "_") == clean_name:
                    return parts[1]
        return None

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
        """Sauvegarde atomique du manifest JSON (désactivée en mode déploiement immuable 'ultimate')."""
        if os.environ.get("MELODI_DEPLOYMENT_PROFILE", "basic").strip().lower() == "ultimate":
            return
        import tempfile
        self.vendor_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".manifest_", suffix=".tmp", dir=str(self.vendor_dir))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, self.manifest_file)
            self._isolated_map_cache = dict(data.get("isolated", {}))
            try:
                self._manifest_mtime = self.manifest_file.stat().st_mtime
            except OSError:
                self._manifest_mtime = -1.0
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def get_isolated_map(self) -> dict[str, dict[str, str]]:
        """Retourne la table de routage des paquets isolés {module_name: {pkg_name: version}} (cachée en RAM)."""
        if self._isolated_map_cache is not None:
            return self._isolated_map_cache
        manifest = self.load_manifest()
        iso = manifest.get("isolated", {})
        self._isolated_map_cache = iso if isinstance(iso, dict) else {}
        try:
            self._manifest_mtime = self.manifest_file.stat().st_mtime if self.manifest_file.is_file() else -1.0
        except OSError:
            self._manifest_mtime = -1.0
        return self._isolated_map_cache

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

            # Cas 1 : Le paquet est déjà présent dans le vendor partagé (direct ou sous-dépendance)
            installed_version_str = self.get_vendor_package_version(pkg_name)
            if installed_version_str is not None:
                installed_version = Version(installed_version_str)

                # Vérifier si la version installée satisfait la contrainte
                if req.specifier.contains(installed_version):
                    if pkg_name in packages:
                        if module_name not in packages[pkg_name].get("used_by", []):
                            packages[pkg_name].setdefault("used_by", []).append(module_name)
                    else:
                        packages[pkg_name] = {
                            "version": installed_version_str,
                            "raw_req": dep_str,
                            "used_by": [module_name]
                        }
                    results["resolved"].append({"name": pkg_name, "version": installed_version_str, "mode": "shared"})
                    continue

                # Incompatibilité : isolation automatique pour ce module
                logger.warning(
                    "Conflit de dépendance pour '%s': %s exige '%s', mais la version partagée est %s. BASCULE EN ISOLATION.",
                    pkg_name, module_name, dep_str, installed_version_str
                )
                if auto_install:
                    target_dir = self.isolated_dir / module_name
                    target_dir.mkdir(parents=True, exist_ok=True)
                    success, installed_ver, err_detail = self._install_package(dep_str, target_dir)
                    if success:
                        isolated.setdefault(module_name, {})[pkg_name] = installed_ver or str(req.specifier)
                        results["isolated"].append({"name": pkg_name, "version": installed_ver, "mode": "isolated"})
                    else:
                        results["errors"].append({"dep": dep_str, "error": err_detail or "Échec pip install dans isolation"})
                continue

            # Cas 2 : Le paquet n'est pas encore présent dans le vendor partagé
            if auto_install:
                success, installed_ver, err_detail = self._install_package(dep_str, self.vendor_dir)
                if success:
                    packages[pkg_name] = {
                        "version": installed_ver or "unknown",
                        "raw_req": dep_str,
                        "used_by": [module_name]
                    }
                    results["resolved"].append({"name": pkg_name, "version": installed_ver, "mode": "shared_new"})
                else:
                    results["errors"].append({"dep": dep_str, "error": err_detail or "Échec installation dans /vendor/"})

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

    def _build_vendor_dependency_graph(self, target_dir: Path | None = None) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
        """
        Analyse les métadonnées (*.dist-info/METADATA) de tous les paquets dans target_dir (par défaut /vendor/)
        pour construire le graphe orienté des dépendances internes :
        - direct_reqs : paquet -> ensemble des paquets qu'il requiert (Requires-Dist)
        - reverse_graph : paquet -> ensemble des paquets qui le requièrent (parents)
        """
        direct_reqs: dict[str, set[str]] = {}
        reverse_graph: dict[str, set[str]] = {}

        scan_dir = target_dir or self.vendor_dir
        if not scan_dir.is_dir():
            return direct_reqs, reverse_graph

        for dist in scan_dir.glob("*.dist-info"):
            meta = dist / "METADATA"
            parts = dist.stem.split("-")
            pkg_name = parts[0].lower().replace("-", "_")
            req_set = set()

            if meta.is_file():
                try:
                    with open(meta, "r", encoding="utf-8", errors="ignore") as f:
                        for line in f:
                            if line.startswith("Requires-Dist:"):
                                raw = line[len("Requires-Dist:"):].strip()
                                try:
                                    req = Requirement(raw)
                                    # Ignorer les dépendances optionnelles de dev/docs/test
                                    if req.marker and "extra" in str(req.marker):
                                        continue
                                    clean_dep = req.name.lower().replace("-", "_")
                                    req_set.add(clean_dep)
                                except Exception:
                                    pass
                except Exception as e:
                    logger.debug("Erreur lecture METADATA pour %s : %s", dist.name, e)

            direct_reqs[pkg_name] = req_set

        for parent, children in direct_reqs.items():
            for child in children:
                reverse_graph.setdefault(child, set()).add(parent)

        return direct_reqs, reverse_graph

    def get_all_parent_packages(self, pkg_name: str, reverse_graph: dict[str, set[str]] | None = None) -> list[str]:
        """
        Calcule la clôture transitive de tous les paquets Python qui requièrent
        directement ou indirectement ce paquet (ex: fonttools est requis par fpdf2).
        """
        clean_name = pkg_name.lower().replace("-", "_")
        if reverse_graph is None:
            _, reverse_graph = self._build_vendor_dependency_graph()

        parents: set[str] = set()
        queue = list(reverse_graph.get(clean_name, set()))
        while queue:
            p = queue.pop(0)
            if p not in parents:
                parents.add(p)
                for ancestor in reverse_graph.get(p, set()):
                    if ancestor not in parents:
                        queue.append(ancestor)

        return sorted(list(parents))

    def get_modules_using_package(self, pkg_name: str, _visited: set[str] | None = None) -> list[str]:
        """
        Retourne la liste de tous les modules qui utilisent ou déclarent ce paquet Python,
        directement ou transitivement (via un paquet parent requis).
        """
        clean_name = pkg_name.lower().replace("-", "_")
        if _visited is None:
            _visited = set()
        if clean_name in _visited:
            return []
        _visited.add(clean_name)

        modules_using: set[str] = set()

        # 1. Modules déclarant ce paquet dans le manifest
        manifest = self.load_manifest()
        packages = manifest.get("packages", {})
        if clean_name in packages:
            for m in packages[clean_name].get("used_by", []):
                modules_using.add(m)

        # 2. Scanner les modules dans modules/ et base/ pour dépendance directe
        isolated_map = manifest.get("isolated", {})
        for base_folder in [self.base_dir / "modules", self.base_dir]:
            if base_folder.is_dir():
                for m_dir in base_folder.iterdir():
                    if m_dir.is_dir():
                        if base_folder == self.base_dir and m_dir.name != "base":
                            continue
                        # Si le module utilise une version isolée de ce paquet, il n'utilise pas la version partagée
                        if clean_name in isolated_map.get(m_dir.name, {}):
                            continue
                        deps = self.parse_module_dependencies(m_dir)
                        for dep_str in deps:
                            try:
                                req = Requirement(dep_str)
                                if req.name.lower().replace("-", "_") == clean_name:
                                    modules_using.add(m_dir.name)
                            except Exception:
                                if clean_name in dep_str.lower():
                                    modules_using.add(m_dir.name)

        # 3. Résolution transitive : si ce paquet est requis par un paquet parent P (ex: fpdf2)
        # alors tous les modules utilisant P utilisent transitivement ce paquet !
        _, reverse_graph = self._build_vendor_dependency_graph()
        parent_pkgs = self.get_all_parent_packages(clean_name, reverse_graph)
        for parent_pkg in parent_pkgs:
            for m in self.get_modules_using_package(parent_pkg, _visited.copy()):
                modules_using.add(m)

        return sorted(list(modules_using))

    def _delete_vendor_package_files(self, pkg_name: str) -> bool:
        """Supprime tous les dossiers et fichiers d'un paquet dans /vendor/."""
        clean_name = pkg_name.lower().replace("-", "_")
        found = False

        if not self.vendor_dir.is_dir():
            return False

        # 1. Dossiers de packages
        for item in self.vendor_dir.iterdir():
            if item.is_dir() and not item.name.endswith(".dist-info") and not item.name.endswith(".egg-info"):
                if item.name.lower().replace("-", "_") == clean_name:
                    shutil.rmtree(item, ignore_errors=True)
                    found = True
            elif item.is_file() and item.name.endswith(".py"):
                stem = item.stem.lower().replace("-", "_")
                if stem == clean_name:
                    item.unlink(missing_ok=True)
                    found = True

        # 2. Métadonnées dist-info et egg-info
        for dist in self.vendor_dir.glob("*"):
            if dist.is_dir() and (dist.name.endswith(".dist-info") or dist.name.endswith(".egg-info")):
                parts = dist.name.split("-")
                dist_pkg = parts[0].lower().replace("-", "_")
                if dist_pkg == clean_name:
                    shutil.rmtree(dist, ignore_errors=True)
                    found = True

        return found

    def uninstall_package(self, package_name: str, force: bool = False) -> tuple[bool, str]:
        """
        Désinstalle une bibliothèque Python du vendor si aucun module ne l'utilise
        et qu'aucun autre paquet ne la requiert comme sous-dépendance (ou si force=True).
        """
        clean_name = package_name.lower().replace("-", "_")
        used_by = self.get_modules_using_package(clean_name)
        parents = self.get_all_parent_packages(clean_name)

        if not force:
            if len(parents) > 0:
                parents_str = ", ".join(f"'{p}'" for p in parents)
                modules_str = f" (requis pour {', '.join('@' + m for m in used_by)})" if used_by else ""
                return False, f"Impossible de désinstaller '{package_name}' car c'est une sous-dépendance obligatoire de {parents_str}{modules_str}."

            if len(used_by) > 0:
                modules_str = ", ".join(f"@{m}" for m in used_by)
                return False, f"Impossible de désinstaller '{package_name}' car il est actuellement utilisé par : {modules_str}."

        deleted = self._delete_vendor_package_files(clean_name)

        manifest = self.load_manifest()
        packages = manifest.get("packages", {})
        if clean_name in packages:
            del packages[clean_name]
            self._save_manifest(manifest)

        # Nettoyage si présent dans isolated
        isolated = manifest.get("isolated", {})
        for mod, pkgs in list(isolated.items()):
            if clean_name in pkgs:
                del pkgs[clean_name]
                if not pkgs:
                    del isolated[mod]
                self._save_manifest(manifest)

        logger.info("Bibliothèque '%s' désinstallée du vendor.", clean_name)
        return True, f"Bibliothèque Python '{clean_name}' désinstallée avec succès."

    def clean_orphans(self) -> list[str]:
        """
        Supprime du vendor partagé les paquets qui ne sont plus utilisés par aucun module
        et qui ne sont les sous-dépendances d'aucun paquet actif.
        """
        manifest = self.load_manifest()
        packages = manifest.get("packages", {})
        removed: list[str] = []

        to_delete = [
            name for name in list(packages.keys())
            if len(self.get_modules_using_package(name)) == 0 and len(self.get_all_parent_packages(name)) == 0
        ]
        for pkg_name in to_delete:
            self._delete_vendor_package_files(pkg_name)
            del packages[pkg_name]
            removed.append(pkg_name)

        if removed:
            self._save_manifest(manifest)
            logger.info("Paquets orphelins supprimés de /vendor/ : %s", removed)

        return removed

    def _install_package(self, requirement_str: str, target_dir: Path) -> tuple[bool, str | None, str | None]:
        """Installe un paquet via pip --target et retourne (succès, version, détail_erreur)."""
        if os.environ.get("MELODI_DEPLOYMENT_PROFILE", "basic").strip().lower() == "ultimate":
            return (
                False,
                None,
                "Installation pip à chaud interdite en mode déploiement 'ultimate' (runtime immuable).",
            )
        try:
            cmd = [
                sys.executable, "-m", "pip", "install",
                requirement_str,
                "--target", str(target_dir),
                "--no-user",
                "--upgrade"
            ]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
            # Détecter la version installée
            installed_version = self._detect_installed_version(requirement_str, target_dir)
            return True, installed_version, None
        except subprocess.CalledProcessError as e:
            stderr = (e.stderr or "").strip()
            logger.error("Erreur pip install '%s' vers %s: %s", requirement_str, target_dir, stderr)
            if "No matching distribution found" in stderr or "Could not find a version" in stderr:
                detail = f"Paquet introuvable sur PyPI pour '{requirement_str}' (vérifiez l'orthographe)."
            else:
                last_line = stderr.splitlines()[-1] if stderr else str(e)
                detail = f"Erreur pip : {last_line}"
            return False, None, detail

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
            # Cas 2 : Paquet présent dans le vendor partagé (direct ou sous-dépendance)
            elif (vendor_ver := self.get_vendor_package_version(pkg_name)) is not None:
                location = "shared"
                installed_version = vendor_ver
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
            used_by = self.get_modules_using_package(pkg_name)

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

        success, installed_ver, err_detail = self._install_package(package_spec, target_dir)
        if not success:
            return False, err_detail or f"Échec de l'installation du paquet isolé '{package_spec}'.", None

        manifest = self.load_manifest()
        manifest.setdefault("isolated", {}).setdefault(module_name, {})[pkg_name] = installed_ver or str(req.specifier)

        # Retirer le module de 'used_by' du paquet partagé s'il y était
        packages = manifest.get("packages", {})
        if pkg_name in packages and module_name in packages[pkg_name].get("used_by", []):
            packages[pkg_name]["used_by"].remove(module_name)

        self._save_manifest(manifest)
        logger.info("Paquet '%s' isolé avec succès pour le module '%s' (version %s)", pkg_name, module_name, installed_ver)
        return True, f"Paquet '{pkg_name}' isolé avec succès pour '{module_name}' (v{installed_ver}).", installed_ver

    def _remove_package_files_from_dir(self, target_dir: Path, clean_name: str) -> None:
        """Supprime les fichiers d'un paquet (code, .dist-info, .libs) dans target_dir en lisant top_level.txt."""
        if not target_dir.is_dir():
            return

        top_levels: set[str] = {clean_name}
        dist_dirs: list[Path] = []
        for dist in target_dir.glob("*.dist-info"):
            stem_pkg = dist.stem.split("-")[0].lower().replace("-", "_")
            if stem_pkg == clean_name:
                dist_dirs.append(dist)
                tl_file = dist / "top_level.txt"
                if tl_file.is_file():
                    try:
                        for line in tl_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                            mod_item = line.strip()
                            if mod_item:
                                top_levels.add(mod_item)
                    except Exception:
                        pass

        for tl in top_levels:
            pkg_dir = target_dir / tl
            if pkg_dir.is_dir():
                shutil.rmtree(pkg_dir, ignore_errors=True)
            pkg_py = target_dir / f"{tl}.py"
            if pkg_py.is_file():
                pkg_py.unlink(missing_ok=True)

        for libs_dir in target_dir.glob(f"{clean_name}*.libs"):
            if libs_dir.is_dir():
                shutil.rmtree(libs_dir, ignore_errors=True)

        for dist in dist_dirs:
            shutil.rmtree(dist, ignore_errors=True)

    def unisolate_package(self, module_name: str, package_name: str) -> tuple[bool, str]:
        """
        Supprime l'isolation d'un paquet pour un module et nettoie ses sous-dépendances
        devenues orphelines dans /vendor/isolated/<module_name>/, puis tente de le reconnecter au vendor mutualisé.
        """
        manifest = self.load_manifest()
        isolated = manifest.get("isolated", {})
        packages = manifest.get("packages", {})

        clean_name = package_name.lower().replace("-", "_")

        if module_name not in isolated or clean_name not in isolated[module_name]:
            return False, f"Le paquet '{clean_name}' n'est pas isolé pour le module '{module_name}'."

        module_isolated_dir = self.isolated_dir / module_name
        direct_reqs, _ = self._build_vendor_dependency_graph(module_isolated_dir)

        # Supprimer l'entrée du manifest
        del isolated[module_name][clean_name]
        remaining_roots = set(isolated[module_name].keys())
        if not isolated[module_name]:
            del isolated[module_name]

        # Calculer tous les paquets encore requis par les racines restantes (BFS)
        keep_pkgs: set[str] = set()
        queue = list(remaining_roots)
        while queue:
            curr = queue.pop(0)
            if curr in keep_pkgs:
                continue
            keep_pkgs.add(curr)
            for dep in direct_reqs.get(curr, ()):
                if dep not in keep_pkgs:
                    queue.append(dep)

        # Supprimer les fichiers physiques du paquet et ses sous-dépendances orphelines
        removed_extras: list[str] = []
        if module_isolated_dir.is_dir():
            installed_in_iso: set[str] = {clean_name}
            for dist in module_isolated_dir.glob("*.dist-info"):
                installed_in_iso.add(dist.stem.split("-")[0].lower().replace("-", "_"))

            for pkg_to_check in installed_in_iso:
                if pkg_to_check not in keep_pkgs:
                    self._remove_package_files_from_dir(module_isolated_dir, pkg_to_check)
                    if pkg_to_check != clean_name:
                        removed_extras.append(pkg_to_check)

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
        logger.info("Isolation supprimée pour '%s' sur le module '%s' (extras supprimés: %s).", clean_name, module_name, removed_extras)
        if removed_extras:
            return True, (
                f"Isolation de '{clean_name}' et de ses sous-dépendances ({', '.join(sorted(removed_extras))}) "
                f"supprimée pour '{module_name}'."
            )
        return True, f"Isolation de '{clean_name}' supprimée pour '{module_name}'."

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
        success, installed_ver, err_detail = self._install_package(package_spec, self.vendor_dir)
        if not success:
            return False, err_detail or f"Échec de l'installation dans /vendor/ pour '{package_spec}'.", None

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

        _, reverse_graph = self._build_vendor_dependency_graph()
        all_packages: dict[str, Any] = {}

        # 1. Charger depuis le manifest
        for name, data in packages.items():
            clean_name = name.lower().replace("-", "_")
            used_by = self.get_modules_using_package(clean_name)
            parent_pkgs = self.get_all_parent_packages(clean_name, reverse_graph)
            is_transitive = len(parent_pkgs) > 0
            all_packages[clean_name] = {
                "version": data.get("version", "unknown"),
                "raw_req": data.get("raw_req", clean_name),
                "used_by": used_by,
                "required_by_packages": parent_pkgs,
                "is_transitive": is_transitive,
                "can_uninstall": len(used_by) == 0 and not is_transitive,
            }

        # 2. Scanner les paquets physiques dans /vendor/ via *.dist-info
        if self.vendor_dir.is_dir():
            for dist in self.vendor_dir.glob("*.dist-info"):
                parts = dist.stem.split("-")
                if len(parts) >= 2:
                    clean_name = parts[0].lower().replace("-", "_")
                    version = parts[1]
                    if clean_name not in all_packages:
                        used_by = self.get_modules_using_package(clean_name)
                        parent_pkgs = self.get_all_parent_packages(clean_name, reverse_graph)
                        is_transitive = len(parent_pkgs) > 0
                        all_packages[clean_name] = {
                            "version": version,
                            "raw_req": clean_name,
                            "used_by": used_by,
                            "required_by_packages": parent_pkgs,
                            "is_transitive": is_transitive,
                            "can_uninstall": len(used_by) == 0 and not is_transitive,
                        }

        orphans = [
            name for name, data in all_packages.items()
            if not data.get("used_by") and not data.get("required_by_packages")
        ]

        # 3. Scanner également les paquets et sous-dépendances physiques dans /vendor/isolated/<module>/
        isolated_details: dict[str, dict[str, Any]] = {}
        for mod_name, root_pkgs in isolated.items():
            mod_iso_dir = self.isolated_dir / mod_name
            _, iso_reverse_graph = self._build_vendor_dependency_graph(mod_iso_dir)
            mod_entries: dict[str, Any] = {}

            for pkg_name, ver in (root_pkgs or {}).items():
                clean_pkg = pkg_name.lower().replace("-", "_")
                mod_entries[clean_pkg] = {
                    "version": ver,
                    "is_transitive": False,
                    "required_by_packages": [],
                }

            if mod_iso_dir.is_dir():
                for dist in mod_iso_dir.glob("*.dist-info"):
                    parts = dist.stem.split("-")
                    if len(parts) >= 2:
                        clean_pkg = parts[0].lower().replace("-", "_")
                        ver = parts[1]
                        if clean_pkg not in mod_entries:
                            parent_pkgs = self.get_all_parent_packages(clean_pkg, iso_reverse_graph)
                            mod_entries[clean_pkg] = {
                                "version": ver,
                                "is_transitive": True,
                                "required_by_packages": parent_pkgs,
                            }
            isolated_details[mod_name] = mod_entries

        return {
            "vendor_path": str(self.vendor_dir),
            "isolated_path": str(self.isolated_dir),
            "shared_packages": all_packages,
            "isolated_modules": isolated,
            "isolated_details": isolated_details,
            "orphans": orphans,
            "total_shared": len(all_packages),
            "total_isolated": sum(len(pkgs) for pkgs in isolated.values()),
            "total_orphans": len(orphans),
        }
