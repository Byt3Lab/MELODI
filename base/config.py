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