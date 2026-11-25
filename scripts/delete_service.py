import os
import shutil
import subprocess
import sys

from core import PATH_DIR_RACINE
from core.utils import get_os_type, get_service_name, join_paths
from .utils import (
    get_mac_service_label,
    is_admin,
    is_service_installed,
    is_windows_service_installed,
    is_windows_task_installed,
)

os_type = get_os_type()
base_dir = PATH_DIR_RACINE


def delete_linux_service(service_name: str) -> bool:
    """Stop, disable, and remove a systemd service unit on Linux."""
    unit_name = service_name if service_name.endswith(".service") else f"{service_name}.service"
    unit_path = f"/etc/systemd/system/{unit_name}"

    if not is_service_installed(service_name, "linux") and not os.path.exists(unit_path):
        print(f"❌ Le service '{service_name}' n'est pas installé sur le système.")
        return True

    try:
        subprocess.run(["systemctl", "stop", unit_name], check=False)
        subprocess.run(["systemctl", "disable", unit_name], check=False)
        if os.path.exists(unit_path):
            os.remove(unit_path)
        subprocess.run(["systemctl", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "reset-failed"], check=False)
        print(f"✅ Le service Linux '{service_name}' a été arrêté et supprimé avec succès !")
        return True
    except Exception as e:
        print(f"❌ Échec de la suppression du service Linux : {e}")
        return False


def delete_windows_service(service_name: str) -> bool:
    """Stop and remove a Windows service (SCM/NSSM) and/or scheduled task."""
    has_scm = is_windows_service_installed(service_name)
    has_task = is_windows_task_installed(service_name)
    bat_path = join_paths(base_dir, "storage", "services", f"{service_name}_run.bat")

    if not has_scm and not has_task and not os.path.exists(bat_path):
        print(f"❌ Le service '{service_name}' n'est pas installé sur le système.")
        return True

    try:
        if has_scm:
            nssm_exe = shutil.which("nssm")
            if nssm_exe:
                subprocess.run([nssm_exe, "stop", service_name], check=False)
                subprocess.run([nssm_exe, "remove", service_name, "confirm"], check=True)
            else:
                subprocess.run(["sc", "stop", service_name], check=False)
                subprocess.run(["sc", "delete", service_name], check=True)

        if has_task:
            subprocess.run(["schtasks", "/End", "/TN", service_name], check=False)
            subprocess.run(["schtasks", "/Delete", "/TN", service_name, "/F"], check=True)

        if os.path.exists(bat_path):
            os.remove(bat_path)

        print(f"✅ Le service Windows '{service_name}' a été arrêté et supprimé avec succès !")
        return True
    except Exception as e:
        print(f"❌ Échec de la suppression du service Windows : {e}")
        return False


def delete_mac_service(service_name: str) -> bool:
    """Stop, unload, and remove a launchd LaunchDaemon on macOS."""
    label = get_mac_service_label(service_name)
    candidate_plists = [
        f"/Library/LaunchDaemons/{label}.plist",
        f"/Library/LaunchDaemons/{service_name}.plist",
    ]
    existing_plists = [p for p in dict.fromkeys(candidate_plists) if os.path.exists(p)]

    if not is_service_installed(service_name, "mac") and not existing_plists:
        print(f"❌ Le service '{service_name}' n'est pas installé sur le système.")
        return True

    try:
        subprocess.run(["launchctl", "bootout", f"system/{label}"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for plist_path in existing_plists:
            subprocess.run(["launchctl", "unload", "-w", plist_path], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            os.remove(plist_path)
        print(f"✅ Le service macOS '{service_name}' ({label}) a été arrêté et supprimé avec succès !")
        return True
    except Exception as e:
        print(f"❌ Échec de la suppression du service macOS : {e}")
        return False


def delete_service(service_name: str = get_service_name()) -> bool:
    """Delete the MELODI system service for the current OS."""
    if not is_admin(os_type):
        print("❌ ERREUR : Ce script nécessite des droits d'administration (sudo / Administrateur).")
        return False

    if os_type == "linux":
        return delete_linux_service(service_name)
    if os_type in ("mac", "darwin"):
        return delete_mac_service(service_name)
    if os_type == "windows":
        return delete_windows_service(service_name)

    print(f"OS not supported: {os_type}")
    return False


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Delete Melodi System Service (Linux, macOS & Windows)")
    parser.add_argument("--service_name", type=str, default=get_service_name(), help="Melodi service name")
    args, _ = parser.parse_known_args()
    ok = delete_service(args.service_name)
    sys.exit(0 if ok else 1)
