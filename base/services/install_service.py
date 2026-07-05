from core.service import Service
from base.repositories import UserRepository
from core.utils import join_paths, path_exist, write_file

class InstallService(Service):
    async def install(self, data:None|dict):
        if data is None:
            return self.response(data={"message":"Contenu JSON manquant ou invalide"}, status_code=400)

        # 2. Extraire les variables du dictionnaire
        db_config:dict|None = data.get('db_config', None)

        if db_config is None:
            return self.response(data={"message":"Configuration de la base de données manquante"}, status_code=400)

         # Extraire les paramètres de configuration de la base de données   
        self.db_provider = db_config.get('provider')
        self.db_user = db_config.get('user')
        self.db_password = db_config.get('password')
        self.db_host = db_config.get('host')
        self.db_port = db_config.get('port')
        self.db_name = db_config.get('name')
        
        admin_user:dict|None = data.get('admin_user', None)
        
        if admin_user is None:
            return self.response(data={"message":"Configuration de l'utilisateur administrateur manquante"}, status_code=400)    
        
        self.admin_username = admin_user.get('username')
        self.admin_email = admin_user.get('email')
        self.admin_password = admin_user.get('password')
        self.admin_first_name = admin_user.get('first_name')
        self.admin_last_name = admin_user.get('last_name')

        if not self.validate_form_data(data):
            return self.response(data={"message":"Données de formulaire manquantes ou invalides"}, status_code=400)
        
        # Mettre à jour la config AVANT d'initialiser la base de données
        self.app.config.set_db_config({
            "db_provider": self.db_provider,
            "db_user": self.db_user,
            "db_password": self.db_password,
            "db_host": self.db_host,
            "db_port": self.db_port,
            "db_name": self.db_name
        })
        # Charger les paramètres d'application s'ils existent
        app_config:dict|None = data.get('app_config', None)

        if app_config is None:
            # Try top-level keys for backward compatibility
            app_config = {
                "type_distribution": data.get("type_distribution"),
                "country": data.get("country"),
                "lang": data.get("lang"),
                "currency": data.get("currency"),
                "time_zone": data.get("time_zone"),
                "prefix_table": data.get("prefix_table"),
                "central_server_url": data.get("central_server_url"),
                "central_server_username": data.get("central_server_username"),
                "central_server_password": data.get("central_server_password"),
                "selected_branch_id": data.get("selected_branch_id")
            }

        self.type_distribution = app_config.get('type_distribution') if app_config else None
        self.country = app_config.get('country') if app_config else None
        self.lang = app_config.get('lang') if app_config else None
        self.currency = app_config.get('currency') if app_config else None
        self.time_zone = app_config.get('time_zone') if app_config else None
        self.prefix_table = app_config.get('prefix_table') if app_config else None
        self.central_server_url = app_config.get('central_server_url') if app_config else None
        self.central_server_username = app_config.get('central_server_username') if app_config else None
        self.central_server_password = app_config.get('central_server_password') if app_config else None
        self.selected_branch_id = app_config.get('selected_branch_id') if app_config else None

        # Save app configuration files early so models pick up prefix during import
        try:
            self._save_app_config()
        except Exception as e:
            return self.response(data={"message":"Erreur lors de la sauvegarde des paramètres de l'application: " + str(e)}, status_code=500)
        
        try:
            await self._init_database()
        except Exception as e:
            return self.response(data={"message":"Erreur de connexion à la base de données: " + str(e)}, status_code=500)

        try:
            await self.app.db.execute("SELECT 1")
        except Exception as e:
            return self.response(data={"message":"Erreur de connexion à la base de données: " + str(e)}, status_code=500)
        
        try:
            await self._create_all_base_tables()
            # Insérer la devise sélectionnée en base de données
            if self.currency:
                from core.utils.geo import get_currency
                from base.models.currency_model import CurrencyModel
                from sqlalchemy import select
                
                currency_info = get_currency(self.currency)
                currency_name = currency_info.get("name", self.currency) if currency_info else self.currency
                currency_symbol = currency_info.get("symbol", self.currency) if currency_info else self.currency
                
                async with self.app.db.get_session() as session:
                    stmt = select(CurrencyModel).filter_by(code=self.currency)
                    res = await session.execute(stmt)
                    if not res.scalar():
                        new_currency = CurrencyModel(
                            code=self.currency,
                            name=currency_name,
                            symbol=currency_symbol
                        )
                        session.add(new_currency)
                        await session.commit()
            
            # Create headquarters branch and save to settings if cloud mode
            if self.type_distribution == 'cloud':
                from base.repositories.branch_repository import BranchRepository
                from base.repositories.setting_repository import SettingRepository
                from core.utils.generate import gen_id_by_uuid4
                
                branch_id = gen_id_by_uuid4(prefix="branch_")
                self.created_branch_id = branch_id
                
                b_code = (app_config.get("branch_code") or "SIEGE").strip().upper()
                b_name = (app_config.get("branch_name") or "Siège Principal").strip()
                b_city = (app_config.get("branch_city") or "").strip()
                b_street = (app_config.get("branch_street") or "").strip()
                
                branch_data = {
                    "branch_id": branch_id,
                    "code": b_code,
                    "name": b_name,
                    "city": b_city,
                    "street": b_street,
                    "country": self.country,
                    "currency_code": self.currency,
                    "timezone": self.time_zone,
                    "is_active": True
                }
                
                branch_repo = BranchRepository(self.module)
                await branch_repo.create_branch(branch_data, ["branch"])
                
                setting_repo = SettingRepository(self.module)
                await setting_repo.set_setting("org_branch_id", branch_id)
                await setting_repo.set_setting("org_default_language", self.lang)
                
        except Exception as e:
            return self.response(data={"message":"Erreur lors de la création des tables de base: " + str(e)}, status_code=500)  

        try:
            self._save_db_config()
        except Exception as e:
            return self.response(data={"message":"Erreur lors de la sauvegarde de la configuration de la base de données: " + str(e)}, status_code=500)
        
        if self.type_distribution != 'local':
            try:
                user_exist = self.app.verify_user_sudo_exist()
                if hasattr(user_exist, '__await__'):
                    user_exist = await user_exist

                if user_exist:
                    self._lock_installation()
                    return self.response(data={"message":"Un utilisateur administrateur existe déjà. Installation annulée."}, status_code=400)  
            except Exception as e:
                return self.response(data={"message":"Erreur lors de la vérification de l'utilisateur administrateur: " + str(e)}, status_code=500)
            
            try:
                await self._create_admin_user()
                
                # Map admin user to headquarters branch
                if hasattr(self, 'created_branch_id') and hasattr(self, 'admin_user_id'):
                    from base.models.branch_model import UserBranchModel
                    async with self.app.db.get_session() as session:
                        user_branch = UserBranchModel(
                            user_id=self.admin_user_id,
                            branch_id=self.created_branch_id,
                            is_default=True
                        )
                        session.add(user_branch)
                        await session.commit()
                        
            except Exception as e:
                return self.response(data={"message":"Erreur lors de la création de l'utilisateur administrateur: " + str(e)}, status_code=500)
        
        try:
            self._lock_installation()
        except Exception as e:
            return self.response(data={"message":"Erreur lors du verrouillage de l'installation: " + str(e)}, status_code=500)
        
        return self.response(data={"message":"ok"}, status_code=200)

    def validate_form_data(self, data:dict)->bool:
        required_db_fields = ['provider', 'user', 'password', 'host', 'port', 'name']
        required_admin_fields = ['username', 'email', 'password', 'first_name', 'last_name']
        required_app_fields = ['type_distribution', 'country', 'lang', 'currency', 'time_zone', 'prefix_table']

        db_config = data.get('db_config', {})
        admin_user = data.get('admin_user', {})
        app_config = data.get('app_config', {})

        for field in required_db_fields:
            if field not in db_config or not db_config[field]:
                print("missing field:", field)
                return False

        if db_config.get("provider", "") != 'postgresql':
            return False

        # Validate admin settings if not local distribution
        if app_config.get('type_distribution') != 'local':
            for field in required_admin_fields:
                if field not in admin_user or not admin_user[field]:
                    print("missing admin field:", field)
                    return False
            
            if len(admin_user.get("password", "")) < 4:
                return False
            
            if "@" not in admin_user.get("email", ""):
                return False
            
            if len(admin_user.get("username", "")) < 4:
                return False
        
        # Validate application settings if provided
        if app_config:
            if app_config.get('type_distribution') == 'local':
                required_local_fields = ['type_distribution', 'prefix_table', 'selected_branch_id']
                for field in required_local_fields:
                    if field not in app_config or not app_config[field]:
                        print("missing local app field:", field)
                        return False
            else:
                for field in required_app_fields:
                    if field not in app_config or not app_config[field]:
                        print("missing app field:", field)
                        return False

            if app_config.get('type_distribution') not in ['cloud', 'local']:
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

        db_conf_path = join_paths(self.app.config.PATH_DIR_CONFIG, "db_conf.json")

        if not path_exist(db_conf_path):
            write_file(db_conf_path, "")

        import json

        write_file(db_conf_path, json.dumps(mapping))
        self.app.config.set_db_config(mapping)

    def _save_app_config(self):
        # Save type_distribution, lang, time_zone, prefix_table and currency to config files
        from core.utils import join_paths, write_file
        import json

        cfg_path = self.app.config.PATH_DIR_CONFIG

        # Type distribution
        td = (self.type_distribution or self.app.config.TYPE_DISTRIBUTION or 'cloud').strip()
        if td not in ['cloud', 'local']:
            td = 'cloud'
        write_file(join_paths(cfg_path, 'type_distribution.txt'), td)
        self.app.config.TYPE_DISTRIBUTION = td

        # Country
        country = (self.country or 'CM').strip().upper()
        write_file(join_paths(cfg_path, 'country.txt'), country)
        self.app.config.COUNTRY = country

        # Lang
        lang = (self.lang or self.app.config.LANG or 'fr').strip()
        write_file(join_paths(cfg_path, 'lang.txt'), lang)
        self.app.config.LANG = lang

        # Time zone
        tz = (self.time_zone or self.app.config.TIME_ZONE or 'UTC').strip()
        write_file(join_paths(cfg_path, 'time_zone.txt'), tz)
        self.app.config.TIME_ZONE = tz

        # Prefix table
        prefix = (self.prefix_table or self.app.config.PREFIX_TABLE or 'ml_').strip().lower()
        if not prefix.endswith('_'):
            prefix = prefix + '_'
        write_file(join_paths(cfg_path, 'prefix_table.txt'), prefix)
        self.app.config.PREFIX_TABLE = prefix

        # Currency
        cur = (self.currency or self.app.config.CURRENCY or 'XAF').strip()
        write_file(join_paths(cfg_path, 'currency.txt'), cur)
        self.app.config.CURRENCY = cur

        # Central Server (if local mode)
        if td == 'local':
            cs_data = {
                "central_server_url": (self.central_server_url or '').strip(),
                "central_server_username": (self.central_server_username or '').strip(),
                "central_server_password": (self.central_server_password or '').strip(),
                "selected_branch_id": (self.selected_branch_id or '').strip()
            }
            write_file(join_paths(cfg_path, 'central_server.json'), json.dumps(cs_data, indent=4))

        # Initialize/update infos_org.json with country, currency, and timezone
        infos_org_path = join_paths(cfg_path, 'infos_org.json')
        org_data = {}
        if path_exist(infos_org_path):
            try:
                org_data = json.loads(read_file(infos_org_path))
            except Exception:
                org_data = {}
        org_data["country"] = country
        org_data["currency"] = cur
        org_data["timezone"] = tz
        if "name" not in org_data:
            org_data["name"] = "Ma Société"
        write_file(infos_org_path, json.dumps(org_data, indent=4))
        self.app.config.infos_org = org_data

    async def _init_database(self):
        await self.app.db.close_engine()
        self.app.db.init_database()

    async def _create_admin_user(self):
        from core.utils.password import hash_password

        user_repo = UserRepository(module=self.module)

        existing_admin = await user_repo.user_sudo_exists()

        if existing_admin:
            raise Exception("Un utilisateur administrateur existe déjà.")

        from core.utils.generate import gen_id_by_uuid4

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
        # import base.models  # Importer pour enregistrer le modèle

        await self.app.db.create_all(BaseModel)

    def _lock_installation(self):
        install_lock_path = join_paths(self.app.config.PATH_DIR_CONFIG, "instal.lock")
    
        write_file(install_lock_path, "")

        self.app.timer_manager.set_timeout(self.app.restart, 3000)

