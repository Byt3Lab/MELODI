import subprocess
from .utils import is_service_installed, is_admin
from core.utils import get_os_type, get_service_name, join_paths
from core import PATH_DIR_RACINE
import os

os_type = get_os_type()

base_dir = PATH_DIR_RACINE

if os_type == "linux":
    venv_python = join_paths(base_dir, "venv", "bin", "python3")
elif os_type == "windows":
    venv_python = join_paths(base_dir, "venv", "Scripts", "python.exe")

def install_linux_service(port, service_name):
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
    ExecStart={venv_python} -m scripts.start_server --port {port}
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
        
def install_windows_service(port, service_name):
    if is_service_installed(service_name, os_type):
        print(f"✅ Le service '{service_name}' est bien installé sur le système.")
        return True

    service_path = f"C:\\Windows\\System32\\sc.exe create {service_name} binPath= \"{venv_python} -m scripts.start_server --port {port}\" start=auto"

def install_service(port=5000, service_name=get_service_name()):
    if not is_admin(os_type):
        print(f"❌ ERREUR : Ce script nécessite des droits d'administration.")
        return

    if os_type == "linux":
        install_linux_service(port, service_name)
    elif os_type == "windows":
        install_windows_service(port, service_name)
    else:
        print(f"OS not supported: {os_type}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Install Melodi Service")
    parser.add_argument("--port", type=int, default=5000, help="Melodi server port")
    parser.add_argument("--service_name", type=str, default=get_service_name(), help="Melodi service name")
    args, unknown = parser.parse_known_args()
    
    install_service(args.port, args.service_name)