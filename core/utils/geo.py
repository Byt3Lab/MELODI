import os
import json

# Resolve path dynamically to avoid circular import issues
PATH_DIR_CORE_SETTINGS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "settings"))

_countries_cache = None
_timezones_cache = None
_currencies_cache = None
_languages_cache = None


def load_countries() -> list[dict]:
    """Loads and returns all countries from countries.json."""
    global _countries_cache
    if _countries_cache is None:
        path = os.path.join(PATH_DIR_CORE_SETTINGS, "countries.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                _countries_cache = json.load(f)
        else:
            _countries_cache = []
    return _countries_cache


def get_country(country_code: str) -> dict | None:
    """Retrieves country details by its ISO 3166-1 alpha-2 code (case-insensitive)."""
    if not country_code:
        return None
    countries = load_countries()
    code_upper = country_code.strip().upper()
    for c in countries:
        if c.get("country_code") == code_upper:
            return c
    return None


def load_timezones() -> dict[str, list[str]]:
    """Loads and returns the timezones mapping from timezones.json."""
    global _timezones_cache
    if _timezones_cache is None:
        path = os.path.join(PATH_DIR_CORE_SETTINGS, "timezones.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                _timezones_cache = json.load(f)
        else:
            _timezones_cache = {}
    return _timezones_cache


def get_timezones_by_country(country_code: str) -> list[str]:
    """Retrieves a list of standard IANA timezones associated with a country code (case-insensitive)."""
    if not country_code:
        return []
    timezones = load_timezones()
    return timezones.get(country_code.strip().upper(), [])


def load_currencies() -> dict[str, dict]:
    """Loads and returns all currencies from currencies.json."""
    global _currencies_cache
    if _currencies_cache is None:
        path = os.path.join(PATH_DIR_CORE_SETTINGS, "currencies.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                _currencies_cache = json.load(f)
        else:
            _currencies_cache = {}
    return _currencies_cache


def get_currency(currency_code: str) -> dict | None:
    """Retrieves currency details by its ISO 4217 code (case-insensitive)."""
    if not currency_code:
        return None
    currencies = load_currencies()
    return currencies.get(currency_code.strip().upper())


def load_languages() -> list[dict]:
    """Loads and returns all languages from languages.json."""
    global _languages_cache
    if _languages_cache is None:
        path = os.path.join(PATH_DIR_CORE_SETTINGS, "languages.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                _languages_cache = json.load(f)
        else:
            _languages_cache = []
    return _languages_cache


def get_language(language_code: str) -> dict | None:
    """Retrieves language details by its ISO 639-1 code (case-insensitive)."""
    if not language_code:
        return None
    languages = load_languages()
    code_lower = language_code.strip().lower()
    for lang in languages:
        if lang.get("code") == code_lower:
            return lang
    return None

