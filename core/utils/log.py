import os
from datetime import datetime
from core import PATH_DIR_RACINE    
from core.utils import create_dir_if_not_exist, write_file, join_paths, run_background

path_dir_log = join_paths(PATH_DIR_RACINE, "storage", "logs")
# On s'assure que le dossier racine des logs existe au démarrage du module
create_dir_if_not_exist(path_dir=path_dir_log, permissions={"read": True, "write": True, "execute": True})

# Utilisation d'un set pour une recherche en O(1) (plus rapide qu'une liste)
LOG_TYPES_ALLOWED = {"activities", "errors", "infos"}

def _write_log_to_file(path_file_log: str, formatted_message: str, path_dir_log_type: str):
    """Effectue l'écriture réelle dans le fichier log."""
    try:
        # On tente d'écrire directement (Optimisation performance)
        write_file(path_file=path_file_log, content=formatted_message, mode="a")
    except FileNotFoundError:
        # Si les sous-dossiers n'existent pas encore (ex: premier log de la journée ou d'un nouveau module)
        try:
            os.makedirs(path_dir_log_type, exist_ok=True)
        except Exception:
            create_dir_if_not_exist(path_dir=path_dir_log_type, permissions={"read": True, "write": True, "execute": True})
            
        write_file(path_file=path_file_log, content=formatted_message, mode="a")

def log(message: str, module_name: str | None = None, options: dict | None = None):
    """
    Enregistre un message de log en arrière-plan.
    Utilise la fonction utilitaire run_background pour gérer l'exécution non bloquante.
    """
    now = datetime.now()
    date_day = now.strftime("%Y-%m-%d")
    heure_actuelle = now.strftime('%H:%M:%S')
    
    # 1. Détermination du sous-dossier du module
    module_folder = module_name.strip() if module_name and module_name.strip() else "core"
    
    # 2. Détermination du type de log
    log_type = "infos"
    if options and "log_type" in options:
        provided_type = options["log_type"]
        if provided_type in LOG_TYPES_ALLOWED:
            log_type = provided_type

    # 3. Construction des chemins
    path_dir_log_type = join_paths(path_dir_log, module_folder, log_type)
    path_file_log = join_paths(path_dir_log_type, f"{date_day}.log")

    # 4. Nettoyage du message pour garantir le format MONO-LIGNE
    clean_message = str(message).replace("\r", "").replace("\n", " | ")

    # Format standard : [2026-06-19 14:30:22] [INFOS] Mon message de log
    formatted_message = f"[{date_day} {heure_actuelle}] [{log_type.upper()}] {clean_message}\n"

    # 5. Exécution en arrière-plan via l'utilitaire global
    run_background(_write_log_to_file, path_file_log, formatted_message, path_dir_log_type)