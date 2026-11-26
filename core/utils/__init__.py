import os
import json
from datetime import datetime
from typing import Any

def read_file(path_file: str, mode="r", encoding="utf-8") -> str|bytes:
    if not path_exist(path_file):
        raise FileNotFoundError(f"The file at {path_file} does not exist.")
    
    if not (mode in ["r", "rb"]):
        mode = "r"

    content = None
    
    if mode == "rb":
        encoding = None  # no encoding for binary mode

    with open(path_file, mode, encoding=encoding) as file:
        content = file.read() 

    return content
    
def read_binary_file(path_file: str) -> bytes:
    return read_file(path_file, "rb")

def write_file(path_file: str, content: str, mode="w") -> None:
    if not (mode in ["w", "a", "wb", "ab"]):
        mode = "w"

    parent = os.path.dirname(path_file)
    if parent:
        os.makedirs(parent, exist_ok=True)

    with open(path_file, mode=mode) as file:
        file.write(content)

def join_paths(*paths: str) -> str:
    return os.path.join(*paths)

def path_exist(*paths: str):
    return os.path.exists(*paths)

file_exists = path_exist

def list_dir(path_dir:str):
    return os.listdir(path=path_dir) 

def create_dir(path_dir, parents=True, exist_ok=True):
    from pathlib import Path
    Path(path_dir).mkdir(parents, exist_ok)

def create_dir_if_not_exist(path_dir, parents=True, exist_ok=True, permissions=None):
    if path_exist(path_dir):
        return
    
    create_dir(path_dir, parents, exist_ok)
    
    if permissions:
        from core.utils.file_permissions import FilePermissions
        fp = FilePermissions(path_dir)
        fp.set_permissions(permissions)

def is_async_function(func):
    import asyncio
    return asyncio.iscoroutinefunction(func)

async def get_current_position():
    """
    Fetches the current GPS position of the user from an external API.
    """
    import httpx

    client = httpx.AsyncClient()
    # Example using a generic IP-based geolocation API since direct GPS isn't standard in backend models
    try:
        response = await client.get('https://ipapi.co/json/')
        response.raise_for_status()
        data = response.json()
        return {
            'latitude': data.get('latitude'),
            'longitude': data.get('longitude'),
            'city': data.get('city'),
            'country': data.get('country_name')
        }
    except httpx.HTTPError as e:
        print(f"Error fetching location: {e}")
        return None

def get_local_ip():
    import socket

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        local_ip = s.getsockname()[0]
    except Exception:
        local_ip = '127.0.0.1'
    finally:
        s.close()
    return local_ip

def get_cpu_count():
    return os.cpu_count()

def get_memory_info():
    import psutil
    return psutil.virtual_memory()

def get_storage_info(path = "/"):
    import shutil
    return shutil.disk_usage(path)

def get_datetime():
    return datetime.now()

def is_docker(app=None) -> bool:
    if app and hasattr(app, "running_config") and isinstance(app.running_config, dict):
        if str(app.running_config.get("plateform", "")).strip().lower() == "docker":
            return True
    try:
        val = get_config("plateform")
        if str(val or "").strip().lower() == "docker":
            return True
    except Exception:
        pass
    if os.path.exists("/.dockerenv"):
        return True
    return False

def is_core_update_blocked(app=None) -> bool:
    """Retourne True si la mise à jour du Core in-place est bloquée (conteneur Docker sans dérogation de test)."""
    if os.environ.get("MELODI_ALLOW_DOCKER_CORE_UPDATE", "").strip() == "1":
        return False
    return is_docker(app)

def get_os_type(app=None) -> str:
    if is_docker(app):
        return "docker"
    import platform
    import sys
    sys_name = platform.system().lower()
    if sys_name == "windows" or os.name == "nt" or sys.platform == "win32":
        return "windows"
    elif sys_name == "darwin" or sys.platform == "darwin":
        return "mac"
    elif sys_name == "linux" or sys.platform.startswith("linux"):
        return "linux"
    return "linux" if os.name == "posix" else "unknown"

def get_restart_command(app=None) -> str:
    os_type = get_os_type(app)
    if os_type == "docker":
        return "docker compose restart melodi_app"
    elif os_type == "windows":
        return "python main.py"
    elif os_type == "mac":
        return "python3 main.py"
    else:
        return "python3 main.py"

def get_restart_instructions(app=None, target_mode="finish_install", lang="fr") -> dict:
    os_type = get_os_type(app)
    is_dk = is_docker(app)
    cmd = get_restart_command(app)

    is_en = str(lang or "").strip().lower().startswith("en")

    if target_mode == "normal":
        badge = "Activation ERP requise" if not is_en else "ERP Activation Required"
        title = "Installation terminée avec succès !" if not is_en else "Installation completed successfully!"
        btn_text = "Vérifier le redémarrage et accéder à l'accueil" if not is_en else "Check restart and access home"
        redirect_url = "/"
        if is_dk:
            subtitle = (
                "Toutes les tables ont été créées et votre administrateur est configuré. Veuillez redémarrer le conteneur Docker pour démarrer l'ERP."
                if not is_en else
                "All database tables and administrator account have been created. Please restart the Docker container to launch the ERP."
            )
            wait_text = f"En attente de l'exécution de '{cmd}'..." if not is_en else f"Waiting for '{cmd}' execution..."
        elif os_type == "windows":
            subtitle = (
                "Toutes les tables ont été créées et votre administrateur est configuré. Veuillez redémarrer le serveur MELODI sous Windows pour démarrer l'ERP."
                if not is_en else
                "All database tables and administrator account have been created. Please restart the MELODI server on Windows to launch the ERP."
            )
            wait_text = f"En attente du redémarrage du serveur ('{cmd}')..." if not is_en else f"Waiting for server restart ('{cmd}')..."
        elif os_type == "mac":
            subtitle = (
                "Toutes les tables ont été créées et votre administrateur est configuré. Veuillez redémarrer le serveur MELODI sous macOS pour démarrer l'ERP."
                if not is_en else
                "All database tables and administrator account have been created. Please restart the MELODI server on macOS to launch the ERP."
            )
            wait_text = f"En attente du redémarrage du serveur ('{cmd}')..." if not is_en else f"Waiting for server restart ('{cmd}')..."
        else:
            subtitle = (
                "Toutes les tables ont été créées et votre administrateur est configuré. Veuillez redémarrer le serveur MELODI sous Linux pour démarrer l'ERP."
                if not is_en else
                "All database tables and administrator account have been created. Please restart the MELODI server on Linux to launch the ERP."
            )
            wait_text = f"En attente du redémarrage du serveur ('{cmd}')..." if not is_en else f"Waiting for server restart ('{cmd}')..."
    else:
        badge = "Redémarrage Requis" if not is_en else "Restart Required"
        title = "Configuration enregistrée !" if not is_en else "Configuration saved!"
        btn_text = "Vérifier le redémarrage et finaliser" if not is_en else "Check restart and complete installation"
        redirect_url = "/install/finish"
        if is_dk:
            subtitle = (
                "Pour initialiser l'application avec vos paramètres, veuillez redémarrer le conteneur Docker."
                if not is_en else
                "To initialize the application with your settings, please restart the Docker container."
            )
            wait_text = f"En attente de l'exécution de '{cmd}'..." if not is_en else f"Waiting for '{cmd}' execution..."
        elif os_type == "windows":
            subtitle = (
                "Pour initialiser l'application avec vos paramètres, veuillez redémarrer le serveur MELODI sous Windows (ex: python main.py)."
                if not is_en else
                "To initialize the application with your settings, please restart the MELODI server on Windows (python main.py)."
            )
            wait_text = f"En attente du redémarrage du serveur ('{cmd}')..." if not is_en else f"Waiting for server restart ('{cmd}')..."
        elif os_type == "mac":
            subtitle = (
                "Pour initialiser l'application avec vos paramètres, veuillez redémarrer le serveur MELODI sous macOS (ex: python3 main.py)."
                if not is_en else
                "To initialize the application with your settings, please restart the MELODI server on macOS (python3 main.py)."
            )
            wait_text = f"En attente du redémarrage du serveur ('{cmd}')..." if not is_en else f"Waiting for server restart ('{cmd}')..."
        else:
            subtitle = (
                "Pour initialiser l'application avec vos paramètres, veuillez redémarrer le serveur MELODI sous Linux (ex: python3 main.py ou ./start.sh)."
                if not is_en else
                "To initialize the application with your settings, please restart the MELODI server on Linux (python3 main.py or ./start.sh)."
            )
            wait_text = f"En attente du redémarrage du serveur ('{cmd}')..." if not is_en else f"Waiting for server restart ('{cmd}')..."

    return {
        "os_type": os_type,
        "is_docker": is_dk,
        "command": cmd,
        "target_mode": target_mode,
        "redirect_url": redirect_url,
        "badge": badge,
        "title": title,
        "subtitle": subtitle,
        "button_text": btn_text,
        "wait_text": wait_text,
    }

def save_config(param_name, param_value, prefix="core"):
    from core.config import PATH_DIR_CONFIG

    os.makedirs(PATH_DIR_CONFIG, exist_ok=True)
    with open(join_paths(PATH_DIR_CONFIG, f"{prefix}_{param_name}.config"), "w") as f:
        f.write(str(param_value))

def get_config(param_name, prefix="core", default=None):
    from core.config import PATH_DIR_CONFIG

    path_file = join_paths(PATH_DIR_CONFIG, f"{prefix}_{param_name}.config")
    if path_exist(path_file):
        return read_file(path_file)
    return default

def delete_config(param_name, prefix="core") -> bool:
    from core.config import PATH_DIR_CONFIG

    path_file = join_paths(PATH_DIR_CONFIG, f"{prefix}_{param_name}.config")
    if path_exist(path_file):
        try:
            os.remove(path_file)
            return True
        except Exception:
            return False
    return False

def config_exists(param_name, prefix="core") -> bool:
    from core.config import PATH_DIR_CONFIG

    path_file = join_paths(PATH_DIR_CONFIG, f"{prefix}_{param_name}.config")
    return path_exist(path_file)

def _resolve_setting_repo(app=None):
    """Résout et instancie SettingRepository en toute sécurité."""
    try:
        from base.repositories.setting_repository import SettingRepository
    except ImportError:
        return None

    if app is not None:
        try:
            return SettingRepository(app)
        except Exception:
            pass

    # Tenter depuis le contexte Quart current_app
    try:
        from quart import current_app
        if current_app:
            target_app = getattr(current_app, "application", None) or getattr(current_app, "app", None) or current_app
            return SettingRepository(target_app)
    except Exception:
        pass

    # Tenter depuis le singleton Application
    try:
        from core.application import Application
        app_inst = Application.get_instance()
        if app_inst:
            return SettingRepository(app_inst)
    except Exception:
        pass

    try:
        return SettingRepository()
    except Exception:
        return None

def _build_db_config_key(param_name: str, prefix: str | None = None) -> tuple[str, bool]:
    """
    Construit la clé SQL en fonction du préfixe éventuel.
    Retourne (clé, has_prefix).
    """
    param_clean = str(param_name).strip()
    if not prefix:
        return param_clean, False

    prefix_clean = str(prefix).strip().rstrip("_")
    if not prefix_clean:
        return param_clean, False

    if param_clean.startswith(f"{prefix_clean}_"):
        return param_clean, True
    return f"{prefix_clean}_{param_clean}", True

async def save_config_db(param_name: str, param_value: Any, prefix: str | None = None, app: Any = None, session: Any = None) -> None:
    """
    Sauvegarde une configuration dans la table des paramètres de base de la base de données.
    - Si prefix est fourni (ex: 'core', 'melodi_crm'), la clé enregistrée sera '{prefix}_{param_name}'.
    - Si param_value est un dict ou une liste, il est automatiquement sérialisé en JSON.
    - Supporte une session transactionnelle SQLAlchemy existante via session=...
    """
    repo = _resolve_setting_repo(app)
    if not repo:
        raise RuntimeError("Impossible de résoudre la connexion à la base de données pour save_config_db.")

    key, _ = _build_db_config_key(param_name, prefix)

    if isinstance(param_value, (dict, list)):
        val_str = json.dumps(param_value)
    elif param_value is None:
        val_str = None
    else:
        val_str = str(param_value)

    await repo.set_setting(key, val_str, session=session)

async def get_config_db(param_name: str, prefix: str | None = None, default: Any = None, app: Any = None, session: Any = None, auto_json: bool = False) -> Any:
    """
    Récupère une configuration depuis la table des paramètres de base de la base de données.
    - Si prefix est fourni, recherche d'abord '{prefix}_{param_name}', puis retombe sur '{param_name}' si non trouvé.
    - Si auto_json=True, tente de désérialiser la valeur au format JSON.
    - Retourne default si la configuration n'existe pas ou si la base de données n'est pas accessible.
    """
    repo = _resolve_setting_repo(app)
    if not repo:
        return default

    key, has_prefix = _build_db_config_key(param_name, prefix)
    val = await repo.get_setting(key, default=None, session=session)

    # Repli sans préfixe si clé non trouvée avec préfixe
    if val is None and has_prefix:
        val = await repo.get_setting(str(param_name).strip(), default=None, session=session)

    if val is None:
        return default

    if auto_json and isinstance(val, str):
        try:
            return json.loads(val)
        except Exception:
            return val

    return val

async def delete_config_db(param_name: str, prefix: str | None = None, app: Any = None, session: Any = None) -> bool:
    """
    Supprime une configuration de la base de données. Retourne True si supprimée, False sinon.
    """
    repo = _resolve_setting_repo(app)
    if not repo:
        return False

    key, has_prefix = _build_db_config_key(param_name, prefix)
    deleted = await repo.delete_setting(key, session=session)
    if not deleted and has_prefix:
        deleted = await repo.delete_setting(str(param_name).strip(), session=session)
    return deleted

async def config_exists_db(param_name: str, prefix: str | None = None, app: Any = None, session: Any = None) -> bool:
    """
    Vérifie si une configuration existe dans la base de données.
    """
    repo = _resolve_setting_repo(app)
    if not repo:
        return False

    key, has_prefix = _build_db_config_key(param_name, prefix)
    exists = await repo.has_setting(key, session=session)
    if not exists and has_prefix:
        exists = await repo.has_setting(str(param_name).strip(), session=session)
    return exists


def get_port():
    val = get_config("port")
    if val:
        try:
            return int(str(val).strip())
        except ValueError:
            pass
    return 8000

def get_service_name():
    val = get_config("service_name")
    return str(val).strip() if val else "melodi"

def get_env_state():
    val = get_config("env")
    return str(val).strip() if val else "dev"

from .timer_manager import TimerManager   
from .middleware_manager import MiddlewareManager 
from .translation import Translation 
from .run_sync import run_sync
from .calculateSHA256 import calculateSHA256
from .hook_manager import HookManager
from .background_task import run_background
from .web_site_manager import WebSiteManager
from .auth_manager import AuthManager
from .permissions import check_user_permission
from .geo import load_countries, get_country, load_timezones, get_timezones_by_country, load_currencies, get_currency, load_languages, get_language
from .url import _url, UrlRegistry, url_registry, register_scope

__all__ = [
    "read_file",
    "read_binary_file",
    "write_file",
    "save_config",
    "get_config",
    "delete_config",
    "config_exists",
    "save_config_db",
    "get_config_db",
    "delete_config_db",
    "config_exists_db",
    "join_paths",
    "path_exist",
    "file_exists",
    "list_dir",
    "create_dir",
    "create_dir_if_not_exist",
    "get_current_position",
    "get_local_ip",
    "get_cpu_count",
    "get_memory_info",
    "get_storage_info",
    "get_datetime",
    "get_os_type",
    "is_docker",
    "is_core_update_blocked",
    "get_restart_command",
    "get_restart_instructions",
    "get_port",
    "get_service_name",
    "TimerManager",
    "HookManager",
    "MiddlewareManager",
    "Translation",
    "Middleware",
    "run_sync",
    "calculateSHA256",
    "run_background",
    "WebSiteManager",
    "AuthManager",
    "check_user_permission",
    "load_countries",
    "get_country",
    "load_timezones",
    "get_timezones_by_country",
    "load_currencies",
    "get_currency",
    "load_languages",
    "get_language",
    "_url",
    "UrlRegistry",
    "url_registry",
    "register_scope"
]
