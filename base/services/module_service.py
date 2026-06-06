import os
import zipfile
import shutil
import json
import uuid
from werkzeug.utils import secure_filename
from core.utils import join_paths, create_dir_if_not_exist, read_file
from core.service import Service

class ModuleService(Service):
    async def remove_module(self, module_name: str) -> tuple[bool, str]:
        """
        Supprime un module du système.
        Retourne (True, message) si succès, ou (False, message_erreur).
        """
        if not module_name:
            return False, "Le nom du module est requis."
        
        target_dir = join_paths(self.app.config.PATH_DIR_MODULES, module_name)
        
        if not os.path.exists(target_dir):
            return False, f"Le module '{module_name}' n'existe pas."
        
        try:
            shutil.rmtree(target_dir)

            self.app.migration.remove_tracking_migration_for_module(module_name)
            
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
        backup_already_exist = False

        try:
            # Save the uploaded file temporarily
            await file_storage.save(temp_zip_path)

            # If an expected hash was provided in the request, the controller should attach it
            # to the file_storage as attribute '_module_hash'. We check and verify it here.
            expected_hash = None
            try:
                expected_hash = getattr(file_storage, '_module_hash', None)
            except Exception:
                expected_hash = None

            if expected_hash:
                # Compute SHA-256 of the uploaded archive for integrity check
                import hashlib
                sha256 = hashlib.sha256()
                with open(temp_zip_path, 'rb') as f:
                    for chunk in iter(lambda: f.read(8192), b''):
                        sha256.update(chunk)

                calculated_hash = sha256.hexdigest()
                if expected_hash.strip().lower() != calculated_hash.lower():
                    return False, "Le hash fourni ne correspond pas à l'archive téléchargée (intégrité invalide)."

            # Extract the zip file
            extract_dir = join_paths(temp_dir, "extracted")
            create_dir_if_not_exist(extract_dir, permissions={"read":True,"write":True,"execute":True})
            
            with zipfile.ZipFile(temp_zip_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)

            # Analyze the extracted content
            # A valid melting module might be either at the root of the ZIP
            # or wrapped in a single root folder.
            items = os.listdir(extract_dir)
            
            if len(items) == 1 and os.path.isdir(join_paths(extract_dir, items[0])):
                # It's wrapped in a single folder
                module_source_dir = join_paths(extract_dir, items[0])
            else:
                raise Exception("L'archive n'est pas un module valide.")

            # Validate presence of infos.json and module.py
            infos_path = join_paths(module_source_dir, "infos.json")
            module_py_path = join_paths(module_source_dir, "module.py")

            if not os.path.exists(infos_path) or not os.path.exists(module_py_path):
                return False, "L'archive ne contient pas un module valide (infos.json ou module.py manquant)."

            # Parse infos.json to get the module name
            try:
                infos_data = json.loads(read_file(infos_path))
                module_name = infos_data.get("name")
                if not module_name:
                    return False, "Le champ 'name' est manquant dans infos.json."
            except Exception as e:
                return False, f"Impossible de lire infos.json: {str(e)}"

            # Basic validation of module name (letters and underscores only)
            if not self.app.module_manager.is_valid_module_name(module_name):
                 return False, f"Le nom du module '{module_name}' est invalide."

            module_dir = self.app.config.PATH_DIR_MODULES
            target_dir = join_paths(module_dir, module_name)
            backup_dir = None
            
            try:
                if os.path.exists(target_dir):
                    if not allow_update:
                        return False, f"Un module nommé '{module_name}' existe déjà."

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

                    backup_dir = join_paths(self.app.config.PATH_DIR_STORAGE_BACKUPS, "module_backup_" + module_name + "_v" + (old_infos.get("version", "0.0.0") if old_infos else "0.0.0"))

                    if not os.path.exists(backup_dir):
                        create_dir_if_not_exist(backup_dir, permissions={"read":True,"write":True,"execute":True})
                        shutil.move(target_dir, backup_dir)
                    else:
                        backup_already_exist = True
                        shutil.rmtree(target_dir)
                
                # Installation / Move to target folder
                shutil.move(module_source_dir, target_dir)

                # migration de la base de donnes (appel asynchrone attendu)
                await self.app.migration._run_migrations_for_module(module_name, target_dir)
            except Exception as e:
                if backup_dir and os.path.exists(backup_dir):
                    shutil.move(backup_dir, target_dir)
                return False, f"Erreur système lors de l'installation : {str(e)}"
            finally:
                if backup_dir and os.path.exists(backup_dir) and not allow_backup and not backup_already_exist:
                    shutil.rmtree(backup_dir)

            if module_name not in self.app.module_manager.list_modules_installs:
                self.app.module_manager.list_modules_installs.append(module_name)
            
            return True, f"Module '{module_name}' installé avec succès."
        except zipfile.BadZipFile:
            return False, "Le fichier ZIP est corrompu."
        except Exception as e:
            return False, f"Erreur système lors de l'installation : {str(e)}"
        finally:
            # Clean up the temporary upload directory
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)

    # List of files at the root of the application to include in core updates/backups
    ROOT_FILES_TO_EXTRACT = [
        "main.py", "dev.sh", "prod.sh", "requirements.txt", "Dockerfile", 
        "docker-compose.yml", "launcher", "help.txt", "README.md", "LICENSE",
        "AGENTS.md", "libs.txt", "install_module_dependencies.py", "install.sh",
        "main.spec"
    ]

    async def extract_and_update_core_zip(self, file_storage, options: dict = {}) -> tuple[bool, str]:
        """
        Gère l'extraction d'un core zippé et son installation.
        L'archive doit contenir un dossier melodi_erp/ avec :
        - core/
        - base/
        - les fichiers racines (main.py, etc.)
        """
        allow_backup = options.get("allow_backup", True)
        allow_upgrade = options.get("allow_upgrade", False)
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
            expected_hash = getattr(file_storage, '_module_hash', None)
            if expected_hash:
                import hashlib
                sha256 = hashlib.sha256()
                with open(temp_zip_path, 'rb') as f:
                    for chunk in iter(lambda: f.read(8192), b''):
                        sha256.update(chunk)
                if expected_hash.strip().lower() != sha256.hexdigest().lower():
                    return False, "L'intégrité de l'archive est invalide (hash mismatch)."

            # Extraction
            extract_dir = join_paths(temp_dir, "extracted")
            create_dir_if_not_exist(extract_dir, permissions={"read":True,"write":True,"execute":True})
            with zipfile.ZipFile(temp_zip_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)

            # Structure verification
            melodi_erp_dir = join_paths(extract_dir, "melodi_erp")
            if not os.path.exists(melodi_erp_dir) or not os.path.isdir(melodi_erp_dir):
                return False, "L'archive doit contenir un dossier 'melodi_erp'."
            
            if not os.path.exists(join_paths(melodi_erp_dir, "core")) or not os.path.exists(join_paths(melodi_erp_dir, "base")):
                return False, "L'archive doit contenir les dossiers 'core' et 'base' dans 'melodi_erp'."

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

            backed_items = [] # (backup_path, original_path, type)

            try:
                # Backup core and base
                for name in ["core", "base"]:
                    src = join_paths(racine_dir, name)
                    if os.path.exists(src):
                        dest = join_paths(backup_melodi_erp, name)
                        shutil.copytree(src, dest)
                        backed_items.append((dest, src, "dir"))

                # Backup root files
                for filename in self.ROOT_FILES_TO_EXTRACT:
                    src = join_paths(racine_dir, filename)
                    if os.path.exists(src):
                        dest = join_paths(backup_melodi_erp, filename)
                        shutil.copy2(src, dest)
                        backed_items.append((dest, src, "file"))

                # Installation
                # 1. Remove old core/base
                for name in ["core", "base"]:
                    path = join_paths(racine_dir, name)
                    if os.path.exists(path):
                        shutil.rmtree(path)

                # 2. Deploy new core/base
                shutil.move(join_paths(melodi_erp_dir, "core"), join_paths(racine_dir, "core"))
                shutil.move(join_paths(melodi_erp_dir, "base"), join_paths(racine_dir, "base"))

                # 3. Deploy new root files
                for filename in self.ROOT_FILES_TO_EXTRACT:
                    src = join_paths(melodi_erp_dir, filename)
                    if os.path.exists(src):
                        dest = join_paths(racine_dir, filename)
                        shutil.copy2(src, dest)

                # Post-installation
                if "base" not in self.app.module_manager.list_modules_installs:
                    self.app.module_manager.list_modules_installs.append("base")

                return True, f"Core mis à jour vers la version {new_version} avec succès."

            except Exception as e:
                # Rollback
                for dest, src, itype in reversed(backed_items):
                    try:
                        if itype == "dir":
                            if os.path.exists(src): shutil.rmtree(src)
                            shutil.copytree(dest, src)
                        else:
                            shutil.copy2(dest, src)
                    except Exception:
                        pass
                return False, f"Erreur lors de l'installation, rollback effectué : {str(e)}"
            finally:
                if not allow_backup and os.path.exists(backup_root):
                    shutil.rmtree(backup_root)

        except Exception as e:
            return False, f"Erreur système : {str(e)}"
        finally:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)