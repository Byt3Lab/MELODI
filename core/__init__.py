import pathlib
import os

PATH_DIR_RACINE = pathlib.Path(__file__).parent.parent.resolve()
PATH_DIR_CONFIG = os.path.join(PATH_DIR_RACINE, "config")
PATH_DIR_CORE = os.path.join(PATH_DIR_RACINE, "core")
PATH_DIR_BASE_MODULE = os.path.join(PATH_DIR_RACINE, "base")
PATH_DIR_MODULES = os.path.join(PATH_DIR_RACINE, "modules")

from core.utils import (
    join_paths, path_exist, read_file,
    get_config, save_config, delete_config, config_exists,
    get_config_db, save_config_db, delete_config_db, config_exists_db
)

def get_prefix_table(module_name: str | None = None) -> str:
    """
    Génère le préfixe unique et nettoyé pour les tables SQL d'un module spécifique.
    Garantit un format strict sans doublon d'underscores : "melodi_suku_"
    """
    prefix_global = ""
    
    # 1. Récupération et nettoyage strict du préfixe global via get_config (fallback "ml")
    global_val = get_config("prefix_table")
    if global_val:
        prefix_global = str(global_val).strip().lower().strip("_")
    else:
        prefix_global = "ml"

    # 2. Si aucun module n'est spécifié, on applique le global seul avec son suffixe
    if module_name is None:
        return f"{prefix_global}_" if prefix_global else ""

    # 3. Détermination du chemin du module
    module_name_clean = module_name.strip().lower()
    if module_name_clean == "base":
        path_dir_module = PATH_DIR_BASE_MODULE
    else:
        path_dir_module = join_paths(PATH_DIR_MODULES, module_name_clean)

    path_file_module_prefix_table = join_paths(path_dir_module, "prefix_table.txt")
    module_prefix = ""

    # 4. Récupération du préfixe spécifique au module (nettoyé également)
    if path_exist(path_file_module_prefix_table):
        module_prefix = read_file(path_file=path_file_module_prefix_table).strip().lower().strip("_")
    else:
        # Fallback dynamique
        module_prefix = module_name_clean.strip("_")

    # 5. Combinaison finale propre
    # On filtre les éléments vides pour éviter les underscores orphelins au début
    parts = [p for p in [prefix_global, module_prefix] if p]
    
    # On joint les morceaux avec un seul underscore et on ajoute le suffixe de fin
    return f"{'_'.join(parts)}_"

from .config import Config
from .application import Application

__all__ = [
    "Application",
    "Config",
    "get_prefix_table",
    "save_config",
    "get_config",
    "delete_config",
    "config_exists",
    "save_config_db",
    "get_config_db",
    "delete_config_db",
    "config_exists_db",
    "PATH_DIR_BASE_MODULE",
    "PATH_DIR_MODULES",
    "PATH_DIR_CORE",
    "PATH_DIR_CONFIG",
    "PATH_DIR_RACINE",
]