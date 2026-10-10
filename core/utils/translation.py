import os
import json
from core.utils import join_paths, path_exist, read_file

class Translation:
    """
    Gestionnaire de traductions pour un module ou pour le core.
    Supporte :
    - La lecture avec mise en cache mémoire des dictionnaires JSON.
    - La méthode historique `translate(filename, keys, lang)`.
    - La méthode raccourcie `t(key, default=None, filename=None, lang=None)`.
    - La découverte des langues installées avec lecture de infos.json.
    """
    def __init__(self, path_dir: str | list[str], default_lang: str = "fr"):
        self.path_dir = join_paths(*path_dir) if isinstance(path_dir, list) else path_dir
        self.default_lang = default_lang or "fr"
        self._cache: dict[str, dict] = {} # key: f"{language}:{filename}" -> parsed dict

    def clear_cache(self):
        """Vide le cache mémoire des traductions."""
        self._cache.clear()

    def _load_json_file(self, language: str, filename: str) -> dict:
        cache_key = f"{language}:{filename}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        path_file = join_paths(self.path_dir, language, filename + ".json")
        if not path_exist(path_file):
            return {}

        try:
            content = read_file(path_file)
            data = json.loads(content) if content else {}
            if isinstance(data, dict):
                self._cache[cache_key] = data
                return data
        except Exception:
            pass

        return {}

    def translate(self, filename: list[str] | str, keys: list[str] | str, lang: str | None = None) -> dict:
        """Méthode historique pour conserver la rétrocompatibilité."""
        translations = {}
        filename_str = join_paths(*filename) if isinstance(filename, list) else filename

        target_lang = lang if isinstance(lang, str) and lang.strip() else self.default_lang

        file_data = self._load_json_file(target_lang, filename_str)
        if not file_data and target_lang != self.default_lang:
            file_data = self._load_json_file(self.default_lang, filename_str)

        if isinstance(keys, str):
            keys = [keys]

        for key in keys:
            translations[key] = file_data.get(key, "")

        return translations

    def t(self, key: str, default: str | None = None, filename: str | None = None, lang: str | None = None) -> str:
        """
        Traduit une clé unique.
        - Si filename est None, cherche d'abord dans 'messages.json'.
        - Si introuvable dans 'messages.json', recherche dans les autres fichiers JSON de la langue.
        - Fallback vers default_lang si non trouvée.
        - Retourne default (ou la clé elle-même) si introuvable.
        """
        if not key:
            return ""

        target_lang = lang if isinstance(lang, str) and lang.strip() else self.default_lang
        fallback_value = default if default is not None else key

        if filename:
            # Recherche ciblée sur un fichier précis
            data = self._load_json_file(target_lang, filename)
            if key in data:
                return data[key]
            if target_lang != self.default_lang:
                fallback_data = self._load_json_file(self.default_lang, filename)
                if key in fallback_data:
                    return fallback_data[key]
            return fallback_value

        # Recherche automatique : d'abord 'messages.json'
        data = self._load_json_file(target_lang, "messages")
        if key in data:
            return data[key]

        # Sinon parcourir les autres fichiers JSON du dossier lang
        lang_dir = join_paths(self.path_dir, target_lang)
        if path_exist(lang_dir) and os.path.isdir(lang_dir):
            try:
                for fname in os.listdir(lang_dir):
                    if fname.endswith(".json") and fname != "messages.json" and fname != "infos.json":
                        base_name = fname[:-5]
                        f_data = self._load_json_file(target_lang, base_name)
                        if key in f_data:
                            return f_data[key]
            except Exception:
                pass

        # Fallback sur la langue par défaut si différent
        if target_lang != self.default_lang:
            data_def = self._load_json_file(self.default_lang, "messages")
            if key in data_def:
                return data_def[key]
            def_dir = join_paths(self.path_dir, self.default_lang)
            if path_exist(def_dir) and os.path.isdir(def_dir):
                try:
                    for fname in os.listdir(def_dir):
                        if fname.endswith(".json") and fname != "messages.json" and fname != "infos.json":
                            base_name = fname[:-5]
                            f_data = self._load_json_file(self.default_lang, base_name)
                            if key in f_data:
                                return f_data[key]
                except Exception:
                    pass

        return fallback_value

    def list_available_languages(self) -> list[dict]:
        """
        Scanne le dossier de langues et retourne la liste des métadonnées
        des langues installées pour ce répertoire.
        """
        languages = []
        if not path_exist(self.path_dir) or not os.path.isdir(self.path_dir):
            return languages

        try:
            for item in sorted(os.listdir(self.path_dir)):
                item_path = join_paths(self.path_dir, item)
                if os.path.isdir(item_path) and not item.startswith("."):
                    infos_file = join_paths(item_path, "infos.json")
                    lang_info = {
                        "code": item,
                        "name": item.upper(),
                        "native_name": item.upper(),
                        "flag": "🌐",
                        "version": "1.0.0",
                        "min_module_version": None,
                        "max_module_version": None,
                        "description": "",
                        "has_infos": False
                    }
                    if path_exist(infos_file):
                        try:
                            content = read_file(infos_file)
                            parsed = json.loads(content)
                            if isinstance(parsed, dict):
                                lang_info.update(parsed)
                                lang_info["has_infos"] = True
                        except Exception:
                            pass
                    languages.append(lang_info)
        except Exception:
            pass

        return languages