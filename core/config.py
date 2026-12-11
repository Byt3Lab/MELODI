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
    PATH_DIR_BASE = PATH_DIR_RACINE
    PATH_DIR_VENDOR = join_paths(PATH_DIR_RACINE, "vendor")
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
    SERVER_MODE = "central"  # "central" ou "local"
    DEPLOYMENT_PROFILE = "basic"  # "basic", "basic_plus", "advanced", "ultimate"
    DEPLOYMENT_PROFILE_SOURCE = "default"  # "env", "hosting", "db", "file", "default"
    RESTART_SYNC_MODE = "local"  # "local", "redis_pubsub", "supervisor", "cluster"
    HOSTING_POLICY = None
    SECRET_KEY_FROM_ENV = False
    JWT_SECRET_KEY_FROM_ENV = False
    CENTRAL_SERVER_URL = ""
    LOCAL_API_KEY = ""
    LOCAL_JWT_TOKEN = ""
    LOCAL_NODE_ID = ""
    LOCAL_NODE_NAME = ""

    def load_app_version(self):
        infos_path = join_paths(self.PATH_DIR_BASE_MODULE, "infos.json")
        if path_exist(infos_path):
            try:
                data = json.loads(read_file(path_file=infos_path))
                if isinstance(data, dict) and "version" in data:
                    self.APP_VERSION = data["version"]
            except Exception:
                pass

    def load_server_mode(self):
        val = os.environ.get("MELODI_SERVER_MODE") or get_config("server_mode")
        if val is not None and str(val).strip():
            self.SERVER_MODE = str(val).strip().lower()
        else:
            self.SERVER_MODE = "central"

    def load_hosting_policy(self):
        from core.deployment.hosting import HostingPolicyManager
        self.HOSTING_POLICY = HostingPolicyManager.load(self.PATH_DIR_RACINE)

    def load_deployment_profile(self):
        from core.deployment.profiles import normalize_profile, normalize_restart_sync_mode

        hosting_policy = getattr(self, "HOSTING_POLICY", None)
        hosting_profile = (
            hosting_policy.enforce.get("deployment_profile")
            if (hosting_policy is not None and getattr(hosting_policy, "enabled", False))
            else None
        )
        hosting_restart_sync = (
            hosting_policy.enforce.get("restart_sync_mode")
            if (hosting_policy is not None and getattr(hosting_policy, "enabled", False))
            else None
        )

        env_val = os.environ.get("MELODI_DEPLOYMENT_PROFILE")
        if env_val is not None and str(env_val).strip():
            self.DEPLOYMENT_PROFILE = normalize_profile(env_val).value
            self.DEPLOYMENT_PROFILE_SOURCE = "env"
        elif hosting_profile:
            self.DEPLOYMENT_PROFILE = normalize_profile(hosting_profile).value
            self.DEPLOYMENT_PROFILE_SOURCE = "hosting"
        else:
            file_val = get_config("deployment_profile")
            if file_val is not None and str(file_val).strip():
                self.DEPLOYMENT_PROFILE = normalize_profile(file_val).value
                self.DEPLOYMENT_PROFILE_SOURCE = "file"
            else:
                self.DEPLOYMENT_PROFILE = "basic"
                self.DEPLOYMENT_PROFILE_SOURCE = "default"

        sync_env = os.environ.get("MELODI_RESTART_SYNC_MODE") or hosting_restart_sync or get_config("restart_sync_mode")
        self.RESTART_SYNC_MODE = normalize_restart_sync_mode(
            sync_env, normalize_profile(self.DEPLOYMENT_PROFILE)
        ).value

    def is_immutable_deployment(self) -> bool:
        return getattr(self, "DEPLOYMENT_PROFILE", "basic") == "ultimate"

    def load_local_server_config(self):
        self.CENTRAL_SERVER_URL = str(get_config("central_server_url") or "").strip().rstrip("/")
        self.LOCAL_API_KEY = str(get_config("local_api_key") or "").strip()
        self.LOCAL_JWT_TOKEN = str(get_config("local_jwt_token") or "").strip()
        self.LOCAL_NODE_ID = str(get_config("local_node_id") or "").strip()
        self.LOCAL_NODE_NAME = str(get_config("local_node_name") or "").strip()

    def load_env(self):
        val = os.environ.get("MELODI_ENV") or get_config("env")
        if val is not None and str(val).strip():
            self.ENV = str(val).strip()
        else:
            self.ENV = "dev"

    def load_port(self):
        val = os.environ.get("MELODI_PORT") or get_config("port")
        if val is not None and str(val).strip():
            try:
                self.PORT = int(str(val).strip())
                return
            except ValueError:
                pass
        self.PORT = 3000

    def load_task_backend(self):
        val = get_config("task_backend")
        if val is not None and str(val).strip():
            self.TASK_BACKEND = str(val).strip()
            return
        self.TASK_BACKEND = os.environ.get("TASK_BACKEND", "internal").strip()

    def __init__(self):
        self.load_hosting_policy()
        self.load_deployment_profile()
        self.ensure_storage_directories()
        self.ensure_config_directories()
        self.ensure_modules_directories()
        self.load_server_mode()
        self.load_local_server_config()
        self.load_app_version()
        self.load_db_config()
        self.load_secret_key()
        self.load_jwt_secret_key()
        self.load_prefix_table()
        self.load_env()
        self.load_port()
        self.load_currency()
        self.load_lang()
        self.load_time_zone()
        self.load_infos_org()
        self.load_task_backend()
        self.REQUIREMENTS_HASH = self.compute_requirements_hash()

    def compute_requirements_hash(self) -> str:
        try:
            req_path = join_paths(self.PATH_DIR_RACINE, "requirements.txt")
            if path_exist(req_path):
                import hashlib
                sha256 = hashlib.sha256()
                with open(req_path, 'rb') as f:
                    for chunk in iter(lambda: f.read(8192), b''):
                        sha256.update(chunk)
                return sha256.hexdigest().strip()
        except Exception as e:
            print(f"[Melodi] Warning: Could not compute requirements_hash: {e}")
        return ""

    def load_prefix_table(self):
        val = get_config("prefix_table")
        if val is not None and str(val).strip():
            self.PREFIX_TABLE = str(val).strip().lower()
            return
        self.PREFIX_TABLE = "ml_"
        save_config("prefix_table", self.PREFIX_TABLE)

    def load_currency(self):
        val = get_config("currency")
        if val is not None and str(val).strip():
            self.CURRENCY = str(val).strip()
            return
        self.CURRENCY = "XAF"

    def load_lang(self):
        val = get_config("lang")
        if val is not None and str(val).strip():
            self.LANG = str(val).strip()
            return
        self.LANG = "fr"

    def load_time_zone(self):
        val = get_config("time_zone")
        if val is not None and str(val).strip():
            self.TIME_ZONE = str(val).strip()
            return
        self.TIME_ZONE = "UTC"

    def load_secret_key(self):
        env_val = os.environ.get("MELODI_SECRET_KEY")
        if env_val is not None and str(env_val).strip():
            self.secret_key = str(env_val).strip()
            self.SECRET_KEY_FROM_ENV = True
            return
        self.SECRET_KEY_FROM_ENV = False
        val = get_config("secret_key")
        if val is not None and str(val).strip():
            self.secret_key = str(val).strip()
            return
        self.secret_key = os.urandom(24).hex()
        if self.DEPLOYMENT_PROFILE not in ("advanced", "ultimate"):
            save_config("secret_key", self.secret_key)

    def load_jwt_secret_key(self):
        env_val = os.environ.get("MELODI_JWT_SECRET_KEY")
        if env_val is not None and str(env_val).strip():
            self.jwt_secret_key = str(env_val).strip()
            self.JWT_SECRET_KEY_FROM_ENV = True
            return
        self.JWT_SECRET_KEY_FROM_ENV = False
        val = get_config("jwt_secret_key")
        if val is not None and str(val).strip():
            self.jwt_secret_key = str(val).strip()
            return
        self.jwt_secret_key = os.urandom(24).hex()
        if self.DEPLOYMENT_PROFILE not in ("advanced", "ultimate"):
            save_config("jwt_secret_key", self.jwt_secret_key)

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
        self.infos_org = {}

    def is_installed(self):
        val = get_config("install")
        return bool(val and str(val).strip() == "finish")

    def is_finish_install(self):
        val = get_config("install")
        return bool(val and str(val).strip() == "finish_install")

    def is_installing(self):
        val = get_config("install")
        return bool(val and str(val).strip() in ("installing", "finish_install"))

    def save_infos_org(self, data):
        from core.utils import save_config_db, run_background
        self.infos_org = data
        try:
            run_background(save_config_db("infos_org", data))
        except Exception:
            pass

    def get_db_url(self):
        # En mode serveur local ou si le provider configuré est sqlite
        if getattr(self, "SERVER_MODE", "central") == "local" or getattr(self, "DB_PROVIDER", "") == "sqlite":
            db_path = join_paths(self.PATH_DIR_STORAGE, "melodi_local.db")
            return f"sqlite+aiosqlite:///{db_path}"

        provider = "postgresql"
        lib = "+asyncpg"
        return f"{provider}{lib}://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    def ensure_config_directories(self):
        create_dir_if_not_exist(self.PATH_DIR_CONFIG, permissions={"read":True,"write":True,"execute":True})

    def ensure_modules_directories(self):
        if self.is_immutable_deployment():
            return
        try:
            create_dir_if_not_exist(self.PATH_DIR_MODULES, permissions={"read":True,"write":True,"execute":True})
            path_init_py = join_paths(self.PATH_DIR_MODULES, "__init__.py")
            if not path_exist(path_init_py):
                write_file(path_file=path_init_py, content="")
        except OSError:
            # En mode hébergeur, modules/ peut être monté en lecture seule
            pass

    def ensure_storage_directories(self):  
        create_dir_if_not_exist(self.PATH_DIR_STORAGE, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_TEMP, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_UPLOADS, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_LOGS, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_CACHE, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_BACKUPS, permissions={"read":True,"write":True,"execute":True})
        create_dir_if_not_exist(self.PATH_DIR_STORAGE_APP_DATA, permissions={"read":True,"write":True,"execute":True})