import os
import json
from core.utils import create_dir_if_not_exist, path_exist, read_file, join_paths, write_file, get_config, save_config
from core import PATH_DIR_RACINE, PATH_DIR_CONFIG, PATH_DIR_CORE, PATH_DIR_BASE_MODULE, PATH_DIR_MODULES

# from doteenv import load_dotenv

# load_dotenv()

def _get_base_app_version():
    try:
        infos_path = join_paths(PATH_DIR_BASE_MODULE, "infos.json")
        if path_exist(infos_path):
            data = json.loads(read_file(path_file=infos_path))
            if isinstance(data, dict) and "version" in data:
                return data["version"]
    except Exception:
        pass
    return "0.1.0"

class Config:
    APP_VERSION = _get_base_app_version()
    PATH_DIR_RACINE = PATH_DIR_RACINE
    PATH_DIR_CONFIG = PATH_DIR_CONFIG
    PATH_DIR_CORE = PATH_DIR_CORE
    PATH_DIR_BASE_MODULE = PATH_DIR_BASE_MODULE
    PATH_DIR_MODULES = PATH_DIR_MODULES
    PATH_DIR_STORAGE = join_paths(PATH_DIR_RACINE, "storage")
    PATH_DIR_STORAGE_TEMP = join_paths(PATH_DIR_STORAGE, "temp")
    PATH_DIR_STORAGE_UPLOADS = join_paths(PATH_DIR_STORAGE, "uploads")
    PATH_DIR_STORAGE_LOGS = join_paths(PATH_DIR_STORAGE, "logs")
    PATH_DIR_STORAGE_CACHE = join_paths(PATH_DIR_STORAGE, "cache")
    PATH_DIR_STORAGE_BACKUPS = join_paths(PATH_DIR_STORAGE, "backups")
    PATH_DIR_STORAGE_APP_DATA = join_paths(PATH_DIR_STORAGE, "appData")
    TYPE_STORAGE = "local"
    TASK_BACKEND = "internal"
    TASKIQ_BROKER_URL = ""
    TASKIQ_RESULT_BACKEND = ""
    CELERY_BROKER_URL = ""
    CELERY_RESULT_BACKEND = ""
    CUSTOM_TASK_MODULE = ""
    PREFIX_TABLE = "ml_"
    CURRENCY = "XAF"
    TIME_ZONE = "UTC"
    LANG = "fr"
    allow_request = True
    path_template_404_not_found: str = ""
    infos_org = {}
    secret_key = "default_secret_key"
    jwt_secret_key = "default_secret_key"
    PORT = 5000
    ENV = "dev"

    def load_app_version(self):
        infos_path = join_paths(self.PATH_DIR_BASE_MODULE, "infos.json")
        if path_exist(infos_path):
            try:
                data = json.loads(read_file(path_file=infos_path))
                if isinstance(data, dict) and "version" in data:
                    self.APP_VERSION = data["version"]
            except Exception:
                pass

    def load_env(self):
        val = get_config("env")
        if val is not None:
            self.ENV = str(val).strip()
            return
        path = join_paths(self.PATH_DIR_CONFIG, "env.txt")
        if path_exist(path):
            self.ENV = read_file(path_file=path).strip()

    def load_port(self):
        val = get_config("port")
        if val is not None and str(val).strip():
            try:
                self.PORT = int(str(val).strip())
                return
            except ValueError:
                pass
        path = join_paths(self.PATH_DIR_CONFIG, "port.txt")
        if path_exist(path):
            self.PORT = int(read_file(path_file=path).strip())
        else:
            self.PORT = 5000
            save_config("port", str(self.PORT))
            write_file(path_file=path, content=str(self.PORT))

    def load_task_backend(self):
        val = get_config("task_backend")
        if val is not None and str(val).strip():
            self.TASK_BACKEND = str(val).strip()
            return
        path = join_paths(self.PATH_DIR_CONFIG, "task_backend.txt")
        if path_exist(path):
            self.TASK_BACKEND = read_file(path_file=path).strip()
        else:
            self.TASK_BACKEND = os.environ.get("TASK_BACKEND", "internal").strip()
            save_config("task_backend", self.TASK_BACKEND)
            write_file(path_file=path, content=self.TASK_BACKEND)

    def __init__(self):
        self.ensure_storage_directories()
        self.ensure_config_directories()
        self.ensure_modules_directories()
        self.load_app_version()
        self.load_db_config()  
        self.load_time_zone()
        self.load_infos_org()
        self.load_secret_key()
        self.load_jwt_secret_key()
        self.load_prefix_table()
        self.load_currency()
        self.load_lang()
        self.load_time_zone()
        self.load_port()
        self.load_task_backend()
        self.generate_requirements_hash()

    def generate_requirements_hash(self):
        try:
            req_path = join_paths(self.PATH_DIR_RACINE, "requirements.txt")
            if path_exist(req_path):
                import hashlib
                sha256 = hashlib.sha256()
                with open(req_path, 'rb') as f:
                    for chunk in iter(lambda: f.read(8192), b''):
                        sha256.update(chunk)
                current_hash = sha256.hexdigest().strip()
                save_config("requirements_hash", current_hash)
                hash_file = join_paths(self.PATH_DIR_CONFIG, "requirements.hash")
                write_file(path_file=hash_file, content=current_hash)
        except Exception as e:
            print(f"[Melodi] Warning: Could not generate requirements.hash: {e}")

    def load_prefix_table(self):
        val = get_config("prefix_table")
        if val is not None and str(val).strip():
            self.PREFIX_TABLE = str(val).strip().lower()
            return
        path = join_paths(self.PATH_DIR_CONFIG, "prefix_table.txt")
        if path_exist(path):
            self.PREFIX_TABLE = read_file(path_file=path).strip().lower()
        else:
            self.PREFIX_TABLE = "ml_"
            save_config("prefix_table", self.PREFIX_TABLE)
            write_file(path_file=path, content=self.PREFIX_TABLE)

    def load_currency(self):
        val = get_config("currency")
        if val is not None and str(val).strip():
            self.CURRENCY = str(val).strip()
            return
        path = join_paths(self.PATH_DIR_CONFIG, "currency.txt")
        if path_exist(path):
            self.CURRENCY = read_file(path_file=path).strip()
        else:
            self.CURRENCY = "XAF"
            save_config("currency", self.CURRENCY)
            write_file(path_file=path, content=self.CURRENCY)

    def load_lang(self):
        val = get_config("lang")
        if val is not None and str(val).strip():
            self.LANG = str(val).strip()
            return
        path = join_paths(self.PATH_DIR_CONFIG, "lang.txt")
        if path_exist(path):
            self.LANG = read_file(path_file=path).strip()
        else:
            self.LANG = "fr"
            save_config("lang", self.LANG)
            write_file(path_file=path, content=self.LANG)

    def load_time_zone(self):
        val = get_config("time_zone")
        if val is not None and str(val).strip():
            self.TIME_ZONE = str(val).strip()
            return
        path = join_paths(self.PATH_DIR_CONFIG, "time_zone.txt")
        if path_exist(path):
            self.TIME_ZONE = read_file(path_file=path).strip()
        else:
            self.TIME_ZONE = "UTC"
            save_config("time_zone", self.TIME_ZONE)
            write_file(path_file=path, content=self.TIME_ZONE)

    def load_secret_key(self):
        val = get_config("secret_key")
        if val is not None and str(val).strip():
            self.secret_key = str(val).strip()
            return
        path = join_paths(self.PATH_DIR_CONFIG, "secret_key.txt")
        if path_exist(path):
            self.secret_key = read_file(path_file=path).strip()
        else:
            self.secret_key = os.urandom(24).hex()
            save_config("secret_key", self.secret_key)
            write_file(path_file=path, content=self.secret_key)

    def load_jwt_secret_key(self):
        val = get_config("jwt_secret_key")
        if val is not None and str(val).strip():
            self.jwt_secret_key = str(val).strip()
            return
        path = join_paths(self.PATH_DIR_CONFIG, "jwt_secret_key.txt")
        if path_exist(path):
            self.jwt_secret_key = read_file(path_file=path).strip()
        else:
            self.jwt_secret_key = os.urandom(24).hex()
            save_config("jwt_secret_key", self.jwt_secret_key)
            write_file(path_file=path, content=self.jwt_secret_key)

    def set_db_config(self, config:dict):
        self.db_config = config
        self.DB_PROVIDER = config.get("db_provider") or self.DB_PROVIDER
        self.DB_USER = config.get("db_user") or self.DB_USER
        self.DB_PASSWORD = config.get("db_password") or self.DB_PASSWORD
        self.DB_HOST = config.get("db_host") or self.DB_HOST
        self.DB_PORT = config.get("db_port") or self.DB_PORT
        self.DB_NAME = config.get("db_name") or self.DB_NAME

    def load_db_config(self):
        self.db_config = {}
        val = get_config("db_conf")
        if val:
            try:
                self.db_config = json.loads(val)
            except Exception:
                self.db_config = {}
        if not self.db_config:
            path = join_paths(self.PATH_DIR_CONFIG, "db_conf.json")
            if path_exist(path):
                try:
                    self.db_config = json.loads(read_file(path_file=path))
                except Exception:
                    self.db_config = {}
        
        self.DB_PROVIDER = self.db_config.get("db_provider") or "postgresql"
        self.DB_USER = self.db_config.get("db_user") or "postgres"
        self.DB_PASSWORD = self.db_config.get("db_password") or "password"
        self.DB_HOST = self.db_config.get("db_host") or "localhost"
        self.DB_PORT = self.db_config.get("db_port") or "5432"
        self.DB_NAME = self.db_config.get("db_name") or "melodi_db"
    
    def load_infos_org(self):
        val = get_config("infos_org")
        if val:
            try:
                self.infos_org = json.loads(val)
                return
            except Exception:
                pass
        path = join_paths(self.PATH_DIR_CONFIG, "infos_org.json")
        if not path_exist(path):
            return
        try:
            self.infos_org = json.loads(read_file(path_file=path))
        except Exception:
            self.infos_org = {}

    def is_installed(self):
        val = get_config("install")
        if val and str(val).strip() == "finish":
            return True
        path = join_paths(self.PATH_DIR_CONFIG, "install.lock")
        if path_exist(path):
            content = read_file(path_file=path)
            if content.strip() == "finish":
                return True
        return False

    def is_installing(self):
        val = get_config("install")
        if val and str(val).strip() == "installing":
            return True
        path = join_paths(self.PATH_DIR_CONFIG, "install.lock")
        if path_exist(path):
            content = read_file(path_file=path)
            if content.strip() == "installing":
                return True
        return False

    def save_infos_org(self, data):
        content = json.dumps(data, indent=4)
        save_config("infos_org", content)
        path = join_paths(self.PATH_DIR_CONFIG, "infos_org.json")
        with open(path, "w") as f:
            f.write(content)
        self.infos_org = data

    def get_db_url(self):
        # Seul PostgreSQL est supporté
        provider = "postgresql"
        lib = "+asyncpg"

        return f"{provider}{lib}://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    def ensure_config_directories(self):
        create_dir_if_not_exist(self.PATH_DIR_CONFIG, permissions={"read":True,"write":True,"execute":True})
        path_init_py = join_paths(self.PATH_DIR_CONFIG, "__init__.py")
        write_file(path_file=path_init_py, content="")

    def ensure_modules_directories(self):
        create_dir_if_not_exist(self.PATH_DIR_MODULES, permissions={"read":True,"write":True,"execute":True})
        path_init_py = join_paths(self.PATH_DIR_MODULES, "__init__.py")
        write_file(path_file=path_init_py, content="")

    def ensure_storage_directories(self):  
        create_dir_if_not_exist(self.PATH_DIR_STORAGE, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_TEMP, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_UPLOADS, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_LOGS, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_CACHE, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_BACKUPS, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_APP_DATA, permissions={"read":True,"write":True,"execute":True})