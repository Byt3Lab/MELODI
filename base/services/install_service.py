from core.service import Service
from base.repositories import UserRepository
from core.utils import join_paths, path_exist, write_file, read_file
import json
import os

class InstallService(Service):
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
        self.type_distribution = app_config.get('type_distribution', 'cloud')
        self.country = app_config.get('country', 'CM')
        self.lang = app_config.get('lang', 'fr')
        self.currency = app_config.get('currency', 'XAF')
        self.time_zone = app_config.get('time_zone', 'UTC')
        self.prefix_table = app_config.get('prefix_table', 'ml_')
        self.central_server_url = app_config.get('central_server_url')
        self.central_server_username = app_config.get('central_server_username')
        self.central_server_password = app_config.get('central_server_password')
        self.selected_branch_id = app_config.get('selected_branch_id')

        # 5. Extract Headquarters branch info
        self.hq_name = app_config.get('hq_name', 'Siège Principal')
        self.hq_code = app_config.get('hq_code', 'SIEGE')
        self.hq_email = app_config.get('hq_email')
        self.hq_phone = app_config.get('hq_phone')
        self.hq_city = app_config.get('hq_city')
        self.hq_state = app_config.get('hq_region') or app_config.get('hq_state')
        self.hq_street = app_config.get('hq_street')
        self.hq_zip_code = app_config.get('hq_zip_code')
        self.hq_region_code = app_config.get('hq_region_code')
        self.hq_city_code = app_config.get('hq_city_code')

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
            admin_conf_path = join_paths(self.app.config.PATH_DIR_CONFIG, "admin_temp.json")
            write_file(admin_conf_path, json.dumps(admin_data, indent=4))
            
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
                "hq_city_code": self.hq_city_code
            }
            hq_conf_path = join_paths(self.app.config.PATH_DIR_CONFIG, "hq_temp.json")
            write_file(hq_conf_path, json.dumps(hq_data, indent=4))
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de la sauvegarde des configurations: {str(e)}"}, status_code=500)

        # Write "installing" into install.lock
        try:
            install_lock_path = join_paths(self.app.config.PATH_DIR_CONFIG, "install.lock")
            write_file(install_lock_path, "installing")
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de l'écriture du lock: {str(e)}"}, status_code=500)

        # Restart app loop after 1 second
        self.app.timer_manager.set_timeout(self.app.reload, 1000)
        return self.response(data={"message": "ok"}, status_code=200)

    async def finalize_install(self) -> dict:
        if not self.app.config.is_installing():
            return self.response(data={"message": "L'application n'est pas en cours d'installation."}, status_code=400)

        admin_conf_path = join_paths(self.app.config.PATH_DIR_CONFIG, "admin_temp.json")
        if not path_exist(admin_conf_path):
            return self.response(data={"message": "Identifiants administrateurs temporaires introuvables."}, status_code=400)

        try:
            admin_data = json.loads(read_file(admin_conf_path))
            self.admin_username = admin_data.get('username')
            self.admin_email = admin_data.get('email')
            self.admin_password = admin_data.get('password')
            self.admin_first_name = admin_data.get('first_name')
            self.admin_last_name = admin_data.get('last_name')
        except Exception as e:
            return self.response(data={"message": f"Erreur lors de la lecture des données admin: {str(e)}"}, status_code=500)

        self.type_distribution = self.app.config.TYPE_DISTRIBUTION
        self.currency = self.app.config.CURRENCY
        self.time_zone = self.app.config.TIME_ZONE
        self.lang = self.app.config.LANG

        country_path = join_paths(self.app.config.PATH_DIR_CONFIG, "country.txt")
        self.country = read_file(country_path).strip() if path_exist(country_path) else "CM"

        hq_conf_path = join_paths(self.app.config.PATH_DIR_CONFIG, "hq_temp.json")
        if path_exist(hq_conf_path):
            try:
                hq_data = json.loads(read_file(hq_conf_path))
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
            except Exception as e:
                return self.response(data={"message": f"Erreur lors de la lecture des données HQ temporaires: {str(e)}"}, status_code=500)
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

        # Check if a sudo user already exists in the database
        try:
            sudo_exists = await self.app.verify_user_sudo_exist()
            if sudo_exists:
                instal_lock_path = join_paths(self.app.config.PATH_DIR_CONFIG, "install.lock")
                write_file(instal_lock_path, "finish")
                
                if path_exist(admin_conf_path):
                    os.remove(admin_conf_path)
                if path_exist(hq_conf_path):
                    os.remove(hq_conf_path)
                    
                self.app.config.__init__()
                self.app.timer_manager.set_timeout(self.app.reload, 1000)
                return self.response(data={"message": "ok"}, status_code=200)
        except Exception:
            pass

        # 2. Create database schemas and seed data
        try:
            await self.app.db.close_engine()
            self.app.db.init_database()
            
            await self._create_all_base_tables()

            # Seed default currency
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

            # Create HQ branch & settings in cloud mode
            if self.type_distribution == 'cloud':
                from base.repositories.branch_repository import BranchRepository
                from base.repositories.setting_repository import SettingRepository
                from core.utils.generate import gen_id_by_uuid4
                from base.models.geo_model import CountryModel, RegionModel, CityModel
                
                async with self.app.db.get_session() as session:
                    from core.utils.geo import get_country as get_std_country
                    std_c = get_std_country(self.country)
                    c_name = std_c.get("name", self.country) if std_c else self.country
                    
                    stmt_c = select(CountryModel).filter_by(name=c_name)
                    c_obj = (await session.execute(stmt_c)).scalar_one_or_none()
                    if not c_obj:
                        c_obj = CountryModel(name=c_name, code_iso=(self.country + 'X')[:3].upper(), default_currency_code=self.currency)
                        session.add(c_obj)
                        await session.commit()
                        await session.refresh(c_obj)
                    
                    r_name = (self.hq_state or "Région Principale").strip()
                    stmt_r = select(RegionModel).filter_by(country_id=c_obj.code_iso, name=r_name)
                    r_obj = (await session.execute(stmt_r)).scalar_one_or_none()
                    if not r_obj:
                        if self.hq_region_code:
                            r_id = self.hq_region_code.lower().strip()
                        else:
                            r_id = c_name.lower().replace(' ', '_') + '_' + r_name.lower().replace(' ', '_')
                        r_obj = RegionModel(id=r_id, country_id=c_obj.code_iso, name=r_name)
                        session.add(r_obj)
                        await session.commit()
                        await session.refresh(r_obj)
                    
                    city_name = (self.hq_city or "Ville Principale").strip()
                    stmt_city = select(CityModel).filter_by(region_id=r_obj.id, name=city_name)
                    city_obj = (await session.execute(stmt_city)).scalar_one_or_none()
                    if not city_obj:
                        if self.hq_city_code:
                            city_unique_id = f"{self.hq_city_code.lower().strip()}"
                        else:
                            city_unique_id = f"{r_obj.id}_{city_name.lower().replace(' ', '_')}"
                        city_obj = CityModel(id=city_unique_id, region_id=r_obj.id, name=city_name, postal_code=self.hq_zip_code)
                        session.add(city_obj)
                        await session.commit()
                        await session.refresh(city_obj)
                        
                branch_id = gen_id_by_uuid4()
                self.created_branch_id = branch_id
                
                branch_data = {
                    "branch_id": branch_id,
                    "code": self.hq_code.strip().upper(),
                    "name": self.hq_name.strip(),
                    "city": city_obj.name,
                    "state": r_obj.name,
                    "street": (self.hq_street or "").strip(),
                    "email": (self.hq_email or "").strip() or None,
                    "phone": (self.hq_phone or "").strip() or None,
                    "zip_code": (self.hq_zip_code or "").strip() or None,
                    "country": c_obj.name,
                    "city_id": city_obj.id,
                    "currency_code": self.currency,
                    "timezone": self.time_zone,
                    "is_active": True
                }
                
                branch_repo = BranchRepository(self.module)
                await branch_repo.create_branch(branch_data, ["branch"])
                
                setting_repo = SettingRepository(self.module)
                await setting_repo.set_setting("org_branch_id", branch_id)
                await setting_repo.set_setting("org_name", self.hq_name.strip())
                await setting_repo.set_setting("org_default_language", self.lang)

        except Exception as e:
            return self.response(data={"message": f"Erreur lors de la création des tables: {str(e)}"}, status_code=500)

        # 3. Create Admin User
        if self.type_distribution != 'local':
            try:
                await self._create_admin_user()
                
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
                return self.response(data={"message": f"Erreur lors de la création de l'administrateur: {str(e)}"}, status_code=500)

        # 4. Lock installation
        try:
            instal_lock_path = join_paths(self.app.config.PATH_DIR_CONFIG, "install.lock")
            write_file(instal_lock_path, "finish")
            
            if path_exist(admin_conf_path):
                os.remove(admin_conf_path)
            
            hq_conf_path = join_paths(self.app.config.PATH_DIR_CONFIG, "hq_temp.json")
            if path_exist(hq_conf_path):
                os.remove(hq_conf_path)

            self.app.config.__init__()
        except Exception as e:
            return self.response(data={"message": f"Erreur lors du verrouillage: {str(e)}"}, status_code=500)

        self.app.timer_manager.set_timeout(self.app.reload, 1000)
        return self.response(data={"message": "ok"}, status_code=200)
    
    def validate_form_data(self, data: dict) -> bool:
        required_db_fields = ['provider', 'user', 'password', 'host', 'port', 'name']
        required_admin_fields = ['username', 'email', 'password', 'first_name', 'last_name']

        db_config = data.get('db_config', {})
        admin_user = data.get('admin_user', {})
        app_config = data.get('app_config', {})

        for field in required_db_fields:
            if field not in db_config or not db_config[field]:
                return False

        if db_config.get("provider") != 'postgresql':
            return False

        if app_config.get('type_distribution') != 'local':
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
            if app_config.get('type_distribution') == 'local':
                required_local_fields = ['type_distribution', 'prefix_table', 'selected_branch_id']
                for field in required_local_fields:
                    if field not in app_config or not app_config[field]:
                        return False
            else:
                required_cloud_fields = ['type_distribution', 'country', 'lang', 'currency', 'time_zone', 'prefix_table']
                for field in required_cloud_fields:
                    if field not in app_config or not app_config[field]:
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
        write_file(db_conf_path, json.dumps(mapping, indent=4))
        self.app.config.set_db_config(mapping)

    def _save_app_config(self):
        cfg_path = self.app.config.PATH_DIR_CONFIG

        td = (self.type_distribution or 'cloud').strip()
        write_file(join_paths(cfg_path, 'type_distribution.txt'), td)
        self.app.config.TYPE_DISTRIBUTION = td

        country = (self.country or 'CM').strip().upper()
        write_file(join_paths(cfg_path, 'country.txt'), country)

        lang = (self.lang or 'fr').strip()
        write_file(join_paths(cfg_path, 'lang.txt'), lang)
        self.app.config.LANG = lang

        tz = (self.time_zone or 'UTC').strip()
        write_file(join_paths(cfg_path, 'time_zone.txt'), tz)
        self.app.config.TIME_ZONE = tz

        prefix = (self.prefix_table or 'ml_').strip().lower()
        if not prefix.endswith('_'):
            prefix += '_'
        write_file(join_paths(cfg_path, 'prefix_table.txt'), prefix)
        self.app.config.PREFIX_TABLE = prefix

        cur = (self.currency or 'XAF').strip()
        write_file(join_paths(cfg_path, 'currency.txt'), cur)
        self.app.config.CURRENCY = cur

        if td == 'local':
            cs_data = {
                "central_server_url": (self.central_server_url or '').strip(),
                "central_server_username": (self.central_server_username or '').strip(),
                "central_server_password": (self.central_server_password or '').strip(),
                "selected_branch_id": (self.selected_branch_id or '').strip()
            }
            write_file(join_paths(cfg_path, 'central_server.json'), json.dumps(cs_data, indent=4))

        infos_org_path = join_paths(cfg_path, 'infos_org.json')
        org_data = {}
        if path_exist(infos_org_path):
            try:
                org_data = json.loads(read_file(infos_org_path))
            except Exception:
                org_data = {}
        org_data["name"] = self.hq_name.strip()
        org_data["country"] = country
        org_data["currency"] = cur
        org_data["timezone"] = tz
        write_file(infos_org_path, json.dumps(org_data, indent=4))
        self.app.config.infos_org = org_data

        import secrets
        new_secret_key = secrets.token_hex(24)
        new_jwt_key = secrets.token_hex(24)
        write_file(join_paths(cfg_path, 'secret_key.txt'), new_secret_key)
        write_file(join_paths(cfg_path, 'jwt_secret_key.txt'), new_jwt_key)

    async def _init_database(self):
        await self.app.db.close_engine()
        self.app.db.init_database()

    async def _create_admin_user(self):
        from core.utils.password import hash_password
        from core.utils.generate import gen_id_by_uuid4

        user_repo = UserRepository(module=self.module)
        existing_admin = await user_repo.user_sudo_exists()
        if existing_admin:
            raise Exception("Un utilisateur administrateur existe déjà.")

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