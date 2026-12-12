import os
import zipfile
import shutil
import json
import uuid
from werkzeug.utils import secure_filename
from core.utils import join_paths, path_exist, create_dir_if_not_exist, read_file, calculateSHA256, is_docker, is_core_update_blocked
from core.service import Service
from pathlib import Path

class ModuleService(Service):
    async def remove_module(self, module_name: str) -> tuple[bool, str]:
        """
        Supprime un module du système.
        Retourne (True, message) si succès, ou (False, message_erreur).
        """
        if hasattr(self.app, "config") and getattr(self.app.config, "DEPLOYMENT_PROFILE", "basic") == "ultimate":
            return False, "Suppression de module à chaud interdite en mode déploiement 'ultimate' (runtime immuable)."
        if not module_name:
            return False, "Le nom du module est requis."
        
        target_dir = join_paths(self.app.config.PATH_DIR_MODULES, module_name)
        
        if not path_exist(target_dir):
            return False, f"Le module '{module_name}' n'existe pas."
        
        try:
            shutil.rmtree(target_dir)

            if hasattr(self.app, "vendor_manager") and self.app.vendor_manager:
                self.app.vendor_manager.unregister_module(module_name)

            import inspect
            rem_res = self.app.migration.remove_tracking_migration_for_module(module_name)
            if inspect.isawaitable(rem_res):
                await rem_res
            
            if module_name in self.app.module_manager.list_modules_installs:
                self.app.module_manager.list_modules_installs.remove(module_name)
            return True, f"Module '{module_name}' supprimé avec succès."
        except Exception as e:
            return False, f"Erreur système lors de la suppression : {str(e)}"

    async def extract_and_install_zip(self, file_storage, options: dict = {}) -> tuple[bool, str]:
        """
        Gère l'extraction d'un module zippé et son installation dans le dossier modules/.
        Retourne (True, message) si succès, ou (False, message_erreur).
        """
        if hasattr(self.app, "config") and getattr(self.app.config, "DEPLOYMENT_PROFILE", "basic") == "ultimate":
            return False, "Installation de module ZIP à chaud interdite en mode déploiement 'ultimate' (runtime immuable)."
        if not file_storage or not file_storage.filename.endswith('.zip'):
            return False, "Le fichier fourni n'est pas une archive ZIP valide."

        filename = secure_filename(file_storage.filename)
        # Create a temp directory for extraction
        temp_id = str(uuid.uuid4())
        temp_dir = join_paths(self.app.config.PATH_DIR_STORAGE_TEMP, temp_id)
        create_dir_if_not_exist(temp_dir, permissions={"read":True,"write":True,"execute":True})
        temp_zip_path = join_paths(temp_dir, filename)
        allow_update = options.get('allow_update', False)
        allow_upgrade = options.get('allow_upgrade', False)
        allow_backup = options.get('allow_backup', False)
        require_existing = bool(options.get('require_existing', False))
        module_hash = options.get('module_hash', None)
        backup_already_exist = False

        try:
            # Save the uploaded file temporarily
            await file_storage.save(temp_zip_path)

            # If an expected hash was provided in the request, the controller should attach it
            # to the file_storage as attribute '_module_hash'. We check and verify it here.
            expected_hash = module_hash
            if expected_hash:
                calculated_hash = await calculateSHA256(temp_zip_path)
                if expected_hash.strip().lower() != calculated_hash.lower():
                    return False, "Le hash fourni ne correspond pas à l'archive téléchargée (intégrité invalide)."

            # Extract the zip file
            extract_dir = join_paths(temp_dir, "extracted")
            create_dir_if_not_exist(extract_dir, permissions={"read":True,"write":True,"execute":True})
            
            from core.utils.zip_security import safe_extract_zip
            safe_extract_zip(temp_zip_path, extract_dir)

            # Analyze the extracted content to locate the module source directory
            ignored_items = {"__MACOSX", ".DS_Store", ".git", "__pycache__"}
            items = [item for item in os.listdir(extract_dir) if item not in ignored_items and not item.startswith("._")]

            module_source_dir = None

            # Si l'archive contient un seul élément qui est un dossier, le code source se trouve à l'intérieur
            if len(items) == 1 and os.path.isdir(join_paths(extract_dir, items[0])):
                module_source_dir = join_paths(extract_dir, items[0])
            else:
                module_source_dir = extract_dir

            # Si infos.json et module.py ne sont pas trouvés directement, chercher le dossier les contenant
            if not (path_exist(join_paths(module_source_dir, "infos.json")) and path_exist(join_paths(module_source_dir, "module.py"))):
                for root, dirs, files in os.walk(extract_dir):
                    if "infos.json" in files and "module.py" in files:
                        module_source_dir = root
                        break

            if not module_source_dir or not (path_exist(join_paths(module_source_dir, "infos.json")) and path_exist(join_paths(module_source_dir, "module.py"))):
                return False, "L'archive ne contient pas un module valide (infos.json ou module.py manquant)."

            infos_path = join_paths(module_source_dir, "infos.json")
            try:
                infos_data = json.loads(read_file(infos_path))
            except Exception as e:
                return False, f"Impossible de lire infos.json: {str(e)}"

            # Determine official module name (slug) and strip version suffixes (ex: nomdumodule_v1.0.0 -> nomdumodule)
            import re
            expected_module_name = options.get('module_name')
            archive_name = infos_data.get("name") or infos_data.get("slug")
            if not archive_name:
                dirname = os.path.basename(module_source_dir) if module_source_dir != extract_dir else filename.replace('.zip', '')
                archive_name = dirname

            detected_module_name = re.sub(r'[-_]v?\d+(\.\d+)*$', '', str(archive_name).strip(), flags=re.IGNORECASE)
            if expected_module_name:
                clean_expected = re.sub(r'[-_]v?\d+(\.\d+)*$', '', str(expected_module_name).strip(), flags=re.IGNORECASE)
                if detected_module_name and detected_module_name != clean_expected:
                    return False, f"L'archive fournie correspond au module '{detected_module_name}' et non au module ciblé '{clean_expected}'."
                module_name = clean_expected
            else:
                module_name = detected_module_name

            if not module_name:
                return False, "Impossible de déterminer le nom du module."

            print(f"Installing module '{module_name}' from archive...")
            # Basic validation of module name (letters and underscores only)
            if not self.app.module_manager.is_valid_module_name(module_name):
                 return False, f"Le nom du module '{module_name}' est invalide."

            module_dir = self.app.config.PATH_DIR_MODULES
            target_dir = join_paths(module_dir, module_name)
            backup_dir = None
            
            is_updating = False
            try:
                if require_existing and not os.path.exists(target_dir):
                    return False, f"Le module '{module_name}' n'est pas installé. Utilisez l'onglet Installer un Module pour une première installation."

                if os.path.exists(target_dir):
                    if not allow_update:
                        return False, f"Un module nommé '{module_name}' existe déjà."

                    is_updating = True
                    # Check version compatibility
                    old_infos = self.app.module_manager.get_module_infos(module_name)
                    if old_infos:
                        old_version = old_infos.get("version", "0.0.0")
                        new_version = infos_data.get("version", "0.0.0")

                        # We check if new_version > old_version.
                        # ModuleManager.check_compatibility only supports ==, >=, <=. 
                        # So new_version > old_version is equivalent to NOT (new_version <= old_version).
                        is_superior = not self.app.module_manager.check_compatibility(
                            constraints=[{"operator": "<=", "version": old_version}],
                            target_version=new_version
                        )

                        if not is_superior and not allow_upgrade:
                            return False, f"La version du module ({new_version}) doit être supérieure à la version installée ({old_version})."

                    old_ver_label = old_infos.get("version", "0.0.0") if old_infos else "0.0.0"
                    backup_dir = join_paths(self.app.config.PATH_DIR_STORAGE_BACKUPS, f"module_backup_{module_name}_v{old_ver_label}_{temp_id[:8]}")

                    if allow_backup:
                        try:
                            from base.services.backup_service import BackupService
                            await BackupService(self.app).create_module_backup(
                                module_name,
                                note="Auto-sauvegarde avant mise à jour",
                                include_db=bool(options.get("include_db", False)),
                            )
                        except Exception as be:
                            print(f"Notice: Auto-sauvegarde versionnée ignorée pour {module_name}: {be}")

                    if not os.path.exists(backup_dir):
                        create_dir_if_not_exist(os.path.dirname(backup_dir), permissions={"read":True,"write":True,"execute":True})
                        shutil.move(target_dir, backup_dir)
                    else:
                        backup_already_exist = True
                        shutil.rmtree(target_dir)
                
                # Installation / Move to target folder
                shutil.move(module_source_dir, target_dir)

                # Inspection uniquement (sans auto-installation) : les bibliothèques Python
                # manquantes doivent être installées manuellement via le Vendor Manager lors de l'activation.
                if hasattr(self.app, "vendor_manager") and self.app.vendor_manager:
                    try:
                        self.app.vendor_manager.resolve_module_dependencies(module_name, Path(target_dir), auto_install=False)
                    except Exception as ve:
                        print(f"Notice: Erreur résolution vendor pour {module_name}: {ve}")

                # migration de la base de donnes (appel asynchrone attendu)
                await self.app.migration._run_migrations_for_module(module_name, target_dir)
            except Exception as e:
                if backup_dir and os.path.exists(backup_dir):
                    if os.path.exists(target_dir):
                        shutil.rmtree(target_dir, ignore_errors=True)
                    shutil.move(backup_dir, target_dir)
                return False, f"Erreur système lors de l'installation : {str(e)}"
            finally:
                if backup_dir and os.path.exists(backup_dir) and not allow_backup and not backup_already_exist:
                    shutil.rmtree(backup_dir)

            if module_name not in self.app.module_manager.list_modules_installs:
                self.app.module_manager.list_modules_installs.append(module_name)

            new_ver = infos_data.get("version", "1.0.0")
            if is_updating:
                return True, f"Module '{module_name}' mis à jour vers la version {new_ver} avec succès."
            return True, f"Module '{module_name}' (v{new_ver}) installé avec succès."
        except zipfile.BadZipFile:
            return False, "Le fichier ZIP est corrompu."
        except Exception as e:
            return False, f"Erreur système lors de l'installation : {str(e)}"
        finally:
            # Clean up the temporary upload directory
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)

    def is_file_ignored(self, filename: str) -> bool:
        """
        Vérifie si un fichier doit être ignoré.
        Exclut les fichiers dont le nom (sans extension) se termine par '_melodi_ignore'.
        """
        name, _ = os.path.splitext(filename)
        return name.endswith("_melodi_ignore") or filename.endswith("_melodi_ignore")

    def get_root_files_to_extract(self, dir_path: str) -> list[str]:
        """
        Récupère la liste de tous les fichiers à la racine du dossier spécifié,
        en excluant les dossiers et les fichiers dont le nom se termine par '_melodi_ignore.(ext)'.
        """
        if not path_exist(dir_path) or not os.path.isdir(dir_path):
            return []
        
        files = []
        for item in os.listdir(dir_path):
            full_path = join_paths(dir_path, item)
            if os.path.isfile(full_path):
                if not self.is_file_ignored(item):
                    files.append(item)
        return files

    async def extract_and_update_core_zip(self, file_storage, options: dict = {}) -> tuple[bool, str]:
        """
        Gère l'extraction d'un core zippé et son installation.
        L'archive doit contenir un dossier melodi_erp/ avec :
        - core/
        - base/
        - scripts/
        - les fichiers racines (main.py, etc.)
        """
        if is_core_update_blocked(self.app):
            return False, self.module.t(
                "base.docker_core_update_blocked",
                "La mise à jour du Core est désactivée dans un conteneur Docker. Veuillez passer par MELODI Launcher pour mettre à jour MELODI et relancer Docker."
            )

        allow_backup = options.get("allow_backup", True)
        allow_upgrade = options.get("allow_upgrade", False)
        module_hash = options.get("module_hash", None)
        racine_dir = self.app.config.PATH_DIR_RACINE

        if not file_storage or not file_storage.filename.endswith('.zip'):
            return False, "Le fichier fourni n'est pas une archive ZIP valide."

        filename = secure_filename(file_storage.filename)
        temp_id = str(uuid.uuid4())
        temp_dir = join_paths(self.app.config.PATH_DIR_STORAGE_TEMP, temp_id)
        create_dir_if_not_exist(temp_dir, permissions={"read":True,"write":True,"execute":True})
        temp_zip_path = join_paths(temp_dir, filename)

        try:
            await file_storage.save(temp_zip_path)

            # Integrity check
            expected_hash = module_hash
            if expected_hash:
                calculated_hash = await calculateSHA256(temp_zip_path)
                if expected_hash.strip().lower() != calculated_hash.lower():
                    return False, "L'intégrité de l'archive est invalide (hash mismatch)."

            # Extraction
            extract_dir = join_paths(temp_dir, "extracted")
            create_dir_if_not_exist(extract_dir, permissions={"read":True,"write":True,"execute":True})
            from core.utils.zip_security import safe_extract_zip
            safe_extract_zip(temp_zip_path, extract_dir)

            print(f"[Melodi Core Update Debug] Archive extraite dans : {extract_dir}")
            raw_contents = os.listdir(extract_dir)
            print(f"[Melodi Core Update Debug] Contenu brut de extract_dir : {raw_contents}")

            # Étape 1 : Vérifier si on a un seul élément et que c'est un dossier.
            # Si oui -> pointer vers ce dossier, sinon -> pointer vers la racine décompressée.
            ignored_items = {"__MACOSX", ".DS_Store", ".git", "__pycache__"}
            items = [item for item in os.listdir(extract_dir) if item not in ignored_items and not item.startswith("._")]
            print(f"[Melodi Core Update Debug] Eléments filtrés ({len(items)}) : {items}")

            if len(items) == 1 and os.path.isdir(join_paths(extract_dir, items[0])):
                melodi_erp_dir = join_paths(extract_dir, items[0])
                print(f"[Melodi Core Update Debug] Un seul dossier trouvé -> melodi_erp_dir = {melodi_erp_dir}")
            else:
                melodi_erp_dir = extract_dir
                print(f"[Melodi Core Update Debug] Pointe vers la racine -> melodi_erp_dir = {melodi_erp_dir}")

            # Si core et base ne sont pas directement trouvés dans melodi_erp_dir, chercher le sous-dossier les contenant
            if not (path_exist(join_paths(melodi_erp_dir, "core")) and path_exist(join_paths(melodi_erp_dir, "base"))):
                for root, dirs, files in os.walk(extract_dir):
                    if "core" in dirs and "base" in dirs:
                        melodi_erp_dir = root
                        print(f"[Melodi Core Update Debug] Dossier contenant core et base localisé -> {melodi_erp_dir}")
                        break

            has_core = path_exist(join_paths(melodi_erp_dir, "core"))
            has_base = path_exist(join_paths(melodi_erp_dir, "base"))
            print(f"[Melodi Core Update Debug] Vérification dans {melodi_erp_dir} : core_exists={has_core}, base_exists={has_base}")

            # Étape 2 : Continuer normalement (vérifier la présence des dossiers core et base dans melodi_erp_dir)
            if not (has_core and has_base):
                return False, "L'archive doit contenir les dossiers 'core' et 'base'."

            # Version check
            new_infos_path = join_paths(melodi_erp_dir, "base", "infos.json")
            if not os.path.exists(new_infos_path):
                return False, "Fichier infos.json manquant dans base/."
            
            try:
                new_infos = json.loads(read_file(new_infos_path))
                new_version = new_infos.get("version", "0.0.0")
            except Exception:
                return False, "Impossible de lire la version de la nouvelle archive."

            current_infos = self.app.module_manager.get_module_infos("base")
            current_version = current_infos.get("version", "0.0.0") if current_infos else "0.0.0"

            is_superior = not self.app.module_manager.check_compatibility(
                constraints=[{"operator": "<=", "version": current_version}],
                target_version=new_version
            )

            if not is_superior and not allow_upgrade:
                return False, f"La version ({new_version}) n'est pas supérieure à la version actuelle ({current_version}). Cochez 'Autoriser l'upgrade' pour forcer."

            # Backup creation
            backup_root = join_paths(self.app.config.PATH_DIR_STORAGE_BACKUPS, f"melodi_erp_backup_{current_version}_{temp_id[:8]}")
            backup_melodi_erp = join_paths(backup_root, "melodi_erp")
            create_dir_if_not_exist(backup_melodi_erp, permissions={"read":True,"write":True,"execute":True})

            # Read previous requirements_hash if present
            from core.utils import get_config, get_config_db, save_config_db, delete_config
            old_req_hash = await get_config_db("requirements_hash", app=self.app) or get_config("requirements_hash")
            if old_req_hash:
                old_req_hash = str(old_req_hash).strip()
            else:
                old_req_hash = None

            backed_items = [] # (backup_path, original_path, type)

            try:
                if allow_backup:
                    try:
                        from base.services.backup_service import BackupService
                        await BackupService(self.app).create_core_backup(
                            note="Auto-sauvegarde avant mise à jour Core",
                            include_db=bool(options.get("include_db", False)),
                        )
                    except Exception as be:
                        print(f"Notice: Auto-sauvegarde versionnée Core ignorée: {be}")

                # Backup core, base, and scripts (if present)
                for name in ["core", "base", "scripts"]:
                    src = join_paths(racine_dir, name)
                    if path_exist(src):
                        dest = join_paths(backup_melodi_erp, name)
                        shutil.copytree(src, dest)
                        backed_items.append((dest, src, "dir"))

                # Backup root files
                for filename in self.get_root_files_to_extract(racine_dir):
                    src = join_paths(racine_dir, filename)
                    if path_exist(src):
                        dest = join_paths(backup_melodi_erp, filename)
                        shutil.copy2(src, dest)
                        backed_items.append((dest, src, "file"))

                # Installation
                # 1. Mandatory directories (core, base)
                for name in ["core", "base"]:
                    old_path = join_paths(racine_dir, name)
                    if path_exist(old_path):
                        shutil.rmtree(old_path)
                    shutil.move(join_paths(melodi_erp_dir, name), old_path)

                # 2. Optional directories (scripts, etc.)
                for name in ["scripts"]:
                    src_item = join_paths(melodi_erp_dir, name)
                    if path_exist(src_item):
                        old_path = join_paths(racine_dir, name)
                        if path_exist(old_path):
                            shutil.rmtree(old_path)
                        shutil.move(src_item, old_path)

                # 3. Deploy new root files
                for filename in self.get_root_files_to_extract(melodi_erp_dir):
                    src = join_paths(melodi_erp_dir, filename)
                    if path_exist(src):
                        dest = join_paths(racine_dir, filename)
                        shutil.copy2(src, dest)

                # 4. Check if requirements.txt hash changed and execute install.py
                req_file_path = join_paths(racine_dir, "requirements.txt")
                if path_exist(req_file_path):
                    new_req_hash = await calculateSHA256(req_file_path)
                    new_req_hash = new_req_hash.strip() if new_req_hash else ""

                    if not old_req_hash or old_req_hash.lower() != new_req_hash.lower():
                        print("[Melodi] requirements.txt hash changed. Executing install.py...")
                        install_py_path = None
                        if path_exist(join_paths(racine_dir, "install.py")):
                            install_py_path = join_paths(racine_dir, "install.py")
                        elif path_exist(join_paths(racine_dir, "scripts", "install.py")):
                            install_py_path = join_paths(racine_dir, "scripts", "install.py")

                        if install_py_path:
                            import subprocess
                            import sys
                            try:
                                subprocess.run([sys.executable, install_py_path], cwd=racine_dir, check=True)
                                print("[Melodi] install.py executed successfully.")
                            except Exception as e:
                                print(f"[Melodi] Error executing install.py: {e}")

                    await save_config_db("requirements_hash", new_req_hash, app=self.app)
                    delete_config("requirements_hash")

                # Post-installation
                if "base" not in self.app.module_manager.list_modules_installs:
                    self.app.module_manager.list_modules_installs.append("base")

                try:
                    await self.module.notify_event_listener("on_core_updated", {"old_version": current_version, "new_version": new_version})
                except Exception:
                    pass

                return True, f"Core mis à jour vers la version {new_version} avec succès."

            except Exception as e:
                # Rollback
                for dest, src, itype in reversed(backed_items):
                    try:
                        if itype == "dir":
                            if path_exist(src): shutil.rmtree(src)
                            shutil.copytree(dest, src)
                        else:
                            shutil.copy2(dest, src)
                    except Exception:
                        pass
                return False, f"Erreur lors de l'installation, rollback effectué : {str(e)}"
            finally:
                if not allow_backup and path_exist(backup_root):
                    shutil.rmtree(backup_root)

        except Exception as e:
            return False, f"Erreur système : {str(e)}"
        finally:
            if path_exist(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)