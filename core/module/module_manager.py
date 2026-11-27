from __future__ import annotations
import importlib.util
import inspect
import json
import os
import sys
import asyncio
from typing import TYPE_CHECKING, Callable, Any
from core.utils import join_paths, path_exist, read_file
from .module import Module

if TYPE_CHECKING:
    from core import Application
    
class ModuleManager:
    """Gère l'ensemble des modules de l'application.

    Responsibilities:
    - charger dynamiquement les modules depuis un dossier
    - tenir un registre des modules chargés
    - fournir des opérations d'ajout / récupération
    """

    def __init__(self, app: Application | None = None):
        self.app = app
        self.PATH_DIR_MODULES = self.app.config.PATH_DIR_MODULES
        self.modules: dict[str, Module] = {}
        self.modules_infos: dict[str, object] = {}
        self.modules_on: list[str] = []
        self.list_modules_installs = []
        self.run_func_when_module_loaded_list: dict[str, list[Callable]] = {}

        self.load_list_modules_installs()
        self.load_modules_on()
        self.check_modules_on(persist=False)

    async def run_func_when_module_loaded(self, func: Callable, module_name: str):
        if self.isLoad(module_name):
            if inspect.iscoroutinefunction(func):
                await func()
            else:
                func()
            return
        if module_name not in self.run_func_when_module_loaded_list:
            if not self.isOn(module_name) or not self.isInstall(module_name):
                return
            self.run_func_when_module_loaded_list[module_name] = []
        self.run_func_when_module_loaded_list[module_name].append(func)

    def load_modules_on(self):
        from core.utils import get_config
        val = get_config("modules_on")
        if val:
            try:
                self.modules_on = json.loads(val)
                return
            except Exception:
                pass
        self.modules_on = []

    async def load_modules_on_db(self):
        from core.utils import get_config_db, save_config_db, get_config, delete_config
        val = await get_config_db("modules_on", app=self.app, auto_json=True)
        if isinstance(val, list):
            self.modules_on = val
        elif isinstance(val, str) and val.strip():
            try:
                parsed = json.loads(val)
                if isinstance(parsed, list):
                    self.modules_on = parsed
            except Exception:
                self.modules_on = []
        else:
            file_val = get_config("modules_on")
            if file_val:
                try:
                    parsed = json.loads(file_val)
                    if isinstance(parsed, list):
                        self.modules_on = parsed
                except Exception:
                    self.modules_on = []
                await save_config_db("modules_on", self.modules_on, app=self.app)
                delete_config("modules_on")
            else:
                self.modules_on = []

        self.check_modules_on(persist=False)
        await self.save_modules_on_db()

    async def save_modules_on_db(self):
        from core.utils import save_config_db
        try:
            await save_config_db("modules_on", self.modules_on, app=self.app)
        except Exception:
            pass
            
    def load_list_modules_installs(self):
        if not os.path.isdir(self.PATH_DIR_MODULES):
            return
        list = os.listdir(self.PATH_DIR_MODULES)

        for current_module_dirname in list:
            if current_module_dirname == "base" or not self.is_valid_module_name(current_module_dirname):
                continue

            if not os.path.isdir(join_paths(self.PATH_DIR_MODULES, current_module_dirname)):
                continue
            
            self.list_modules_installs.append(current_module_dirname)
            
    def check_module_distribution_compatibility(self, name_module: str) -> bool:
        """
        Vérifie la compatibilité de distribution du module avec le mode d'exécution du serveur :
        - En mode Serveur Central : les modules de type 'local' sont interdits.
        - En mode Serveur Local : les modules de type 'central' ou 'cloud' sont interdits.
          Seuls les modules 'local', 'universal' ou core ('base') sont autorisés.
        """
        if name_module == "base":
            return True

        module_infos = self.get_module_infos(name_module)
        if not module_infos:
            return True

        type_dist = str(module_infos.get("type_distribution", "central")).lower().strip()
        server_mode = getattr(self.app.config, "SERVER_MODE", "central") if self.app and hasattr(self.app, "config") else "central"

        if server_mode == "central":
            if type_dist == "local":
                print(f"[Melodi] Le module '{name_module}' est de type de distribution 'local' et ne peut pas être chargé sur un Serveur Central.")
                return False
        elif server_mode == "local":
            if type_dist in ("central", "cloud"):
                print(f"[Melodi] Le module '{name_module}' est de type de distribution '{type_dist}' et ne peut pas être chargé sur un Serveur Local.")
                return False

        return True

    def get_module(self, name: str):
        return self.modules.get(name)

    def _load_module_from_path(self, module_name: str, path: str):
        """Charge un module Python depuis un chemin de fichier et retourne le module importé."""
        
        spec = importlib.util.spec_from_file_location(module_name, path)

        if spec is None or spec.loader is None:
            raise ImportError(f"Impossible de créer le spec pour {path}")
        
        module = importlib.util.module_from_spec(spec)
    
        # enregistrer temporairement pour permettre les imports relatifs
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        
        return module

    async def load_modules(self):
        """Charge dynamiquement tous les modules présents dans `path_modules`.

        Chaque sous-dossier ou fichier doit exposer une variable `module` qui est
        une instance de `Module` (ou d'une sous-classe). Pour chaque module, on
        appelle `module.load()` puis `self.add_module(module)`.
        """
        await self.load_modules_on_db()

        # parcourir les éléments du dossier modules

        for current_module_dirname in self.list_modules_installs:
            await self._load_module(current_module_dirname)

    async def _load_module(self, name_module):
        if self.isLoad(name_module):
            return
        
        if not self.isOn(name_module) or not self.isInstall(name_module):
            return

        path_dir_to_current_module = join_paths(self.PATH_DIR_MODULES, name_module)

        path_file_to_current_module_py = join_paths(path_dir_to_current_module, "module.py")

        if not path_exist(path_file_to_current_module_py):
            # skip directories without python module.py in dir of current_module_dirname
            return

        module_name_space = f"modules.{name_module}.module"

        if hasattr(self.app, "vendor_manager") and self.app.vendor_manager:
            try:
                self.app.vendor_manager.resolve_module_dependencies(name_module, Path(path_dir_to_current_module), auto_install=False)
            except Exception:
                pass

        try:
            mod = self._load_module_from_path(module_name_space, path_file_to_current_module_py)
        except Exception as e:
            # erreur d'import, ignorer ou logger
            print(f"Erreur lors de l'import du module {name_module}: {e}")
            return

        # chercher l'objet `module` à l'intérieur
        module_instance = getattr(mod, "module", None)

        if module_instance is None:
            print(f"Aucun objet `module` de type Module trouvé dans {name_module}, skipped.")
            return

        # assurer que c'est bien une instance de Module
        if not isinstance(module_instance, Module):
            print(f"Objet `module` dans {name_module} n'est pas une instance de Module, skipped.")
            return

        if not self.check_module_distribution_compatibility(name_module):
            return

        module_infos = self.get_module_infos(name_module)

        depends = self.get_module_dependencies(module_infos)

        for depend in depends:
            try:
                parse = self.parse_module_name(depend)
                name = parse.get("name", "")
                if name == "base":
                    continue
                constraints = parse.get("constraints", [])
                is_optional = parse.get("is_optional", False)
                is_on = self.isOn(name)
                is_install = self.isInstall(name)

                if not is_install:
                    if is_optional:
                        continue
                    else:
                        return

                if not is_on:
                    if is_optional:
                        continue
                    else:
                        return

                version = self.get_module_infos(name).get("version")

                if not self.check_compatibility(constraints, version):
                    if is_optional:
                        continue
                    else:
                        return
            except:
                return
            
            try:
                await self._load_module(name)
            except:
                return
            
        # appeler la méthode load() si disponible
        try:
            module_instance.init(app=self.app, dirname=name_module)
            # Check if load is async
            if inspect.iscoroutinefunction(module_instance.load):
                await module_instance.load()
            else:
                module_instance.load()

            # Synchronisation systématique des permissions et rôles via le hook action déclaré par 'base'
            if self.app.hook_manager and hasattr(self.app.hook_manager, "action"):
                perms = getattr(module_instance, "permissions", None)
                if perms and len(perms) > 0:
                    await self.app.hook_manager.action.execute(
                        "base",
                        "sync_permissions",
                        {"module": name_module, "permissions": perms}
                    )
                roles = getattr(module_instance, "roles", None)
                if roles and len(roles) > 0:
                    await self.app.hook_manager.action.execute(
                        "base",
                        "sync_roles",
                        {"module": name_module, "roles": roles}
                    )
        except Exception as e:
            print(f"Erreur pendant module.load() / sync_permissions pour {name_module}: {e}")

        # ajouter au registre d'application
        try:
            self.add_module(module_instance, name_module)
          
            if name_module in self.run_func_when_module_loaded_list:
                for func in self.run_func_when_module_loaded_list[name_module]:
                    if asyncio.iscoroutinefunction(func):
                        await func()
                    else:
                        func()
                del self.run_func_when_module_loaded_list[name_module]
        except Exception as e:
            print(f"Erreur lors de l'enregistrement du module {name_module}: {e}")

    def run_modules(self):
        """Appelle la méthode `_run()` de chaque module chargé."""
        for module_name, module in self.modules.items():
            try:
                module._run()
            except Exception as e:
                print(f"Erreur lors de l'exécution du module {module_name}: {e}")

    def isOn(self, name_module:str)->bool:
        return name_module in self.modules_on

    def isLoad(self, name_module:str)->bool:
        return name_module in self.modules

    def isInstall(self, name_module):
        return name_module in self.list_modules_installs

    async def on_module(self, name_module):
        if self.isOn(name_module):
            return True
        
        if not self.isInstall(name_module):
            return False
        
        path_file_module_py = join_paths(self.PATH_DIR_MODULES, name_module, "module.py")
        path_file_module_infos = join_paths(self.PATH_DIR_MODULES, name_module, "infos.json")
               
        if not path_exist(path_file_module_py) or not path_exist(path_file_module_infos):
            return False
        
        if not self.check_module_distribution_compatibility(name_module):
            return False

        module_infos = self.get_module_infos(name_module)
        
        depends = self.get_module_dependencies(module_infos)
        
        for depend in depends:
            try:
                parse = self.parse_module_name(depend)
                name = parse.get("name", "")
                constraints = parse.get("constraints", [])

                version = self.get_module_infos(name).get("version")
            except:
                return False

            if not self.check_compatibility(constraints, version):
                return False
            
            if name == "base":
                continue
            
            if not await self.on_module(name) == True:
                return False

        self.modules_on.append(name_module)
        await self.save_modules_on_db()
        return True

    async def off_module(self, name_module):
        if not self.isOn(name_module):
            return

        module_infos = self.get_module_infos(name_module)

        depends_by = self.get_depends_by(name_module)

        if len(depends_by) > 0 :
            for d in depends_by:
                if not d == name_module and self.isOn(d):
                    return
        depends = self.get_module_dependencies(module_infos)


        self.modules_on.remove(name_module)
        await self.save_modules_on_db()

        # Unregister the module's contributions from the Registry
        if hasattr(self.app, 'registry'):
            self.app.registry.unregister(name_module)

        return True

    def check_module_readiness(self, module_name: str) -> dict[str, Any]:
        """
        Analyse l'état de préparation et la santé d'un module :
        - Dépendances modules MELODI (installées, actives, compatibles).
        - Dépendances Python via CentralVendorManager (installées, mutualisées, isolées, conflits).
        - Statut synthétique (ready, inactive_deps, missing_deps, python_issues).
        - Liste des bloqueurs et avertissements.
        """
        from pathlib import Path
        infos = self.get_module_infos(module_name) or {}
        raw_depends = self.get_module_dependencies(infos)
        module_deps: list[dict[str, Any]] = []

        blockers: list[str] = []
        warnings: list[str] = []
        inactive_dependencies: list[str] = []
        missing_dependencies: list[str] = []

        for dep in raw_depends:
            parsed = self.parse_module_name(dep)
            dep_name = parsed.get("name", "")
            if not dep_name:
                continue

            constraints = parsed.get("constraints", [])
            is_optional = parsed.get("is_optional", False)

            if dep_name == "base":
                is_installed = True
                is_active = True
                dep_infos = self.get_module_infos("base") or {}
                dep_version = dep_infos.get("version", "1.0.0")
                is_compatible = self.check_compatibility(constraints, dep_version)
                status = "ready" if is_compatible else "incompatible"
            else:
                is_installed = self.isInstall(dep_name)
                is_active = self.isOn(dep_name)
                dep_infos = self.get_module_infos(dep_name) or {}
                dep_version = dep_infos.get("version") if is_installed else None
                is_compatible = self.check_compatibility(constraints, dep_version) if dep_version else False

                if not is_installed:
                    status = "missing"
                    if not is_optional:
                        missing_dependencies.append(dep_name)
                        blockers.append(f"Module '{dep_name}' requis mais non installé.")
                    else:
                        warnings.append(f"Module optionnel '{dep_name}' non installé.")
                elif not is_active:
                    status = "inactive"
                    if not is_optional:
                        inactive_dependencies.append(dep_name)
                        blockers.append(f"Module '{dep_name}' requis mais inactif.")
                    else:
                        warnings.append(f"Module optionnel '{dep_name}' inactif.")
                elif not is_compatible:
                    status = "incompatible"
                    if not is_optional:
                        blockers.append(f"Module '{dep_name}' (v{dep_version}) incompatible avec les contraintes requises.")
                    else:
                        warnings.append(f"Module optionnel '{dep_name}' (v{dep_version}) incompatible.")
                else:
                    status = "ready"

            dep_icon = dep_infos.get("icon")
            dep_title = dep_infos.get("title") or dep_infos.get("name") or dep_name

            module_deps.append({
                "name": dep_name,
                "title": dep_title,
                "icon": dep_icon,
                "raw": dep,
                "constraints": constraints,
                "is_optional": is_optional,
                "is_installed": is_installed,
                "is_active": is_active,
                "installed_version": dep_version,
                "is_compatible": is_compatible,
                "status": status,
            })

        # Inspection des dépendances Python
        python_deps: list[dict[str, Any]] = []
        if hasattr(self.app, "vendor_manager") and self.app.vendor_manager:
            mod_path = Path(self.PATH_DIR_MODULES) / module_name if module_name != "base" else Path(self.app.config.PATH_DIR_RACINE) / "base"
            python_deps = self.app.vendor_manager.inspect_module_python_dependencies(module_name, mod_path)

            for pdep in python_deps:
                if pdep.get("location") == "missing":
                    blockers.append(f"Bibliothèque Python '{pdep.get('display_name')}' non installée.")
                elif pdep.get("conflict"):
                    blockers.append(f"Conflit de version Python sur '{pdep.get('display_name')}' : {pdep.get('conflict_details')}")
                elif not pdep.get("is_compatible"):
                    blockers.append(f"Bibliothèque Python '{pdep.get('display_name')}' incompatible (v{pdep.get('installed_version')}).")

        # Vérification du mode de distribution
        if not self.check_module_distribution_compatibility(module_name):
            server_mode = getattr(self.app.config, "SERVER_MODE", "central") if self.app and hasattr(self.app, "config") else "central"
            type_dist = str(infos.get("type_distribution", "central")).lower().strip()
            if server_mode == "central" and type_dist == "local":
                blockers.append("Ce module est de type 'local' et ne peut s'exécuter que sur un Serveur Local (POS/Edge).")
            elif server_mode == "local" and type_dist in ("central", "cloud"):
                blockers.append(f"Ce module est de type '{type_dist}' et nécessite un Serveur Central.")

        # Synthèse finale
        is_ready = len(blockers) == 0
        can_auto_activate = (
            len(missing_dependencies) == 0
            and all(p.get("is_installed") and p.get("is_compatible") for p in python_deps)
            and all(d.get("status") in ["ready", "inactive"] for d in module_deps if not d.get("is_optional"))
        )

        if is_ready:
            overall_status = "ready"
        elif len(missing_dependencies) > 0:
            overall_status = "missing_deps"
        elif any(p.get("conflict") for p in python_deps):
            overall_status = "python_conflict"
        elif any(p.get("location") == "missing" for p in python_deps):
            overall_status = "python_missing"
        elif len(inactive_dependencies) > 0:
            overall_status = "inactive_deps"
        else:
            overall_status = "blocked"

        return {
            "module_name": module_name,
            "is_ready": is_ready,
            "status": overall_status,
            "blockers": blockers,
            "warnings": warnings,
            "can_auto_activate": can_auto_activate,
            "inactive_dependencies": inactive_dependencies,
            "missing_dependencies": missing_dependencies,
            "module_dependencies": module_deps,
            "python_dependencies": python_deps,
            "counts": {
                "modules_total": len(module_deps),
                "modules_ready": len([d for d in module_deps if d.get("status") == "ready"]),
                "python_total": len(python_deps),
                "python_ready": len([p for p in python_deps if p.get("is_installed") and p.get("is_compatible")]),
                "conflicts": len([p for p in python_deps if p.get("conflict")]),
                "isolated": len([p for p in python_deps if p.get("is_isolated")]),
            }
        }

    async def on_module_with_dependencies(self, module_name: str) -> tuple[bool, str, list[str]]:
        """
        Active un module et toutes ses dépendances requises inactives en une opération atomique ordonnée.
        """
        readiness = self.check_module_readiness(module_name)
        if len(readiness.get("missing_dependencies", [])) > 0:
            missing_str = ", ".join(readiness["missing_dependencies"])
            return False, f"Impossible d'activer le module : dépendances non installées ({missing_str}).", []

        if readiness.get("status") in ["python_conflict", "python_missing"]:
            return False, "Impossible d'activer le module : conflits ou dépendances Python manquantes.", []

        activated: list[str] = []

        # 1. Activer d'abord récursivement les dépendances requises
        for dep in readiness.get("module_dependencies", []):
            if dep.get("is_optional"):
                continue
            dep_name = dep.get("name")
            if dep_name and dep_name != "base" and not self.isOn(dep_name):
                ok, _, sub_activated = await self.on_module_with_dependencies(dep_name)
                if not ok:
                    return False, f"Échec de l'activation de la dépendance '{dep_name}'.", activated
                for m in sub_activated:
                    if m not in activated:
                        activated.append(m)

        # 2. Activer le module cible
        success = await self.on_module(module_name)
        if success:
            if module_name not in activated:
                activated.append(module_name)
            return True, f"Module '{module_name}' et ses dépendances activés avec succès.", activated
        else:
            return False, f"Échec de l'activation du module '{module_name}'.", activated

    def get_module_infos(self,name_module):
        infos = {}

        if (name_module == "base"):
            path = join_paths(self.app.config.PATH_DIR_RACINE, name_module, "infos.json")
        else:
            path = join_paths(self.PATH_DIR_MODULES, name_module, "infos.json")

        if not path_exist(path):
            return None

        try:
            infos = json.loads(read_file(path_file=path))
        except:
            infos = {}

        return infos

    @staticmethod
    def get_module_dependencies(module_infos):
        """Return dependencies from the documented list or legacy nested format."""
        if not isinstance(module_infos, dict):
            return []

        depends = module_infos.get("depends", [])
        if isinstance(depends, dict):
            depends = depends.get("modules", [])
        return depends if isinstance(depends, list) else []

    def get_module_commercial_infos(self, name_module: str) -> dict:
        """
        Retourne la configuration commerciale déclarée dans infos.json,
        ou un dictionnaire par défaut {'enabled': False, 'model': 'free'}.
        """
        infos = self.get_module_infos(name_module) or {}
        return infos.get("commercial", {"enabled": False, "model": "free"})
    
    def get_depends_by(self, name_module):
        depends_by = []

        for m, infos in self.modules_infos.items():
            for depend in self.get_module_dependencies(infos):
                name = self.parse_module_name(depend).get("name", "")

                if name_module == name:
                    depends_by.append(m)

        return depends_by
    
    def set_file_modules_on(self):
        from core.utils import save_config_db, run_background
        try:
            run_background(save_config_db("modules_on", self.modules_on, app=self.app))
        except Exception:
            pass

    def add_module(self, module: Module, name_module:str):
        """Enregistre une instance de module dans le registre."""
        self.modules_infos[name_module] = self.get_module_infos(name_module)
        self.modules[name_module] = module

    def module_exists(self, name_module)->bool:
        return os.path.isdir(join_paths(self.PATH_DIR_MODULES, name_module))
    
    def list_modules(self):
        """
        Parcourt le dossier des modules et retourne une liste d'objets décrivant chaque module.
        Chaque entrée a la forme :
          { "name": <nom_du_module>, "path": <chemin_du_dossier>, "infos": <contenu_json|None>, "enabled": <bool> }
        """
        import json

        PATH_DIR_MODULES = self.app.config.PATH_DIR_MODULES

        modules = []

        for module_name in self.list_modules_installs:
            entry_path = join_paths(PATH_DIR_MODULES, module_name)
            if not os.path.isdir(entry_path):
                continue

            infos = None
            infos_file = join_paths(entry_path, "infos.json")
            if os.path.exists(infos_file):
                try:
                    with open(infos_file, "r", encoding="utf-8") as fh:
                        infos = json.load(fh)
                except Exception as exc:
                    # retourner l'erreur dans le champ infos pour faciliter le debug
                    infos = {"_error": f"Impossible de lire infos.json: {exc}"}

            modules.append({
                "name": module_name,
                "path": entry_path,
                "infos": infos,
                "enabled": module_name in self.modules_on
            })
        return modules

    def get_modules_providing_service(self, service_name: str) -> list[str]:
        """
        Retourne la liste des noms de modules installés qui déclarent fournir le service spécifié.
        Déclarations supportées :
        - Dans infos.json : "services": ["storage"] ou "provides": ["storage"]
        - Dans la classe Module : attribut .services = ["storage"] ou .provides = ["storage"]
        - Détection via HookManager : si le module a enregistré des actions avec le préfixe {service_name}_
        """
        matching_modules = []
        installed_and_loaded = list(dict.fromkeys(self.list_modules_installs + list(self.modules.keys())))

        for mod_name in installed_and_loaded:
            if mod_name == "base":
                continue

            # 1. Vérification déclarative dans infos.json
            infos = self.get_module_infos(mod_name) or {}
            declared_services = infos.get("services") or infos.get("provides") or []
            if isinstance(declared_services, str):
                declared_services = [declared_services]

            if service_name in declared_services:
                matching_modules.append(mod_name)
                continue

            # 2. Vérification sur l'instance Module chargée
            mod_obj = self.modules.get(mod_name)
            if mod_obj:
                mod_services = getattr(mod_obj, "services", None) or getattr(mod_obj, "provides", None) or []
                if isinstance(mod_services, str):
                    mod_services = [mod_services]
                if service_name in mod_services:
                    matching_modules.append(mod_name)
                    continue

            # 3. Détection de repli via ActionManager dans HookManager
            if self.app and hasattr(self.app, "hook_manager") and hasattr(self.app.hook_manager, "action"):
                action_registry = getattr(self.app.hook_manager.action, "actions", {})
                prefix = f"{service_name}_"
                mod_actions = action_registry.get(mod_name, {})
                if any(action_name.startswith(prefix) for action_name in mod_actions.keys()):
                    matching_modules.append(mod_name)

        return matching_modules
    
    def check_modules_on(self, persist: bool = True):
        modules_on = [] 
        
        for module in self.modules_on:
            if self.isInstall(module):
                modules_on.append(module)
                continue
        
        self.modules_on = modules_on
        if persist:
            self.set_file_modules_on()

    def parse_module_name(self, requirement: str) -> dict:
        """
        Analyse une chaîne de dépendance.
        Formats supportés : 
        - 'stock >= 1.0.0'  (Obligatoire)
        - 'stock? >= 1.0.0' ou 'stock?' (Optionnel : charge 'stock' avant s'il existe)
        """
        import re

        requirement = requirement.strip()
        
        # 1. On détecte si le nom du module se termine par '?' (indiquant qu'il est optionnel)
        # Le pattern cherche le nom, et regarde s'il y a un '?' juste après
        match_name = re.match(r"^([a-zA-Z0-9_\-]+)(\?)?\s*(.*)$", requirement)
        
        if not match_name:
            raise ValueError(f"Format de module invalide : {requirement}")

        name = match_name.group(1)
        is_optional = match_name.group(2) == '?'
        constraints_str = match_name.group(3).strip()

        constraints = []
        SUPPORTED_OPERATORS = ["==", ">=", "<="]

        if constraints_str:
            sub_pattern = r"([=<>!]+)\s*([\d\w\.\-]+)"
            all_matches = re.findall(sub_pattern, constraints_str)
            
            for op, ver in all_matches:
                if op not in SUPPORTED_OPERATORS:
                    raise ValueError(f"L'opérateur '{op}' n'est pas supporté.")
                
                constraints.append({
                    "operator": op,
                    "version": ver.rstrip(',')
                })

        return {
            "name": name,
            "is_optional": is_optional, # True si optionnel, False si obligatoire
            "constraints": constraints
        }

    def check_compatibility(self, constraints: list[dict[str, str]], target_version: str) -> bool:
        """
        Détermine si une version cible satisfait toutes les contraintes de version spécifiées.

        Args:
            constraints: Liste des dictionnaires de contraintes (opérateur, version).
            target_version: La version du module à vérifier (ex: "1.5.0").

        Returns:
            True si la version cible est compatible avec TOUTES les contraintes, False sinon.
        """

        from packaging.version import parse as parse_version

        # 1. Analyser la version cible une seule fois
        try:
            v_target = parse_version(target_version)
        except Exception:
            # Gérer les cas où la version cible est invalide
            print(f"Erreur: La version cible '{target_version}' est invalide.")
            return False
            
        # 2. Parcourir toutes les contraintes
        for constraint in constraints:
            op = constraint.get("operator")
            ver_str = constraint.get("version")
            
            # 3. Analyser la version de la contrainte
            try:
                v_constraint = parse_version(ver_str)
            except Exception:
                print(f"Avertissement: La contrainte '{op}{ver_str}' est invalide et ignorée.")
                return False

            # 4. Évaluer la contrainte
            is_satisfied = False
            
            if op == "==":
                is_satisfied = (v_target == v_constraint)
            elif op == ">=":
                is_satisfied = (v_target >= v_constraint)
            elif op == "<=":
                is_satisfied = (v_target <= v_constraint)
            else:
                # Opérateur inconnu
                print(f"Avertissement: Opérateur inconnu '{op}' ignoré.")
                return False
                
            # Si une seule contrainte n'est pas satisfaite, le module est incompatible
            if  is_satisfied == False:
                return False

        # Si toutes les contraintes ont été vérifiées et satisfaites
        return True

    @staticmethod
    def parse_module_namespace(name: str) -> dict:
        """
        Analyse un nom de module selon la convention normalisée `<editeur>_<nom>`.
        Découpe sur le premier '_' :
          - 'melodi_sale' -> {'publisher': 'melodi', 'short_name': 'sale', 'is_namespaced': True}
          - 'byt3lab_suku' -> {'publisher': 'byt3lab', 'short_name': 'suku', 'is_namespaced': True}
          - 'melodi_assets_management' -> {'publisher': 'melodi', 'short_name': 'assets_management', 'is_namespaced': True}
          - 'base' -> {'publisher': None, 'short_name': 'base', 'is_namespaced': False}
        """
        clean = (name or "").strip()
        if "_" in clean:
            publisher, short_name = clean.split("_", 1)
            if publisher and short_name:
                return {
                    "publisher": publisher.lower(),
                    "short_name": short_name,
                    "is_namespaced": True,
                }
        return {
            "publisher": None,
            "short_name": clean,
            "is_namespaced": False,
        }

    @staticmethod
    def is_namespaced_module_name(name: str) -> bool:
        """Vérifie la conformité stricte au standard `<editeur>_<nom>` en minuscules."""
        import re

        return bool(re.match(r"^[a-z][a-z0-9]*_[a-z][a-z0-9_]*$", name or ""))

    def is_valid_module_name(self, name: str) -> bool:
        """
        Vérifie que le nom du module respecte la norme `<editeur>_<nom>` :
        - 'base' est autorisé en tant que module système central
        - tout autre module doit être structuré en `<editeur>_<nom>` en minuscules
          (ex: `melodi_sale`, `byt3lab_suku`, `melodi_assets_management`)
        """
        if name == "base":
            return True
        return self.is_namespaced_module_name(name)

        