from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "base"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)

class BaseTables(BaseModuleTables):
    """Centralisation dynamique des tables SQL du module de base de l'ERP."""
    USERS = f"{PREFIX_TABLE}users"
    CONTACTS = f"{PREFIX_TABLE}contacts"
    SCHEMA_MIGRATIONS = f"{PREFIX_TABLE}schema_migrations"
    ROLES = f"{PREFIX_TABLE}roles"
    PERMISSIONS = f"{PREFIX_TABLE}permissions"
    ROLE_PERMISSIONS = f"{PREFIX_TABLE}role_permissions"
    USER_ROLES = f"{PREFIX_TABLE}user_roles"
    ROLE_INHERITANCE = f"{PREFIX_TABLE}role_inheritance"
    CONTACT_ADDRESSES = f"{PREFIX_TABLE}contact_addresses"
    CONTACT_CHANNELS = f"{PREFIX_TABLE}contact_channels"
    CONTACT_CATEGORIES = f"{PREFIX_TABLE}contact_categories"
    COMPANY_BRANCHES = f"{PREFIX_TABLE}company_branches"
    USER_BRANCHES = f"{PREFIX_TABLE}user_branches"
    BRANCH_CATEGORIES = f"{PREFIX_TABLE}branch_categories"
    BRANCH_CATEGORY_REL = f"{PREFIX_TABLE}branch_category_rel"
    CONTACT_CATEGORY_REL = f"{PREFIX_TABLE}contact_category_rel"
    CONTACT_COMPANY_REL = f"{PREFIX_TABLE}contact_company_rel"
    SMTP_ACCOUNTS = f"{PREFIX_TABLE}smtp_accounts"
    CURRENCIES = f"{PREFIX_TABLE}currencies"
    EXCHANGE_RATES = f"{PREFIX_TABLE}exchange_rates"
    TAX_ZONES = f"{PREFIX_TABLE}tax_zones"
    TAXES = f"{PREFIX_TABLE}taxes"
    TAX_RULES = f"{PREFIX_TABLE}tax_rules"
    SETTINGS = f"{PREFIX_TABLE}settings"
    # Geographic structure
    GEO_COUNTRIES = f"{PREFIX_TABLE}geo_countries"
    GEO_REGIONS = f"{PREFIX_TABLE}geo_regions"
    GEO_CITIES = f"{PREFIX_TABLE}geo_cities"
    GEO_ZONES = f"{PREFIX_TABLE}geo_zones"
    GEO_ZONE_COUNTRY_REL = f"{PREFIX_TABLE}geo_zone_country_rel"
    # Media management
    MEDIA = f"{PREFIX_TABLE}media"
    # Local servers & offline sync
    LOCAL_SERVERS = f"{PREFIX_TABLE}local_servers"
    SYNC_QUEUE = f"{PREFIX_TABLE}sync_queue"
    # Universal bug & error tracking
    ERROR_EVENTS = f"{PREFIX_TABLE}error_events"