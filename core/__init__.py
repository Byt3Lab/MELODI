import pathlib
from core.utils import join_paths, path_exist, read_file

PATH_DIR_RACINE = pathlib.Path(__file__).parent.parent.resolve()
PATH_DIR_CONFIG = join_paths(PATH_DIR_RACINE, "config")
PATH_DIR_CORE = join_paths(PATH_DIR_RACINE, "core")
PATH_DIR_BASE_MODULE = join_paths(PATH_DIR_RACINE, "base")
PATH_DIR_MODULES = join_paths(PATH_DIR_RACINE, "modules")

def get_prefix_table(module_name=None):
    path = join_paths(PATH_DIR_CONFIG, "prefix_table.txt")
    prefix = ""
    if path_exist(path):
        prefix = read_file(path_file=path).strip()

    if module_name is not None:
        if module_name == "base":
            path_dir_module = PATH_DIR_BASE_MODULE
        else:
            path_dir_module = join_paths(PATH_DIR_MODULES, module_name)

        path_file_module_prefix_table = join_paths(path_dir_module, "prefix_table.txt")
        module_prefix = ""

        if path_exist(path_file_module_prefix_table):
            module_prefix = read_file(path_file=path_file_module_prefix_table).strip()

        prefix = prefix + module_prefix
    
    return prefix.lower()

from .config import Config
from .application import Application