import os
from datetime import datetime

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

def get_os_type():
    if os.name == "nt":
        return "windows"
    elif os.name == "posix":
        return "linux"
    else:
        return "unknown"

def get_port():
    from core.config import PATH_DIR_CONFIG
    path_file = join_paths(PATH_DIR_CONFIG, "port.txt")
    if path_exist(path_file):
        return int(read_file(path_file))
    return 8000

def get_service_name():
    from core.config import PATH_DIR_CONFIG
    path_file = join_paths(PATH_DIR_CONFIG, "service_name.txt")
    if path_exist(path_file):
        return read_file(path_file)
    return "melodi"

def get_env_state():
    from core.config import PATH_DIR_CONFIG
    path_file = join_paths(PATH_DIR_CONFIG, "env.txt")
    if path_exist(path_file):
        return read_file(path_file)
    return "dev"

from .timer_manager import TimerManager   
from .middleware_manager import MiddlewareManager 
from .translation import Translation 
from .run_sync import run_sync
from .calculateSHA256 import calculateSHA256
from .hook_manager import HookManager
from .background_task import run_background
from .web_site_manager import WebSiteManager
from .permissions import check_user_permission
from .geo import load_countries, get_country, load_timezones, get_timezones_by_country, load_currencies, get_currency, load_languages, get_language

__all__ = [
    "read_file",
    "read_binary_file",
    "write_file",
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
    "check_user_permission",
    "load_countries",
    "get_country",
    "load_timezones",
    "get_timezones_by_country",
    "load_currencies",
    "get_currency",
    "load_languages",
    "get_language"
]
