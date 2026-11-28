from core.service import Service
from base.repositories import UserRepository
from core.utils import join_paths, path_exist, write_file, read_file, get_config, save_config, delete_config
import json
import os

class InstallService(Service):
    def _schedule_auto_restart_if_supervised(self, delay: float = 0.8) -> bool:
        """Déclenche un redémarrage automatique si le processus est supervisé par scripts/start.py."""
        if str(os.environ.get("MELODI_SUPERVISED_BY_STARTER", "")).strip() != "1":
            return False
        if hasattr(self.app, "schedule_restart"):
            self.app.schedule_restart(delay=delay)
            return True
        return False

    async def pair_central(self, data: dict | None) -> dict:
        """
        Contacte le serveur central pour valider les identifiants administrateur et récupérer la clé API.
        """
        if not data:
            return self.response(data={"message": "Données manquantes"}, status_code=400)

        central_url = str(data.get("central_url") or "").strip().rstrip("/")
        admin_username = data.get("admin_username")
        admin_password = data.get("admin_password")
        node_name = data.get("node_name") or "Serveur Local"
        node_code = data.get("node_code") or ""

        if not central_url:
            return self.response(data={"message": "L'adresse du serveur central est requise."}, status_code=400)
        if not admin_username or not admin_password:
            return self.response(data={"message": "Identifiant et mot de passe administrateur du serveur central requis."}, status_code=400)

        import httpx
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(
                    f"{central_url}/api/base/local-servers/pair",
                    json={
                        "admin_username": admin_username,
                        "admin_password": admin_password,
                        "node_name": node_name,
                        "node_code": node_code
                    }
                )
                if res.status_code == 200:
                    return self.response(data=res.json(), status_code=200)
                else:
                    err_data = res.json() if res.headers.get("content-type", "").startswith("application/json") else {}
                    msg = err_data.get("message") or f"Échec de validation sur le serveur central (HTTP {res.status_code})"
                    return self.response(data={"message": msg}, status_code=res.status_code)
        except Exception as e:
            return self.response(data={"message": f"Impossible de joindre le serveur central : {str(e)}"}, status_code=500)

    async def install_local(self, data: dict | None) -> dict:
        """
        Finalise l'installation en mode Serveur Local (avec SQLite et appairage Central).
        """
        if not data:
            return self.response(data={"message": "Données manquantes"}, status_code=400)

        pairing = data.get("pairing") or {}
        admin_user = data.get("admin_user") or {}
        org_config = data.get("org_config") or {}
        app_config = data.get("app_config") or {}

        central_url = str(pairing.get("central_url") or "").strip().rstrip("/")
        api_key = str(pairing.get("api_key") or "").strip()
        jwt_token = str(pairing.get("jwt_token") or "").strip()
        node_id = str(pairing.get("node_id") or "").strip()
        node_name = str(pairing.get("node_name") or "Serveur Local").strip()
        node_code = str(pairing.get("node_code") or "LOC-01").strip()

        if not central_url or not api_key:
            return self.response(data={"message": "Paramètres d'association au serveur central incomplets."}, status_code=400)

        self.admin_username = admin_user.get("username")
        self.admin_email = admin_user.get("email") or f"{self.admin_username}@local.melodi"
        self.admin_password = admin_user.get("password")
        self.admin_first_name = admin_user.get("first_name") or "Admin"
        self.admin_last_name = admin_user.get("last_name") or "Local"

        if not self.admin_username or not self.admin_password:
            return self.response(data={"message": "Identifiant et mot de passe de l'administrateur local requis."}, status_code=400)

        self.currency = org_config.get("currency") or "XAF"
        self.lang = app_config.get("lang") or org_config.get("lang") or "fr"
        self.time_zone = app_config.get("time_zone") or org_config.get("time_zone") or "UTC"
        self.country = org_config.get("country") or "CM"
        org_name = org_config.get("org_name") or node_name

        # 1. Sauvegarde des configurations locales
        try:
            import secrets
            save_config("server_mode", "local")
            save_config("central_server_url", central_url)
            save_config("local_api_key", api_key)
            save_config("local_jwt_token", jwt_token)
            save_config("local_node_id", node_id)
            save_config("local_node_name", node_name)
            save_config("local_node_code", node_code)
            save_config("db_conf", json.dumps({"db_provider": "sqlite"}, indent=4))
            save_config("prefix_table", "ml_")
            save_config("secret_key", secrets.token_hex(24))
            save_config("jwt_secret_key", secrets.token_hex(24))

            self.app.config.SERVER_MODE = "local"
            self.app.config.DB_PROVIDER = "sqlite"
            self.app.config.CENTRAL_SERVER_URL = central_url
            self.app.config.LOCAL_API_KEY = api_key
            self.app.config.LOCAL_JWT_TOKEN = jwt_token
            self.app.config.LOCAL_NODE_ID = node_id
            self.app.config.LOCAL_NODE_NAME = node_name
            self.app.config.PREFIX_TABLE = "ml_"
            self.app.config.CURRENCY = self.currency
            self.app.config.LANG = self.lang
            self.app.config.TIME_ZONE = self.time_zone
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de la sauvegarde de la configuration locale: {str(e)}"}, status_code=500)

        # 2. Initialisation de la base SQLite et création des tables
        try:
            await self._init_database()
            await self._create_all_base_tables()
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de la création de la base de données locale SQLite: {str(e)}"}, status_code=500)

        # 3. Création du compte administrateur local
        try:
            await self._create_admin_user()
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de la création de l'administrateur local: {str(e)}"}, status_code=500)

        # 4. Enregistrement des paramètres dans la base SQLite locale
        try:
            from base.repositories.setting_repository import SettingRepository
            setting_repo = SettingRepository(self.module)
            await setting_repo.set_setting("org_name", org_name)
            await setting_repo.set_setting("currency", self.currency)
            await setting_repo.set_setting("org_currency", self.currency)
            await setting_repo.set_setting("lang", self.lang)
            await setting_repo.set_setting("org_default_language", self.lang)
            await setting_repo.set_setting("time_zone", self.time_zone)
            await setting_repo.set_setting("country", self.country)
            await setting_repo.set_setting("server_mode", "local")
            await setting_repo.set_setting("central_server_url", central_url)
            await setting_repo.set_setting("local_node_id", node_id)
            await setting_repo.set_setting("local_node_name", node_name)
            await setting_repo.set_setting("local_node_code", node_code)
            await setting_repo.set_setting("site_active", "base")
            await setting_repo.set_setting("modules_on", json.dumps([]))
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de l'enregistrement des paramètres locaux: {str(e)}"}, status_code=500)

        # 5. Verrouillage de l'installation
        try:
            save_config("install", "finish")
            self.app.config.__init__()
            self.app.app_is_installed = True
            self.app.app_is_finish_install = False
            self.app.app_is_installing = False
            self.app.user_sudo_exist = True
        except Exception as e:
            return self.response(data={"message": f"Erreur lors du verrouillage de l'installation: {str(e)}"}, status_code=500)

        auto_restarting = self._schedule_auto_restart_if_supervised(delay=0.8)
        return self.response(data={"message": "Serveur Local installé avec succès !", "state": "installed", "auto_restarting": auto_restarting}, status_code=200)

    async def install(self, data: dict | None) -> dict:
        if not data:
            return self.response(data={"message": "Contenu JSON manquant ou invalide"}, status_code=400)

        db_config = data.get('db_config')
        admin_user = data.get('admin_user')
        app_config = data.get('app_config')

        if not db_config:
            return self.response(data={"message": "Configuration de la base de données manquante"}, status_code=400)
        if not admin_user:
            return self.response(data={"message": "Configuration de l'utilisateur administrateur manquante"}, status_code=400)
        if not app_config:
            return self.response(data={"message": "Configuration de l'application manquante"}, status_code=400)

        # 1. Validation of inputs
        if not self.validate_form_data(data):
            return self.response(data={"message": "Données de formulaire manquantes ou invalides"}, status_code=400)

        # 2. Extract database parameters
        self.db_provider = db_config.get('provider')
        self.db_user = db_config.get('user')
        self.db_password = db_config.get('password')
        self.db_host = db_config.get('host')
        self.db_port = db_config.get('port')
        self.db_name = db_config.get('name')

        # 3. Extract admin parameters
        self.admin_username = admin_user.get('username')
        self.admin_email = admin_user.get('email')
        self.admin_password = admin_user.get('password')
        self.admin_first_name = admin_user.get('first_name')
        self.admin_last_name = admin_user.get('last_name')

        # 4. Extract application parameters
        self.country = app_config.get('country') or 'CM'
        self.lang = app_config.get('lang') or 'fr'
        self.currency = app_config.get('currency') or getattr(self.app.config, "CURRENCY", None) or "XAF"
        self.time_zone = app_config.get('time_zone') or 'UTC'
        self.prefix_table = app_config.get('prefix_table') or 'ml_'

        # 5. Extract Headquarters branch info with safe defaults
        self.hq_name = app_config.get('hq_name') or 'Siège Principal'
        self.hq_code = app_config.get('hq_code') or 'SIEGE'
        self.hq_email = app_config.get('hq_email') or self.admin_email
        self.hq_phone = app_config.get('hq_phone') or '+237 000 000 000'
        self.hq_city = app_config.get('hq_city') or 'Douala'
        self.hq_state = app_config.get('hq_region') or app_config.get('hq_state') or 'Littoral'
        self.hq_street = app_config.get('hq_street') or 'Siège Social'
        self.hq_zip_code = app_config.get('hq_zip_code') or '0000'
        self.hq_region_code = app_config.get('hq_region_code') or 'LT'
        self.hq_city_code = app_config.get('hq_city_code') or 'DLA'

        # 6. Test DB connection
        import asyncpg
        try:
            conn = await asyncpg.connect(
                user=self.db_user,
                password=self.db_password,
                database=self.db_name,
                host=self.db_host,
                port=self.db_port
            )
            await conn.close()
        except Exception as e:
            return self.response(data={"message": f"Test de connexion échoué. Configuration de la base de données invalide: {str(e)}"}, status_code=400)

        # Apply DB configuration dynamically in active memory
        self.app.config.set_db_config({
            "db_provider": self.db_provider,
            "db_user": self.db_user,
            "db_password": self.db_password,
            "db_host": self.db_host,
            "db_port": self.db_port,
            "db_name": self.db_name
        })

        # 7. Write configuration files
        try:
            self._save_app_config()
            self._save_db_config()
            admin_data = {
                "username": self.admin_username,
                "email": self.admin_email,
                "password": self.admin_password,
                "first_name": self.admin_first_name,
                "last_name": self.admin_last_name
            }
            save_config("admin_temp", json.dumps(admin_data, indent=4))
            
            hq_data = {
                "hq_name": self.hq_name,
                "hq_code": self.hq_code,
                "hq_email": self.hq_email,
                "hq_phone": self.hq_phone,
                "hq_city": self.hq_city,
                "hq_state": self.hq_state,
                "hq_street": self.hq_street,
                "hq_zip_code": self.hq_zip_code,
                "hq_region_code": self.hq_region_code,
                "hq_city_code": self.hq_city_code,
                "country": (self.country or "CM").strip().upper(),
                "lang": (self.lang or "fr").strip(),
                "currency": (self.currency or "XAF").strip().upper(),
                "time_zone": (self.time_zone or "UTC").strip(),
                "infos_org": getattr(self.app.config, "infos_org", {})
            }
            save_config("hq_temp", json.dumps(hq_data, indent=4))
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de la sauvegarde des configurations: {str(e)}"}, status_code=500)

        # Write "finish_install" state for enrollment
        try:
            save_config("install", "finish_install")
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de l'écriture du lock: {str(e)}"}, status_code=500)

        auto_restarting = self._schedule_auto_restart_if_supervised(delay=0.8)
        return self.response(data={"message": "ok", "state": "restart_for_finish", "auto_restarting": auto_restarting}, status_code=200)

    async def finalize_install(self) -> dict:
        if getattr(self.app, "booted_mode", None) != "finish_install":
            return self.response(data={"message": "Veuillez redémarrer le conteneur ou serveur avant de finaliser l'installation."}, status_code=400)

        if not self.app.config.is_installing():
            return self.response(data={"message": "L'application n'est pas en cours d'installation."}, status_code=400)

        admin_data = None
        raw_admin = get_config("admin_temp")
        if raw_admin:
            try:
                admin_data = json.loads(raw_admin)
            except Exception as e:
                admin_data = None

        if not admin_data:
            return self.response(data={"message": "Identifiants administrateurs temporaires introuvables."}, status_code=400)

        self.admin_username = admin_data.get('username')
        self.admin_email = admin_data.get('email')
        self.admin_password = admin_data.get('password')
        self.admin_first_name = admin_data.get('first_name')
        self.admin_last_name = admin_data.get('last_name')

        hq_data = None
        raw_hq = get_config("hq_temp")
        if raw_hq:
            try:
                hq_data = json.loads(raw_hq)
            except Exception:
                hq_data = None

        self.currency = (hq_data.get("currency") if isinstance(hq_data, dict) else None) or self.app.config.CURRENCY or "XAF"
        self.time_zone = (hq_data.get("time_zone") if isinstance(hq_data, dict) else None) or self.app.config.TIME_ZONE or "UTC"
        self.lang = (hq_data.get("lang") if isinstance(hq_data, dict) else None) or self.app.config.LANG or "fr"

        country_val = (hq_data.get("country") if isinstance(hq_data, dict) else None) or get_config("country")
        self.country = str(country_val).strip() if country_val else "CM"
        self.infos_org = (hq_data.get("infos_org") if isinstance(hq_data, dict) else None) or getattr(self.app.config, "infos_org", {}) or {
            "name": (hq_data.get("hq_name") if isinstance(hq_data, dict) else None) or "Siège Principal",
            "country": self.country,
            "currency": self.currency,
            "timezone": self.time_zone
        }

        if hq_data:
            self.hq_name = hq_data.get('hq_name', 'Siège Principal')
            self.hq_code = hq_data.get('hq_code', 'SIEGE')
            self.hq_email = hq_data.get('hq_email')
            self.hq_phone = hq_data.get('hq_phone')
            self.hq_city = hq_data.get('hq_city', 'Ville Principale')
            self.hq_state = hq_data.get('hq_state', 'Région Principale')
            self.hq_street = hq_data.get('hq_street')
            self.hq_zip_code = hq_data.get('hq_zip_code')
            self.hq_region_code = hq_data.get('hq_region_code')
            self.hq_city_code = hq_data.get('hq_city_code')
        else:
            self.hq_name = self.app.config.infos_org.get("name", "Siège Principal")
            self.hq_code = "SIEGE"
            self.hq_email = None
            self.hq_phone = None
            self.hq_city = "Ville Principale"
            self.hq_state = "Région Principale"
            self.hq_street = None
            self.hq_zip_code = None
            self.hq_region_code = None
            self.hq_city_code = None

        # 1. Initialize database connection
        try:
            await self._init_database()
            await self.app.db.execute("SELECT 1")
        except Exception as e:
            return self.response(data={"message": f"Impossible de se connecter à la base de données: {str(e)}"}, status_code=500)

        # 2. Create database schemas and seed data
        try:
            await self.app.db.close_engine()
            self.app.db.init_database()
            
            await self._create_all_base_tables()

            from base.repositories.setting_repository import SettingRepository
            setting_repo = SettingRepository(self.module)
            org_name = (hq_data.get('hq_name') if isinstance(hq_data, dict) else None) or self.hq_name or "Organisation"
            await setting_repo.set_setting("org_name", org_name.strip())
            await setting_repo.set_setting("org_default_language", self.lang)
            await setting_repo.set_setting("lang", self.lang)
            if self.currency:
                await setting_repo.set_setting("currency", self.currency)
                await setting_repo.set_setting("org_currency", self.currency)
                await setting_repo.set_setting("org_default_currency", self.currency)
            await setting_repo.set_setting("time_zone", self.time_zone)
            await setting_repo.set_setting("timezone", self.time_zone)
            await setting_repo.set_setting("country", self.country)
            await setting_repo.set_setting("org_country", self.country)
            if self.hq_email:
                await setting_repo.set_setting("org_email", self.hq_email.strip())
            if self.hq_phone:
                await setting_repo.set_setting("org_phone", self.hq_phone.strip())
            await setting_repo.set_setting("site_active", "base")
            await setting_repo.set_setting("task_backend", self.app.config.TASK_BACKEND)
            await setting_repo.set_setting("infos_org", json.dumps(self.infos_org, indent=4))
            await setting_repo.set_setting("modules_on", json.dumps([]))
            if getattr(self.app.config, "REQUIREMENTS_HASH", ""):
                await setting_repo.set_setting("requirements_hash", self.app.config.REQUIREMENTS_HASH)


        except Exception as e:
            return self.response(data={"message": f"Erreur lors de la création des tables: {str(e)}"}, status_code=500)

        # 3. Create Admin User
        try:
            await self._create_admin_user()
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de la création de l'administrateur: {str(e)}"}, status_code=500)

        # 4. Lock installation
        try:
            save_config("install", "finish")
            delete_config("admin_temp")
            delete_config("hq_temp")
            for obsolete_key in ("country", "lang", "time_zone", "currency", "infos_org"):
                delete_config(obsolete_key)
            self.app.config.__init__()
            self.app.app_is_installed = True
            self.app.app_is_finish_install = False
            self.app.app_is_installing = False
            self.app.user_sudo_exist = True
        except Exception as e:
            return self.response(data={"message": f"Erreur lors du verrouillage: {str(e)}"}, status_code=500)

        auto_restarting = self._schedule_auto_restart_if_supervised(delay=0.8)
        return self.response(data={"message": "ok", "state": "restart_for_erp", "auto_restarting": auto_restarting}, status_code=200)
    
    def validate_form_data(self, data: dict) -> bool:
        required_db_fields = ['provider', 'user', 'password', 'host', 'port', 'name']
        required_admin_fields = ['username', 'email', 'password', 'first_name', 'last_name']
        required_cloud_fields = ['lang', 'time_zone']

        db_config = data.get('db_config', {})
        admin_user = data.get('admin_user', {})
        app_config = data.get('app_config', {})

        for field in required_db_fields:
            if field not in db_config or not db_config[field]:
                return False

        if db_config.get("provider") != 'postgresql':
            return False

        for field in required_admin_fields:
            if field not in admin_user or not admin_user[field]:
                return False
        
        if len(admin_user.get("password", "")) < 4:
            return False
        if "@" not in admin_user.get("email", ""):
            return False
        if len(admin_user.get("username", "")) < 4:
            return False
        
        if app_config:
            if not app_config.get('country'):
                app_config['country'] = 'CM'
            if not app_config.get('prefix_table'):
                app_config['prefix_table'] = 'ml_'

            for field in required_cloud_fields:
                if field not in app_config or not app_config[field]:
                    return False

            if len(app_config.get('prefix_table', '')) < 1:
                return False

        return True

    def _save_db_config(self):
        mapping = {
            "db_provider": self.db_provider,
            "db_user": self.db_user,
            "db_password": self.db_password,
            "db_host": self.db_host,
            "db_port": self.db_port,
            "db_name": self.db_name
        }
        content = json.dumps(mapping, indent=4)
        save_config("db_conf", content)
        self.app.config.set_db_config(mapping)

    def _save_app_config(self):
        country = (self.country or 'CM').strip().upper()
        lang = (self.lang or 'fr').strip()
        self.app.config.LANG = lang

        tz = (self.time_zone or 'UTC').strip()
        self.app.config.TIME_ZONE = tz

        prefix = (self.prefix_table or 'ml_').strip().lower()
        if not prefix.endswith('_'):
            prefix += '_'
        save_config("prefix_table", prefix)
        self.app.config.PREFIX_TABLE = prefix

        cur = (self.currency or '').strip()
        if cur:
            self.app.config.CURRENCY = cur

        org_data = dict(getattr(self.app.config, "infos_org", {}) or {})
        org_data["name"] = self.hq_name.strip()
        org_data["country"] = country
        if cur:
            org_data["currency"] = cur
        org_data["timezone"] = tz
        self.app.config.infos_org = org_data

        import secrets
        save_config("server_mode", "central")
        self.app.config.SERVER_MODE = "central"
        new_secret_key = secrets.token_hex(24)
        new_jwt_key = secrets.token_hex(24)
        save_config("secret_key", new_secret_key)
        save_config("jwt_secret_key", new_jwt_key)

    async def _init_database(self):
        await self.app.db.close_engine()
        self.app.db.init_database()

    async def _create_admin_user(self):
        from core.utils.password import hash_password
        from core.utils.generate import gen_id_by_uuid4

        user_repo = UserRepository(module=self.module)
        existing_admin = await user_repo.user_sudo_exists()
        if existing_admin:
            self.admin_user_id = existing_admin.user_id if hasattr(existing_admin, "user_id") else None
            return

        user_id = gen_id_by_uuid4(prefix="user_")
        password = hash_password(self.admin_password)

        new_admin = {
            "user_id": user_id,
            "username": self.admin_username,
            "password": password,
            "email": self.admin_email,
            "is_sudo": True,
            "is_active": True,
            "first_name": self.admin_first_name,
            "last_name": self.admin_last_name
        }
        
        await user_repo.create_user(new_admin)
        self.admin_user_id = user_id

    async def _create_all_base_tables(self):
        from core.orm.model import BaseModel
        await self.app.db.create_all(BaseModel)