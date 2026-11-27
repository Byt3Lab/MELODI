import os
import json
import re
from core.utils import join_paths, path_exist, read_file


def interpolate(text: str, context: dict | None = None) -> str:
    """
    Remplace les variables dans la chaîne traduite au format [variable].
    Tolérant aux variables manquantes : conserve [variable] si non fournie dans context.
    """
    if not text or not context or not isinstance(context, dict):
        return text or ""

    def replace_var(match):
        var_name = match.group(1)
        if var_name in context:
            val = context[var_name]
            return str(val) if val is not None else ""
        return match.group(0)

    # Remplacement des balises [variable]
    return re.sub(r'\[([a-zA-Z0-9_\-\.]+)\]', replace_var, text)


class Translation:
    """
    Gestionnaire de traductions pour un module ou pour le core.
    Supporte :
    - La lecture avec mise en cache mémoire des dictionnaires JSON.
    - La méthode historique `translate(filename, keys, lang)`.
    - La méthode raccourcie `t(key, default=None, filename=None, lang=None, context=None)`.
    - L'interpolation de variables au format [cle].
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

    @staticmethod
    def _extract_key(data: dict, key: str):
        if not isinstance(data, dict):
            return None
        if key in data:
            return data[key]
        if "." in key:
            curr = data
            for part in key.split("."):
                if isinstance(curr, dict) and part in curr:
                    curr = curr[part]
                else:
                    return None
            return curr
        return None

    def t(self, key: str, default: str | None = None, filename: str | None = None, lang: str | None = None, context: dict | None = None) -> str:
        """
        Traduit une clé unique avec interpolation optionnelle des variables de contexte : [nom_var].
        - Supporte les clés directes et la notation pointée imbriquée : "section.cle".
        - Si filename est None, cherche d'abord dans 'messages.json'.
        - Si introuvable dans 'messages.json', recherche dans les autres fichiers JSON de la langue.
        - Fallback vers default_lang si non trouvée.
        - Retourne default (ou la clé elle-même) si introuvable.
        - Applique le remplacement des variables [cle] via le dictionnaire context.
        """
        if not key:
            return ""

        target_lang = lang if isinstance(lang, str) and lang.strip() else self.default_lang
        fallback_value = default if default is not None else key

        raw_result = None

        if filename:
            # Recherche ciblée sur un fichier précis
            data = self._load_json_file(target_lang, filename)
            raw_result = self._extract_key(data, key)
            if raw_result is None and target_lang != self.default_lang:
                fallback_data = self._load_json_file(self.default_lang, filename)
                raw_result = self._extract_key(fallback_data, key)
        else:
            # Recherche automatique : d'abord 'messages.json'
            data = self._load_json_file(target_lang, "messages")
            raw_result = self._extract_key(data, key)
            if raw_result is None:
                # Sinon parcourir les autres fichiers JSON du dossier lang
                lang_dir = join_paths(self.path_dir, target_lang)
                if path_exist(lang_dir) and os.path.isdir(lang_dir):
                    try:
                        for fname in os.listdir(lang_dir):
                            if fname.endswith(".json") and fname != "messages.json" and fname != "infos.json":
                                base_name = fname[:-5]
                                f_data = self._load_json_file(target_lang, base_name)
                                raw_result = self._extract_key(f_data, key)
                                if raw_result is not None:
                                    break
                    except Exception:
                        pass

                # Fallback sur la langue par défaut si différent
                if raw_result is None and target_lang != self.default_lang:
                    data_def = self._load_json_file(self.default_lang, "messages")
                    raw_result = self._extract_key(data_def, key)
                    if raw_result is None:
                        def_dir = join_paths(self.path_dir, self.default_lang)
                        if path_exist(def_dir) and os.path.isdir(def_dir):
                            try:
                                for fname in os.listdir(def_dir):
                                    if fname.endswith(".json") and fname != "messages.json" and fname != "infos.json":
                                        base_name = fname[:-5]
                                        f_data = self._load_json_file(self.default_lang, base_name)
                                        raw_result = self._extract_key(f_data, key)
                                        if raw_result is not None:
                                            break
                            except Exception:
                                pass

        if raw_result is None:
            raw_result = fallback_value

        return interpolate(str(raw_result), context)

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


_global_base_translation = None

def get_base_translation() -> Translation:
    global _global_base_translation
    if _global_base_translation is None:
        _global_base_translation = Translation(path_dir=join_paths("base", "langs"), default_lang="fr")
    return _global_base_translation

def t(key: str, default: str | None = None, filename: str | None = None, lang: str | None = None, context: dict | None = None) -> str:
    """Helper global pour traduire via les dictionnaires du base module."""
    return get_base_translation().t(key, default=default, filename=filename, lang=lang, context=context)

def _(key: str, default: str | None = None, filename: str | None = None, lang: str | None = None, context: dict | None = None) -> str:
    """Alias pour t()."""
    return t(key, default=default, filename=filename, lang=lang, context=context)