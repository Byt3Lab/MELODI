import subprocess
from .utils import is_service_installed, is_admin
from core.utils import get_os_type, get_service_name, join_paths
from core import PATH_DIR_RACINE
import os

service_name = get_service_name()
os_type = get_os_type()

base_dir = PATH_DIR_RACINE

if os_type == "linux":
    venv_python = join_paths(base_dir, "venv", "bin", "python3")
elif os_type == "windows":
    venv_python = join_paths(base_dir, "venv", "Scripts", "python.exe")
else:
    venv_python = None

def install_linux_service():
    if is_service_installed(service_name, os_type):
        print(f"✅ Le service '{service_name}' est bien installé sur le système.")
        return True

    service_path = f"/etc/systemd/system/{service_name}.service"
    user_name = os.getlogin() if hasattr(os, 'getlogin') else 'root'
    
    service_content = f"""[Unit]
    Description=MELODI ERP Application Service
    After=network.target

    [Service]
    Type=simple
    User={user_name}
    WorkingDirectory={base_dir}
    ExecStart={venv_python} -m scripts.start_server
    Restart=always
    RestartSec=5
    StandardOutput=journal
    StandardError=journal

    [Install]
    WantedBy=multi-user.target
    """

    try:
        # Écriture du fichier unitaire de service Systemd
        with open(service_path, "w", encoding="utf-8") as f:
            f.write(service_content)
            
        # Prise en compte du service par Systemd et lancement
        subprocess.run(["systemctl", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "enable", f"{service_name}.service"], check=True)
        subprocess.run(["systemctl", "start", f"{service_name}.service"], check=True)
        
        print(f"🚀 Le service Linux '{service_name}' a été installé et démarré avec succès !")
        return True
    except Exception as e:
        print(f"❌ Échec de l'installation du service Linux : {e}")
        return False
        
def install_windows_service():
    if is_service_installed(service_name, os_type):
        print(f"✅ Le service '{service_name}' est bien installé sur le système.")
        return True

    service_path = f"C:\\Windows\\System32\\sc.exe create {service_name} binPath= \"{venv_python} main.py\" start=auto"

if is_admin(os_type):
    if os_type == "linux":
        install_linux_service()
    elif os_type == "windows":
        install_windows_service()
    else:
        print(f"OS not supported: {os_type}")
else:
    print(f"❌ ERREUR : Ce script nécessite des droits d'administration.")