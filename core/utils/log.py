
from core import PATH_DIR_RACINE    
from datetime import datetime
from core.utils import create_dir_if_not_exist, write_file, join_paths

def log(message, options: dict | None = None):
    date_day = datetime.now().strftime("%Y-%m-%d")
    
    path_dir_log = join_paths(PATH_DIR_RACINE, "storage", "logs")
    print(path_dir_log)
    create_dir_if_not_exist(path_dir=path_dir_log, permissions={"read": True, "write": True, "execute": True})

    path_file_log = join_paths(path_dir_log, f"{date_day}.log")

    heure_actuelle = datetime.now().strftime('%H:%M:%S')
    start_message = "---[START]---\n"
    end_message = "\n---[END]---\n"
    formatted_message = f"{start_message} [{heure_actuelle}] {message} {end_message}"

    write_file(path_file=path_file_log, content=formatted_message, mode="a")
