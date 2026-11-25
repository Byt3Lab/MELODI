import subprocess
import sys
import os

def get_mac_service_label(service_name: str) -> str:
    """Return the launchd label for a MELODI service on macOS."""
    clean = str(service_name or "melodi").strip()
    if clean.startswith("com."):
        return clean
    return f"com.melodi.{clean}"


def is_admin(os_type):
    """
    Vérifie si le script actuel est exécuté avec les privilèges administrateur.
    Renvoie True si admin/root, False sinon.
    """
    try:
        if os_type in ("linux", "mac", "darwin"):
            # ---- Test pour Linux / macOS ----
            if hasattr(os, 'getuid'):
                # os.getuid() renvoie 0 si l'utilisateur est 'root' (sudo)
                return os.getuid() == 0
        elif os_type == "windows":
            import ctypes
            # Appelle l'API Windows pour vérifier si le jeton actuel est élevé
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        else:
            return False
            
    except Exception as e:
        print(f"[-] Impossible de vérifier les privilèges : {e}")
        return False

def is_service_installed(service_name, os_type):
    if os_type == "windows":
        return is_windows_service_installed(service_name)
    elif os_type == "linux":
        return is_linux_service_installed(service_name)
    elif os_type in ("mac", "darwin"):
        return is_mac_service_installed(service_name)
    else:
        return False
        
def is_windows_service_installed(service_name):
    """
    Vérifie si un service Windows est installé.
    Renvoie True s'il existe, False sinon.
    """
    try:
        # Exécute la commande de requête de service
        result = subprocess.run(
            ["sc", "query", service_name],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        # Le code d'erreur 1060 signifie "The specified service does not exist as an installed service."
        if "1060" in result.stderr or "1060" in result.stdout:
            return False
            
        # Si la commande s'est exécutée avec succès (returncode 0), le service existe
        return result.returncode == 0
        
    except FileNotFoundError:
        print("[!] Erreur : Impossible d'exécuter la commande 'sc'.", file=sys.stderr)
        return False


def is_windows_task_installed(service_name):
    """
    Vérifie si une tâche planifiée Windows existe pour ce service.
    Renvoie True si elle existe, False sinon.
    """
    try:
        result = subprocess.run(
            ["schtasks", "/Query", "/TN", service_name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False


def is_linux_service_installed(service_name):
    """
    Vérifie si un service systemctl est installé sur le système.
    Renvoie True s'il existe, False sinon.
    """
    # Ajoute l'extension .service si elle a été oubliée
    if not service_name.endswith('.service'):
        service_name += '.service'

    unit_path = f"/etc/systemd/system/{service_name}"
    if os.path.exists(unit_path):
        return True

    try:
        # On exécute la commande de vérification sans afficher le résultat à l'écran
        result = subprocess.run(
            ["systemctl", "list-unit-files", service_name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False # Évite que Python ne lève une erreur si le service n'existe pas
        )
        
        # Si le code de retour est 0, le service est bien installé
        return result.returncode == 0
        
    except FileNotFoundError:
        # Sécurité si le script est lancé sur un OS sans systemctl (comme Windows)
        print("[!] Erreur : systemctl n'est pas disponible sur ce système.")
        return False


def is_mac_service_installed(service_name):
    """
    Vérifie si un service launchd est installé sur macOS.
    Renvoie True s'il existe, False sinon.
    """
    label = get_mac_service_label(service_name)
    for plist_name in (f"{label}.plist", f"{service_name}.plist"):
        if os.path.exists(f"/Library/LaunchDaemons/{plist_name}"):
            return True

    try:
        result = subprocess.run(
            ["launchctl", "list", label],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return result.returncode == 0
    except FileNotFoundError:
        print("[!] Erreur : launchctl n'est pas disponible sur ce système.")
        return False