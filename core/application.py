import os
from typing import Any
from core.routing import Router, Dispatcher
from core.utils import TimerManager, HookManager, MiddlewareManager, path_exist, read_file, WebSiteManager, AuthManager
from core.component import Registry
from core.module import ModuleManager
from core.server import Server
from core.db import DataBase, VirtualFKRegistry
from core.config import Config
from core.file_management import Storage
from core.cache import Cache
from core.module.vendor_manager import CentralVendorManager
from core.db.migration import Migration
from core.prefix_table import PrefixTable
from core.page_builder import ComponentRegistry
from core.tasks import TaskManager
from core.entitlement import EntitlementManager

class Application:
    _instance = None

    def __init__(self):
        Application._instance = self
        self.running_config = None
        self.process_manager_config = None
        self.websocket_config = None
        self.server = Server()
        if hasattr(self.server, "app") and self.server.app is not None:
            self.server.app.application = self
        self.init()

    @classmethod
    def get_instance(cls):
        return cls._instance


    def init(self):
        import time
        import uuid
        from datetime import datetime

        raw_ts = os.environ.get("MELODI_BOOT_TS")
        try:
            self.boot_ts = int(raw_ts) if raw_ts else int(time.time() * 1000)
        except (ValueError, TypeError):
            self.boot_ts = int(time.time() * 1000)

        self.boot_id = os.environ.get("MELODI_BOOT_ID") or f"{self.boot_ts}-{uuid.uuid4().hex[:8]}"
        self.boot_time = datetime.now().isoformat()
        self.booted_mode = "unknown"
        self.supervision_mode: str = "standalone"
        self.supervision_owner: str | None = None
        self._local_config_version: str | None = None
        self._last_config_check: float = 0.0
        self._config_check_interval: float = 3.0
        self._soft_reload_lock = None
        self._restarting: bool = False
        self.config = Config()
        self.prefix_table = PrefixTable()
        self._init_components()

    def _init_components(self):
        try:
            self.db = DataBase(self)
            self.migration = Migration(self)
        except Exception as e:
            from core.utils.log import log
            log("Database connection error: " + str(e))
            print("Database connection error:", e)
            return
        
        self.admin_router = Router(id="admin")
        self.api_admin_router = Router(id="api_admin", type_router="api")
        self.api_router = Router(id="api", type_router="api")
        self.public_router = Router(id="public")

        self.website_manager = WebSiteManager(app=self)
        self.auth_manager = AuthManager(app=self)
        self.entitlement_manager = EntitlementManager(app=self)

        self.hook_manager = HookManager()
        self.virtual_fks = VirtualFKRegistry(self)
        self.timer_manager = TimerManager()
        self.module_manager = ModuleManager(app=self)
        self.middleware_manager = MiddlewareManager()
        self.vendor_manager = CentralVendorManager.get_instance(self.config.PATH_DIR_RACINE)
        self.vendor_manager.init_environment()
        from core.mail import MailService
        self.mail_service = MailService(app=self)
        self.email_manager = self.mail_service
        self.registry = Registry(app=self)
        self.storage = Storage(app=self)
        from core.error_tracking import ErrorTracker
        self.error_tracker = ErrorTracker(app=self)
        self.task_manager = TaskManager(active_backend_name=self.config.TASK_BACKEND, app=self)
        self.app_is_installed = self.config.is_installed()
        self.app_is_finish_install = self.config.is_finish_install()
        self.app_is_installing = self.config.is_installing()
        self.user_sudo_exist = False
        self.cache = Cache(app=self)
        from core.deployment import (
            DeploymentProfileManager,
            RestartCoordinator,
            bind_hosting_policy,
        )
        self.deployment_manager = DeploymentProfileManager()
        self.restart_coordinator = RestartCoordinator(self)
        self.deployment_report = None
        bind_hosting_policy(self, self.config.HOSTING_POLICY)
        self.list_404_pages = {}
        self.component_registry = ComponentRegistry()
        self.server.set_secret_key(self.config.secret_key)
        
        from core.utils import get_os_type, is_docker, get_restart_command
        self.default_global_template_context = {
            "app": self,
            "component_registry": self.component_registry,
            "registry": self.registry,
            "config": self.config,
            "boot_id": self.boot_id,
            "boot_ts": self.boot_ts,
            "booted_mode": getattr(self, "booted_mode", "unknown"),
            "supervision_mode": getattr(self, "supervision_mode", "standalone"),
            "hosting_policy": self.hosting_policy.to_public_dict() if getattr(self, "hosting_policy", None) else {"enabled": False},
            "os_type": get_os_type(self),
            "is_docker": is_docker(self),
            "restart_command": get_restart_command(self),
            "running_config": self.running_config or {},
        }

        self.server.before_serving(self.build)
        self.server.after_serving(self.cleanup)
        self.server.before_request()(self._check_config_version_before_request)

    async def cleanup(self):
        """Arrêt propre des tâches de fond, du coordinateur de restart et du pool de connexions DB."""
        import asyncio
        try:
            if getattr(self, "restart_coordinator", None) is not None:
                await self.restart_coordinator.stop()
        except Exception:
            pass

        try:
            event_mgr = getattr(getattr(self, "hook_manager", None), "event_listener", None)
            bg_tasks = getattr(event_mgr, "background_tasks", None)
            if bg_tasks:
                for task in list(bg_tasks):
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*list(bg_tasks), return_exceptions=True)
        except Exception:
            pass

        try:
            if getattr(self, "db", None) is not None and hasattr(self.db, "close_engine"):
                await self.db.close_engine()
        except Exception:
            pass

    async def bump_config_version(self) -> str:
        """Incrémente le compteur system_config_version en DB pour notifier les autres workers."""
        import time
        import uuid
        new_version = f"{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}"
        self._local_config_version = new_version
        try:
            await self.save_config_db("system_config_version", new_version)
        except Exception:
            pass
        return new_version

    async def soft_reload(self) -> dict[str, Any]:
        """Rechargement doux en mémoire (sans redémarrer le processus) :
        paramètres org, thème, backends (storage, mail, tasks) et cache RBAC.
        """
        import asyncio
        if self._soft_reload_lock is None:
            self._soft_reload_lock = asyncio.Lock()

        async with self._soft_reload_lock:
            await self.inject_org_settings()

            try:
                if getattr(self, "storage", None) is not None and hasattr(self.storage, "reload_backend"):
                    self.storage.reload_backend()
            except Exception:
                pass

            try:
                if getattr(self, "mail_service", None) is not None and hasattr(self.mail_service, "reload_providers"):
                    self.mail_service.reload_providers()
            except Exception:
                pass

            await self.init_rbac_cache(broadcast=False)

            try:
                db_ver = await self.get_config_db("system_config_version", default="0")
                self._local_config_version = str(db_ver) if db_ver is not None else "0"
            except Exception:
                pass

            return {
                "status": "reloaded",
                "config_version": self._local_config_version,
            }

    async def _check_config_version_before_request(self):
        """Vérifie périodiquement (throttle RAM) si system_config_version a changé en DB."""
        import time
        if getattr(self, "booted_mode", None) != "normal" or getattr(self, "_restarting", False):
            return
        try:
            from quart import request as quart_req
            path = getattr(quart_req, "path", "") or ""
        except Exception:
            path = ""

        if path.startswith(("/static/", "/melodijs/", "/api/base/ping", "/healthz", "/readyz")):
            return

        now = time.monotonic()
        if now - self._last_config_check < self._config_check_interval:
            return
        self._last_config_check = now

        try:
            db_version = await self.get_config_db("system_config_version", default="0")
            db_version_str = str(db_version) if db_version is not None else "0"
            if self._local_config_version is None:
                self._local_config_version = db_version_str
            elif db_version_str != str(self._local_config_version):
                await self.soft_reload()
        except Exception:
            pass

    def _get_restart_flag_path(self):
        from pathlib import Path
        base_dir = getattr(getattr(self, "config", None), "PATH_DIR_RACINE", os.getcwd())
        return Path(base_dir) / "storage" / ".restart_requested"

    def _is_hypercorn_worker(self) -> bool:
        try:
            import psutil
            ppid = os.getppid()
            if not ppid or ppid <= 1:
                return False
            parent = psutil.Process(ppid)
            cmdline = " ".join(parent.cmdline()).lower()
            name = (parent.name() or "").lower()
            return "hypercorn" in cmdline or "hypercorn" in name
        except Exception:
            return False

    def _perform_process_restart(self):
        import signal
        import sys
        if self._is_hypercorn_worker():
            try:
                import psutil
                psutil.Process(os.getppid()).terminate()
                return
            except Exception:
                pass

        if hasattr(signal, "SIGTERM") and not sys.platform.startswith("win"):
            try:
                os.kill(os.getpid(), signal.SIGTERM)
                return
            except Exception:
                pass

        os._exit(42)

    def schedule_restart(self, delay: float = 0.3, broadcast: bool = True) -> dict[str, Any]:
        """Planifie un redémarrage complet propre capté par le mini-superviseur (scripts/start.py)
        ou coordonné entre nœuds selon le profil de déploiement actif."""
        import asyncio

        from core.deployment.hosting import get_hosting_policy, is_hosting_locked, touch_restart_trigger_file

        profile = getattr(self.config, "DEPLOYMENT_PROFILE", "basic")
        restart_sync_mode = getattr(self.config, "RESTART_SYNC_MODE", "local")
        hosting_policy = get_hosting_policy(self)

        if is_hosting_locked(self, "restart"):
            return {
                "status": "hosting_locked",
                "profile": profile,
                "message": (
                    f"Le redémarrage est verrouillé par votre hébergeur ({hosting_policy.get_provider_name()}). "
                    f"{hosting_policy.get_provider_message()}"
                ),
                "boot_id": self.boot_id,
                "boot_ts": self.boot_ts,
            }

        trigger_file = hosting_policy.get_restart_trigger_file()
        if trigger_file:
            ok, detail = touch_restart_trigger_file(self.config.PATH_DIR_RACINE, trigger_file)
            return {
                "status": "trigger_file_touched" if ok else "error",
                "profile": profile,
                "trigger_file": detail,
                "message": (
                    f"Redémarrage demandé via le fichier déclencheur hébergeur ({detail})."
                    if ok
                    else f"Échec du déclenchement de redémarrage ({detail})."
                ),
                "boot_id": self.boot_id,
                "boot_ts": self.boot_ts,
            }

        if profile == "ultimate":
            return {
                "status": "orchestrator_managed",
                "profile": profile,
                "message": "En mode Ultime (Cluster), les redémarrages sont gérés par l'orchestrateur (rolling update).",
                "boot_id": self.boot_id,
                "boot_ts": self.boot_ts,
            }

        restart_flag = self._get_restart_flag_path()
        try:
            restart_flag.parent.mkdir(parents=True, exist_ok=True)
            restart_flag.write_text(str(self.boot_id), encoding="utf-8")
        except OSError:
            pass

        if self._restarting:
            return {
                "status": "restarting",
                "boot_id": self.boot_id,
                "boot_ts": self.boot_ts,
            }
        self._restarting = True

        async def _delayed_exit():
            if broadcast and profile == "advanced" and restart_sync_mode == "redis_pubsub":
                try:
                    await self.restart_coordinator.broadcast_restart(reason="schedule_restart", delay=delay)
                except Exception:
                    pass
            await asyncio.sleep(max(0.0, float(delay)))
            self._perform_process_restart()

        try:
            loop = asyncio.get_running_loop()
            loop.create_task(_delayed_exit())
        except RuntimeError:
            self._perform_process_restart()

        return {
            "status": "restarting",
            "profile": profile,
            "restart_sync_mode": restart_sync_mode,
            "boot_id": self.boot_id,
            "boot_ts": self.boot_ts,
        }

    def restart(self):
        return self.schedule_restart()

    def stop(self):
        return True

    def reload(self):
        return self.schedule_restart()
    
    async def inject_org_settings(self):
        logo_path = "/static/base/melodi.png"
        favicon_url = "/static/base/icon.png"
        org_name = "MELODI"
        org_theme = "melodi"
        try:
            base_module = self.module_manager.modules.get("base")
            from base.repositories.setting_repository import SettingRepository
            repo = SettingRepository(base_module or self)
            
            settings = await repo.get_all_settings()

            # Migration automatique ascendante des configurations fichiers vers la DB si absentes
            await self._migrate_file_configs_to_db(repo, settings)

            # Sync advanced settings to app.config
            pm_mode = settings.get("process_manager_mode") or settings.get("sidecar_mode")
            if pm_mode:
                self.config.PROCESS_MANAGER_MODE = pm_mode
                self.config.SIDECAR_MODE = pm_mode

            pm_enabled = settings.get("process_manager_enabled") or settings.get("sidecar_enabled")
            if pm_enabled:
                self.config.PROCESS_MANAGER_ENABLED = pm_enabled
                self.config.SIDECAR_ENABLED = pm_enabled

            custom_pm_module = settings.get("custom_process_manager_module") or settings.get("custom_sidecar_module")
            if custom_pm_module:
                self.config.CUSTOM_PROCESS_MANAGER_MODULE = custom_pm_module
                self.config.CUSTOM_SIDECAR_MODULE = custom_pm_module

            custom_pm_url = settings.get("custom_process_manager_url") or settings.get("custom_sidecar_url")
            if custom_pm_url:
                self.config.CUSTOM_PROCESS_MANAGER_URL = custom_pm_url
                self.config.CUSTOM_SIDECAR_URL = custom_pm_url

            if "websocket_mode" in settings:
                self.config.WEBSOCKET_MODE = settings["websocket_mode"]
            if "websocket_host" in settings:
                self.config.WEBSOCKET_HOST = settings["websocket_host"]
            if "websocket_port" in settings and settings["websocket_port"].isdigit():
                self.websocket_port = int(settings["websocket_port"])
                if hasattr(self, "running_config") and isinstance(self.running_config, dict):
                    self.running_config["websocket_port"] = int(settings["websocket_port"])
            if "custom_websocket_module" in settings:
                self.config.CUSTOM_WEBSOCKET_MODULE = settings["custom_websocket_module"]
            if "custom_websocket_url" in settings:
                self.config.CUSTOM_WEBSOCKET_URL = settings["custom_websocket_url"]
            if "mode_storage" in settings:
                self.config.TYPE_STORAGE = settings["mode_storage"]
            if "aws_access_key_id" in settings:
                self.config.AWS_ACCESS_KEY_ID = settings["aws_access_key_id"]
            if "aws_secret_access_key" in settings:
                self.config.AWS_SECRET_ACCESS_KEY = settings["aws_secret_access_key"]
            if "aws_bucket_name" in settings:
                self.config.AWS_BUCKET_NAME = settings["aws_bucket_name"]
            if "aws_region" in settings:
                self.config.AWS_REGION = settings["aws_region"]
            if "aws_endpoint_url" in settings:
                self.config.AWS_ENDPOINT_URL = settings["aws_endpoint_url"]
            if "gcs_bucket_name" in settings:
                self.config.GCS_BUCKET_NAME = settings["gcs_bucket_name"]
            if "gcs_credentials_path" in settings:
                self.config.GOOGLE_APPLICATION_CREDENTIALS = settings["gcs_credentials_path"]
            if "custom_storage_module" in settings:
                self.config.CUSTOM_STORAGE_MODULE = settings["custom_storage_module"]
            if "mode_cache" in settings or "active_cache_backend" in settings:
                self.config.MODE_CACHE = settings.get("active_cache_backend") or settings.get("mode_cache") or "local_memory"
            if "redis_host" in settings:
                self.config.REDIS_HOST = settings["redis_host"]
            if "redis_port" in settings:
                self.config.REDIS_PORT = settings["redis_port"]
            if "redis_password" in settings:
                self.config.REDIS_PASSWORD = settings["redis_password"]
            if "redis_db" in settings:
                self.config.REDIS_DB = settings["redis_db"]
            if "custom_cache_module" in settings:
                self.config.CUSTOM_CACHE_MODULE = settings["custom_cache_module"]

            # Synchroniser le profil de déploiement depuis la DB si non verrouillé par ENV ou Mode Hébergeur
            from core.deployment.profiles import normalize_profile, normalize_restart_sync_mode
            from core.deployment.hosting import get_hosting_policy as _get_hp
            _hp = _get_hp(self)
            _dp_source = getattr(self.config, "DEPLOYMENT_PROFILE_SOURCE", "default")
            if _dp_source not in ("env", "hosting") and not _hp.is_locked("deployment_profile") and "deployment_profile" in settings:
                self.config.DEPLOYMENT_PROFILE = normalize_profile(settings["deployment_profile"]).value
                self.config.DEPLOYMENT_PROFILE_SOURCE = "db"
            if (
                not (_hp.enabled and _hp.enforce.get("restart_sync_mode"))
                and not _hp.is_locked("deployment_profile")
                and "restart_sync_mode" in settings
            ):
                self.config.RESTART_SYNC_MODE = normalize_restart_sync_mode(
                    settings["restart_sync_mode"],
                    normalize_profile(self.config.DEPLOYMENT_PROFILE),
                ).value

            # Recharger effectivement le backend de cache configuré (corrige le blocage sur MemoryCache)
            self._reload_cache_backend()
            if "mode_email" in settings:
                self.config.EMAIL_MODE = settings["mode_email"]
            if "custom_email_module" in settings:
                self.config.CUSTOM_EMAIL_MODULE = settings["custom_email_module"]
            if "task_backend" in settings:
                self.config.TASK_BACKEND = settings["task_backend"]
            if "taskiq_broker_url" in settings:
                self.config.TASKIQ_BROKER_URL = settings.get("taskiq_broker_url", "")
            if "taskiq_result_backend" in settings:
                self.config.TASKIQ_RESULT_BACKEND = settings.get("taskiq_result_backend", "")
            if "custom_task_module" in settings:
                self.config.CUSTOM_TASK_MODULE = settings["custom_task_module"]

            self.task_manager.reload_backend(self.config.TASK_BACKEND)

            if settings.get("org_logo_url") or settings.get("org_logo_path"):
                logo_path = settings.get("org_logo_url") or settings.get("org_logo_path")
            
            if settings.get("org_favicon_url"):
                favicon_url = settings.get("org_favicon_url")
            elif settings.get("org_logo_url"):
                favicon_url = settings.get("org_logo_url")
            
            org_name = settings.get("org_name", "MELODI")

            org_theme = settings.get("org_theme", "melodi")
            if base_module:
                from base.services.theme_service import ThemeService
                theme_service = ThemeService(base_module)
                await theme_service.sync_with_theme_manager()

            # Synchroniser la devise, la langue, le fuseau horaire et le pays depuis la base de données
            cur = settings.get("currency") or settings.get("org_default_currency")
            if cur:
                self.config.CURRENCY = str(cur).strip().upper()

            lang = settings.get("lang") or settings.get("org_default_language")
            if lang:
                self.config.LANG = str(lang).strip().lower()

            tz = settings.get("time_zone") or settings.get("org_timezone")
            if tz:
                self.config.TIME_ZONE = str(tz).strip()

            country = settings.get("country") or settings.get("org_country")
            if country:
                self.config.COUNTRY = str(country).strip().upper()

            if "infos_org" in settings:
                import json
                try:
                    self.config.infos_org = json.loads(settings["infos_org"]) if isinstance(settings["infos_org"], str) else settings["infos_org"]
                except Exception:
                    pass

            if "site_active" in settings and hasattr(self, "website_manager") and self.website_manager:
                self.website_manager.site_active = str(settings["site_active"]).strip()
                if hasattr(self.website_manager, "update_public_router"):
                    self.website_manager.update_public_router()

            if hasattr(self, "auth_manager") and self.auth_manager:
                self.auth_manager.sync_active_states_from_settings(settings)
        except Exception:
            org_theme = "melodi"
            pass
        self.default_global_template_context.update(dict(org_name=org_name, org_logo_path=logo_path, org_favicon_url=favicon_url, org_theme=org_theme))
        self.default_global_template_context["running_config"] = getattr(self, "running_config", None) or {}

    async def _migrate_file_configs_to_db(self, repo, settings: dict):
        """
        Migre automatiquement les configurations fonctionnelles existantes
        du dossier config/ vers la table de configuration DB si absentes,
        puis supprime les fichiers .config devenus obsolètes.
        """
        from core.utils import get_config, delete_config, save_config_db
        migrated_any = False

        # 1. Devise
        val_cur = get_config("currency") or get_config("CURRENCY") or settings.get("org_default_currency") or settings.get("org_currency")
        if val_cur and str(val_cur).strip():
            cur = str(val_cur).strip().upper()
            if "currency" not in settings:
                await save_config_db("currency", cur, app=self)
                settings["currency"] = cur
                migrated_any = True
            if "org_default_currency" not in settings:
                await save_config_db("org_default_currency", cur, app=self)
                settings["org_default_currency"] = cur
                migrated_any = True
        delete_config("currency")
        delete_config("CURRENCY")

        # 2. Langue
        val_lang = get_config("lang") or settings.get("org_default_language") or "fr"
        if val_lang and str(val_lang).strip():
            lang = str(val_lang).strip().lower()
            if "lang" not in settings:
                await save_config_db("lang", lang, app=self)
                settings["lang"] = lang
                migrated_any = True
            if "org_default_language" not in settings:
                await save_config_db("org_default_language", lang, app=self)
                settings["org_default_language"] = lang
                migrated_any = True
        delete_config("lang")

        # 3. Fuseau horaire
        val_tz = get_config("time_zone") or settings.get("org_timezone") or settings.get("timezone") or "UTC"
        if val_tz and str(val_tz).strip():
            tz = str(val_tz).strip()
            if "time_zone" not in settings:
                await save_config_db("time_zone", tz, app=self)
                settings["time_zone"] = tz
                migrated_any = True
        delete_config("time_zone")

        # 4. Pays
        val_country = get_config("country") or settings.get("org_country") or "CM"
        if val_country and str(val_country).strip():
            country = str(val_country).strip().upper()
            if "country" not in settings:
                await save_config_db("country", country, app=self)
                settings["country"] = country
                migrated_any = True
        delete_config("country")

        # 5. Informations d'organisation
        val_org = get_config("infos_org")
        if val_org and str(val_org).strip():
            if "infos_org" not in settings:
                await save_config_db("infos_org", str(val_org).strip(), app=self)
                settings["infos_org"] = str(val_org).strip()
                migrated_any = True
        delete_config("infos_org")

        # 6. Site public actif
        val_site = get_config("site_active")
        if val_site and str(val_site).strip():
            site = str(val_site).strip()
            if "site_active" not in settings:
                await save_config_db("site_active", site, app=self)
                settings["site_active"] = site
                migrated_any = True
        delete_config("site_active")

        # 7. Backend de tâches
        val_tb = get_config("task_backend")
        if val_tb and str(val_tb).strip():
            backend = str(val_tb).strip()
            if "task_backend" not in settings and "active_task_backend" not in settings:
                await save_config_db("task_backend", backend, app=self)
                await save_config_db("active_task_backend", backend, app=self)
                settings["task_backend"] = backend
                settings["active_task_backend"] = backend
                migrated_any = True
        delete_config("task_backend")

        # 8. Modules actifs
        val_mod = get_config("modules_on")
        if val_mod and str(val_mod).strip():
            if "modules_on" not in settings:
                await save_config_db("modules_on", str(val_mod).strip(), app=self)
                settings["modules_on"] = str(val_mod).strip()
                migrated_any = True
        delete_config("modules_on")

        # 9. Filtres et extensions d'authentification
        for auth_key in ("auth_active_filters", "auth_disabled_filters", "auth_active_extensions", "auth_disabled_extensions"):
            val_auth = get_config(auth_key)
            if val_auth and str(val_auth).strip():
                if auth_key not in settings:
                    await save_config_db(auth_key, str(val_auth).strip(), app=self)
                    settings[auth_key] = str(val_auth).strip()
                    migrated_any = True
            delete_config(auth_key)

        # 10. Empreinte requirements_hash
        val_req = get_config("requirements_hash") or getattr(self.config, "REQUIREMENTS_HASH", "")
        if val_req and str(val_req).strip():
            if "requirements_hash" not in settings:
                await save_config_db("requirements_hash", str(val_req).strip(), app=self)
                settings["requirements_hash"] = str(val_req).strip()
                migrated_any = True
        delete_config("requirements_hash")

        # 11. Paramètres d'exécution serveur (env, host, port, plateform, service_name, num_workers)
        for srv_key in ("env", "host", "port", "plateform", "service_name", "num_workers"):
            val_srv = get_config(srv_key)
            if val_srv is not None and str(val_srv).strip():
                if srv_key not in settings:
                    await save_config_db(srv_key, str(val_srv).strip(), app=self)
                    settings[srv_key] = str(val_srv).strip()
                    migrated_any = True
            delete_config(srv_key)

        if migrated_any:
            print("[MELODI] Migration des configurations fichiers vers la base de données effectuée avec succès.")


    async def build(self): 
        self.app_is_installed = self.config.is_installed()
        self.app_is_finish_install = self.config.is_finish_install()
        self.app_is_installing = self.config.is_installing()

        # ÉTAT 2 : Mode Finalisation (après 1er redémarrage, core_install='finish_install')
        if self.app_is_finish_install:
            self.booted_mode = "finish_install"
            self.default_global_template_context["booted_mode"] = self.booted_mode
            await self.build_finish_install()
            return

        # ÉTAT 1 : Mode Installeur (application non installée)
        if not self.app_is_installed:
            self.booted_mode = "installer"
            self.default_global_template_context["booted_mode"] = self.booted_mode
            await self.build_installer()
            return
        
        # ÉTAT 3 : Mode Installé (core_install='finish')
        db_connected = await self.test_database_connexion()
        if not db_connected:
            self.booted_mode = "db_error"
            self.default_global_template_context["booted_mode"] = self.booted_mode
            await self.build_error_database_connexion()
            return
        
        self.user_sudo_exist = await self.verify_user_sudo_exist()
        
        if not self.user_sudo_exist:
            self.booted_mode = "installer"
            self.default_global_template_context["booted_mode"] = self.booted_mode
            self.app_is_installed = False
            await self.build_installer()
            return

        self.booted_mode = "normal"
        self.default_global_template_context["booted_mode"] = self.booted_mode

        self.user_sudo_exist = True

        from base.module import module as base_module

        base_module.init(app=self, dirname="base")
        self.module_manager.add_module(base_module, "base")
        
        await base_module.load()

        # Migrer les fichiers .config restants et synchroniser les paramètres DB avant le chargement des modules
        await self.inject_org_settings()

        # Synchroniser les permissions et les catégories du module de base
        if self.hook_manager and hasattr(self.hook_manager, "action"):
            await self.hook_manager.action.execute(
                "base",
                "sync_permissions",
                {"module": "base", "permissions": getattr(base_module, "permissions", [])}
            )
        elif hasattr(base_module, "sync_permissions"):
            await base_module.sync_permissions()
        if hasattr(base_module, "sync_contact_categories"):
            await base_module.sync_contact_categories()
        if hasattr(base_module, "sync_branch_categories"):
            await base_module.sync_branch_categories()
        
        await self.module_manager.load_modules()

        base_module._run()

        self.module_manager.run_modules()
        
        # Initialiser le cache des rôles et permissions
        await self.init_rbac_cache(broadcast=False)

        # Valider la conformité du profil de déploiement actif
        await self._enforce_deployment_profile_at_boot()

        try:
            db_ver = await self.get_config_db("system_config_version", default="0")
            self._local_config_version = str(db_ver) if db_ver is not None else "0"
        except Exception:
            self._local_config_version = "0"

        self.register_routers()

    def _reload_cache_backend(self) -> None:
        """Recharge le backend de cache actif à partir de self.config."""
        if not getattr(self, "cache", None) or not hasattr(self.cache, "reload_backend"):
            return
        mode_cache = str(getattr(self.config, "MODE_CACHE", "local_memory") or "local_memory").strip().lower()
        try:
            if mode_cache == "redis":
                port_raw = getattr(self.config, "REDIS_PORT", 6379)
                db_raw = getattr(self.config, "REDIS_DB", 0)
                self.cache.reload_backend(
                    "redis",
                    host=getattr(self.config, "REDIS_HOST", "localhost") or "localhost",
                    port=int(str(port_raw).strip()) if str(port_raw).strip().isdigit() else 6379,
                    password=getattr(self.config, "REDIS_PASSWORD", None) or None,
                    db=int(str(db_raw).strip()) if str(db_raw).strip().isdigit() else 0,
                )
            elif mode_cache == "custom_module":
                self.cache.reload_backend(
                    "custom_module",
                    target_module=getattr(self.config, "CUSTOM_CACHE_MODULE", ""),
                )
            else:
                self.cache.reload_backend(mode_cache)
        except Exception as exc:
            print(f"[MELODI] Avertissement : impossible de recharger le backend de cache '{mode_cache}' ({exc}).")

    async def _enforce_deployment_profile_at_boot(self) -> None:
        """Valide le profil de déploiement au démarrage et démarre le coordinateur si nécessaire."""
        import os
        report = await self.deployment_manager.validate(self, check_live=True)
        self.deployment_report = report

        if not report.is_valid:
            formatted = report.format_text()
            skip_check = os.environ.get("MELODI_SKIP_PROFILE_CHECK", "").strip() == "1"
            if getattr(self.config, "ENV", "dev") == "prod" and not skip_check:
                print(formatted)
                raise RuntimeError(
                    f"Démarrage refusé : la configuration ne respecte pas le profil de déploiement "
                    f"'{report.profile}'. Définissez MELODI_SKIP_PROFILE_CHECK=1 en secours.\n{formatted}"
                )
            print(f"[MELODI] AVERTISSEMENT PROFIL DE DÉPLOIEMENT :\n{formatted}")

        if (
            getattr(self.config, "DEPLOYMENT_PROFILE", "basic") == "advanced"
            and getattr(self.config, "RESTART_SYNC_MODE", "local") == "redis_pubsub"
        ):
            await self.restart_coordinator.start()

    async def build_installer(self):
        from base.module import module as base_module
        
        base_module.init(app=self, dirname="base")
        self.module_manager.add_module(base_module, "base")
        await base_module.load_installer()
        base_module._run()

        self.register_routers()

    async def build_error_database_connexion(self):
        from base.module import module as base_module
        base_module.init(app=self, dirname="base")
        self.module_manager.add_module(base_module, "base")
        await base_module.load_error_database_connexion()
        base_module._run()
        self.register_routers()
            
    async def build_finish_install(self):
        from base.module import module as base_module
        base_module.init(app=self, dirname="base")
        self.module_manager.add_module(base_module, "base")
        await base_module.load_finish_install()
        base_module._run()
        self.register_routers()
        
    def run(self, host="0.0.0.0", port="3000", debug=True):
        self.server.run(host=host, port=port, debug=debug)

    def get_server(self):
        return self.server.get_app()

    def register_routers(self):
        if hasattr(self, "website_manager") and self.website_manager:
            self.website_manager.update_public_router()
        else:
            self.public_router.add_router(self.website_manager.get_active_router())

        from base.middlewares import jwt_auth_middleware, auth_required_middleware
        self.api_admin_router.add_middleware(jwt_auth_middleware)
        # self.admin_router.add_middleware(auth_required_middleware)

        public_dispatcher = Dispatcher(self, router=self.public_router)
        admin_dispatcher = Dispatcher(self, router=self.admin_router)
        api_dispatcher = Dispatcher(self, router=self.api_router, type_dispatcher="api")
        api_admin_dispatcher = Dispatcher(self, router=self.api_admin_router, type_dispatcher="api_admin")
        
        self.server.set_dispatcher(public_dispatcher, "public")
        self.server.set_dispatcher(admin_dispatcher, "admin")
        self.server.set_dispatcher(api_dispatcher, "api")
        self.server.set_dispatcher(api_admin_dispatcher, "api_admin")

    def register_route_not_found(self): 
        pass

    def register_404_page(self, module_name: str, handler):
        self.list_404_pages[module_name] = handler

    async def render_404_page(self, request, response):
        active_site = self.website_manager.site_active
        handler = self.list_404_pages.get(active_site)
        if not handler:
            handler = self.list_404_pages.get("base")
        
        if callable(handler):
            return await handler(request, response)
        elif isinstance(handler, str):
            response.status = 404
            old_module = response.module
            response.module = None
            try:
                content = await response.render_template(handler)
            finally:
                response.module = old_module
            return await response.send_response(content)
            
        response.status = 404
        return await response.send_response("Page Not Found")

    async def test_database_connexion(self):
        try:
            self.db.init_database()
            async with self.db.get_session() as session:
                from sqlalchemy import text
                await session.execute(text("SELECT 1"))
            return True
        except Exception as e:
            from core.utils.log import log
            log("Database connection test failed: " + str(e))
            print("Database connection test failed:", e)
            return False

    async def verify_user_sudo_exist(self):
        from base.config import BaseTables

        query = f"SELECT user_id from {BaseTables.USERS} WHERE is_sudo = true LIMIT 1;"
        try:
            res = await self.db.execute(query)
            return len(res) > 0
        except Exception as e:
            print("Database connection error:", e)
            return False

    def get_contact_roles(self):
        roles = []
        for module in self.module_manager.modules.values():
            if hasattr(module, "contact_categories") and module.contact_categories:
                roles.extend(module.contact_categories)
            elif hasattr(module, "contact_roles") and module.contact_roles:
                roles.extend(module.contact_roles)
        return roles

    def get_contact_categories(self):
        return self.get_contact_roles()

    def get_branch_types(self):
        types = []
        for module in self.module_manager.modules.values():
            if hasattr(module, "branch_categories") and module.branch_categories:
                types.extend(module.branch_categories)
            elif hasattr(module, "branch_types") and module.branch_types:
                types.extend(module.branch_types)
        return types

    def get_branch_categories(self):
        return self.get_branch_types()

    async def init_rbac_cache(self, broadcast: bool = True):
        """Initialise le cache des rôles et des permissions."""
        from base.models.role_model import RoleModel, RolePermissionModel, UserRoleModel, RoleInheritanceModel
        from base.models.permission_model import PermissionModel
        from core.orm import select

        role_permissions = {}
        user_permissions = {}
        role_inheritance = {} # parent -> list of children

        try:
            async with self.db.get_session() as session:
                # 1. Charger l'héritage des rôles
                stmt = select(RoleInheritanceModel)
                res = await session.execute(stmt)
                for ri in res.scalars().all():
                    if ri.parent_role_id not in role_inheritance:
                        role_inheritance[ri.parent_role_id] = []
                    role_inheritance[ri.parent_role_id].append(ri.child_role_id)

                # 2. Charger les rôles et leurs permissions directes
                stmt = select(RoleModel)
                res = await session.execute(stmt)
                roles = {r.role_id: r.slug for r in res.scalars().all()}

                stmt = select(RolePermissionModel)
                res = await session.execute(stmt)
                role_perms_list = list(res.scalars().all())

                # Mapper les permissions directes par rôle slug
                direct_role_permissions = {}
                for rp in role_perms_list:
                    role_slug = roles.get(rp.role_id)
                    if role_slug:
                        if role_slug not in direct_role_permissions:
                            direct_role_permissions[role_slug] = set()
                        direct_role_permissions[role_slug].add(rp.permission_id)

                # 3. Résoudre l'héritage (calculer toutes les permissions héritées récursivement)
                def get_all_permissions_for_role(role_id, visited=None):
                    if visited is None:
                        visited = set()
                    if role_id in visited:
                        return set()
                    visited.add(role_id)
                    
                    role_slug = roles.get(role_id)
                    perms = set(direct_role_permissions.get(role_slug, []))

                    children = role_inheritance.get(role_id, [])
                    for child_id in children:
                        perms.update(get_all_permissions_for_role(child_id, visited))
                    return perms

                # Remplir le cache des rôles
                for r_id, r_slug in roles.items():
                    role_permissions[r_slug] = list(get_all_permissions_for_role(r_id))

                # Stocker dans le cache global
                self.cache.set("role_permissions", role_permissions)

                # 4. Charger le cache utilisateur (user_id -> list of permissions)
                stmt = select(UserRoleModel)
                res = await session.execute(stmt)
                user_roles_list = list(res.scalars().all())

                for ur in user_roles_list:
                    u_id = ur.user_id
                    r_id = ur.role_id
                    r_slug = roles.get(r_id)
                    if r_slug:
                        if u_id not in user_permissions:
                            user_permissions[u_id] = set()
                        user_permissions[u_id].update(role_permissions.get(r_slug, []))

                # Convertir les sets en listes pour le stockage en cache
                final_user_permissions = {u_id: list(perms) for u_id, perms in user_permissions.items()}
                self.cache.set("user_permissions", final_user_permissions)

                # 5. Charger le cache des agences de l'utilisateur si le module branches est présent
                user_branches = {}
                try:
                    from modules.melodi_branches.models.branch_model import UserBranchModel
                    stmt = select(UserBranchModel)
                    res = await session.execute(stmt)
                    user_branches_list = list(res.scalars().all())
                    for ub in user_branches_list:
                        if ub.user_id not in user_branches:
                            user_branches[ub.user_id] = []
                        user_branches[ub.user_id].append(ub.branch_id)
                except Exception:
                    pass
                self.cache.set("user_branches", user_branches)

                # 6. Charger le cache des rôles de l'utilisateur (user_id -> list of role slugs)
                user_roles = {}
                for ur in user_roles_list:
                    u_id = ur.user_id
                    r_slug = roles.get(ur.role_id)
                    if r_slug:
                        if u_id not in user_roles:
                            user_roles[u_id] = []
                        user_roles[u_id].append(r_slug)
                self.cache.set("user_roles", user_roles)

                print("Cache RBAC initialisé avec succès")
        except Exception as e:
            print(f"Erreur lors de l'initialisation du cache RBAC: {e}")

        if broadcast and getattr(self, "booted_mode", None) == "normal":
            try:
                await self.bump_config_version()
            except Exception:
                pass

    async def get_config_db(self, param_name: str, prefix: str | None = None, default: Any = None, session: Any = None, auto_json: bool = False):
        from core.utils import get_config_db
        return await get_config_db(param_name, prefix=prefix, default=default, app=self, session=session, auto_json=auto_json)

    async def save_config_db(self, param_name: str, param_value: Any, prefix: str | None = None, session: Any = None):
        from core.utils import save_config_db
        return await save_config_db(param_name, param_value, prefix=prefix, app=self, session=session)

    async def delete_config_db(self, param_name: str, prefix: str | None = None, session: Any = None):
        from core.utils import delete_config_db
        return await delete_config_db(param_name, prefix=prefix, app=self, session=session)

    async def config_exists_db(self, param_name: str, prefix: str | None = None, session: Any = None):
        from core.utils import config_exists_db
        return await config_exists_db(param_name, prefix=prefix, app=self, session=session)
