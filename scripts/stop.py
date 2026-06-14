# Pour permettre un redémarrage sans coupure, vous devez lancer Hypercorn avec plusieurs processus ouvriers (workers). La règle générale est d'avoir 2×nombre de cœurs CPU+1.

# Exemple pour un serveur avec 2 cœurs CPU (5 workers) :
# hypercorn main:app --workers 5 --bind 127.0.0.1:8000

#!/bin/bash

# 2. Vous demandez à Hypercorn de recharger le code proprement
# pkill -HUP -f hypercorn

# echo "Application Quart rechargée avec succès sans interruption !"
import subprocess
from core.utils import get_os_type, get_service_name
from .utils import is_service_installed

os_type = get_os_type()
service_name = get_service_name()

def stop_on_linux():
    if is_service_installed(service_name, os_type):
        subprocess.run(["systemctl", "stop", service_name])
        subprocess.run(["systemctl", "disable", service_name])
    else:
        subprocess.run(["pkill", "-HUP", "-f", "hypercorn"])
    print("Application stopped")

def stop_on_windows():
    if is_service_installed(service_name, os_type):
        subprocess.run(["sc", "stop", service_name])
    else:
        subprocess.run(["taskkill", "/F", "/IM", "python.exe"])
    print("Application stopped")

if os_type == "linux":
    stop_on_linux()
elif os_type == "windows":
    stop_on_windows()
else:
    print(f"OS not supported: {os_type}")