import subprocess
from .utils import is_service_installed, is_admin
from core.utils import get_os_type, get_service_name, join_paths
from core import PATH_DIR_RACINE
import os

service_name = get_service_name()
os_type = get_os_type()

def delete_linux_service():
    if not is_service_installed(service_name, os_type):
        print(f"❌ Le service '{service_name}' n'est pas installé sur le système.")
        return True

    try:
        subprocess.run(["systemctl", "stop", f"{service_name}.service"], check=True)
        subprocess.run(["systemctl", "disable", f"{service_name}.service"], check=True)
        subprocess.run(["rm", f"/etc/systemd/system/{service_name}.service"], check=True)
        subprocess.run(["systemctl", "daemon-reload"], check=True)
        print(f"✅ Le service Linux '{service_name}' a été arrêté et désactivé avec succès !")
        return True
    except Exception as e:
        print(f"❌ Échec de la suppression du service Linux : {e}")
        return False
        
def delete_windows_service():
    if not is_service_installed(service_name, os_type):
        print(f"❌ Le service '{service_name}' n'est pas installé sur le système.")
        return True 

    try:
        subprocess.run(["sc", "stop", service_name], check=True)
        subprocess.run(["sc", "delete", service_name], check=True)
        print(f"✅ Le service Windows '{service_name}' a été arrêté et supprimé avec succès !")
        return True
    except Exception as e:
        print(f"❌ Échec de la suppression du service Windows : {e}")
        return False

if is_admin(os_type):
    if os_type == "linux":
        delete_linux_service()
    elif os_type == "windows":
        delete_windows_service()
    else:
        print(f"OS not supported: {os_type}")
else:
    print(f"❌ ERREUR : Ce script nécessite des droits d'administration.")