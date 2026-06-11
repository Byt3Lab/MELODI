from core import PATH_DIR_MODULES, get_prefix_table, path_exist, read_file, join_paths
import os

class PrefixTable:
    def __init__(self):
        self.prefixs: dict[str, str] = {}
        self.load()
    
    def get(self, module_name:str):  
        if module_name in self.prefixs:
            return self.prefixs[module_name]
        prefix = get_prefix_table(module_name)
        self.prefixs[module_name] = prefix
        return prefix
    
    def load(self):
        self.get("base")
        path_dir_modules = PATH_DIR_MODULES

        for name in os.listdir(path_dir_modules):
            if name.startswith(".") or name.startswith("__") or name.endswith(".py") or name.endswith(".pyc"):
                continue
            self.get(name)