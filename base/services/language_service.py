import os
import json
import zipfile
import shutil
import uuid
from werkzeug.utils import secure_filename
from packaging.version import parse as parse_version

from core.service import Service
from core.utils import join_paths, path_exist, create_dir_if_not_exist, read_file, calculateSHA256


class LanguageService(Service):
    """
    Service pour la gestion des paquets de langues par module et core.
    Gère :
    - L'inspection des langues installées par module avec vérification de compatibilité.
    - La validation de la structure d'un pack de langue (infos.json avec min/max version).
    - L'extraction et installation d'un pack de langue (manuelle ou via Hub).
    - La suppression d'un pack de langue.
    """

    def get_module_version(self, module_name: str) -> str:
        """Récupère la version actuelle d'un module ou du core."""
        if module_name in ("base", "core"):
            base_infos = self.app.module_manager.get_module_infos("base") or {}
            return base_infos.get("version") or getattr(self.app.config, "APP_VERSION", "1.0.0")
        infos = self.app.module_manager.get_module_infos(module_name)
        if infos and isinstance(infos, dict):
            return infos.get("version", "1.0.0")
        return "1.0.0"

    def check_version_compatibility(self, target_version: str, min_version: str | None, max_version: str | None) -> tuple[bool, str]:
        """
        Vérifie si target_version satisfait les bornes min_version et max_version.
        """
        if not target_version:
            return False, "Version cible du module introuvable."

        try:
            v_target = parse_version(target_version)
        except Exception:
            return False, f"Version cible '{target_version}' invalide."

        if min_version:
            try:
                v_min = parse_version(min_version)
                if v_target < v_min:
                    return False, f"Version requise minimum : {min_version} (version actuelle : {target_version})"
            except Exception:
                return False, f"min_module_version '{min_version}' invalide."

        if max_version:
            try:
                v_max = parse_version(max_version)
                if v_target > v_max:
                    return False, f"Version supportée maximum : {max_version} (version actuelle : {target_version})"
            except Exception:
                return False, f"max_module_version '{max_version}' invalide."

        return True, "Compatible"

    def get_module_langs_dir(self, module_name: str) -> str:
        """Retourne le chemin absolu du dossier 'langs' pour un module donné."""
        if module_name in ("base", "core"):
            return join_paths(self.app.config.PATH_DIR_BASE_MODULE, "langs")
        return join_paths(self.app.config.PATH_DIR_MODULES, module_name, "langs")

    def get_installed_languages_by_module(self) -> dict[str, dict]:
        """
        Retourne toutes les langues installées groupées par module.
        Structure retournée :
        {
            "base": {
                "name": "base",
                "title": "Système de Base (Core)",
                "version": "1.0.0",
                "langs": [...]
            },
            "melodi_product": { ... }
        }
        """
        result = {}

        # 1. Base / Core
        base_dir = self.get_module_langs_dir("base")
        base_version = self.get_module_version("base")
        base_langs = []
        if path_exist(base_dir) and os.path.isdir(base_dir):
            for item in sorted(os.listdir(base_dir)):
                lang_dir = join_paths(base_dir, item)
                if os.path.isdir(lang_dir) and not item.startswith("."):
                    info = self._inspect_language_folder(lang_dir, item, "base", base_version)
                    base_langs.append(info)

        result["base"] = {
            "name": "base",
            "title": "Système & Core",
            "version": base_version,
            "is_active": True,
            "langs": self._compute_langs_completion(base_langs),
            "langs_count": len(base_langs)
        }

        # 2. Modules tiers
        modules_list = self.app.module_manager.list_modules()
        for mod in modules_list:
            mod_name = mod.get("name")
            if not mod_name or mod_name == "base":
                continue
            mod_version = self.get_module_version(mod_name)
            langs_dir = self.get_module_langs_dir(mod_name)
            mod_langs = []
            if path_exist(langs_dir) and os.path.isdir(langs_dir):
                for item in sorted(os.listdir(langs_dir)):
                    lang_dir = join_paths(langs_dir, item)
                    if os.path.isdir(lang_dir) and not item.startswith("."):
                        info = self._inspect_language_folder(lang_dir, item, mod_name, mod_version)
                        mod_langs.append(info)

            mod_infos = mod.get("infos")
            if not isinstance(mod_infos, dict):
                mod_infos = {}

            mod_title = mod_infos.get("title") or mod_name
            result[mod_name] = {
                "name": mod_name,
                "title": mod_title,
                "version": mod_version,
                "is_active": mod.get("is_active", False) if isinstance(mod, dict) else False,
                "langs": self._compute_langs_completion(mod_langs),
                "langs_count": len(mod_langs)
            }

        return result

    def _compute_langs_completion(self, langs: list[dict]) -> list[dict]:
        """Calcule le taux de complétude réel de chaque langue par rapport à la langue de référence du module."""
        if not langs:
            return langs
        default_lang = getattr(self.app.config, "LANG", "fr")
        ref_keys = 0
        for l in langs:
            if l.get("code") == default_lang and l.get("keys_count", 0) > 0:
                ref_keys = l["keys_count"]
                break
        if ref_keys == 0:
            ref_keys = max((l.get("keys_count", 0) for l in langs), default=0)

        for l in langs:
            kc = l.get("keys_count", 0)
            if ref_keys > 0:
                l["completion"] = min(100, round((kc / ref_keys) * 100))
            else:
                l["completion"] = 100 if kc > 0 else 0
        return langs

    def _inspect_language_folder(self, lang_dir: str, lang_code: str, module_name: str, module_version: str) -> dict:
        infos_path = join_paths(lang_dir, "infos.json")
        info = {
            "code": lang_code,
            "name": lang_code.upper(),
            "native_name": lang_code.upper(),
            "flag": "🌐",
            "version": "1.0.0",
            "module": module_name,
            "min_module_version": None,
            "max_module_version": None,
            "description": "",
            "is_compatible": True,
            "compatibility_msg": "Compatible",
            "files_count": 0,
            "keys_count": 0
        }

        if path_exist(infos_path):
            try:
                parsed = json.loads(read_file(infos_path))
                if isinstance(parsed, dict):
                    info.update(parsed)
            except Exception:
                pass

        # Compter les fichiers .json de traduction et le nombre total de clés
        try:
            files = [f for f in os.listdir(lang_dir) if f.endswith(".json") and f != "infos.json"]
            info["files_count"] = len(files)
            total_keys = 0
            for fname in files:
                try:
                    data = json.loads(read_file(join_paths(lang_dir, fname)))
                    if isinstance(data, dict):
                        total_keys += len(data)
                except Exception:
                    pass
            info["keys_count"] = total_keys
        except Exception:
            info["files_count"] = 0
            info["keys_count"] = 0

        # Vérifier compatibilité
        is_compat, msg = self.check_version_compatibility(
            module_version,
            info.get("min_module_version"),
            info.get("max_module_version")
        )
        info["is_compatible"] = is_compat
        info["compatibility_msg"] = msg

        return info

    async def install_language_zip(self, file_storage, target_module: str | None = None, options: dict = {}) -> tuple[bool, str, dict]:
        """
        Extrait et installe une archive ZIP de langue.
        Retourne (success, message, metadata).
        """
        if not file_storage or not file_storage.filename.endswith(".zip"):
            return False, "Le fichier fourni n'est pas une archive ZIP valide.", {}

        filename = secure_filename(file_storage.filename)
        temp_id = str(uuid.uuid4())
        temp_dir = join_paths(self.app.config.PATH_DIR_STORAGE_TEMP, f"lang_{temp_id}")
        create_dir_if_not_exist(temp_dir, permissions={"read": True, "write": True, "execute": True})
        temp_zip_path = join_paths(temp_dir, filename)

        try:
            await file_storage.save(temp_zip_path)

            # Vérification hash si présent
            expected_hash = options.get("signature_hash")
            if expected_hash:
                calc_hash = await calculateSHA256(temp_zip_path)
                if expected_hash.strip().lower() != calc_hash.lower():
                    return False, "La signature SHA256 ne correspond pas à l'archive téléchargée.", {}

            extract_dir = join_paths(temp_dir, "extracted")
            create_dir_if_not_exist(extract_dir, permissions={"read": True, "write": True, "execute": True})

            from core.utils.zip_security import safe_extract_zip
            safe_extract_zip(temp_zip_path, extract_dir)

            # Trouver le dossier contenant infos.json
            lang_source_dir = None
            if path_exist(join_paths(extract_dir, "infos.json")):
                lang_source_dir = extract_dir
            else:
                for root, dirs, files in os.walk(extract_dir):
                    if "infos.json" in files:
                        lang_source_dir = root
                        break

            if not lang_source_dir:
                return False, "L'archive de langue est invalide : fichier infos.json manquant.", {}

            # Lire infos.json
            infos_path = join_paths(lang_source_dir, "infos.json")
            try:
                lang_metadata = json.loads(read_file(infos_path))
            except Exception as e:
                return False, f"Impossible de lire infos.json : {str(e)}", {}

            lang_code = (lang_metadata.get("code") or "").strip().lower()
            if not lang_code:
                return False, "Le code de langue ('code') est obligatoire dans infos.json.", {}

            declared_module = (lang_metadata.get("module") or target_module or "base").strip().lower()
            effective_module = target_module or declared_module

            # Valider compatibilité avec la version du module installé
            current_mod_version = self.get_module_version(effective_module)
            min_ver = lang_metadata.get("min_module_version")
            max_ver = lang_metadata.get("max_module_version")

            is_compat, compat_msg = self.check_version_compatibility(current_mod_version, min_ver, max_ver)
            if not is_compat and not options.get("force", False):
                return False, f"Incompatibilité de version : {compat_msg}", lang_metadata

            # Destination
            dest_langs_dir = self.get_module_langs_dir(effective_module)
            target_lang_dir = join_paths(dest_langs_dir, lang_code)
            create_dir_if_not_exist(dest_langs_dir, permissions={"read": True, "write": True, "execute": True})

            if path_exist(target_lang_dir):
                shutil.rmtree(target_lang_dir)
            create_dir_if_not_exist(target_lang_dir, permissions={"read": True, "write": True, "execute": True})

            # Copier tous les fichiers utiles
            for item in os.listdir(lang_source_dir):
                if item.startswith(".") or item in ("__MACOSX", "__pycache__"):
                    continue
                s_path = join_paths(lang_source_dir, item)
                d_path = join_paths(target_lang_dir, item)
                if os.path.isfile(s_path):
                    shutil.copy2(s_path, d_path)
                elif os.path.isdir(s_path):
                    shutil.copytree(s_path, d_path)

            # Rafraîchir les instances de translation si le module est chargé
            mod_obj = self.app.module_manager.modules.get(effective_module)
            if mod_obj and hasattr(mod_obj, "translation") and mod_obj.translation:
                mod_obj.translation.clear_cache()

            return True, f"Langue '{lang_code}' installée avec succès pour le module '{effective_module}'.", lang_metadata

        except Exception as e:
            return False, f"Erreur lors de l'installation de la langue : {str(e)}", {}
        finally:
            try:
                shutil.rmtree(temp_dir)
            except Exception:
                pass

    def delete_language(self, module_name: str, lang_code: str) -> tuple[bool, str]:
        """Supprime une langue d'un module."""
        if not module_name or not lang_code:
            return False, "Nom du module et code de langue requis."

        lang_code = lang_code.strip().lower()
        if module_name in ("base", "core") and lang_code == getattr(self.app.config, "LANG", "fr"):
            return False, f"Impossible de supprimer la langue par défaut du système ('{lang_code}')."

        langs_dir = self.get_module_langs_dir(module_name)
        target_dir = join_paths(langs_dir, lang_code)

        if not path_exist(target_dir):
            return False, f"La langue '{lang_code}' n'est pas installée pour '{module_name}'."

        try:
            shutil.rmtree(target_dir)
            mod_obj = self.app.module_manager.modules.get(module_name)
            if mod_obj and hasattr(mod_obj, "translation") and mod_obj.translation:
                mod_obj.translation.clear_cache()
            return True, f"Langue '{lang_code}' supprimée avec succès du module '{module_name}'."
        except Exception as e:
            return False, f"Erreur lors de la suppression : {str(e)}"

    def get_available_languages_list(self) -> list[dict]:
        """Retourne la liste des langues disponibles dans le système avec leurs métadonnées."""
        base_dir = self.get_module_langs_dir("base")
        langs = []
        seen = set()
        base_version = self.get_module_version("base")

        if path_exist(base_dir) and os.path.isdir(base_dir):
            for item in sorted(os.listdir(base_dir)):
                lang_dir = join_paths(base_dir, item)
                if os.path.isdir(lang_dir) and not item.startswith("."):
                    info = self._inspect_language_folder(lang_dir, item, "base", base_version)
                    langs.append(info)
                    seen.add(item)

        # Ajouter d'autres langues trouvées dans les modules installés
        modules_list = self.app.module_manager.list_modules()
        for mod in modules_list:
            m_name = mod.get("name") if isinstance(mod, dict) else getattr(mod, "name", None)
            if not m_name or m_name == "base":
                continue
            m_dir = self.get_module_langs_dir(m_name)
            if path_exist(m_dir) and os.path.isdir(m_dir):
                for item in sorted(os.listdir(m_dir)):
                    l_dir = join_paths(m_dir, item)
                    if os.path.isdir(l_dir) and not item.startswith(".") and item not in seen:
                        info = self._inspect_language_folder(l_dir, item, m_name, self.get_module_version(m_name))
                        langs.append(info)
                        seen.add(item)

        return langs

    def get_module_translations(self, module_name: str, lang: str, filename: str | None = None) -> dict:
        """Charge le dictionnaire de traduction d'un module pour une langue donnée."""
        langs_dir = self.get_module_langs_dir(module_name)
        lang_dir = join_paths(langs_dir, lang)

        # Fallback vers default_lang si la langue demandée n'existe pas pour ce module
        default_lang = getattr(self.app.config, "LANG", "fr")
        if (not path_exist(lang_dir) or not os.path.isdir(lang_dir)) and lang != default_lang:
            lang_dir = join_paths(langs_dir, default_lang)

        if not path_exist(lang_dir) or not os.path.isdir(lang_dir):
            return {}

        translations = {}
        if filename:
            clean_name = filename[:-5] if filename.endswith(".json") else filename
            target_file = join_paths(lang_dir, f"{clean_name}.json")
            if path_exist(target_file):
                try:
                    data = json.loads(read_file(target_file))
                    if isinstance(data, dict):
                        translations.update(data)
                except Exception:
                    pass
        else:
            files = []
            try:
                for f in sorted(os.listdir(lang_dir)):
                    if f.endswith(".json") and f != "infos.json":
                        files.append(f)
            except Exception:
                pass

            # Priorité à messages.json d'abord, puis les autres
            if "messages.json" in files:
                files.remove("messages.json")
                files.insert(0, "messages.json")

            for fname in files:
                fpath = join_paths(lang_dir, fname)
                try:
                    data = json.loads(read_file(fpath))
                    if isinstance(data, dict):
                        translations.update(data)
                except Exception:
                    pass

        return translations

    def get_all_translations(self, lang: str, module_name: str | None = None, filename: str | None = None) -> dict:
        """
        Retourne les dictionnaires de traduction pour un module précis ou pour l'ensemble du système.
        """
        if module_name and module_name != "all":
            mod_trans = self.get_module_translations(module_name, lang, filename)
            return {
                "lang": lang,
                "module": module_name,
                "translations": mod_trans
            }

        merged = {}
        by_module = {}

        # 1. Base / Core en premier
        base_dict = self.get_module_translations("base", lang, filename)
        merged.update(base_dict)
        by_module["base"] = base_dict

        # 2. Modules actifs
        modules_list = self.app.module_manager.list_modules()
        for mod in modules_list:
            m_name = mod.get("name") if isinstance(mod, dict) else getattr(mod, "name", None)
            is_active = mod.get("is_active", False) if isinstance(mod, dict) else getattr(mod, "is_active", False)
            if not m_name or m_name == "base" or not is_active:
                continue
            m_dict = self.get_module_translations(m_name, lang, filename)
            if m_dict:
                merged.update(m_dict)
                by_module[m_name] = m_dict

        return {
            "lang": lang,
            "module": "all",
            "translations": merged,
            "modules": by_module
        }
