from __future__ import annotations
import importlib.util
import json
import os
import sys
import asyncio
from typing import TYPE_CHECKING, Callable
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
        self.check_modules_on()

    async def run_func_when_module_loaded(self, func: Callable, module_name: str):
        if self.isLoad(module_name):
            if asyncio.iscoroutinefunction(func):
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
        path = join_paths(self.app.config.PATH_DIR_CONFIG, "modules_on.json")
        if not path_exist(path):
            self.modules_on = [] 
            return

        try:
            self.modules_on = json.loads(read_file(path_file=path))
        except:
            self.modules_on = []
            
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

        module_infos = self.get_module_infos(name_module)
    
        type_distribution = module_infos.get("type_distribution", "")

        if type_distribution != "" and type_distribution != self.app.config.TYPE_DISTRIBUTION:
            print(f"Le module {name_module} n'est pas compatible avec la distribution {self.app.config.TYPE_DISTRIBUTION}")
            return

        try:
            depends = module_infos["depends"]["modules"]
        except:
            depends = []

        for depend in depends:
            try:
                parse = self.parse_module_name(depend)
                name = parse.get("name", "")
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
            if asyncio.iscoroutinefunction(module_instance.load):
                await module_instance.load()
            else:
                module_instance.load()
            
            # Synchroniser les permissions après le chargement
            await self.sync_permissions(module_instance)
            await self.sync_categories(module_instance)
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
        
        module_infos = self.get_module_infos(name_module)
        
        try:
            depends = module_infos["depends"]["modules"]
        except:
            depends = []
        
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
        self.set_file_modules_on()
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
        try:
            depends = module_infos["depends"]["modules"]
        except:
            depends = []


        self.modules_on.remove(name_module)
        self.set_file_modules_on()

        # Unregister the module's contributions from the Registry
        if hasattr(self.app, 'registry'):
            self.app.registry.unregister(name_module)

        for depend in depends:
            try:
                name = self.parse_module_name(depend).get("name", "")
            except:
                return False
            
            await self.off_module(name)

        return True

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
    
    def get_depends_by(self, name_module):
        depends_by = []

        for m, infos in self.modules_infos.items():
            try:
                depends = infos["depends"]["modules"]
            
                for depend in depends:
                    name = self.parse_module_name(depend).get("name", "")
                    
                    if name_module == name:
                        depends_by.append(m)
            except:
                continue

        return depends_by
    
    def set_file_modules_on(self):
        PATH_FILE_MODULES_ON = self.app.config.PATH_DIR_CONFIG + "/modules_on.json"

        with open(PATH_FILE_MODULES_ON, "w", encoding="utf-8") as fh:
            content = json.dumps(self.modules_on, indent=4, ensure_ascii=False)
            fh.write(f"{content}")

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
    
    def check_modules_on(self):
        modules_on = [] 
        
        for module in self.modules_on:
            if self.isInstall(module):
                modules_on.append(module)
                continue
        
        self.modules_on = modules_on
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

    def is_valid_module_name(self, name: str) -> bool:
        """
        Vérifie que le nom du module :
        - commence obligatoirement par une lettre
        - contient uniquement des lettres, des chiffres et des underscores (_)
        - ne contient aucun caractère spécial (espaces, tirets, accents)
        """
        import re

        pattern = r"^[A-Za-z][A-Za-z0-9_]*$"
        return bool(re.match(pattern, name))

    async def sync_permissions(self, module_instance: Module):
        """Synchronise les permissions du module avec la base de données."""
        if not hasattr(module_instance, 'permissions') or not module_instance.permissions:
            return

        from base.models.permission_model import PermissionModel
        from core.orm import select

        try:
            async with self.app.db.get_session() as session:
                # 1. Récupérer toutes les permissions existantes du module en base
                stmt = select(PermissionModel).filter_by(module_name=module_instance.dirname)
                result = await session.execute(stmt)
                db_permissions = {p.permission_id: p for p in result.scalars().all()}

                # 2. Synchroniser les permissions déclarées
                declared_permission_ids = set()
                for p in module_instance.permissions:
                    permission_id = p.id
                    description = p.description
                    declared_permission_ids.add(permission_id)

                    # Parser l'ID pour extraire la ressource et l'action
                    # Format attendu : <module>.<resource>:<action>
                    # Ex : base.users:read
                    resource_name = "unknown"
                    action_name = "unknown"
                    
                    parts = permission_id.split(".")
                    if len(parts) == 2:
                        subparts = parts[1].split(":")
                        if len(subparts) == 2:
                            resource_name = subparts[0]
                            action_name = subparts[1]

                    if permission_id in db_permissions:
                        # Mettre à jour si nécessaire
                        db_p = db_permissions[permission_id]
                        if db_p.description != description or not db_p.is_active or db_p.resource_name != resource_name or db_p.action_name != action_name:
                            db_p.description = description
                            db_p.resource_name = resource_name
                            db_p.action_name = action_name
                            db_p.is_active = True
                    else:
                        # Créer une nouvelle permission
                        new_p = PermissionModel(
                            permission_id=permission_id,
                            module_name=module_instance.dirname,
                            resource_name=resource_name,
                            action_name=action_name,
                            description=description,
                            is_active=True
                        )
                        session.add(new_p)

                # 3. Désactiver les permissions qui ne sont plus déclarées
                for p_id, db_p in db_permissions.items():
                    if p_id not in declared_permission_ids and db_p.is_active:
                        db_p.is_active = False

                await session.commit()
                print(f"Permissions synchronisées avec succès pour le module {module_instance.dirname}")
        except Exception as e:
            print(f"Erreur lors de la synchronisation des permissions pour {module_instance.dirname}: {e}")

    async def sync_categories(self, module_instance: Module):
        """Synchronise les catégories de contacts et d'agences déclarées par le module avec la base de données."""
        # 1. Synchroniser les catégories de contacts
        if hasattr(module_instance, 'contact_categories') and module_instance.contact_categories:
            from base.models.contact_model import ContactCategoryModel
            from core.orm import select
            
            try:
                async with self.app.db.get_session() as session:
                    stmt = select(ContactCategoryModel)
                    result = await session.execute(stmt)
                    db_cats = {c.category_id: c for c in result.scalars().all()}
                    
                    for c in module_instance.contact_categories:
                        cat_id = c.name
                        if cat_id in db_cats:
                            db_c = db_cats[cat_id]
                            if db_c.name != c.label or db_c.color != c.color or db_c.slug != c.name:
                                db_c.name = c.label
                                db_c.color = c.color
                                db_c.slug = c.name
                        else:
                            new_c = ContactCategoryModel(
                                category_id=cat_id,
                                slug=c.name,
                                name=c.label,
                                color=c.color
                            )
                            session.add(new_c)
                    await session.commit()
                    print(f"Catégories de contact synchronisées avec succès pour {module_instance.dirname}")
            except Exception as e:
                print(f"Erreur lors de la synchronisation des catégories de contact pour {module_instance.dirname}: {e}")

        # 2. Synchroniser les catégories d'agences
        if hasattr(module_instance, 'branch_categories') and module_instance.branch_categories:
            from base.models.branch_model import BranchCategoryModel
            from core.orm import select
            
            try:
                async with self.app.db.get_session() as session:
                    stmt = select(BranchCategoryModel)
                    result = await session.execute(stmt)
                    db_branches = {b.branch_category_id: b for b in result.scalars().all()}
                    
                    for b in module_instance.branch_categories:
                        b_id = b.name
                        if b_id in db_branches:
                            db_b = db_branches[b_id]
                            if db_b.name != b.label or db_b.slug != b.name or db_b.description != b.icon:
                                db_b.name = b.label
                                db_b.slug = b.name
                                db_b.description = b.icon
                        else:
                            new_b = BranchCategoryModel(
                                branch_category_id=b_id,
                                slug=b.name,
                                name=b.label,
                                description=b.icon
                            )
                            session.add(new_b)
                    await session.commit()
                    print(f"Catégories d'agence synchronisées avec succès pour {module_instance.dirname}")
            except Exception as e:
                print(f"Erreur lors de la synchronisation des catégories d'agences pour {module_instance.dirname}: {e}")

        