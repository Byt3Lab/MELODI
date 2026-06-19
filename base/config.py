from core import get_prefix_table
from core.db.module_tables import ModuleTables

MODULE_NAME = "base"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)

class BaseTables(ModuleTables):
    """Centralisation dynamique des tables SQL du module de base de l'ERP."""
    USERS = f"{PREFIX_TABLE}users"
    CONTACTS = f"{PREFIX_TABLE}contacts"
    SCHEMA_MIGRATIONS = f"{PREFIX_TABLE}schema_migrations"  # Une nouvelle table s'ajoute ici...